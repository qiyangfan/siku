# 实施与验收记录

## 范围与结论

按任务快照实施唯一在途 change `2026-12-17-refactor-index-artifact-transactions`。任务 1.1–4.1 均已完成并验证。首次全量验收发现 `ruff check .` 的导入排序问题，修正 `indexer.py` 导入后重跑全部门禁，结果全绿。

独立复核覆盖本 change 的实现与测试差异，未发现已证实的行为缺陷或范围外改动。索引构建和消减继续保留各自构建校验、错误上下文与恢复决策。

## 实现

- 新增 `src/siku/retrieve/index_artifacts.py`，集中正式/暂存路径、提交凭证匹配、暂存清理、成对替换和 SQLite 单侧替换。
- `indexer.py` 与 `service.py` 共用路径、凭证判断和发布操作；`indexer.py` 继续导出原路径入口。
- `reduction.py` 共用文件操作，但保留 `recover_pending_reduction` 的四个恢复分支；向量已切换、SQLite 未切换时只补 SQLite。
- 新增/补充聚焦测试，覆盖凭证缺失与不匹配、旧索引保留、SQLite/WAL/SHM 与向量暂存清理、向量先于 SQLite 替换、替换异常传播及消减中断恢复。

## 验证证据

- 聚焦测试：`tests/test_retrieve_service.py`、`tests/test_retrieve_sync.py`、`tests/test_sync_removal.py` 首轮 `77 passed`；包含新增工件测试的分组分别 `59 passed`、`30 passed`。
- 全量测试：`env -u DASHSCOPE_API_KEY -u NO_PROXY -u no_proxy uv run python -m pytest` → `953 passed, 2 deselected`。
- 格式：`uv run ruff format --check .` → `419 files already formatted`。
- OpenSpec（归档前）：`openspec validate --all --strict` → `11 passed, 0 failed`。
- Ruff lint：初次检查发现 `indexer.py` 中常量重导出造成的导入排序问题；移除非必要常量重导出并保留 `database_path`、`vectors_dir_path` 内部入口后，复验 `uv run ruff check .` → `All checks passed!`。
- 提交钩子复核：mypy 指出旧 `indexer` 路径入口需要显式 re-export；在 `index_artifacts.py` 声明导出面并显式重导出路径函数，聚焦测试 `25 passed`、`uv run mypy src tests` 对 150 个文件无问题、Ruff lint 通过。
- 最终格式检查：`uv run ruff format --check .` → `420 files already formatted`。
- 最终 OpenSpec（归档前）：`openspec validate --all --strict` → `11 passed, 0 failed`。
- 归档后 OpenSpec：`openspec validate --all --strict` → `10 passed, 0 failed`（10 个主规格；唯一 change 已归档）。

## Golden set

按真实 DashScope embedding 通道运行现有 `golden-set-v1.jsonl`，使用指定基线 `benchmarks/baselines/dashscope-text-embedding-v3-golden-set-v1.json`。修复导入排序后再次运行，结果一致：

- Recall@5：`0.9375`
- MRR@10：`0.8927083333333333`
- 对照结果：`passed: true`，`dropped_metrics: []`
- 命令未使用 `--save-baseline`，基线未更新。
- 基线文件在工作区无 diff。

## 负向验收

- 缺失或不匹配提交凭证在查询、增量同步和来源消减路径均拒绝继续；测试锁定既有异常类型/错误文本，并确认拒绝时旧 SQLite 与来源清单不被替换。
- 暂存清理覆盖 SQLite 主文件、`-wal`、`-shm` 和向量目录；成对替换顺序断言为先向量、后 SQLite，替换异常向调用方传播。
- 向量已切换而 SQLite 未切换时，保留暂存 SQLite 并仅执行 SQLite 单侧补齐；既有恢复测试通过。普通索引写入口保留可恢复的暂存对。

## 须知项与阻塞项

- 自行裁决：共享模块使用窄文件函数，而非事务类或业务回调；这是 D1–D4 已定边界的直接落实，不改变 schema、提交标记格式或用户可见错误。
- HANDOFF 中约 50 项依赖升级、Dependabot 告警与 `codeql-action` 成组升级属于 owner 裁决，本轮未实施。
- 本 change 已于 2026-12-18 归档至 `openspec/changes/archive/2026-12-17-refactor-index-artifact-transactions/`；无 spec delta，`openspec validate --all --strict` 通过。
