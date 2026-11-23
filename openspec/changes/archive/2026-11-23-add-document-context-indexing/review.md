# 评审记录：2026-11-23-add-document-context-indexing

> 状态：已实现、验证并归档（2026-11-23）。以下证据均为本机实跑；测试统一使用
> `env -u DASHSCOPE_API_KEY -u NO_PROXY -u no_proxy`（NO_PROXY 的 `[::1]` 会让
> httpx 假红）。

## 实现要点

- 索引文本 = 去重后的 [标题（缺失回退来源名）、来源文件名、结构锚点（`content`
  占位除外，正文已逐字含则跳过）] + 换行 + 块正文；仅用于 FTS 分词与 embedding。
  `chunks.text`、`Citation`、`chunk_id` 与返回正文不变。
- `INDEX_TEXT_VERSION = "doc-context-v1"` 写入 `index_meta`；查询与非重建的增量
  同步在校验不一致时抛 `IndexTextVersionMismatchError`，映射为 HTTP 409 /
  `index_text_version_mismatch`，文案给出 `siku index --rebuild`。
- 评测 config 增加 `index_text_version`；基线身份比较纳入该字段。
- 新语料：`qx7r-k3.xlsx`（工作表 H4/W9）、`memo-9k.docx`（标题 MX-77、章节
  Q-31b/R-8c）、`ops-log.docx`（10 个区块复述“巡检记录”的干扰文档）；正文均不复述
  对应代号。
- fixture：`benchmarks/golden-set-v1.jsonl` = v0 27 题原样 + 5 条 `doc-context-*`
  判别题；v0 文件与既有基线未改动。

## A/B 证据（通道 dashscope text-embedding-v3，RRF-only）

同通道、同参数（top_k=10 / candidate_k=50 / rrf_k=60）；旧跑为实现前代码 + 旧索引
（无 `index_text_version`），新跑为实现后全量重建（`doc-context-v1`）。

| 子集 | Recall@5 旧→新 | MRR@10 旧→新 |
| --- | --- | --- |
| v0 27 题 | 0.9630 → 0.9630 | 0.9333 → 0.9333 |
| 判别 5 题 | 0.0000 → 0.8000 | 0.0000 → 0.6733 |
| v1 全量 32 题 | 0.8125 → 0.9375 | 0.7875 → 0.8927 |

判别题逐题（旧 `first_rank` → 新 `first_rank`）：

| id | 查询 | 期望 | 旧 | 新 | 备注 |
| --- | --- | --- | --- | --- | --- |
| doc-context-01 | qx7r-k3 巡检记录 | qx7r-k3.xlsx 任意块 | 未命中 | 1 | 命中 W9/H4 |
| doc-context-02 | H4 巡检记录 | sheet:H4 | 未命中 | 6 | 部分：Recall@5=0，MRR=0.167 |
| doc-context-03 | memo-9k 巡检记录 | memo-9k.docx 任意块 | 未命中 | 1 | 命中 content/R-8c/Q-31b |
| doc-context-04 | Q-31b 巡检记录 | Q-31b | 未命中 | 1 | — |
| doc-context-05 | MX-77 巡检记录 | R-8c | 未命中 | 5 | 标题只在 content 块与索引文本出现 |

- 隔离过程：初版判别查询在 15 块语料上被向量臂噪声污染（旧口径 3/5 命中）；按任务
  3.2 的换语料规则加入 `ops-log.docx` 干扰文档后重跑旧口径，5/5 未命中。
- doc-context-05 期望锚点在旧跑后由 Q-31b 调整为 R-8c：旧口径 top-10 不含任何
  memo 块（按旧口径索引重建复核），任何 memo 期望同为未命中；Q-31b 因正文较长在
  BM25 长度归一化下排到 top-10 之外，R-8c 才承载“标题进入索引文本”的干净证据。
- 回归门禁：以 `benchmarks/baselines/dashscope-text-embedding-v3-golden-set-v1.json`
  复跑，输出「回归门禁: 通过（不低于基线）」。
- 新基线快照：`benchmarks/baselines/dashscope-text-embedding-v3-golden-set-v1.json`
  （32 题、`index_text_version=doc-context-v1`、Recall@5=0.9375 / MRR@10=0.8927）；
  旧 `benchmarks/baselines/dashscope-text-embedding-v3.json` 未改动。

## 版本门禁与错误面（实跑）

- 旧索引上 `siku search`：exit 1，输出「已建索引的索引文本口径与当前版本不一致：
  请执行 siku index --rebuild 全量重建索引后再检索。」旧索引保持 26 块未被破坏。
- 旧索引上非重建 `siku index`：exit 1，同一指引；显式 `--rebuild` 成功并写入
  `index_meta.index_text_version=doc-context-v1`。
- HTTP：`tests/test_api.py` 断言映射为 409 / `index_text_version_mismatch`；
  `tests/test_retrieve_service.py` 断言查询拒绝；`tests/test_retrieve_sync.py`
  断言增量拒绝与重建成功。

## 评审门禁

- `uv run pytest`：**942 passed, 2 deselected**（exit 0）。
- `uv run ruff check .`：All checks passed。
- `uv run ruff format --check .`：414 files already formatted。
- `openspec validate --changes --strict`：3 passed, 0 failed。
- 契约：`SearchResult`、search/ask JSON 与既有 API 契约字段未改动；OpenAPI 快照
  测试随全量通过。
- 增容后 A/B 暴露 DashScope 单请求 10 条上限，`EMBED_BATCH_LIMIT` 64→10（纯传输
  分批，旧/新评测同参数），已记入 design.md「实施记录」。

## 独立评审记录（2026-11-23）

- 方式：独立代理只读审查未提交 diff 与新增文件，对照 proposal/design/spec 逐条核对。
- 结论：无 blocker、无代码路径 major。已处理：补齐本文件与 tasks 证据；把
  `EMBED_BATCH_LIMIT` 使能修改写入 design.md。
- 保留的 minor（均为设计取舍）：
  - 旧 v0 基线没有 `index_text_version` 时按既有兼容逻辑跳过该键比较（design D3 明示）；
    新基线记录该字段，跨版本比较会被身份校验拒绝。
  - 去重按“逐字子串”判定：`page:1` 会被正文中的 `page:10` 视为已出现；标题与来源名
    互为前缀时两者都保留——与 D1“逐字出现才去重”的口径一致。
  - doc-context-05 使用 R-8c 锚点而非任意块：任意块会被 content 块（正文含 MX-77）
    在旧口径命中，破坏判别性。

## 归档前清单

- [x] 判别语料与 golden-set v1 逐条有判别理由
- [x] A/B 逐题证据写入本文件
- [x] 新基线快照生成且未覆盖旧基线
- [x] 独立评审完成
- [x] 主规格 `retrieval` 按 delta 同步
