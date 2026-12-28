# 任务：结构腐化治理第四轮（全量修复）

> 顺序按审查报告优先级；每项完成即勾选。验证口径：全量 pytest + e2e、ruff、mypy、
> lint-imports、vulture、deptry、pylint；ui vitest/tsc/build/eslint；cargo test/clippy。

## 止血（P4 + P13 立即项）

- [x] 1.1 锁超时常量正名：`http_help.WRITE_LOCK_TIMEOUT_SECS` → `HTTP_WRITE_LOCK_TIMEOUT_SECS`
      （不同名），`sync/locking.py` 删除失真的「三面同值」注释并注明 HTTP 面独立更短
- [x] 1.2 `_run_purge` 旁路改 `_fail_job`（失败收尾单点恢复）
- [x] 1.3 `SyncSource.from_row` 行映射单点（3 处复制收敛，SELECT 列序常量配套）
- [x] 1.4 wiki 社区内部关系谓词单点（`graph.community.internal_relations`）
- [x] 1.5 CLI 评测别名导入删除（10+4 处 `_x` 别名改顶层正常导入）
- [x] 1.6 冻结报告重建改 `dataclasses.replace`
- [x] 1.7 `model_supply` docstring 过期名（`_reranker_component`）修正
- [x] 1.8 MASTER.md 主题口径回写（暗色两态）
- [x] 1.9 `LibraryJobKind` 前端从 api.ts 导出

## P1 任务扩展点收敛

- [x] 2.1 `JobSpec` 声明式任务描述 + `_begin_job(spec)` 统一骨架
- [x] 2.2 `_finish_after_body` 取消门 → 索引收尾 → 终态模板（ingest/scan/purge 共用）
      与 `_set_terminal_state` 终态出口
- [x] 2.3 staged 改经 `args` 传递，删除管理器 `_staged` 字段
- [x] 2.4 routes 五处忙 409 收敛 `_start_library_job`（on_busy 钩子承载 ingest 清理）

## P3 vault 布局与命名单点

- [x] 3.1 `siku/vault_layout.py` 下沉为无依赖根模块；删除 `sync/vault_layout.py`
- [x] 3.2 删除 import-linter 特批条款（pyproject ignore_imports）
- [x] 3.3 pipeline `_VaultLayout` 字面量副本改用常量；`notes_reader` 裸 `"notes"` 改常量
- [x] 3.4 `SOURCE_ID_SHORT_LEN = 12` 单点（pipeline/stage_file/stage_upload 三处）
- [x] 3.5 wiki 条目文件名读侧单点：`wiki.render.parse_entry_file_name`（reading 删正则镜像）
- [x] 3.6 wiki 条目缺省标题单点：`entry_fallback_title`（render H1 与 reading 回退共用）

## P2 前端问答域拆分

- [x] 4.1 `useAskFlow` hook 下沉问答域状态与提交流程
- [x] 4.2 AskPanel / QuestionSuggestions 外移出 App.tsx
- [x] 4.3 手写 `askSeqRef` 改 `useSequencedAsync`（序号机制单轨）
- [x] 4.4 建议区 effect 补 `knowledgeEpoch` 依赖（行为缺口修复）
- [x] 4.5 健康轮询间隔 10_000 常量化

## P6 三入口收敛

- [x] 6.1 `build_reranker_optional` 单点策略；`reranker_component` 改薄委托；
      `build_search_service` 复用同策略
- [x] 6.2 ask 入口执行内核 `qa.service.run_ask_entry`（HTTP/MCP 薄壳）
- [x] 6.3 HTTP 检索命中响应复用 `SearchResult.to_payload`
- [x] 6.4 MCP `_call` 兜底经错误族表映射（漏列不再静默降级 internal_error）
- [x] 6.5 MCP/HTTP 图谱查询界限常量单点（`GRAPH_*_LIMIT/DEPTH`）

## P7 类型与字面量单点

- [x] 7.1 reading 内层 dataclass 删除，读侧直返 pydantic 响应模型
- [x] 7.2 `IngestStatus` 单点（models.py 定义，library_view 引用）
- [x] 7.3 `LibraryJobKind` 前端单点（api.ts 导出）
- [x] 7.4 工厂类型别名收敛 `http_help`（app/routes_graph_wiki/library 三处重声明删除）
- [x] 7.5 `validate_rank_limits` 共享校验函数
- [x] 7.6 `LibrarySourceInfo.from_source` 单点（三端点字段展开收敛）
- [x] 7.7 `LibraryScanSettingsResponse` 构造单点（读写两端点共用）
- [x] 7.8 `job_not_found` 404 文案双写保留（契约面文案，未改动）

## P9 错误面

- [x] 9.1 `CREDENTIAL_PAIRING_HINT` 凭证口径句常量（7 处收敛）
- [x] 9.2 协议名单文案 join 单点（`_PROTOCOL_LIST_TEXT`，删除文案内硬编码名单）
- [x] 9.3 settings `protocol 仅 LLM 通道可用` 规则单点（`_reject_non_llm_protocol`）

## P8 清理态守卫统一

- [x] 8.1 `sync.locking.library_write_guard_for`：锁 + 按实际写入目标的中断恢复
- [x] 8.2 ingest/graph/wiki 三路由统一走守卫（wiki 对齐 graph 口径——行为增强）
- [x] 8.3 来源启停/删除两登记写路由接入守卫（补齐统一前置——行为增强）

## P12 原子写单点

- [x] 10.1 `siku/files.py`：`atomic_write_bytes/text` + `atomic_copy_file`
- [x] 10.2 消费方接线：model_supply config（fsync+0600）、pipeline 投影/附件、
      graph parquet、wiki 条目与索引

## P5 文档化空语料分叉

- [x] 11.1 graph-wiki spec delta「空语料的两面行为」（change 内 specs/）
- [x] 11.2 CLI 与 HTTP 两侧注释互指

## 触发器台账

- [x] 12.1 ROADMAP 增补：第 4 个 LLM 协议接入时收敛 protocol→adapter 注册表
- [x] 12.2 ROADMAP 增补：附件摘要缓存（AttachmentDigestCache）上限触发器

## P11 前端收敛二批

- [x] 13.1 api.ts `request<T>` 中间层（30 个请求函数模板收敛）
- [x] 13.2 `ApiErrorCode` 常量单点（7 处裸字符串比对收敛）
- [x] 13.3 SettingsView 接入 async-gate（失败卡/加载条同构内联删除）
- [x] 13.4 Graph/Wiki 异步动作 loading/error 包裹层模板化
- [x] 13.5 Browse/Wiki 双栏详情模板组件化（含同构告警块）
- [x] 13.6 测试 fetch mock helper 收敛进 test-utils
- [x] 13.7 design-system.test 补壳页颜色同源断言（含 theme-color meta）

## Tauri 壳收敛

- [x] 14.1 `stop_previous_sidecar` / `stop_sidecar_generation` 合并（谓词参数化）
- [x] 14.2 `wait_for_health` / `monitor_sidecar` 循环骨架收敛
- [x] 14.3 `reap_exited_process` 两臂 take 逻辑去重
- [x] 14.4 启动事件名/恢复参数字面量 Rust 与 shell-ui 单点断言

## 验证

- [x] 15.1 全量验证矩阵通过（见头部口径）并在 review.md 记录
