# Git Worktree 与原子 Commit 规范

## 1. 多仓识别与 Worktree 隔离

- **先定目标仓、逐仓巡检**：根仓 `.gitignore` 默认忽略 `code/` 与 `adapters/`，根仓状态不反映子仓脏状态。动工前先确定本次实际涉及的仓库集合，**逐仓**执行 `git rev-parse --show-toplevel`、`git status` 与 `git worktree list`，并记录「仓库 → 基线 → worktree 路径」映射。
- **禁止在脏主工作树混改**：若任一目标仓的主工作树已有其他任务的未提交改动，禁止在其上叠加修改或混入同一个 commit；从干净基线新建独立 worktree 与分支（`feat/<topic>` / `fix/<topic>` / `refactor/<topic>`）：
  ```bash
  git worktree add ../<repo>-<topic> -b fix/<topic> <base-ref>
  ```
- **保护并行改动**：严禁未经明确授权执行 `git reset --hard`、`git checkout -- .` 或覆盖其他并行会话的未提交改动。
- **仅清理本任务资源**：任务合入主分支后，仅对**本任务新建且已合入**的 worktree 与分支执行 `git worktree remove <path>` 和分支清理。

## 2. 小步原子 Commit

- **即做即提（全门禁准入）**：每完成一个可独立验证的逻辑单元，必须先通过对应 Tier 的**全部必跑门禁**（见 [review Skill](../.agents/skills/review/SKILL.md)，含 Tier 3 的 L4 闭环；若 L3 为 `Unavailable` 且未获用户明确豁免则禁止提交），随后立即原子提交，不要长期堆叠跨任务改动。
- **精确暂存**：只 `git add <本任务文件>`；禁止在脏工作树盲目 `git add -A` 或 `git add .`。
- **分仓独立提交**：跨多个 Git 仓库改动时，每个仓库独立验证、独立提交。
- **约定式提交信息**：使用 `fix(scope): ...` / `feat(scope): ...` / `refactor(scope): ...` / `docs(scope): ...`，简明写清改了什么。
