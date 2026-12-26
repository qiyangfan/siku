# Tasks

## 1. 基线与特征锁定

- [x] 1.1 全量 pytest / ruff check / ruff format 基线确认绿（953 passed 起点）。（≤2h）
- [x] 1.2 锁定双轨实现、死代码、错误包装样板、哈希/命名重复的现状清单（审查报告 10 问题）。（≤2h）

## 2. 双轨与死代码删除

- [x] 2.1 删除双轨旧轨实现，单轨收敛。（≤2h）
- [x] 2.2 删除 `SyncRegistry.remove_entry`、`SyncService.has_pending_work` 等死代码与残留签名。（≤2h）

## 3. 跨模块单点化

- [x] 3.1 哈希与附件命名：新增 `hashing.sha256_of`，`artifact_basename` / `source_id_of_artifact` 单点，library_view 删本地副本。（≤2h）
- [x] 3.2 错误包装：CLI `graph_stage_fail`（cli/errors.py）+ HTTP `_log_and_map`（api/http_help.py），8+8 处 except 收敛；保留 debug 堆栈（exc_info 补回）。（≤2h）
- [x] 3.3 LLM 装配与 key 解析：`build_llm_provider` 单点；`_resolve_credential` 收敛 embedding/rerank。（≤2h）
- [x] 3.4 sync 收敛：`SyncEntry.from_row` + `dataclasses.replace` + 写锁守卫拆分 + `AUTO_CLEANABLE_REASONS` 常量化。（≤2h）
- [x] 3.5 UI 收敛：`api.ts` 导出 `isApiError` / `connectionFallback`，六视图删除本地副本。（≤2h）

## 4. 集成验收

- [x] 4.1 全量 `uv run pytest`（955 passed）、`ruff check` / `format --check`、ui eslint / tsc / vitest（133 passed）/ prettier 全绿。（≤2h）
- [x] 4.2 独立子代理对照 diff 复查 10 项：行为等价、新耦合、死抽象、测试断言；3 处发现（死常量、debug 堆栈丢失、别名导入漏网）已修复并复验。（≤2h）
