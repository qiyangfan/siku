# 实施与验收记录

## 范围与结论

按结构腐化审查报告（10 问题）执行全量收敛，44 个文件改动、净减约 57 行。
全部任务完成；独立子代理复查 10 项，9 项通过，3 处发现均已修复。
对外行为等价：错误码、HTTP 状态、用户文案逐字核对无漂移。

## 实现（对应审查问题 1–10）

- 双轨删除与死代码：`SyncRegistry.remove_entry`、`SyncService.has_pending_work`、
  旧轨实现全部移除，全仓 grep 无引用。
- 错误包装：`src/siku/cli/errors.py` 新增 `graph_stage_fail`（graph.py 两处
  isinstance 分支收敛）；`src/siku/api/http_help.py` 新增 `_log_and_map`
  （8 处 HTTP except 三段式收敛，mapper 注入 read/ask/probe 三面），debug 堆栈经
  独立 `exc_info` 行保留。
- 哈希与命名：`src/siku/hashing.py` 新增 `sha256_of`（1MB 分块流式，与原实现逐行等价）；
  `sync/service.py` 的 `artifact_basename` / `source_id_of_artifact` 成为唯一实现，
  library_view 删除本地 `_SOURCE_ID_SUFFIX` 正则与 `_sha256_file`。
- LLM 装配与 key 解析：`build_llm_provider` 单点装配（timeout/transport 显式缺省，
  断言收紧）；`_resolve_credential` 统一 embedding/rerank（明文 → env → strip or None）。
- sync：`SyncEntry.from_row` 行映射单点；`dataclasses.replace` 替代手写重建；
  写锁守卫拆 `library_write_guard`（内核）+ `cli_write_guard`（CLI 面），
  MCP 面直接用内核守卫；tombstone 可自动清理子集常量化 `AUTO_CLEANABLE_REASONS`
  （library_view 实际引用，避免死常量）。
- UI：`ui/src/api.ts` 导出 `isApiError` / `connectionFallback`（断连文案唯一来源），
  App/Browse/Graph/Library/Settings/Wiki 六视图删除本地副本。

## 复查发现与修复

1. `TOMBSTONE_REASONS` 定义后零引用（死常量）→ 改为 `AUTO_CLEANABLE_REASONS`
   （missing/superseded 可清理子集）并让 `library_view.py` 判断真正引用。
2. `_log_and_map` 收敛后 ingest/search 原 `exc_info=True` 堆栈丢失 → 补独立
   `logger.debug("%s stack trace:", ..., exc_info=exc)` 行。
3. ingest/retrieve/scan 三处 `retrieval_error_message as _retrieval_error_message`
   别名导入漏网 → 统一原名直用。
4. 判断后不动：purge/removal 共用删除函数的 warning 事件名 `purge unlink failed` →
   `doc unlink failed`（中性命名，函数已服务两条路径）。

## 验证（2026-12-25）

- `uv run pytest`：955 passed / 2 deselected（基线 953，新增 QA fenced-JSON 与
  symlink 拒删两用例）。
- `uv run ruff check src/ tests/`、`ruff format --check` 全过。
- ui：eslint 0 error、tsc 0 error、vitest 133 passed（12 files）、prettier 通过。
- 独立复查证据：错误码/状态/文案与 diff 原行逐字一致；哈希分块、正则捕获组语义等价；
  import-linter 三契约无违规（cli→api 为入口层正向依赖，不在禁区）；
  测试断言只收紧未放宽、无 skip。

## 遗留

- `ui/pnpm-lock.yaml` 未跟踪文件来历不明，不在本 change 处理，待 owner 裁决入库或删除。
- 工作区含非本任务改动（`ui/src-tauri/main.rs` 健康探测超时 2→3s），提交时显式区分。
