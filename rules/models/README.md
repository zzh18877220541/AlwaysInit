# 模型特定上下文路由

按模型/客户端隔离维护纠偏指令，避免把 A 模型的补丁喂给 B 模型浪费上下文。

## 仓内入口

| 模型 / 客户端 | 加载方式 | 事实来源 |
| --- | --- | --- |
| Gemini / Antigravity | 自动叠加全局 `~/.gemini/GEMINI.md` + 仓内 `AGENTS.md` + `GEMINI.md` | [GEMINI.md](../../GEMINI.md) |
| Claude Code | 自动加载 `CLAUDE.md`（顶部 `@AGENTS.md`） | [CLAUDE.md](../../CLAUDE.md) |
| Codex / GPT | Astra 主对话直接按 `AGENTS.md` 执行 | [codex.md](codex.md) |
| Neon → Astra 委派 | 仅高 ROI 场景按需读取 | [cross-model-collab.md](cross-model-collab.md) |

## 全局入口（跨仓库生效）

- Gemini / Antigravity：`~/.gemini/GEMINI.md`（独立维护极简跨仓版，**不软链到仓内 `GEMINI.md`**，避免在工作区内被重复注入两遍）。
- Claude Code：`~/.claude/CLAUDE.md`
- Codex：`~/.codex/AGENTS.md`

## 编写原则

- **单一事实来源**：通用红线写进 `AGENTS.md` / `rules/`，审查规则写进 [review Skill](../../.agents/skills/review/SKILL.md)，模型文件只放该模型特有的纠偏并链接出处。
- **克制精炼**：只写经验证的真问题，每个模型文件控制在 30 行以内。
