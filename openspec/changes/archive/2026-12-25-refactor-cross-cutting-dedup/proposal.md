# 提案：收敛跨模块重复实现（结构腐化治理第二轮）

## Why

全仓结构腐化审查识别出 10 类因分期迭代、补丁式叠加形成的重复实现：错误包装、哈希与
附件命名约定、LLM 装配、API key 解析、SyncEntry 行映射、UI 错误守卫等同一概念在多处
各写一份，新增场景需要多点同步修改且口径易漂移。本轮按审查报告一次性全量收敛，
要求行为等价（错误码、HTTP 状态、文案、异常传播逐字核对）。

## What Changes

- 错误包装收敛：CLI 图谱/wiki 阶段统一 `graph_stage_fail`；HTTP 路由 8 处 except 块
  统一 `_log_and_map`（debug 日志 + 领域映射 + 错误响应单出口，mapper 可注入
  map_read_error / map_ask_error / map_probe_error）。
- 哈希与命名单点化：新增 `hashing.sha256_of`；`artifact_basename` /
  `source_id_of_artifact` 成为附件命名唯一实现，library_view 删除本地正则副本。
- LLM 装配单点化：`build_llm_provider` 统一装配；provider 工件解析收敛。
- API key 解析收敛：`_resolve_credential`（明文优先 → env 回退 → strip or None），
  embedding 与 rerank 两条路径共用。
- sync 收敛：`SyncEntry.from_row` 行映射单点；条目重建改 `dataclasses.replace`；
  写锁守卫拆为 `library_write_guard`（内核）+ CLI/MCP 各自薄包装；
  tombstone 可清理子集常量化 `AUTO_CLEANABLE_REASONS`。
- UI 收敛：`api.ts` 导出 `isApiError` / `connectionFallback`，六个视图删除本地副本。
- 死代码删除：`SyncRegistry.remove_entry`、`SyncService.has_pending_work`、
  双轨实现旧轨、`_SOURCE_ID_SUFFIX` 本地副本等。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。对外 CLI/HTTP/MCP 行为不变（错误码、状态码、文案逐字等价）；
本 change 声明 `skip_specs: true`。

## 现状证据

- HTTP 路由 8 处 `except` 块重复「debug 日志 + map_domain_error + _error_response」三段式。
- `api/library_view.py` 与 `sync/service.py` 各自实现 `--<source_id>` 后缀正则与文件名还原。
- `api_providers.py` embedding 的 `_resolve_api_key` 与 rerank 的内联 key 解析重复。
- `sync/registry.py` 两处手写 SyncEntry 字段映射；`sync/service.py` 三处手写条目重建。
- 六个 UI 视图各抄一份 `isApiError` + 断连文案三元判断。
- CLI ingest/retrieve/scan 各留 `retrieval_error_message` 别名导入。

## 受影响决策

- ADR-0004：语料事实层与派生物结构不变，仅收敛实现。
- ADR-0005 / ADR-0006：检索链路算法与 golden set 口径不变。
- ADR-0010：删除标记与清理语义不变（防护口径统一属行为增强，有新测试覆盖）。

## Non-goals（不做清单）

- 不改任何对外契约、错误码、HTTP 状态与用户可见文案。
- 不引入新框架或规则引擎；只做单点化收敛与死代码删除。
- 不重构 `qa/service.py` 编排流程与图谱抽取算法（未发现结构性问题）。
- 不处理 `ui/pnpm-lock.yaml` 未跟踪文件（来历不明，另行裁决）。
