# 实施任务

每项 ≤ 2h；先写失败测试，再实现。检索链路改动必须过 ADR-0006 的 golden set 门禁。

## 1. 索引文本构造

- [x] 1.1 失败测试先行：`build_index_text` 表驱动——标题/来源名/锚点拼接、正文已含
  上下文时不重复、缺失标题回退来源名、`content` 占位锚点忽略、正文逐字不变；实现
  纯函数与 `ChunkRecord.index_text`（默认 `None`，数据库回读旧块时为 `None`）。
- [x] 1.2 失败测试先行：`read_note` 为每个块产出索引文本（标题 + 来源名 + 锚点 +
  正文），`text`/`citation` 逐字不变；`indexer` 用索引文本做分词与 embedding，全文
  可命中标题/锚点，回读 `chunks.text` 仍是投影原文。实现接线。

## 2. 版本门禁与错误面

- [x] 2.1 失败测试先行：旧索引缺少或不匹配 `index_text_version` 时，检索与非重建的
  增量同步拒绝并给重建指引；显式全量重建成功并写入当前版本。实现版本常量、元数据
  写入与校验、`IndexTextVersionMismatchError`。
- [x] 2.2 失败测试先行：HTTP/CLI 归一化错误映射返回可读中文与 409/错误码，不含
  堆栈；桌面错误面沿用既有重建指引。实现 `api/messages.py` 映射与文案。

## 3. 评测与基线

- [x] 3.1 新增判别语料：正文不复述来源文件名/标题/结构锚点，查询只命中这些上下文；
  新增 `benchmarks/golden-set-v1.jsonl`（v0 原题 + 判别题 + 控制题），逐条写明判别
  维度；fixture 校验测试通过，v0 文件与既有基线不动。
- [x] 3.2 实现前用旧代码跑 v1，逐题记录旧口径；实现后同通道、同参数复跑。验收：
  v0 子集 Recall@5/MRR@10 不低于旧口径；判别子集提升；v1 全量整体不低于旧口径。
  若判别题在旧代码已命中，换更隔离的语料或查询后重跑，不把非判别题计为收益。
- [x] 3.3 评测报告 config 记录 `index_text_version`，基线身份比较纳入该字段，测试
  不同索引文本版本的基线拒绝直接比较；生成新通道基线快照（显式路径、不覆盖旧
  基线），更新 `benchmarks/README.md` 的重跑命令与基线说明。

## 4. 验证与回写

- [x] 4.1 全量 `uv run pytest`、`uv run ruff check .`、`uv run ruff format --check .`、
  `openspec validate --changes --strict`；确认 `SearchResult`、search/ask JSON 与
  既有 API 契约字段不变。
- [x] 4.2 README 与 `benchmarks/README.md` 回写：索引文本含文档上下文、升级后需
  一次全量重建、v1 基线路径与命令；归档时同步主规格并完成独立评审记录。
