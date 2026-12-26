# Tasks

## 1. 基线与分支

- [x] 1.1 全量 pytest / ruff 基线绿确认，审查问题清单按层落位四个 worktree。（≤2h）
- [x] 1.2 四分支并行修复：fix-api / fix-graph / fix-sync / fix-ui。（≤2h）

## 2. 分层修复

- [x] 2.1 API 层：_begin_job/_fail_job 收敛、confirm 契约补齐、依赖注入闭包统一。（≤2h）
- [x] 2.2 graph/MCP/CLI 层：协议 close()、textutil/document_or_raise/resolve_llm_or_fail 单点、CVE 升级。（≤2h）
- [x] 2.3 sync/检索层：六值词表、vault 布局单点、暂存哈希复用、user_removed 下移。（≤2h）
- [x] 2.4 UI 层：通用异步门控组件、判别联合状态、九操作模板、文案查表化。（≤2h）
- [x] 2.5 Tauri 壳：锁恢复样板收敛、健康探测超时常量入库。（≤2h）

## 3. 集成验收

- [x] 3.1 四分支 --no-ff 合入 main；全量 pytest 970 + e2e 2、ruff、mypy 155 文件 0 问题、import-linter 全绿。（≤2h）
- [x] 3.2 ui 五套门禁（build/vitest 137/eslint/prettier）+ cargo test 11 passed；A10 confirm 契约两端逐字核对。（≤2h）
