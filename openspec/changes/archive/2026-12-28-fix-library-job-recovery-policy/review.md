# 复查记录

## 范围与结论

复核范围包括 `src/siku/api/library.py` 的任务声明与线程启动流程、所有 `JobSpec` 构造点、资料库任务回归测试和本 change 的全部 OpenSpec 文件。
`rg '_spawn\(|JobSpec\(' src tests` 确认 `_spawn` 只有 `_begin_job` 一个调用点，且现在传入完整 `JobSpec`。确认的问题已修复，没有发现遗留的同类判断或新增问题。

## 修复复核

- `JobSpec.recover_before_write` 默认是 `True`；入库、重建和扫描任务保持原来的通用写前恢复行为。
- `_spawn` 只读取 `spec.recover_before_write`，不再根据 `job.kind` 分支。
- 清理与移除任务各自声明 `False`；`_run_purge` 和 `_run_remove` 的任务体、重试与终态处理没有改动。
- 无 HTTP/CLI 契约、持久化格式、写锁范围或任务终态变化。

## 验收记录

- 新增用例在实现前按预期失败，提示 `JobSpec` 缺少 `recover_before_write`；实现后恢复策略用例通过。
- `uv run pytest tests/test_api_library.py tests/test_sync_removal.py tests/test_api_sync.py`：65 passed。
- `uv run pytest`：988 passed，2 deselected。
- `uv run ruff check .`、`uv run ruff format --check .`、`uv run mypy` 均通过。
- `uv run pre-commit run --all-files` 全部通过，包含 Pylint、import-linter、OpenSpec strict、前端与 Rust 门禁。
- `git diff --check` 通过；未提交、未推送。

## 结论

本次仅修复任务恢复策略的声明位置。保留了清理和移除现有语义；新增任务默认先执行通用恢复，只有显式设置 `recover_before_write=False` 才会跳过。无需数据或接口迁移。
