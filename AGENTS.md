# 工作区规则

## 从哪开始

从 [主题索引](workspace/index.md) 逐级阅读命中的子主题和问题。通用操作读 [日常操作 skill](.agents/skills/workspace-operator/SKILL.md)。当前环境缺少能力时读 [适配器实现 skill](.agents/skills/adapter-implementation/SKILL.md)。按任务打开链接，限制首次读取的文件。

## 放在哪里

- `workspace/<主题>/` 放研究问题和判断。无归属内容放 `workspace/others/`。按该层索引定位进展、公共资料和问题。
- `code/<仓>/` 放组件代码。不同上游才需要独立代码根。组件和适配器可以按需接入。
- `runs/` 保存实际生效的配置、代码与输入身份、尝试、结果及产物引用。完整 checkpoint 按 run 的预算和引用关系保留。
- `adapters/` 放本站实现、配置与验收证据。
- `.scratch/` 随时可清理。用于结论和交接的证据放到稳定位置，凭据由执行环境注入。

运行和清理服从现场权限。已有结果和他人任务受保护。评测完成度及可比性以规格、实际运行收据和结果为准。

迁移包明选 `.gitignore`、`AGENTS.md`、`interfaces.md`、`verify_run.py`、`.agents/skills/` 和审核过的 `workspace/` 文件。打包前检查文件内容和链接目标。
