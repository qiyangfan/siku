# 提案：结构腐化治理第三轮（四分支并行收敛）

## Why

全仓结构腐化第三轮审查指出 API、graph/MCP/CLI、sync/检索、UI 四层及 Tauri 壳的
层叠迭代残留：任务启动/失败收尾五入口各写一份；异步门控、就绪话术、断连判定
六视图各留本地副本；扫描状态词表、vault 布局常量散落多处；协议消费面靠鸭子探测
管理连接生命周期。本轮按四个 worktree（fix-api / fix-graph / fix-sync / fix-ui）
并行修复、逐支合入 main，要求行为等价（错误码、HTTP 状态、用户可见文案逐字核对；
A10 契约字段 confirm 在 Python/TS 两端同形落位）。

## What Changes

- API 层：`start_*` 五入口收敛 `_begin_job` 助手、任务失败收尾收敛 `_fail_job`；
  依赖注入闭包口径统一；契约字段 `confirm` 补齐与请求校验补齐；错误码分流统一。
- graph/MCP/CLI 层：LlmProvider/GraphExtractor/Summarizer 协议补 `close()`，
  消费面删除鸭子探测；`strip_code_fence` 下沉 `siku/textutil`；extractor 空产出
  守卫收敛 `document_or_raise`；CLI 提取 `resolve_llm_or_fail` 与共享 LLM 选项类型；
  升级 pypdf/transformers 修复 CVE。
- sync/检索层：扫描结果状态收窄为六值词表；vault 布局单点化；摄取暂存复用
  计划期哈希免二次全量读；`user_removed` 清理判定下移 sync 层；索引消减发布后
  清除暂存目标元数据键；同哈希多路径来源补调试日志。
- UI 层：异步序号守卫与详情资源流程收敛 hooks（`useSequencedAsync` /
  `useDetailResource` / `useAskReadiness`）；三段门控收敛通用 `async-gate` 组件；
  wiki 流程状态归一判别联合；资料库九个同构操作收敛公共模板；任务文案查表化；
  厂商预设与就绪话术模块化。
- Tauri 壳：锁恢复样板收敛、sidecar 进程回收探测提取；健康探测超时 2→3s
  常量化入库（`HEALTH_REQUEST_TIMEOUT_SECS`）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。对外 CLI/HTTP/MCP/UI 行为不变（错误码、状态码、文案逐字等价）；
本 change 声明 `skip_specs: true`。

## 现状证据

- API 五入口各自手写任务创建 + 失败收尾流程，错误分流口径不一。
- 六个 UI 视图各抄一份异步门控/就绪话术/断连判断；九个同构资料库操作
  各手写一份「执行→刷新→报错」模板。
- 扫描状态字符串无词表约束；vault 子目录名在多处裸字面量拼接。
- provider 协议无 close，消费面以鸭子类型探测连接生命周期。
- 健康探测超时改动长期滞留工作区，无常量承载。

## 受影响决策

- ADR-0004：语料事实层与派生物结构不变，仅收敛实现。
- ADR-0010：来源投递与资料库状态语义不变；`confirm` 契约字段按既定口径补齐。
- ADR-0012：LLM 多协议适配行为不变，仅补生命周期（close）。

## Non-goals（不做清单）

- 不改对外契约、不改检索算法、不动 golden set 基线。
- 不处理 `ui/pnpm-lock.yaml`（已隔离，待 owner 裁决）。
- 不处理约 50 项依赖升级与 Dependabot/codeql 成组更新（owner 裁决项）。
