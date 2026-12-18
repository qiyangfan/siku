# 设计：检索索引成对工件操作

## Context

见 `proposal.md`。本设计依赖的当前行为边界如下：

- `indexer.sync_index` 先构建并校验临时 SQLite 与向量目录，再按向量目录、SQLite 的顺序替换正式产物；构建失败时清理临时产物并保留旧索引。
- `SearchService` 在查询前检查 SQLite 元数据与向量目录提交标记是否相同。
- `reduction.stage_index_reduction` 不调用 embedding，单独复制剩余来源；完成后由 `recover_pending_reduction` 根据暂存与正式产物的提交标记恢复中断。
- 移除流程可能已把向量切换到新版本而 SQLite 仍为旧版本。这个状态由移除标记、同一提交凭证和保留的暂存 SQLite 支持向前恢复，不能被普通构建的清理逻辑抹掉。

相关行为契约已分别记录于 `openspec/specs/retrieval/spec.md` 与 `openspec/specs/library-sync/spec.md`。本 change 不修改它们的要求。

## Goals / Non-Goals

**Goals:**

- 为正式索引和暂存索引定义一套共享的底层路径、标记校验、残片清理与成对替换原语。
- 让索引构建、查询校验、来源消减共用提交凭证校验条件。
- 保持两个构建工作流的独立性；共享的是文件与提交不变量，而不是上层业务流程。

**Non-Goals:**

- 不把索引构建和移除消减改造成同一算法或通用事务框架。
- 不改动图谱、Wiki、来源同步状态机、任务管理器或检索排序。
- 不用新的 GoF 抽象包装简单文件操作。

## Decisions

### D1. 建立检索领域的工件模块

新增 `src/siku/retrieve/index_artifacts.py`，集中管理检索库文件名、正式/暂存路径、SQLite `-wal`/`-shm` 伴生文件规则，以及与双工件发布直接相关的底层操作。模块名称描述它拥有的领域资源，不使用 `utils` 或 `common`。

索引同步、查询服务和消减模块依赖该模块。既有调用方仍可从 `indexer.py` 使用 `database_path`、`vectors_dir_path` 等稳定内部入口；必要时由 `indexer.py` 继续导入并导出这些名称，避免把本次纯内部整理扩展成导入路径迁移。

**备选方案：** 把共享函数继续放在 `indexer.py`，让 `reduction.py` 依赖索引构建模块。拒绝此方案，因为来源消减不属于普通索引构建，当前 `reduction.py` 已从 `indexer.py` 导入私有路径常量；再把清理、校验和发布都堆到构建模块会加重反向职责耦合。

### D2. 只共享机械不变量，保留调用方错误语义

共享 helper 负责检查 DB commit 与向量 `.commit` 是否存在且相等；调用点仍保留自己的异常上下文和既有错误文案，避免 CLI/API 的原始错误文本意外漂移。helper 不负责读取模型身份、索引文本版本、来源清单或消减目标。

共享清理 helper 删除临时 SQLite 及其 WAL/SHM 伴生文件，并清理临时向量目录。它不得在普通查询路径运行，也不得被 `recover_pending_reduction` 用来清除可恢复暂存对。

共享成对替换 helper 固定执行相同的安全顺序：清除旧 SQLite 伴生文件、移除旧向量目录、替换向量目录、替换 SQLite。日志仍留在各工作流调用点，以保留 `index sync` 与 `index reduction` 的上下文。

**备选方案：** 新建可配置事务类，为不同流程提供 hook、状态对象和发布回调。拒绝此方案；当前共享不变量数量有限，类层级会把可直读的文件操作转化为间接控制流。

### D3. 保留来源消减的专属恢复决策

`recover_pending_reduction` 继续独占恢复状态判断：

1. 正式 DB 与正式向量都已匹配暂存 commit 时，只清理消减残留。
2. 正式向量已切换、正式 DB 未切换时，只替换正式 SQLite，再清理暂存。
3. 两份正式产物都未完成切换时，使用已经校验的暂存对执行完整发布。
4. 暂存缺件或凭证不匹配时，明确报损坏；不猜测、不盲删。

第 2 种路径只完成 SQLite 单侧切换，不能调用要求两份暂存产物齐全的成对发布 helper。成对替换与单侧补齐应是语义清晰的两个操作，禁止用布尔参数把它们揉成一个模糊入口。

**备选方案：** 把恢复决策搬入通用的索引事务模块。拒绝此方案；决策依据包含 `user_removed` tombstone 与恢复约束，属于移除生命周期，而不是一般索引读写。

### D4. 保持两条构建管线的专属校验

`_validate_temp_build` 校验全量同步的块数、FTS 行数与向量行数；`_validate_staged_build` 还校验消减后的文档数。两种校验有不同前置和诊断信息，保持各自实现。共享文件发布不应成为合并它们的理由。

同理，正常同步仍依据当前 provider 校验模型配置并嵌入新块；来源消减继续沿用旧索引的模型元数据且不需要 provider。两者的来源复制、计数和元数据规则不抽成策略层。

## 全仓结构审查与优化排序

本轮范围覆盖 `src/siku`、`ui/src`、`ui/src-tauri/src`、相关测试、架构决策和现有 OpenSpec 契约。结果按“重复不变量的维护风险”优先，不按行数排序。

| 优先级 | 位置与证据 | 判断与建议 |
|---|---|---|
| P1，本 change | `retrieve/indexer.py`、`retrieve/service.py`、`retrieve/reduction.py` 都执行 SQLite/LanceDB 提交标记判断；索引同步和消减还各自管理同一组暂存路径、WAL/SHM 清理与双产物替换。相关行为横跨 `test_retrieve_sync.py`、`test_retrieve_service.py`、`test_sync_removal.py`。 | 已证实的重复存储不变量，错误地分散在三个使用路径。先抽共享工件原语；保留构建差异及已确认移除的恢复状态机。 |
| P2，后续独立 change | `api/library.py` 中 `start_ingest`、`start_rebuild`、`start_scan`、`start_purge`、`start_remove` 重复忙检查、写锁、任务槽、取消事件和线程启动；五种 worker 又分别写入任务终态。 | 可以建立小型启动模板与集中终态转换；任务各自的取消和索引收尾不同，先补齐状态迁移表和测试，再决定是否用轻量 Command/State 结构。不要现在建立通用工作流引擎。 |
| P2，后续独立 change | `ui/src/LibraryView.tsx` 同时协调资料清单、异步任务轮询、文件导入、来源目录、扫描设置、确认框和错误提示；展示部分已拆到 `LibraryPanels.tsx`。 | 交互协调状态可拆成 `useLibraryJob` 与来源设置 hook，并让现有页面继续编排组合。先以现有 `LibraryView.test.tsx` 固定轮询、取消、完成刷新和缓存失效，再拆分。 |
| P3，需以职责边界而非行数驱动 | `sync/service.py` 同时包含扫描执行、超替对账、清理和手动移除，操作共享 registry、tombstone 与 observer。 | 文件较长但同属来源生命周期，分散后可能让失败收尾更难追踪。若后续状态转换继续增长，可先把“标记/检疫对账”或“物理清理”提为窄协作者；不建议按方法数量机械拆类。 |
| P3，低频高风险 | `ui/src-tauri/src/main.rs` 约 1200 行，覆盖 sidecar 生命周期、跨平台进程树终止、健康监控、恢复页和生命周期测试。 | 这些逻辑高度耦合且涉及 Unix/Windows 安全收尾。若要拆，优先隔离平台进程操作并维持现有代际/关闭协议；只为减行数拆文件收益低。 |
| P4，当前无需拆分 | `api/app.py` 仍包含问答、设置和应用装配，但资料库与图谱/Wiki 路由已分别抽到模块；应用工厂负责构造共享对象并注册路由。 | 现有职责部分集中是组合根所需。除非路由组出现独立依赖/生命周期，再拆 settings 或 QA router；不要只按资源名移动闭包。 |

另外，`api/settings.py` 的 `_PROBE_ERROR_MAPPERS` 已是显式有序错误映射链，`extractors.registry`、provider 工厂和 `GraphRefresh` 已提供注册/工厂边界。本轮没有发现必须引入新的全局容器、服务定位器、事件总线或插件系统才能消除的结构问题。

## 23 种 GoF 模式适配矩阵

模式评审用于判断“已有合适实现、可作为后续候选、当前不适用”；没有为了覆盖目录而要求引入全部模式。P1 选用共享领域原语，不强行套入 GoF 类结构。

| 分类 | 模式 | 项目适配判断 |
|---|---|---|
| 创建型 | Abstract Factory（抽象工厂） | 当前模型端点与 extractor 是不同能力协议，没有需要成组切换的兼容产品族；逐项 factory 足够。 |
| 创建型 | Builder（建造者） | 配置和结果对象已有 Pydantic/dataclass 校验；复杂可选字段构造没有形成重复痛点，不增加 builder。 |
| 创建型 | Factory Method（工厂方法） | 已有 extractor 注册表、provider 工厂和 `llm_extractor_factory`；当前用法合理。 |
| 创建型 | Prototype（原型） | 没有需要复制复杂可变对象以配置新实例的场景；`deepcopy` 会模糊资源所有权。 |
| 创建型 | Singleton（单例） | 不适用全局单例；FastAPI app state 与依赖注入保持实例隔离、测试可替换。 |
| 结构型 | Adapter（适配器） | 已有 `_JobObserver` 把任务快照适配为 `ScanObserver`，provider 实现也适配外部端点协议。 |
| 结构型 | Bridge（桥接） | provider protocol 已分离上层检索服务与端点实现；再加 bridge 层没有新增独立变化轴。 |
| 结构型 | Composite（组合） | 图谱是关系网络，不是共享树操作的递归部件层次；NetworkX 数据结构不等同于 GoF Composite。 |
| 结构型 | Decorator（装饰器） | FastAPI/pytest 装饰器属于框架用法；未发现需对多个业务对象动态叠加的横切行为。 |
| 结构型 | Facade（外观） | `AnswerService` 封装检索、上下文打包、provider 与引用验证；内核服务边界已承担外观职责。 |
| 结构型 | Flyweight（享元） | 没有大量重复对象导致内存压力的证据；需要先有 profiling，再考虑共享对象池。 |
| 结构型 | Proxy（代理） | `_SearchSupplyCache` 对搜索服务工厂提供缓存/失效包装，局部已有代理式用途；无需抽通用代理框架。 |
| 行为型 | Chain of Responsibility（责任链） | 设置探测错误由 `_PROBE_ERROR_MAPPERS` 按优先级逐项匹配，已显式实现；派生异常顺序有注释和测试约束。 |
| 行为型 | Command（命令） | `LibraryJobManager.start_*` 与 worker 已隐含任务命令概念；可在任务类型增长前先统一启动协议，未来再评估 typed command。 |
| 行为型 | Interpreter（解释器） | 查询输入与来源计划不是用户定义的表达式语言；暂无解释器问题域。 |
| 行为型 | Iterator（迭代器） | 代码大量使用 Python 内建迭代是语言惯用法，不构成需要自定义迭代器对象的架构机会。 |
| 行为型 | Mediator（中介者） | `SyncService` 是领域应用服务，协调有明确业务归属；另造全局中介者会弱化依赖方向。 |
| 行为型 | Memento（备忘录） | 索引 commit marker 是成对发布凭证，不是对象状态快照；移除恢复应保留现有显式状态决策。 |
| 行为型 | Observer（观察者） | `ScanObserver` 将执行层与任务进度回报解耦，职责窄且有实际调用方，保留。 |
| 行为型 | State（状态） | `_Job.state` 使用 Literal，但 worker 多处直接更新终态；后续可集中迁移规则，需先厘清各任务取消/失败语义。 |
| 行为型 | Strategy（策略） | `Extractor`、`EmbeddingProvider`、`RerankerProvider` 等协议允许后端替换，已是项目核心扩展点。 |
| 行为型 | Template Method（模板方法） | worker 收尾存在共用片段但输入和取消语义不同；抽象基类模板会隐藏差异，当前只适合共享窄启动步骤。 |
| 行为型 | Visitor（访问者） | 图谱和结果处理以显式数据函数为主，没有稳定的异构对象层次需要外置操作集合。 |

## Risks / Trade-offs

- [替换顺序或 WAL/SHM 清理被无意改变] → 成对发布 helper 固定操作顺序；测试检查旧版本保留、凭证匹配和中断恢复，保留原有事务边界。
- [统一异常 helper 改变 CLI/API 文案] → 把“是否匹配”集中到共享校验，错误文案由调用点传入或生成；现有错误映射测试保持原样。
- [普通构建清掉可恢复的消减暂存] → 临时残片清理只允许在现有确认/恢复前置与构建失败收尾中按原条件调用；增加保留已确认暂存对的回归。
- [为减少重复而抽象过度] → 新模块只暴露路径、校验、清理、替换这几类文件操作，不接收业务回调、不管理 job、不决定恢复状态。
- [真实查询或索引行为漂移] → 对照现有聚焦测试；重排算法和索引文本不改，golden set 基线不重写。

## Migration Plan

无数据迁移。实施时先补足共享原语所需的行为特征测试，再新增工件模块并逐一迁移三个调用路径，最后复核恢复路径仍能处理向量单侧已切换的状态。若回归失败，可回退模块调用并恢复原本地实现；磁盘格式和已生成索引无需回滚或重建。

## Open Questions

无。新模块的具体 helper 命名在实现时按现有 `retrieve` 命名风格确定，不改变模块职责或任务拆分。
