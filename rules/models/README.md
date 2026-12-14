# 模型特定上下文路由（AlwaysInit）

不同模型的常见行为偏差不同，应按**模型/客户端隔离**维护纠偏指令，避免把 A 模型的补丁喂给 B 模型浪费上下文或产生反作用。

## 1. 仓内入口（随 AlwaysInit 跨机迁移，单一事实来源）

| 模型 / 客户端 | 加载方式 | 事实来源文件 | 其他模型是否读取 |
| --- | --- | --- | --- |
| Gemini / Antigravity / Gemini CLI | Antigravity 自动叠加 `AGENTS.md` + `GEMINI.md`；Gemini CLI 需在 `~/.gemini/settings.json` 配 `"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}` | [GEMINI.md](../../GEMINI.md) | 否（无需加载对应纠偏文件） |
| Claude Code | 客户端自动加载根目录 `CLAUDE.md`（顶部 `@AGENTS.md` 继承通用宪法） | [CLAUDE.md](../../CLAUDE.md) | 否（无需加载对应纠偏文件） |
| Codex / GPT | Astra 主对话直接按工作区入口执行 | [codex.md](codex.md) | 否 |
| Neon 任务调度 | 仅主对话委派时读取 | [cross-model-collab.md](cross-model-collab.md) | 仅在执行对应审查时按需读取 |

### 独立审查

- **Neon 及其他非 Astra 主对话**仅在本任务实际新增、修改或删除代码时，按[独立审查规则](../independent-review.md)和 [review](../../.agents/skills/review/SKILL.md) 分级审查。以本任务的改动为准，忽略其他任务的未提交代码。
- 源码、测试、脚本和配置中实际执行的命令或逻辑属于代码。纯文档、规范、注释、示例文字、参数配置、数据、资产和运行记录只做适用的验证，不派 Reviewer、不附审查回执。混合改动按代码部分定级，相关文档随代码核对。
- **Astra 主对话**仅在用户明确要求相应审查流程时启用。执行 Git 规则、`code-taste`、测试或故障排查均不自动启用。

> 后续若接入新模型：客户端支持专属根文件时，沿用“专属根文件 = 单一事实来源”；仅读 `AGENTS.md` 时，在 `rules/models/<model>.md` 新增并在 `AGENTS.md` 路由表登记。

## 2. 本机全局入口（跨仓库生效，非仓内文件）

若希望某条模型纠偏对本机**所有仓库**生效，可同步到各客户端全局位置（**全局文件须保持核心规则自包含**，不依赖仓内相对链接在无 AlwaysInit 的子仓中一定存在）：
- Gemini / Antigravity：`~/.gemini/GEMINI.md` / `~/.gemini/config/`
- Claude Code：`~/.claude/CLAUDE.md`
- Codex：`~/.codex/AGENTS.md`（或 `~/.codex/config.toml` 的 `developer_instructions`）

## 3. 编写原则

- **只写经验证的真问题**：遇到某模型反复出现特定坏习惯再补一条，不预写空泛口号。
- **不与 `AGENTS.md` 重复**：通用红线与流程写进 `AGENTS.md` / `rules/`，跨模型委派机制写进 [cross-model-collab.md](cross-model-collab.md)，模型文件只放该模型特有的规则并链接出处。例外：`GEMINI.md` 经 `~/.gemini/GEMINI.md` 软链全局生效，在其他仓里相对链接会失效，核心规则须自包含摘要。
- **保持精炼**：每个模型文件建议控制在 50 行以内。
