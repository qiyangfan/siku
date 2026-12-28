# retrieval Specification

## Purpose
从本地 Markdown 事实层生成可删除、可全量重建的混合检索索引：中文安全的 FTS5 全文
召回与本地向量召回经候选融合与重排后，返回带来源锚点的可追溯结果，并以版本化
golden set 与基线快照作为检索质量回归门禁。

## Requirements

### Requirement: 从 Markdown 事实层建立可重建索引

系统 SHALL 只读取 `vault/notes/` 中的 Markdown 投影建立派生索引，并 SHALL 保存每个文档
与检索块的 `source_id`、`source_hash`、来源名称、相对路径、结构锚点和正文。

#### Scenario: 建立结构化检索块

- **GIVEN** 一个包含 frontmatter 和多个二级结构区块的 Markdown 投影
- **WHEN** 用户执行索引同步
- **THEN** 系统为每个非空结构区块建立稳定的检索块，并保留对应 anchor、ordinal 和
  `source_hash`

#### Scenario: 相同来源 hash 不变

- **GIVEN** 某来源已经建立索引且其 `source_hash` 未变化
- **WHEN** 用户再次执行索引同步
- **THEN** 系统跳过该来源的解析、分词和 embedding，不产生重复检索块

#### Scenario: 单来源 hash 变化

- **GIVEN** 某来源的 Markdown 投影 `source_hash` 发生变化
- **WHEN** 用户执行索引同步
- **THEN** 系统只替换该来源的旧块、全文条目和向量，旧块不得继续出现在查询结果中

#### Scenario: 全量重建

- **GIVEN** 现有派生索引可能损坏或模型配置发生变化
- **WHEN** 用户执行显式全量重建
- **THEN** 系统忽略旧派生数据，按当前 `vault/notes/` 生成新索引，失败时旧索引仍可查询

### Requirement: 提供中文安全的全文检索

系统 SHALL 对 Markdown 正文和查询使用同一套确定性预分词规则，并 SHALL 通过参数化查询
在 SQLite FTS5 中执行 BM25 全文召回；系统 MUST NOT 将连续中文原文直接交给裸 FTS5。

#### Scenario: 中文短语命中

- **GIVEN** 索引中存在包含中文术语的检索块
- **WHEN** 用户以该术语或短语查询
- **THEN** 全文召回返回包含该检索块的候选，并保留其来源名称、路径、hash 和 anchor

#### Scenario: 英文数字型号保留

- **GIVEN** 检索块同时包含中文、英文、数字或连字符型号
- **WHEN** 用户查询英文词、数字或完整型号
- **THEN** 预分词不会丢失这些 token，全文召回可以返回对应检索块

#### Scenario: 合法查询无全文命中

- **GIVEN** 查询语句合法但没有任何全文匹配
- **WHEN** 系统执行全文召回
- **THEN** 系统返回空候选而不是抛出内部错误

### Requirement: 执行混合召回与重排

系统 SHALL 将 BM25 候选与向量候选合并后进行确定性的候选融合，并 SHALL 使用用户配置
的 rerank 端点对融合候选重排；用户显式选择 `reranker=none` 时，系统 SHALL 按融合
分数直接排序。最终结果 SHALL 按稳定规则排序并包含可追溯来源信息。

#### Scenario: 两路候选合并

- **GIVEN** BM25 与向量召回分别返回候选，且两路候选存在交集或差集
- **WHEN** 用户执行检索
- **THEN** 系统对候选去重、融合两路排名、执行重排（或按 none 配置跳过），并返回不
  超过 `top_k` 条结果

#### Scenario: 排名相同的稳定顺序

- **GIVEN** 两个结果的重排分数和融合分数均相同
- **WHEN** 系统生成最终结果
- **THEN** 系统使用稳定的 chunk 标识作次级排序，使相同输入得到相同顺序

#### Scenario: 返回结构锚点

- **GIVEN** 命中的检索块来自带页码、slide 或 sheet 锚点的投影
- **WHEN** 系统返回搜索结果
- **THEN** 结果包含该 anchor、source_hash、相对 note 路径与正文，使调用者可以定位原件

#### Scenario: 重排器未配置

- **GIVEN** 用户显式配置 `reranker=none`（如自部署端点不提供 rerank API）
- **WHEN** 用户执行检索
- **THEN** 系统按 RRF 融合分数排序返回结果，行为确定性与其他配置一致

### Requirement: 提供检索 CLI

系统 SHALL 提供 `siku index`、`siku search QUERY` 和 `siku evaluate-retrieval` 命令；
三类命令 SHALL 支持模型供给参数（embedding/rerank 端点与凭证，或来自分层配置）；
CLI SHALL 使用简体中文用户文案，并 SHALL 支持稳定的 JSON 输出供后续 HTTP 层复用。

#### Scenario: 同步索引并报告统计

- **GIVEN** 一个包含有效投影和未知/无关文件的 vault 以及已配置的 embedding 端点
- **WHEN** 用户执行 `siku index`
- **THEN** 系统完成索引同步并报告 created、updated、skipped、removed 统计，未知文件不
  进入索引

#### Scenario: 查询并返回结果

- **GIVEN** 当前存在模型配置匹配的可用索引
- **WHEN** 用户执行 `siku search QUERY`
- **THEN** CLI 返回按最终分数排序的结果、来源元数据和结构锚点；无命中时成功返回空结果

#### Scenario: 索引不可用

- **GIVEN** 用户尚未建立索引、索引版本损坏或模型配置不一致
- **WHEN** 用户执行 `siku search QUERY`
- **THEN** CLI 以非零状态退出并给出执行索引或重建的明确提示

#### Scenario: 模型端点未配置

- **GIVEN** 用户未以任何层级配置 embedding（或必需的 rerank）端点
- **WHEN** 用户执行需要模型调用的 `siku index` 或 `siku search QUERY`
- **THEN** CLI 以非零状态退出并给出可行动的配置指引（config.toml 模板或参数示例），
  不产生半成品数据

### Requirement: 以 golden set 作为检索回归门禁

系统 SHALL 提供版本化的 golden set、评测指标和**按模型通道**保存的基线快照；同一
通道的检索评测分数低于该通道已提交基线时 SHALL 失败，分数相同或提升时 SHALL 通过。

#### Scenario: 运行 golden set 评测

- **GIVEN** 一个版本化的问题-期望来源集合、已配置的模型通道和可用检索索引
- **WHEN** 用户执行 `siku evaluate-retrieval`
- **THEN** 系统报告 Recall@5、MRR@10、逐题命中情况以及通道/模型/参数元数据

#### Scenario: 评测分数不低于基线

- **GIVEN** 当前评测分数不低于所属通道的已提交基线
- **WHEN** 回归门禁比较当前结果与基线
- **THEN** 命令成功退出并保留可审计的比较结果

#### Scenario: 评测分数低于基线

- **GIVEN** 当前评测分数低于所属通道的已提交基线
- **WHEN** 回归门禁比较当前结果与基线
- **THEN** 命令以非零状态退出并指出下降的指标，不得自动覆盖旧基线

#### Scenario: 通道基线缺失

- **GIVEN** 用户首次以某个新的模型通道执行评测
- **WHEN** 所属通道不存在基线快照且未提供 `--save-baseline`
- **THEN** 命令以非零状态退出并提示显式建立该通道基线，不得静默跳过比较

### Requirement: 提供向量召回与模型配置校验

系统 SHALL 通过用户配置的 embedding 端点（openai 兼容 `POST /embeddings`）建立向量
索引，并 SHALL 在查询时执行向量召回；系统 SHALL 保存模型标识、端点通道标识与向量
维度，并在配置不匹配时拒绝混用。系统 MUST NOT 在索引元数据、日志或评测基线中记录
API 凭证。

#### Scenario: 向量索引使用端点 provider

- **GIVEN** 一个已配置且可达的 embedding 端点和若干检索块
- **WHEN** 用户执行索引同步
- **THEN** 系统分批调用端点为每个新增或变化的检索块保存向量及其模型元数据，且不暴露
  provider 的第三方对象

#### Scenario: 模型元数据不一致

- **GIVEN** 已有向量索引的模型标识或维度与当前配置不一致
- **WHEN** 用户执行查询或增量索引
- **THEN** 系统拒绝混用并提示执行显式全量重建

#### Scenario: 端点不可达或凭证无效

- **GIVEN** embedding 端点不可达、返回 401/429/5xx 或未配置
- **WHEN** 用户执行需要向量的索引或查询
- **THEN** 系统返回明确的用户可读错误与配置指引，不写入可用索引半成品

### Requirement: 索引文本携带文档上下文且返回正文保持原文

系统 SHALL 在建立检索索引时，将文档标题、来源文件名与结构锚点作为索引上下文并入全文
索引与向量索引的输入；检索块的展示正文与引用定位 SHALL 保持 Markdown 投影中的原始
正文和原始锚点不变。已在正文中出现的上下文片段 SHALL NOT 重复拼接；占位锚点 SHALL
NOT 进入索引上下文。

#### Scenario: 文档身份命中

- **GIVEN** 某检索块的正文不含其文档标题或来源文件名
- **WHEN** 用户以该标题或文件名发起检索
- **THEN** 系统能够返回该检索块，且结果正文仍是投影原文

#### Scenario: 结构锚点命中

- **GIVEN** 某检索块的正文不含其章节、工作表或幻灯片锚点
- **WHEN** 用户以该锚点发起检索
- **THEN** 系统能够返回该检索块，且引用定位仍是原始锚点

#### Scenario: 展示正文与引用不变

- **GIVEN** 索引上下文已参与全文与向量索引
- **WHEN** 用户查看任一检索结果
- **THEN** 结果的正文、来源名、投影路径、来源哈希与锚点与该块在投影中的原文一致，
  不包含索引上下文前缀

### Requirement: 索引文本版本参与索引与评测口径

系统 SHALL 在索引元数据中记录索引文本构造版本，并在该版本与当前实现不一致时拒绝
查询与非重建的增量同步，提示用户执行显式全量重建；系统 SHALL NOT 在旧版本索引上
增量混入新索引文本。全量重建 SHALL 写入当前版本。检索评测的基线快照与通道身份
SHALL 记录索引文本构造版本，不同版本的评测结果 SHALL NOT 直接比较。

#### Scenario: 旧索引拒绝查询

- **GIVEN** 已有索引由不同索引文本构造版本建立
- **WHEN** 用户执行检索
- **THEN** 系统以用户可读错误拒绝并提供全量重建指引，不返回按混合口径计算的结果

#### Scenario: 旧索引拒绝增量同步

- **GIVEN** 已有索引由不同索引文本构造版本建立
- **WHEN** 用户执行非重建的索引同步
- **THEN** 系统拒绝混用并保留旧索引可查询，提示执行显式全量重建

#### Scenario: 全量重建写入当前版本

- **GIVEN** 旧索引版本不一致
- **WHEN** 用户执行显式全量重建
- **THEN** 系统按当前索引文本构造版本重建全文与向量索引，后续查询与增量同步可用

#### Scenario: 基线记录并比较索引文本版本

- **GIVEN** 检索评测生成基线快照
- **WHEN** 后续评测使用不同的索引文本构造版本
- **THEN** 系统拒绝把两者作为同一口径比较，并提示生成匹配版本的新基线

### Requirement: 正在使用的搜索服务不会被缓存刷新关闭

搜索或问答请求正在使用缓存中的服务时，设置更新或缓存清理 SHALL NOT 关闭该请求正在使用的 provider。服务退出使用后，若已被标记为过期，SHALL 被关闭并从缓存移除。

#### Scenario: 设置更新与搜索并发

- **GIVEN** 搜索请求已取得一个缓存服务并正在使用其 provider
- **WHEN** 设置保存使该服务失效
- **THEN** 当前请求可正常完成，服务在请求释放后关闭，后续请求取得新服务

#### Scenario: 闲置服务被设置更新

- **GIVEN** 缓存服务没有正在进行的请求
- **WHEN** 设置保存使该服务失效
- **THEN** 服务立即关闭并从缓存移除
