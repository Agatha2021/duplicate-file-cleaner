# 重复文件清理 skill（WorkBuddy 技能）

一个 Install 到 WorkBuddy 就能用的技能：你说一句话，它帮你找出文件夹里内容完全相同的重复文件，每组保留一份、其余送进回收站（可还原）。

**适合人群**：已经在用 WorkBuddy 的人。完全零基础、不用 WorkBuddy 的人不适用（那种情况请用桌面 exe 版）。

---

## 它是干什么的

- 找出文件夹里**内容完全相同**的文件（按内容比对，改了名也能认出来）
- 每组保留一份原件，其余移到**回收站**，随时可还原
- 删除前会先扫描、列出结果、等你确认，绝不偷偷删
- 扫描 → 确认 → 清理 → 验证，全程有据可查

---

## 怎么安装（约 1 分钟）

### 第 1 步：下载

在本仓库右侧 **Releases** 里下载 `duplicate-file-cleaner.zip`。

### 第 2 步：解压

把 zip 解压，得到一个 `duplicate-file-cleaner` 文件夹（里面有 SKILL.md 和 scripts 文件夹）。

### 第 3 步：放到 skills 目录

把这个 `duplicate-file-cleaner` 文件夹整个放到 WorkBuddy 的技能目录里：

```
C:\Users\你的用户名\.workbuddy\skills\duplicate-file-cleaner\
```

放好后应该是这个样子：

```
C:\Users\你的用户名\.workbuddy\skills\
└── duplicate-file-cleaner\
    ├── SKILL.md
    └── scripts\
        └── dedup_core.py
```

> 提示：如果 `.workbuddy\skills` 文件夹不存在，就自己新建一个。

### 第 4 步：重启 WorkBuddy

关掉再打开 WorkBuddy，技能就生效了。

### 第 5 步：装一个小依赖（只需一次）

这个技能用 `send2trash` 把文件送进回收站。如果你的电脑还没装，打开命令行（Win+R 输入 cmd 回车），粘贴这行回车：

```
pip install send2trash
```

> 如果提示 pip 不是内部命令，说明没装 Python。让懂电脑的同事帮忙装一下 Python 3，再执行上面这行。

---

## 怎么用

安装好后，直接在 WorkBuddy 里用大白话说话就行，比如：

- “帮我清理 D 盘资料文件夹里的重复文件”
- “扫描一下微信文件目录，看看有多少重复的，先别删”
- “把重复文件清掉，每组保留最早的那份”

它会先扫描并告诉你结果（多少组重复、能腾多少空间），**等你确认后才删除**。你也可以随时追问“为什么这两个算重复”。

---

## 常见问题

**Q：会误删文件吗？**
A：只删内容完全相同的文件，每组必留一份，且删除进回收站可还原。删除前会让你确认。

**Q：扫描很久没反应？**
A：文件上万时比对内容要几分钟，属正常。可以说“只处理大于 10MB 的文件”快速清大文件。

**Q：删除后去哪找？**
A：Windows 回收站，右键“还原”即可。

**Q：支持什么系统？**
A：Windows 10/11，需装 Python 3。

---

## 给开发者

- `SKILL.md`：技能定义（触发词、工作流程、安全规则）
- `scripts/dedup_core.py`：核心脚本，三个命令 `scan` / `execute` / `verify`
- 打包命令（技能作者用）：`python package_skill.py <skill目录> <输出目录>`

## 许可

MIT，详见 LICENSE。
