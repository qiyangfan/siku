# ROADMAP — siku 路线图与触发器台账

> 本文件是**唯一的排序队列**，回答"接下来干什么、哪些先不做"。
> openspec change 只代表"正在干的下一步"——**不预写远期骨架**：proposal 的 Non-goals
> 与 ≤2h 任务粒度需要执行前的上下文，提前写是小说；spec 是行为契约，实现前写是猜测，
> 过期 spec 比没有 spec 危险（它有权威外衣）。遗忘的防线 = 本台账 + ADR 复核信号 +
> 流程门禁（无 change 不写功能代码），而不是许愿池。
>
> 纪律：开 change 前先来此对齐排序；归档 change 后回来更新勾稽（完成项划线并指向
> archive）。Backlog 升格规则：用户点名 + 影响当前架构设计时，先补 ADR 再排期。

## 阶段总览

阶段划分对齐 ADR-0002 三阶段发布：Phase 1–4 属发布阶段一（localhost WebUI），
Phase 5 = 发布阶段二（Tauri 无签名），Phase 6 = 发布阶段三（签名）。

| Phase | 主题 | 交付物 | 核心闸门 |
|---|---|---|---|
| 0 | 脚手架与治理层 | uv 项目、CI 三作业绿、宪法+ADR+openspec、ROADMAP | ✅ 已完成（2026-09-17） |
| 1 | 摄取纵切面 | `Extractor` 协议 + MD 投影 + `source_hash` 幂等 + vault 布局；PDF/Word/PPT/Excel 各通一格式 | ✅ 已完成（2026-09-17，归档 `2026-09-17-add-ingest-vertical-slice`） |
| 2 | 检索纵切面 | SQLite schema + FTS5 中文分词 + LanceDB + BM25 混合召回 + reranker + **golden set v0** | ✅ 已完成（2026-09-17，归档 `2026-09-17-add-retrieval-vertical-slice`；baseline v0：Recall@5=1.000 / MRR@10=0.957，该基线已随 BYOK 退役为历史记录，见 Phase 5+ 行） |
| 3 | 图谱与 wiki | 抽取后端（graphify 方法复用）+ 实体/关系/社区落 parquet + 总目条目生成 | ✅ 已完成（2026-09-18，归档 `2026-09-18-add-graph-wiki-vertical-slice`；幂等闸门 + 五剧本 fake 全绿，真实冒烟 DeepSeek 通道 10 次调用质量复核合格） |
| 4 | WebUI 最小集与问答 | 问答编排 + `/api/ask` + React 对话最小闭环；浏览/图谱/wiki 为支撑视图 | ✅ 已完成（2026-09-18，归档 `2026-09-18-add-qa-vertical-slice`；无状态、非流式） |
| 5 | Tauri 壳（阶段二） | 无签名桌面包，GitHub Releases + Homebrew | ✅ 已完成（2026-09-19，归档 `2026-09-19-add-tauri-desktop-shell`，desktop-shell spec 入主 specs；macOS arm64 冒烟 ✅，Windows/Linux 冒烟经用户裁决豁免、移触发器台账；Release 无限期禁用） |
| 5+ | 模型供给 BYOK 端点化（发布前瘦身打磨） | 删除进程内模型（torch/权重），LLM/embedding/rerank 全走用户端点；分层 config.toml；sidecar 305MiB；通道化基线 | ✅ 已完成（2026-09-19，归档 `2026-09-19-add-byok-model-supply`；model-supply spec 入主 specs；双通道基线实测由用户裁决豁免，可随时按 benchmarks/README.md 补录） |
| 5++ | 桌面上手补齐（配模型 → 进资料 → 看知识） | 设置中心 / 资料管理 / 浏览·图谱·wiki 视图 | ✅ 已完成（2026-09-19，归档 `2026-09-19-add-ui-settings-center` 三端点 + 免重启生效 + React 设置视图；归档 `2026-09-19-add-desktop-library` 五端点 + 进程内单任务槽 + React 资料库视图；归档 `2026-09-19-add-browse-graph-wiki-views` 八个只读端点 + Sigma.js 图谱画布 + 浏览/wiki 视图 + 实体联动问答，http-api/web-ui spec 增量均已入主 specs）——上手链路（配模型 → 进资料 → 看知识）闭环 |
| 5++⁺ | 来源目录同步（进资料自动化延伸） | 受管喂养 + 定时扫描 + 标记式删除 | ✅ 已完成（2026-09-24，归档 `2026-09-24-add-directory-sync`：`siku.sync` 内核 + `library.sqlite3` 库域状态 + serve 轮询调度 + 来源/扫描/间隔/清理端点 + `siku scan` + 资料库来源目录区；library-sync spec 入主 specs；ADR-0010；取消收尾衔接索引修订 desktop-library 决议 #3；评审循环四轮 + 追加裁决） |
| 5++⁺⁺ | 桌面格式补齐与单文档移除 | 轻量默认摄取运行时 + 手动文档确认移除 | ✅ 已完成（2026-10-02，归档 `2026-10-02-complete-desktop-format-ingest` 与 `2026-10-02-remove-manual-library-document`：pypdf/Office 进核心、pandoc 随包 + 三平台产物门禁、稳定格式错误码；`source_id`/`removable` 清单、`POST /api/library/remove` + `siku remove`、无模型索引消减与暂存对恢复、图谱/Wiki 快照失效、filelock 跨进程写互斥；ADR-0013 接受、ADR-0004/0010 回写；ingest/desktop-shell/library-sync/http-api/web-ui/graph-wiki 六主规格增量入档） |
| 6 | 签名与更新（阶段三） | Apple 公证 + Windows 签名 + 自动更新 | 更新链路灰度可用 |

## 当前排序队列

2026-11-09 两项已实施验收归档：

1. ~~add-entity-join-retrieval~~ ✅（2026-11-09，归档
   `2026-11-09-add-entity-join-retrieval`）：实体 join 检索增强通道——SAG
   （arXiv:2606.15971）式查询时动态超边：查询串确定性种子解析 → H=1 共现 join 扩展
   → 带溯源的桥接证据 chunk；纯确定性零模型调用，只读 entities.parquet 实体锚点
   （`SourceAnchor.chunk_id`）与检索索引两份既有派生物，零 schema 变更；消费面 = MCP
   第八个只读工具 `entity_evidence`；entity-join 主规格入档 + mcp-server 增量入档；
   ADR-0015 已接受；中文多跳评测（16 对标注）：桥接场景 join Recall@10 **8/8** vs
   纯混合召回 **1/8**，共现/歧义场景持平 8/8；升级路径见触发器台账 ADR-0015 两行。
2. ~~add-ci-e2e-smoke~~ ✅（2026-11-09，归档 `2026-11-09-add-ci-e2e-smoke`，
   skip_specs）：CI 版 E2E 冒烟门禁——`tests/e2e`（fake 三通道端点 + 真实 serve
   五段编排 + 端点自检）、pytest `e2e` marker 默认排除、ci.yml 独立 job + changes
   门控（fail-open）；断线演练自证红/绿；CI 首跑两面验证随推送后首周观察纪律执行
   （纪律与降级预案见归档 review.md）。

2026-10-02 三项提案已实施并通过验收归档：

1. ~~complete-desktop-format-ingest~~ ✅（2026-10-02，归档
   `2026-10-02-complete-desktop-format-ingest`）：pypdf 默认 PDF + Office 库进核心
   依赖 + pandoc 3.11 随包（SHA-256 锁定、三平台产物门禁入 CI/release）+ 扫描件/
   旧二进制格式稳定错误码；ADR-0013 已接受，ADR-0004 同步修订；冻结 sidecar
   干净环境冒烟通过（615 MiB，无 torch）；Release 禁用与实机豁免保持。
2. ~~remove-manual-library-document~~ ✅（2026-10-02，归档
   `2026-10-02-remove-manual-library-document`）：手动文档按 `source_id` 确认移除
   （`POST /api/library/remove` / `siku remove`）、`removable` 服务端资格、无模型
   索引消减与暂存对恢复、旧图谱/Wiki 快照失效、`user_removed` 完整收尾入全量
   清理、filelock 跨进程同库写互斥 + 扫描锁后重验；UI 行内移除/重试与知识缓存
   失效通知；ADR-0010 清理边界已回写。
3. ~~dark-theme~~ ✅（2026-10-02，归档 `2026-10-02-dark-theme`）：暗色三态主题——
   Mantine 内建 auto 初值 + 库默认键持久化、resolver light/dark 分流取值（暗色
   对比度逐族标定并守卫钉住 ≥4.5:1）、两处 HTML 接 ColorSchemeScript 同源初始化
   脚本（防首帧闪烁 + 防漂移测试）、壳页暗色块同源、header 两态切换入口、图谱
   边线/标签色随主题；web-ui 主规格新增「主题三态与两态对比度」需求。

排序队列已清空。2026-10-10 本轮两项已实施验收归档：

1. ~~add-mcp-server~~ ✅（2026-10-10，归档
   `2026-10-10-add-mcp-server`）：MCP 标准接入面——`siku mcp` stdio 服务器直连内核，
   六只读工具（search/ask/list_documents/read_document/graph_search/graph_neighbors）
   + 幂等 `ingest`，与 CLI/serve 共用写入互斥；官方 MCP Python SDK v2（2.3.0）进核心
   依赖（既有钉版零移动）；ADR-0014 已接受；mcp-server 主规格入档；全量 pytest 830 通过。
2. ~~fix-supply-protocol-dead-end~~ ✅（2026-10-10，归档
   `2026-10-10-fix-supply-protocol-dead-end`）：待裁项收口（owner 授权定案）——
   协议越界在就绪判定转数据（`ask_readiness.invalid` token，与请求期同源不谎报）、
   设置读取面文件层可读时恒 200、`PUT` 落盘成功返回成功形状、`siku serve` 统一容忍
   供给配置错误启动（部分可用性：LLM 通道坏不废检索）、请求面 503 归一零漂移；
   UI 无效警示条不提供保存可修入口；顺带收敛 5 处主规格超长 Requirement，
   `--specs --strict` 恢复 **9/9**；全量 pytest 834、ui vitest 131 通过。

收款继续 Mock，不另开支付方案。最近完成并归档：

0. **全栈依赖升级至 2026-10-18 最新稳定版**：归档 `2026-10-18-upgrade-dependencies-2026-10`
   （skip_specs）——Python lock 刷新（filelock 4.2.2 跨大版本 + 跨进程锁验证；typer 被
   docling-core 上界钉住留 0.26.8）、前端 eslint 10/vite 8/TS 6.0.2/sigma 4（GraphCanvas
   适配 + 亮暗视觉回归）/react 19.3.1/marked 18.1.1（ReDoS 修复）、Rust tauri 2.12.4 +
   ureq 3 + edition 2024（MSRV 1.90）、setup-uv v10.3.0 + pre-commit-hooks v6；
   `react-hooks/set-state-in-effect` 9 处降 warn 待独立重构。评审证据见该归档 review.md。

1. **模型供给错误分型与双面文案**：归档 `2026-10-01-fix-model-supply-error-surfacing`——401/403 凭证
   被拒不再与「未配置」同型；config.toml 不可解析时 PUT 可覆盖自救 + serve 可启动，且设置页给出
   显式确认的覆盖入口；`ask_readiness` 计入 serve 的 CLI 层；`map_domain_error` 分 CLI/HTTP 双面文案。

2. **通用组件与移动端导航**：归档 `2026-09-24-adopt-mantine-ui-components`；新增 ADR-0011，
   接入 Mantine Core 9.x，移动端使用三项底部导航与更多视图菜单。
3. **桌面本地服务恢复**：归档 `2026-09-24-recover-sidecar-after-exit`；Tauri 监测 sidecar
   运行期故障，并提供重新启动和串行关闭清理。
4. **基于内容的提问建议**：归档 `2026-09-24-recommend-content-based-questions`；从已导入
   笔记章节与 wiki 实体生成可编辑建议，空语料不展示固定示例。

阶段依赖：1→2→3→4 严格串行（2 依赖 1 的投影，3 依赖 2 的元数据）；Phase 4 的 UI
骨架可与 3 后半并行（契约先行）；5、6 按 ADR-0002 触发，不抢先。

### 2026-11-21 新增（用户点名，测量门禁先行）

+ ~~add-tokenizer-perf-gate~~ ✅（2026-11-21，归档 `2026-11-21-add-tokenizer-perf-gate`，
  skip_specs）：把触发器「中文分词成为检索瓶颈」落成可执行门禁——基线 tokenize
  12.77 MB/s、占非 embedding 索引 CPU 56.47%（G1 成立）；纯 Python 批量扫描优化到
  23.58 MB/s（1.97×）；编译型 Python 2.06–2.12× 未达 3×，owner 裁决停在 M1、
  不采纳 Rust/PyO3 与 M3 集成。口径与阈值见归档的 review/design。

### 2026-12-17 新增（结构优化：先收敛存储不变量）

1. ~~refactor-index-artifact-transactions~~ ✅（2026-12-18，归档
   `2026-12-17-refactor-index-artifact-transactions`，skip_specs）：索引同步与无模型来源
   消减共用 SQLite/LanceDB 提交标记校验、暂存清理、成对发布及 SQLite 单侧替换；
   保留消减专属恢复分支和两条构建校验。全量 pytest 953 passed、Ruff 与 OpenSpec
   strict 通过，DashScope golden set Recall@5=0.9375 / MRR@10=0.8927；基线未改。
   设计与验收证据见归档 `design.md`、`review.md`。
2. ~~refactor-cross-cutting-dedup~~ ✅（2026-12-25，归档
   `2026-12-25-refactor-cross-cutting-dedup`，skip_specs）：结构腐化审查 10 问题全量
   收敛——错误包装（CLI `graph_stage_fail` + HTTP `_log_and_map`）、哈希与附件命名
   （`hashing.sha256_of` + `artifact_basename` 单点）、LLM 装配与 key 解析
   （`build_llm_provider` + `_resolve_credential`）、SyncEntry 行映射与写锁守卫、
   UI `isApiError`/`connectionFallback` 六视图收敛、死代码删除；行为等价（错误码/
   状态/文案逐字核对），全量 pytest 955 passed + ui vitest 133，独立复查 10 项
   9 过、3 发现已修。证据见归档 `review.md`。
3. ~~refactor-structural-round3~~ ✅（2026-12-26，归档
   `2026-12-26-refactor-structural-round3`，skip_specs）：结构腐化治理第三轮，
   四分支（fix-api/fix-graph/fix-sync/fix-ui）并行收敛后逐支 --no-ff 合入——API
   `_begin_job`/`_fail_job` 任务收敛与 confirm 契约补齐、三协议 close() 删鸭子
   探测、sync 六值词表与 vault 布局单点、UI 三 hooks + async-gate 门控 + 九操作
   模板、Tauri 锁恢复收敛与健康探测超时常量化入库；94 文件 +2856/-2016。
   行为等价（错误码/状态/文案逐字核对，confirm 两端同形），全量 pytest 970 +
   e2e 2、ui vitest 137、cargo test 11。证据见归档 `review.md`。
4. ~~refactor-structural-round4~~ ✅（2026-12-28，归档
   `2026-12-27-refactor-structural-round4`）：结构腐化治理第四轮（全量修复）——
   13 组残留问题按优先级闭环：资料库任务扩展点 JobSpec 化 + routes 忙 409 单点、
   App.tsx 拆分（useAskFlow/组件外移，建议区补知识失效依赖）、vault_layout 下沉
   根层删 import-linter 特批、写锁常量正名 + 来源登记写接统一守卫、清理态守卫
   统一（wiki 对齐 graph 口径，行为增强）、三入口收敛（rerank 策略/ask 执行内核/
   to_payload/MCP 族表兜底）、类型与字面量单点、凭证句与协议名单文案常量、
   原子写单点（siku/files.py）、前端 request 中间层 + ApiErrorCode + 门控/动作/
   双栏同构件 + 壳页颜色同源断言、Tauri 壳四项收敛；graph-wiki spec 增补
   「空语料的两面行为」（本轮唯一 spec 增量）；触发器台账补第 4 协议与摘要
   缓存上限两行。48 文件修改 + 9 新文件，+1299/-1742（净减 443 行）；行为变化
   仅两处文档语义收敛（来源登记写补恢复前置、wiki 自定义 data_dir 补清理态
   检查）+ 前端建议区失效重取。pytest 974 + e2e 2、契约零漂移、mypy/ruff/
   lint-imports/pylint 全绿、ui vitest 140/tsc/eslint/build、cargo test 12/
   clippy。证据见归档 `review.md`。
5. ~~guard-ask-readiness-refresh~~ ✅（2026-12-28，归档
   `2026-12-28-guard-ask-readiness-refresh`）：全仓复查 13 项问题全量闭环——
   来源编号收紧为 8–64 位小写十六进制并精确匹配；移除中断与 Wiki 清理失败保留
   可重试状态；统一解析路径后的写锁并共用单一超时预算；异步任务释放写锁后发布
   终态；检索缓存服务增加请求租约；Wiki 目录换装可恢复且旧备份不复活已删条目；
   Parquet 同目录暂存原子替换；UI 请求序号保护、图谱三操作独立忙碌状态、知识
   失效立即清空旧建议；桌面启动代际过期停止；三个构建脚本复用共享文件哈希。
   六份主规格同步增量（web-ui/http-api/library-sync/retrieval/graph-wiki/
   desktop-shell），`openspec validate --specs --strict` 10 passed；全量 pytest
   986 + e2e 2、ui vitest 143 + build、cargo test 13、pre-commit 全绿。证据见
   归档 `review.md`。
6. ~~fix-library-job-recovery-policy~~ ✅（2026-12-28，归档
   `2026-12-28-fix-library-job-recovery-policy`，skip_specs）：将写前恢复策略放入
   `JobSpec`，默认保持开启，清理和移除任务显式关闭；共享任务启动流程不再按任务
   名称判断。保留两类任务原有收尾与重试行为；全量 pytest 988 passed、2 deselected，
   全量 pre-commit 通过。证据见归档 `review.md`。

### 2026-12-18 勾稽（质量门禁收口）

+ ~~add-python-quality-gates~~ ✅（2026-12-18，归档
  `2026-11-19-add-python-quality-gates`，skip_specs）：Python 结构门禁——ruff
  `C901`/`PLR0912`/`PLR0915` 与 `PERF`/`RET`/`TID`/`ICN` 命中清零，pylint 模块体积与
  三条 R09xx 规则、import-linter 三条依赖边界契约阻断入 CI。实现随 `f718b73` /
  `76bf896` 推送；CI 首绿 2026-12-10（run 48482079352），归档仅滞后于 Actions 锁定。
+ ~~add-secret-scanning~~ ✅（2026-12-18，归档 `2026-11-19-add-secret-scanning`，
  skip_specs）：gitleaks 8.30.1 密钥扫描门禁（`.gitleaks.toml` + `security.yml` 的
  `secrets` job + pre-commit 首位 hook）；`secrets` 与 `CI / 测试（Python 3.12）`经 ruleset
  `require-checks-on-main` 设为 main 的 required check，Repository admin bypass，直推不受影响。

## 各阶段一句话目标

+ **Phase 1**：让语料"进得来"——任何格式丢进 `vault/`，投影与锚点自动落位，重跑无害。
+ **Phase 2**：让检索"答得准"——混合召回 + 重排，且每个参数改动都有分数裁决。✅
+ **Phase 3**：让知识"自己长"——图谱与总目条目从语料可再生，换模型可全量重建。✅
+ **Phase 4**：让产品"答得上"——localhost API 契约、检索驱动的有来源单轮问答与 React
  对话闭环已完成；浏览/图视图/wiki 后续围绕问答补齐。
+ **Phase 5**：让用户"装得上"——双击即开，无需命令行。
+ **Phase 6**：让更新"敢点"——签名与自动更新，面向全量用户。

## 触发器台账（散落在各 ADR 复核信号的统一收口）

| 触发条件 | 动作 | 来源 |
|---|---|---|
| CI 总时长 > 2 分钟 | 3.14 哨兵作业降级为每周定时跑 | ADR-0008 |
| Phase 5 打包钉死解释器 | 重评 3.14 哨兵必要性 | ADR-0008 |
| 图谱达 10⁵ 边级 | NetworkX 换 igraph | ADR-0003 |
| 语料 > 10⁶ chunk 或出现多用户并发写 | 重开存储 ADR（产品定位不变） | ADR-0003 |
| 接入第三个抽取引擎时接口仍放不下 | 重开 Extractor 接口设计 | ADR-0005 |
| 某格式抽取差评持续（如扫描件） | 换/加 Extractor，不动存储契约 | ADR-0004 |
| 出现 Excel 深度查询需求 | 加 DuckDB 直查通道，不塞检索层 | ADR-0004 |
| 出现超大原件（百 MB 级） | 附件"链接模式"例外 | ADR-0004 |
| 回归分数不降但满意度降 | 扩 golden set 标注，而非调参 | ADR-0006 |
| 中文分词成为检索瓶颈 | 重开 FTS5 分词器选型 → 2026-11-21 实测瓶颈成立，以纯 Python 优化收口（1.97×）；换 FTS5 分词器会改 token 语义，若要做另立 change 并重跑 golden set | ADR-0006 / ADR-0003；归档 `2026-11-21-add-tokenizer-perf-gate` |
| 强多人协作需求 | 独立产品线评估，不改单机内核契约 | ADR-0002 |
| 商业化决策 | 商标全类目清查（SIKU 玩具品牌） | ADR-0007 |
| 发布解禁（Release 重启 / Phase 6 启动） | 执行 Windows/Linux 实机安装冒烟并回填（清单见 docs/desktop.md） | 用户裁决 2026-09-19，归档 `2026-09-19-add-tauri-desktop-shell` |
| 有 Ollama / 云端 key 的环境 | 补录双通道基线（复现路径见 benchmarks/README.md） | 用户裁决 2026-09-19，归档 `2026-09-19-add-byok-model-supply` |
| 云端 key 环境补录 ✅ | `dashscope-text-embedding-v3` 通道基线已入 `benchmarks/baselines/`（Recall@5=0.9630 / MRR@10=0.9444，rerank-none，2026-10-10）；本地 Ollama 通道仍待环境 | 归档 `2026-10-10-fix-supply-protocol-dead-end` 轮次 |
| Phase 6（代码签名 + 自动更新）重启 | 证书到位且 owner 明确指令双条件齐备才启动；期间不作为待办、不反复评审 | 用户裁决 2026-10-02 |
| 有真实 BYOK 端点环境 | 设置中心/资料库/浏览·图谱·wiki 三视图 Tauri 壳内手工冒烟（serve 级全链路冒烟已记账于各归档 change review.md） | 归档 `2026-09-19-add-ui-settings-center` 及后续桌面上手 change |
| typescript-eslint 宣布支持 TS 7 | 另开 TS 7 升级件（当前钉 ~6.0.2 过渡版，区间 `<6.1.0`） | 归档 `2026-10-18-upgrade-dependencies-2026-10` |
| Node 26 进入 LTS（2026-10-28 已过） | 例行维护顺手把 CI/setup-node 从 24 切 26，不单独开窗 | 归档 `2026-10-18-upgrade-dependencies-2026-10` |
| lancedb #4516（并列分顺序不稳定）与 #4364（自定义分词器）关闭，且 golden set A/B 对比不降 | 另开 LanceDB 原生 FTS 迁移件（证据与对比矩阵见该归档 design.md） | 归档 `2026-10-18-upgrade-dependencies-2026-10` |
| docling-core 放开 `typer<0.27` 上界 | typer 随下一轮依赖升级带入 0.27（当前 0.26.8 可用，无急迫性） | 归档 `2026-10-18-upgrade-dependencies-2026-10` |
| Tauri v2 single-instance 插件发布使用 zbus ≥6.9.0 的稳定版 | 升级并复核 zbus_names/zvariant/zvariant_derive 三条 unmaintained 告警，再移除已不需要的 RUSTSEC-2026-0724 ignore；不采用未审查 PR 或 Tauri 3 alpha | ADR-0002 / upstream #3716、#3759 |
| 多跳评测已证 join 通道显著补盲（桥接 8/8 vs 混合 1/8） | 评估 `/api/ask` opt-in 集成与 WebUI 呈现（届时过 golden set 门禁，另开 change；是否立案先对齐排序） | 归档 `2026-11-09-add-entity-join-retrieval` / ADR-0015 |
| 种子召回或排序成为多跳瓶颈 | 引入 LLM query 实体抽取 / LLM 证据链重排（SAG 消融旁证见 ADR-0015） | 归档 `2026-11-09-add-entity-join-retrieval` / ADR-0015 |
| 接入第 4 个 LLM 协议 | 收敛 `graph.providers` 的 protocol→adapter 注册表（现三分支顺序匹配 + 名单单点，分支清晰暂不抽象；第四轮审查 P10 裁决） | 归档 `2026-12-27-refactor-structural-round4` |
| 桌面长驻会话出现附件摘要缓存内存压力 | 给 `AttachmentDigestCache` 加条目上限/LRU（当前无界驻留为 KB 级，无实害） | 归档 `2026-12-27-refactor-structural-round4` |

## Backlog（明确不进当前阶段，防 scope creep）

Ollama 全离线通道（✅ 已随 BYOK 端点化落地为自部署端点供给，2026-09-19）·
只读发布 / vault 同步伴侣功能（Phase 5 后）·
DuckDB 直查 Excel（见触发器）· 附件链接模式（见触发器）· 大语料增量图谱更新
（当前全量重建已够快）· EPUB/HTML 摄取（零边际成本，Phase 1 顺手带走，不入闸门）·
多语言界面 · 移动端阅读。
