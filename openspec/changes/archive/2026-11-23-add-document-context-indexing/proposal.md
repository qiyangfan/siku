# 提案：检索索引文本携带文档上下文

## Why

siku 的全文与向量两条召回通道都只索引结构块正文：`notes_reader.read_note` 丢弃投影
H1 标题，`## <anchor>` 只作定位不入正文；`indexer` 对 `chunk.text` 执行分词与
embedding。结果是文档标题、来源文件名与章节/工作表/幻灯片锚点只存在于元数据，不在
任何召回通道里。正文没有复述文档身份或章节名的块，用文档名、章节名或工作表名提问时
结构性不可召回——这是索引文本缺上下文，不是排序参数问题。

同 portfolio 的 Kongming 在「向量 + 全文 + RRF」的同构链路上已验证「索引文本 = 文档名
+ 块正文」：判别语料 Recall 0.291→1.000，15 文档回归在红线内。本次在 siku 自己的
SQLite FTS5 + LanceDB 链路上复现该机制，并按 ADR-0006 用自己的 golden set 重新取证，
不直接沿用 Kongming 的数字作为 siku 结论。

## What Changes

- 索引文本改为「文档标题 + 来源文件名 + 结构锚点 + 块正文」，仅用于全文 token 与
  embedding 输入；`chunks.text`、返回正文与引用定位保持投影原文不变。已在正文中出现
  的上下文片段不重复拼接；`content` 占位锚点不参与索引文本。
- 新增索引文本构造版本（`index_text_version`），写入 `index_meta`；查询与非重建的
  增量同步发现版本不一致时拒绝混用并提示 `siku index --rebuild`，全量重建写入当前
  版本。
- 评测口径同步记录索引文本版本；新增判别语料与 `golden-set-v1.jsonl`（v0 原题 +
  判别题），实现前用旧代码记录旧口径，实现后同通道、同参数复跑。旧 v0 基线与新基线
  各自保留，不覆盖历史证据。
- 受影响决策：ADR-0006（golden set 回归门禁）、ADR-0003（SQLite FTS5 + LanceDB
  三件套）、ADR-0004（Markdown 投影是语料事实层）、ADR-0009（BYOK embedding
  通道）。不新增 ADR。

## 范围裁决（为什么只做这一条）

| 最近召回优化 | siku 适配判断 | 裁决 |
| --- | --- | --- |
| 索引文本带文档上下文 | siku 同样只索引块正文；机制同构、零新增模型调用 | 纳入本件 |
| 全文兜底轮零分过滤 | siku 全文召回走 `MATCH`，不匹配即无行，没有零分兜底轮 | 不适用，无需同步 |
| agent 多查询分解 | siku 主链路无意图路由；多跳由 ADR-0015 实体 join 承担；现有 golden set 无多跳桶 | 不纳入；先做多跳判别实验，有正收益另立 change |

三条不是阶段拆分：一条是已证机制的移植，一条机制不存在，一条是未证收益的新能力。
把后两条塞进本 change，会让一个可独立验收的索引修复混入新运行时调用与未验证假设，
也无法各自通过 ADR-0006 的门禁。

## Capabilities

### Modified Capabilities

- `retrieval`：索引文本携带文档上下文，新增索引文本构造版本与重建门禁；检索结果
  正文、引用与既有 API/CLI 契约不变。

## Impact

代码面：`src/siku/retrieve/`（`models.py` 的 chunk 领域模型、`notes_reader.py` 的
索引文本构造、`indexer.py` 的 embedding/分词接线与元数据写入、`service.py` 的索引
校验、`errors.py` 与 `api/messages.py` 的归一化错误）及对应测试。
基准面：`benchmarks/corpus/` 判别语料、`benchmarks/golden-set-v1.jsonl`、新通道基线
快照与 `benchmarks/README.md`。
运维面：升级后旧索引需执行一次 `siku index --rebuild`；桌面端已有重建入口，错误文案
给出同一指引。无存储 schema 变更、无新增依赖、无 UI 契约与 API 响应结构变更。

## Non-goals（不做清单）

- 不引入查询分解、查询改写或多查询融合：未在 siku 上取得收益证据，且会新增模型调用
  与延迟；复核信号 = 混合召回在多跳判别集出现失败案例且离线分解实验为正收益。
- 不做全文零分兜底过滤：siku 没有兜底召回轮，问题不存在。
- 不改切块策略、不新增父子块、不改 RRF/重排/top-k 参数。
- 不把索引文本持久化为新的 SQLite 列或表；不改变 `chunk_id` 派生算法与引用稳定性。
- 不改 `golden-set-v0.jsonl` 与既有基线快照；新 fixture 使用新版本文件。
- 不改 ADR；不扩展设置页重建告警（版本不一致由查询/增量同步的错误面提示）。
- 不在本次执行 git commit / push：按用户逐次授权纪律，改动留在工作树。

## 与项目路线的关系

ADR-0006 要求所有检索链路改动过 golden set 门禁；本件属于该门禁内的索引文本口径
修正，不新增产品能力，不占 ROADMAP 阶段排序。
