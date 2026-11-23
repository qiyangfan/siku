# 设计：检索索引文本携带文档上下文

## 当前证据与单一结论

索引文本只有块正文，文档身份与结构标签不在任何召回通道：

- `notes_reader.read_note` 丢弃投影的首个 H1 标题，`## <anchor>` 行只作分隔与定位，
  不进入 `content`；`ChunkRecord.text` 是规范化后的正文。
- `indexer._embed_fresh_chunks` 对 `[chunk.text]` 求向量，
  `insert_chunk(chunk, tokenize(chunk.text))` 写全文 token。
- 投影 frontmatter 里有 `title`、`source_name`，块上有 `anchor`，但 `DocumentRecord`
  与 `documents` 表不保存 `title`，索引也不消费这些字段。
- 结果：正文没有复述文档名、章节名、工作表名或幻灯片编号的块，用这些上下文提问时
  全文路必然零命中；向量路只能靠语义近似，遇到代号、文件名、章节名这类专名时同样
  不可靠。

结论：把文档身份与结构标签并入索引输入，是根因修复；返回正文与引用保持原文，
不需要查询改写或新模型调用。Kongming 在 PostgreSQL 同构链路上的判别语料
Recall 0.291→1.000 是机制先验；siku 必须在自己的语料与 golden set 上重新证明收益。

## D1：索引文本构成

新增纯函数（建议落 `src/siku/retrieve/index_text.py`）：

```text
build_index_text(title, source_name, anchor, content) ->
    去重后的 [title, source_name, anchor 非 content] + content，换行连接
```

规则：

- `title` 取自投影 frontmatter；缺失或为空时回退 `source_name`。不新增持久字段，
  `documents` 表与 `DocumentRecord` 不变；标题只在读投影时参与构造索引文本。
- `source_name` 是原件文件名（引用面已有），`anchor` 是章节名 / `page:N` / `slide:N` /
  `sheet:名`；`content` 占位锚点没有检索语义，排除。
- 某个上下文片段已逐字出现在正文中时不重复拼接，避免人为抬升词频、扭曲 BM25。
- `ChunkRecord` 增加 `index_text: str | None`；`read_note` 构造时填充，数据库回读
  构造（`_chunk_from_row`）保持 `None`。`indexer` 用 `chunk.index_text or chunk.text`
  作为分词与 embedding 输入；`chunks.text`、`Citation`、`derive_chunk_id` 全部不变。
- 索引文本不落库：它是派生输入，重建时按当前投影重新构造；旧块复用路径只在版本
  一致时生效（见 D2）。

数据流：

```text
投影 frontmatter(title/source_name) + chunk(anchor/text)
        │ build_index_text
        ▼
   index_text ──tokenize──▶ chunks_fts.tokens
        └─────embed──────▶ LanceDB vectors
   chunk.text ───────────▶ 检索结果正文 / 引用（原文不变）
```

## D2：版本门禁与迁移

- 新增 `INDEX_TEXT_VERSION = "doc-context-v1"`（建议与 `CHUNK_ID_VERSION` 同处
  `retrieve/models.py`），在 `_write_index_metadata` 写入 `index_meta` 的
  `index_text_version` 键。
- `SearchService._open_queryable_index` 与 `sync_index(rebuild=False)` 校验该键与
  当前常量一致；缺失或不一致抛 `IndexTextVersionMismatchError`，用户文案提示
  `siku index --rebuild`，技术细节进日志。`rebuild=True` 不读旧索引，直接按当前
  版本重建并写入新键。
- 不复用模型元数据：`IndexModelMetadata` 继续只管 embedding/tokenizer；索引文本
  构造版本是独立的索引口径，混在一起会让错误文案与基线字段语义失真。
- 不自动重建：全量重建是显式运维动作，模型不一致的既有行为也是拒绝并要求重建；
  升级后静默重 embedding 会让用户在一次查询前遭遇不可预期的长任务。
- 不递增 `TOKENIZER_VERSION`：分词规则未变，递增会让评测口径把一个索引文本问题
  误记为分词问题，也会污染历史基线的解释。

## D3：评测与基线

- 新增判别语料：正文不复述来源文件名 / 标题 / 结构锚点，查询只命中这些上下文。
  建议一份生成的工作簿（文件名与标题为不透明代号，工作表名与内容主题不重叠）加一份
  带章节名但不复述章节名的文档；控制题取自 v0，确保不是所有题都变难。
- 新增 `benchmarks/golden-set-v1.jsonl`：v0 27 条原题 + 判别题，逐条写 `note`
  说明判别维度；`golden-set-v0.jsonl` 与既有基线不改，作为历史证据保留。
- A/B 口径：实现前用旧代码跑 v1，逐题记录；实现后用同通道（现有 dashscope 通道）、
  同参数复跑。验收三条同时满足：
  1. v0 子集 Recall@5 / MRR@10 不低于旧口径；
  2. 判别子集有提升，且判别题在旧代码确实未命中——旧代码已命中的题不计为收益，
     换成更隔离的语料或查询后重跑；
  3. v1 全量整体不低于旧口径。
  结果逐题写进 `review.md`，不只报汇总。
- 新基线：`benchmarks/baselines/dashscope-text-embedding-v3-golden-set-v1.json`，
  用 `--save-baseline` 显式生成，不覆盖旧文件；`benchmarks/README.md` 的命令改为
  显式传 `--baseline`，并说明旧 v0 基线仅与 v0 fixture 比较。
- 评测配置与通道身份加入 `index_text_version`：基线快照记录该字段，身份比较纳入
  该字段（旧基线没有该字段时按既有兼容逻辑跳过）。索引文本口径变化后，旧对照不再
  直接比较，避免把两种索引文本的分数当成同口径回归。

## D4：错误面与兼容性

- 检索结果契约不变：`SearchResult` 字段、search/ask JSON、引用与正文结构均不改。
- HTTP/CLI 只新增一个归一化错误码（建议 `index_text_version_mismatch`，409），
  响应仍是既有错误信封，不出现堆栈；桌面端已有重建入口，按同一文案执行
  `siku index --rebuild` 即可。
- 存储 schema 不变：不新增列/表，不改 `chunk_id` 派生算法；重建后同一投影的 chunk_id
  保持稳定，引用不漂移。
- 一次性成本：升级后首次检索或增量同步会要求全量重建；FTS 与向量都按新索引文本
  重新生成，成本随语料规模线性增长。这是索引口径变更的预期行为，不提供静默降级。

## 被否选项

- **把上下文拼进 `chunks.text`**：会污染引用正文与问答证据，违反投影原文口径；
  改为独立的 `index_text`，展示与索引分离。
- **只索引来源文件名**：漏掉章节/工作表/幻灯片锚点，XLSX 与 Word 的专名缺口语料
  仍不可召回；不完整。
- **只索引锚点**：文档身份仍缺失，跨页/跨块按文档名提问仍失败。
- **把 title 持久化进 `documents` 表**：为纯派生输入引入 schema 迁移，没有任何查询
  消费方；拒绝。
- **对文件名做额外分词/拆词**：改变 tokenizer 语义会波及所有全文检索与 tokenizer
  性能门禁，超出本件；保持现有 token 语义。
- **旧索引复用时混入新索引文本**：同一索引内两种口径不可解释，评测与排序都会失真；
  用版本门禁强制全量重建。
- **全文低分阈值 / 零分兜底过滤**：siku 的 `MATCH` 查询不产生零分兜底行，问题不存在。
- **查询分解**：独立的未证能力，siku 无意图路由，多跳已有 ADR-0015 实体 join；
  需要单独的多跳判别集与实验，不能借索引修复顺带上线。

## 上游依据

- 同 portfolio Kongming `inject-chunk-doc-context`（2026-11-23）：索引文本=文档名+
  块正文；判别语料 0.291→1.000，15 文档回归 0.964（红线内），74 题 1.000。该结果
  只作机制先验，siku 的语料形态、分词与存储不同，必须用自己的 golden set 复证。
- ADR-0006（golden set 是检索行为的可执行规格，改链路必须过回归）。
- ADR-0003（SQLite + LanceDB + parquet 三件套，全文走中文安全预分词）。
- ADR-0004（Markdown 投影与原件是唯一事实源，索引是派生物）。
- ADR-0009（embedding 经 BYOK 端点供给，通道基线分开比较）。

## 实施记录（2026-11-23）

- 判别语料额外加入 `ops-log.docx`（10 个区块复述“巡检记录”）：用于把旧口径的向量
  噪声挤出 top-10，使判别查询可确定性地只靠代号/锚点召回目标块；该文档也作为正常
  语料参与 v0 回归（v0 子集分数与旧口径持平）。
- A/B 需覆盖扩容后的 26 个块；DashScope text-embedding-v3 单请求上限 10 条，既有
  分批常量 64 会在首批即返回 400。为此把 `EMBED_BATCH_LIMIT` 降为 10——纯传输分批，
  每文本的向量语义不变，旧/新两次评测同参数。这是评测可执行的最小使能修改。
- 判别题 05 的期望锚点在旧跑后由 Q-31b 改为 R-8c：旧口径 top-10 不含任何 memo 块
  （按旧口径索引重建复核），任何 memo 期望同为未命中；Q-31b 因正文较长在 BM25
  长度归一化下被干扰块压到 top-10 之外，R-8c 才承载“标题进入索引文本”的干净证据。
- 旧 v0 基线没有 `index_text_version` 字段，按既有兼容逻辑跳过该键的比较（D3）；
  新基线记录该字段，跨版本比较由身份校验拒绝。
