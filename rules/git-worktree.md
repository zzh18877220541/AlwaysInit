# Git Worktree 与原子 Commit 规范

## 1. 并行开发用 Worktree 隔离

- **动工前先巡检**：改代码前先运行 `git status` 与 `git worktree list`。
- **禁止在脏主工作树混改**：若主工作树已有其他任务的未提交改动，禁止在其上叠加修改或混入同一个 commit；从干净基线新建独立 worktree 与分支（`feat/<topic>` / `fix/<topic>` / `refactor/<topic>`）：
  ```bash
  git worktree add ../<repo>-<topic> -b fix/<topic> <base-ref>
  ```
- **保护并行改动**：严禁未经明确授权执行 `git reset --hard`、`git checkout -- .` 或覆盖其他并行会话的未提交改动。
- **及时收口**：任务合入主分支后及时 `git worktree remove <path>` 并清理已合并分支。

## 2. 小步原子 Commit

- **即做即提**：每完成一个可独立验证的逻辑单元（修完一个 bug、落地一个特性、完成一次重构），在通过静态门禁、单测与 [独立 Review](independent-review.md) 后**立即原子提交**，不要长期在工作区堆叠跨任务改动。
- **精确暂存**：只 `git add <本任务文件>`；禁止在脏工作树盲目 `git add -A` 或 `git add .`。
- **分仓独立提交**：跨多个 Git 仓库改动时，每个仓库独立验证、独立提交。
- **约定式提交信息**：使用 `fix(scope): ...` / `feat(scope): ...` / `refactor(scope): ...` / `docs(scope): ...`，简明写清改了什么。
