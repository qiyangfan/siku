# Tasks

## 1. 行为特征测试

- [x] 1.1 补齐查询、增量索引与来源消减遇到缺失/不匹配提交标记时的测试，锁定异常类型、原错误文案和旧索引保留语义；先运行 `tests/test_retrieve_service.py`、`tests/test_retrieve_sync.py`、`tests/test_sync_removal.py` 中相关用例。（≤2h）
- [x] 1.2 补齐暂存 SQLite/WAL/SHM 与向量目录清理、成对发布顺序的测试，并保留向量已切换后的消减恢复用例；验证发布顺序和可恢复暂存对行为。（≤2h）

## 2. 共享索引工件原语

- [x] 2.1 新增 `retrieve/index_artifacts.py`，集中正式/暂存路径和提交凭证匹配逻辑；由调用方保留既有错误文案，验证匹配、不匹配及缺失工件场景。（≤2h）
- [x] 2.2 在新模块集中 SQLite 伴生文件/向量目录清理、成对发布及 SQLite 单侧替换操作；用临时目录测试伴生文件清理、替换先后和异常传播。（≤2h）

## 3. 逐路径接入

- [x] 3.1 让 `indexer.py` 与 `service.py` 使用共享路径、提交校验、临时清理和成对发布原语；运行索引同步及查询校验相关测试，确认现有 `indexer` 路径导入仍可用。（≤2h）
- [x] 3.2 让 `reduction.py` 使用共享校验、清理和发布原语，同时保留专属计数校验及 `recover_pending_reduction` 分支；运行 `tests/test_sync_removal.py`，确认向量单侧切换仍可向前恢复且无需模型。（≤2h）

## 4. 集成验收

- [x] 4.1 运行三个相关测试文件及全量 `uv run pytest`、`uv run ruff check .`、`uv run ruff format --check .`；按 ADR-0006 运行现有 golden set 评测，不更新基线，并确认 HTTP/CLI 错误口径与索引行为无漂移。（≤2h）

## Workflow follow-up

- [x] 按 `docs/ROADMAP.md` 排序，在两项在途质量门禁 change 收尾归档后再开始本 change 的 apply。
- [x] 完成独立代码复核和项目门禁后归档本 change；因 `skip_specs: true`，不新增或同步行为规格。
