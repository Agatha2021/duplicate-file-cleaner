# -*- coding: utf-8 -*-
"""
重复文件清理核心脚本（供 skill 调用）

用法：
  python dedup_core.py scan   "<文件夹>" [--keep newest|oldest] [--min-size MB] [--plan 路径]
  python dedup_core.py execute "<删除计划.json>"
  python dedup_core.py verify  "<删除计划.json>"

安全：删除一律通过 Windows 系统回收站接口送入回收站，可还原；绝不永久删除。
零依赖：只用 Python 标准库 + Windows 系统 API，无需 pip install 任何东西。
"""

import sys
import os
import json
import hashlib
import collections
import re
import argparse
import ctypes
from ctypes import wintypes

MB = 1048576
COPY_RE = re.compile(r'\(\d+\)')


# ---- Windows 系统回收站接口（零依赖） ----
class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ('hwnd', wintypes.HWND),
        ('wFunc', wintypes.UINT),
        ('pFrom', wintypes.LPCWSTR),
        ('pTo', wintypes.LPCWSTR),
        ('fFlags', ctypes.c_uint16),
        ('fAnyOperationsAborted', wintypes.BOOL),
        ('hNameMappings', ctypes.c_void_p),
        ('lpszProgressTitle', wintypes.LPCWSTR),
    ]


FO_DELETE = 0x0003
FOF_ALLOWUNDO = 0x0040      # 送入回收站（可还原）
FOF_NOCONFIRMATION = 0x0010
FOF_NOERRORUI = 0x0400
FOF_SILENT = 0x0004
RECYCLE_FLAGS = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT


def send_to_recycle(path):
    """用 Windows 系统 API 把文件送入回收站，返回 (是否成功, 错误码)。"""
    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = FO_DELETE
    op.pFrom = os.path.abspath(path) + '\0'   # SHFileOperation 要求双 NUL 结尾
    op.pTo = None
    op.fFlags = RECYCLE_FLAGS
    op.fAnyOperationsAborted = False
    op.hNameMappings = None
    op.lpszProgressTitle = None
    try:
        res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    except Exception as e:
        return False, str(e)
    return (res == 0 and not op.fAnyOperationsAborted), res


def long_path(p):
    p = os.path.abspath(p)
    return p if p.startswith('\\\\?\\') else '\\\\?\\' + p


def short_path(p):
    return p[4:] if p.startswith('\\\\?\\') else p


def rel_path(p, root_long):
    if p.startswith(root_long):
        return p[len(root_long):].lstrip('\\')
    return short_path(p)


def md5_of(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def cmd_scan(args):
    root = os.path.abspath(args.folder)
    if not os.path.isdir(root):
        print(json.dumps({'error': '目录不存在: %s' % root}, ensure_ascii=False))
        return 1
    root_long = long_path(root)
    min_bytes = args.min_size * MB

    by_size = collections.defaultdict(list)
    nfiles = 0
    for dp, _, files in os.walk(root_long):
        for fn in files:
            p = os.path.join(dp, fn)
            try:
                by_size[os.stat(p).st_size].append(p)
                nfiles += 1
            except Exception:
                pass

    cands = {s: ps for s, ps in by_size.items()
             if s > 0 and len(ps) > 1 and s >= min_bytes}
    by_hash = collections.defaultdict(list)
    for s, ps in cands.items():
        for p in ps:
            try:
                by_hash[(s, md5_of(p))].append(p)
            except Exception:
                pass
    dups = [(s, h, ps) for (s, h), ps in by_hash.items() if len(ps) > 1]
    dups.sort(key=lambda x: -(x[0] * (len(x[2]) - 1)))

    plan = []
    for s, h, ps in dups:
        items = []
        for p in ps:
            try:
                m = os.stat(p).st_mtime
            except Exception:
                m = 0
            marked = 1 if COPY_RE.search(os.path.splitext(os.path.basename(p))[0]) else 0
            items.append({'path': p, 'rel': rel_path(p, root_long), 'mtime': m,
                          'marked': marked, 'plen': len(p)})
        if args.keep == 'oldest':
            items.sort(key=lambda x: (x['mtime'], x['marked'], x['plen'], x['rel']))
        else:
            items.sort(key=lambda x: (-x['mtime'], x['marked'], x['plen'], x['rel']))
        plan.append({'size': s, 'keep': items[0], 'delete': items[1:]})

    total_del = sum(len(g['delete']) for g in plan)
    freed = sum(g['size'] * len(g['delete']) for g in plan)
    data = {'root': root, 'root_long': root_long, 'nfiles': nfiles,
            'groups': len(plan), 'total_del': total_del, 'freed_bytes': freed,
            'freed_MB': round(freed / MB, 1), 'plan': plan}

    plan_path = args.plan or os.path.join(root, '删除计划.json')
    with open(plan_path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)

    summary = {k: data[k] for k in ('root', 'nfiles', 'groups', 'total_del', 'freed_MB')}
    summary['plan_path'] = plan_path
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_execute(args):
    if sys.platform != 'win32':
        print(json.dumps({'error': '本工具仅支持 Windows 系统'}, ensure_ascii=False))
        return 1
    if not os.path.exists(args.plan):
        print(json.dumps({'error': '删除计划不存在: %s' % args.plan}, ensure_ascii=False))
        return 1
    with open(args.plan, encoding='utf-8') as f:
        plan = json.load(f)

    targets = []
    for g in plan:
        for d in g['delete']:
            targets.append({'path': short_path(d['path']), 'rel': d['rel']})

    ok = fail = skip = 0
    errors = []
    for t in targets:
        if not os.path.exists(t['path']):
            skip += 1
            continue
        success, code = send_to_recycle(t['path'])
        if success and not os.path.exists(t['path']):
            ok += 1
        else:
            fail += 1
            errors.append({'file': t['rel'], 'error': '系统回收站接口返回: %s' % code})

    result = {'deleted': ok, 'failed': fail, 'skipped': skip, 'errors': errors[:50]}
    log_path = os.path.join(os.path.dirname(os.path.abspath(args.plan)), '清理日志.txt')
    try:
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write('删除 %d，失败 %d，跳过 %d\n' % (ok, fail, skip))
            for e in errors:
                f.write('失败: %s | %s\n' % (e['file'], e['error']))
        result['log_path'] = log_path
    except Exception:
        pass
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_verify(args):
    if not os.path.exists(args.plan):
        print(json.dumps({'error': '删除计划不存在: %s' % args.plan}, ensure_ascii=False))
        return 1
    with open(args.plan, encoding='utf-8') as f:
        plan = json.load(f)
    keep_ok = keep_total = left = 0
    for g in plan:
        keep_total += 1
        if os.path.exists(short_path(g['keep']['path'])):
            keep_ok += 1
        for d in g['delete']:
            if os.path.exists(short_path(d['path'])):
                left += 1
    passed = (keep_ok == keep_total and left == 0)
    print(json.dumps({'keep_ok': keep_ok, 'keep_total': keep_total,
                      'delete_remaining': left, 'passed': passed}, ensure_ascii=False, indent=2))
    return 0 if passed else 1


def main():
    ap = argparse.ArgumentParser(description='重复文件清理核心脚本')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p1 = sub.add_parser('scan')
    p1.add_argument('folder')
    p1.add_argument('--keep', choices=['newest', 'oldest'], default='newest')
    p1.add_argument('--min-size', type=float, default=0)
    p1.add_argument('--plan', default=None)
    p1.set_defaults(func=cmd_scan)

    p2 = sub.add_parser('execute')
    p2.add_argument('plan')
    p2.set_defaults(func=cmd_execute)

    p3 = sub.add_parser('verify')
    p3.add_argument('plan')
    p3.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
