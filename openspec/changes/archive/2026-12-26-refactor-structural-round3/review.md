# 实施与验收记录

## 范围与结论

结构腐化审查第三轮，四分支并行修复后逐支 `--no-ff` 合入 main：
wt/fix-api（ea43470）→ wt/fix-graph（0422656）→ wt/fix-sync（78c2270）→
wt/fix-ui（93d2ef3）。合计 94 文件、+2856/-2016、领先 origin/main 37 提交
（含 4 合并）。对外行为等价：错误码、HTTP 状态、用户文案逐字核对无漂移；
A10 契约字段 `confirm` 两端同形（`api/models.py:319,376,383` 与
`ui/src/api.ts:442,531,544`），全仓无 `confirmed` 残留。

## 实现（按层，对应 32 条代码提交主题）

- API：`_begin_job`/`_fail_job` 收敛五入口任务收尾；依赖注入闭包口径统一；
  confirm 契约与请求校验补齐；`model_supply` 工厂承接装配切换。
- graph/MCP/CLI：三协议补 `close()`、删鸭子探测；`strip_code_fence` 下沉
  textutil（graph.parsing 保留再导出）；`document_or_raise` 统一五处空产出守卫；
  CLI `resolve_llm_or_fail` 与共享选项类型去重三命令；删除 embedding/rerank
  双胞胎包装；pypdf/transformers CVE 升级（pillow 上游无修复版临时 ignore）。
- sync/检索：扫描六值状态词表（删两处类型忽略）；vault 子目录名常量与投影
  格式解析入口单点；暂存复用计划期哈希（perf）；`user_removed` 判定下移；
  消减发布清暂存元数据键（fix）；entity_join 直连 index_artifacts 取路径；
  `has_work` 纳入 stat_refresh 并以数据类承载刷新计划（fix）；扫描时间改为
  计划执行成功后登记（fix）。
- UI（7 提交）：`use-sequenced-async` / `use-detail-resource` / `use-ask-readiness`
  三 hooks；`async-gate`（RetryCard/LoadingLine）通用门控；wiki 状态判别联合；
  九同构操作公共模板；任务文案查表化并对齐预览载荷契约；就绪状态单源化与
  健康检查写点统一；厂商预设（channel-presets）与建议区派生管线（
  question-suggestions）模块化。
- Tauri 壳：锁恢复样板收敛 + sidecar 回收探测提取；健康探测超时 3s 以
  `HEALTH_REQUEST_TIMEOUT_SECS`（main.rs:18）常量入库。
- docs：ADR 区间口径统一 0001~0015；run_purge 补索引消减时序口径。

## 判断后不动

- `LibrarySyncSection`（ui/src/components/LibraryPanels.tsx:86）16 个 props：
  判定「不是问题，不修」——功能正常、组件测试全绿，参数面偏宽属整洁度偏好
  而非缺陷，不挂账。
- GraphView/WikiView 的 `useAskReadiness` 挂载自拉保留（两视图测试按视图自拉
  mock，强行单源改动面大；共享的 api.ts 解析层已单源）。

## 验证（2026-12-26，合并后 main）

- 全量 `uv run pytest`：970 passed + e2e 2 passed。
- `uv run ruff check` / `ruff format --check` 全绿；mypy 155 文件 0 问题；
  import-linter 3 契约 kept。
- ui：vite build 通过、vitest 137 passed（13 files）、eslint 0 error、
  prettier 通过。
- ui/src-tauri：cargo test 11 passed。
- 未跑 golden set（纯重构、行为等价；基线 Recall@5=0.9375 / MRR@10=0.8927 未动）。

## 遗留

- `ui/pnpm-lock.yaml` 仍未跟踪，隔离于 `~/.cache/siku-quarantine-pnpm-lock.yaml`，
  待 owner 裁决入库 pnpm 双锁体系或删除。
- 约 50 项依赖升级（Python 18 / 前端 29 / Rust 4 / Actions 4）、Dependabot
  安全更新与告警开关、codeql-action 拆分 PR 成组更新：待 owner 决定。
