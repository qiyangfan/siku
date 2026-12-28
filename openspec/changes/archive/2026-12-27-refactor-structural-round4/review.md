# 实施与验收记录

## 范围与结论

结构腐化治理第四轮（全量修复）：第四轮全仓审查的全部真实问题按优先级落地，
无遗留项。工作区未提交（commit/push 待 owner 指令）。13 组问题全部闭环：
P1 任务扩展点、P2 App 拆分、P3 vault 布局下沉、P4 锁口径正名、P5 空语料分叉
spec 化、P6 三入口收敛、P7 类型单点、P8 清理态守卫统一、P9 错误面收敛、
P11 前端二批、P12 原子写单点、P13 立即项、Tauri 壳收敛；P10 按裁决挂触发器。

## 实现（按审查编号）

- **P1**：`JobSpec` 声明式任务描述 + `_begin_job(spec)` 统一骨架；
  `_finish_after_body`（取消门→索引收尾→终态）与 `_set_terminal_state`
  单点；staged 改经 `args`；routes 五处忙 409 收敛 `_start_library_job`
  （`JOB_BUSY_RESPONSE` 入 http_help，ingest 变体走 on_busy 清理）。
- **P2**：问答域下沉 `use-ask-flow.ts`（表单/就绪/建议/提交/在途作废），
  AskPanel+QuestionSuggestions 外移 `ask-panel.tsx`；手写 `askSeqRef`
  改 `useSequencedAsync`；**建议区 effect 补 `knowledgeEpoch` 依赖**（行为
  缺口修复：失效后建议重取）；导航/健康常量出 `navigation.tsx`/`health.ts`
  （含 `HEALTH_POLL_INTERVAL_MS`、`SERVICE_STATUS_META` 查表）。App 761→约 300 行。
- **P3**：`siku/vault_layout.py` 下沉根层（附依赖依据注释）；删
  `sync/vault_layout.py` 与 import-linter 特批条款；pipeline `_VaultLayout`
  与 notes_reader 裸 `"notes"` 改常量；`SOURCE_ID_SHORT_LEN=12` 单点；
  `wiki.render.parse_entry_file_name` 读侧单点（reading 删正则镜像）；
  `entry_fallback_title` 双向单点。
- **P4**：`HTTP_WRITE_LOCK_TIMEOUT_SECS`（1.0，不同名）与
  `WRITE_LOCK_TIMEOUT_SECS`（2.0）各自正名，删除「三面同值」失真注释；
  来源启停/删除两登记写路由接入统一守卫（补齐中断移除恢复前置）。
- **P5**：graph-wiki spec 增补「空语料的两面行为」Requirement + 2 Scenario
  （change 内 specs/ delta）；CLI/HTTP 两侧注释互指。
- **P6**：`build_reranker_optional` 单点策略（strict 分流），CLI
  `reranker_component` 薄委托、`build_search_service` 复用；ask 执行内核
  `qa.service.run_ask_entry`（HTTP/MCP 薄壳，检索服务所有权由参数声明）；
  HTTP 检索命中复用 `to_payload`；MCP `_call` 兜底经错误族表映射（漏列
  不再静默降级 internal_error）；图谱查询界限常量单点（HTTP Query 与 MCP
  Field 同源）。
- **P7**：reading 内层 dataclass 删除（读侧直返 pydantic 模型，MCP 面改
  `model_dump`）；`IngestStatus`/`IndexStatus` 单点；`LibraryJobKind` 导出；
  工厂类型别名收敛 http_help；rank 校验共享函数；`LibrarySourceInfo.from_source`
  与扫描设置响应构造单点。
- **P8**：`library_write_guard_for`（锁 + 按实际写入目标的清理态检查）；
  ingest/graph/wiki 三路由统一走守卫——**wiki 对齐 graph 口径（行为增强：
  自定义 data_dir 亦检查）**；新增 `tests/test_write_guard_alignment.py`
  四用例钉住行为。
- **P9**：`CREDENTIAL_PAIRING_HINT` 凭证口径句常量（messages 5 处 +
  settings 2 处）；协议名单文案 `_PROTOCOL_LIST_TEXT`（join 单点，删文案内
  硬编码名单）；settings protocol 规则单点 `_reject_non_llm_protocol`。
- **P11**：api.ts `request`/`jsonRequest` 中间层（fetch 模板从 30 处收敛到
  1 处）；`ApiErrorCode` 常量（7 处裸字符串消费收敛）；SettingsView 接入
  async-gate（RetryCard 增 `extraActions`，LoadingLine 复用）；
  `useAsyncAction` 动作模板（GraphView 三处五段式收敛，特殊错误分型保持
  手写）；`RefreshFailureHint`（Graph/Wiki 空态刷新失败同构块单点）；
  `detail-pane.tsx`（DetailBackButton/MarkdownBody/DetailEmptyHint）+
  `useDetailResource.open` 派生单点 + `listItemClass`；
  `mockFetchByRoutes`/`jsonResponse` 收敛进 test-utils（三份路由表式副本
  删除）；design-system.test 增「壳页颜色与主题 token 同源」三断言
  （亮/暗 token 白名单 + 两份 HTML theme-color meta）。
- **P12**：`siku/files.py`（atomic_write_bytes/text + atomic_copy_file）；
  消费方接线：config（fsync+0600 显式声明）、摄取投影/附件、图谱 parquet
  （BytesIO 序列化）、wiki 条目与索引；流式/换装变体按裁决保留各自实现。
- **P13**：`_run_purge` 改 `_fail_job`；`SyncSource.from_row` 行映射单点；
  wiki 内部关系谓词单点（`graph.community.internal_relations`）；CLI 评测
  别名导入删除 + `dataclasses.replace`；`model_supply` docstring 过期名
  修正；MASTER.md 主题口径回写（浅/暗两态）；`LibraryJobKind` 导出。
- **Tauri 壳**：`take_stoppable_sidecar`（谓词参数化）合并两停止函数；
  `probe_sidecar` 收敛两循环骨架的退役检查+reap 前置；`reap_exited_process`
  两臂合并（outcome 模式）；内嵌测试 `shell_ui_references_startup_event_and_recovery_param`
  用 `include_str!` 钉住事件名与恢复参数的同源。

## 行为变化（两处，均为向文档语义收敛的增强）

1. 来源启停/删除（`PUT/DELETE /api/library/sources/{id}`）先执行中断移除
   恢复（统一守卫前置）；正常态无观感差异。
2. wiki 自定义 `data_dir` 时也执行清理态检查（对齐 graph 口径与
   「写入口第一步完成中断消减」的文档语义）。
另有前端行为缺口修复：问答建议区随知识失效（`knowledgeEpoch`）重取。

## 验证（2026-12-27，本机）

- `uv run pytest`：**974 passed**（含新增 4 守卫用例）+ e2e 2 passed；
  契约快照零漂移（`--refresh` 后 git diff 为空）。
- ruff check / format 全绿；mypy strict 166 文件 0 问题；
  import-linter 3 契约 kept（特批条款已删）；vulture / deptry 通过；
  pylint 警告族与结构族双跑 10.00/10。
- ui：tsc 0 错、eslint 0 问题、vitest **140 passed**（含 3 个新颜色同源
  断言）、vite build 通过（chunk 体积告警为既有基线）。
- ui/src-tauri：cargo test **12 passed**（含新增同源断言）、clippy 通过。
- openspec validate：change valid。

## 判断后不动（与审查裁决一致）

- messages 三张错误映射表的文案分叉是产品语义（CLI/HTTP/ask/probe 各面
  指引不同），只收敛了重复句与名单，未矩阵化查表。
- WikiView 流程动作的 graph 缺失错误分型保持手写（未套 useAsyncAction 模板）。
- 库视图 `job_not_found` 404 三因混一文案、ingest 进度锁段粒度、
  AttachmentDigestCache 无界驻留（挂触发器）：均为契约/低危裁决项。
- GraphCanvas 视觉魔法数簇、scanner 三值词表、DASHSCOPE 单厂商回退：排除
  标准成立，不重构。
