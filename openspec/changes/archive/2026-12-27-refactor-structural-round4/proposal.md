# 提案：结构腐化治理第四轮（全量修复）

## Why

全仓结构性审查（第四轮）在三轮治理之后识别出残留的真实结构问题 13 组：资料库任务
扩展点未抽象（五入口端点模板逐字复制 + 管理器上帝类）、App.tsx 上帝组件（问答域
450 行悬在应用壳、建议区不随知识失效刷新）、vault 布局「唯一来源」被依赖分层打破
（一个概念四种姿态 + import-linter 特批）、同库写入口口径失真（锁超时同名常量三值、
HTTP 登记写绕过统一守卫）、CLI/HTTP 图谱空语料行为分叉无 spec 依据、三入口装配与
映射残留多份平行实现、类型与字面量联合多份维护、清理态守卫三处三判据（graph/wiki
对同一输入行为分歧）、错误面凭证文案七处重复 + MCP 漏列异常静默降级、原子写模板
七份、前端请求模板/门控/机器口径散落、Tauri 壳两处近同构函数与循环骨架。本轮按
优先级顺序全量修复，不留尾巴。

## What Changes

- 止血：写锁超时常量正名（HTTP 面独立命名，删除「三面同值」失真注释）；`_run_purge`
  旁路改 `_fail_job`；SyncSource 行映射单点；wiki 社区内部关系谓词单点；CLI 评测别名
  导入删除；冻结报告重建改 `dataclasses.replace`；model_supply docstring 改名对齐；
  MASTER.md 主题口径回写（暗色两态）；`LibraryJobKind` 前端导出。
- API：任务扩展点收敛为 JobSpec 表 + 统一收尾骨架；routes 五处忙 409 收敛共享辅助；
  staged 改经 args 传递；reading 内层 DTO 删除（读侧直返 pydantic 模型）；
  `ingest_status`/类型别名/校验器/`LibrarySourceInfo` 单点化；清理态守卫统一
  （wiki 对齐 graph 口径，行为增强）；检索命中响应复用 `to_payload`；凭证文案常量。
- 内核：vault_layout 下沉为无依赖根模块并删除 import-linter 特批；短哈希长度常量
  单点；wiki 条目文件名解析双向单点（render 侧提供 parse）；`build_search_service`
  吸收 rerank 模式语义，CLI search/evaluation 改走工厂并删除 `reranker_component`；
  ask 入口执行内核抽取（qa 层）；MCP `_call` 兜底经错误族表映射。
- 前端：问答域下沉 `useAskFlow`，AskPanel/QuestionSuggestions 外移；手写序号改
  `useSequencedAsync`；建议区 effect 补 `knowledgeEpoch` 依赖（行为缺口修复）；
  api.ts `request<T>` 中间层与 `ApiErrorCode` 常量；SettingsView 接入 async-gate；
  Graph/Wiki 异步动作 loading/error 包裹层模板化；Browse/Wiki 双栏模板组件化；
  测试 fetch mock 收敛进 test-utils；design-system.test 补壳页颜色同源断言。
- Tauri 壳：sidecar 停止双函数合并、健康监视双循环骨架收敛、reap 两臂去重、
  启动事件名常量入 shell-ui 同源断言。
- 文档：graph-wiki spec 增补空语料两面行为 Scenario；ROADMAP 触发器台账补
  「第 4 个 LLM 协议」与「附件摘要缓存上限」两行。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- graph-wiki：增补「图谱构建空语料的两面行为」Requirement（CLI 面顺带生成空总目、
  HTTP 面只返回 `empty_corpus` 字段由客户端决策）。行为契约本身不变，显式文档化
  既有分叉。

## 现状证据

- `LibraryJobManager` 31 方法（library.py:170-653）；routes_library.py 五处逐字
  相同的忙 409 块（243/291/334/369/410）；取消收尾骨架三份；`_run_purge` 旁路
  `_fail_job`（607-610）。
- `WRITE_LOCK_TIMEOUT_SECS` 同名双值（sync/locking.py:59=2.0 vs api/http_help.py:19=1.0）
  且 locking 侧注释「三面同值」失真；routes_library.py:201/221 裸用
  `library_write_lock` 跳过中断移除恢复。
- vault_layout 自称唯一来源，但 ingest/pipeline.py 自建 `_VaultLayout` 字面量、
  retrieve/notes_reader.py 裸写 `"notes"`、graph/service.py 靠 import-linter 特批
  （pyproject.toml:219-221）。
- App.tsx 761 行：问答域 8 个 useState 在壳顶层、AskPanel 16 props、手写
  askSeqRef 双轨、建议区 effect 依赖缺 knowledgeEpoch。
- CLI graph 空语料顺带生成 wiki（cli/commands/graph.py:82-85）而 HTTP 面无此
  行为且 spec 未记载。
- 其余证据见第四轮审查报告（P1~P13 各条，均带文件:行号）。

## 受影响决策

- ADR-0004：语料事实层与派生物结构不变；vault_layout 仅模块落位下沉。
- ADR-0010：来源登记写路由补齐「写入口先完成中断消减恢复」的统一前置（对齐
  既有文档语义，属行为增强）；清理态守卫判据统一为 graph 口径。
- ADR-0012：LLM 多协议适配行为不变；错误面文案分叉保持（仅收敛重复句）。

## Non-goals（不做清单）

- 不改检索算法、不动 golden set 基线、不跑无关的索引重建。
- 不为 3 协议/3 通道建注册表，不为 5 种任务建类层次（第 4 协议触发器入台账）。
- 不动 round3 已裁决项（16-props 组件、useAskReadiness 挂载自拉）。
- 不收敛 frontmatter 写侧预检/读侧权威分层（设计取舍）。
- 不执行 git commit / git push（待 owner 指令）。
