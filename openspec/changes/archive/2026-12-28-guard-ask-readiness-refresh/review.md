# 复查记录

## 范围与结论

范围口径：全仓源码与完整提交历史。审查基线为 `7c7ea17`，从首提交 `95b1dd5` 起共 166 个提交；同时纳入工作区全部未提交变更、当前 OpenSpec change 和新增测试。历史显示功能按摄取、检索、图谱、API、设置、资料库与同步等纵切面逐步扩展，后续由 `0c31935` 和 `d124fa1` 两轮大范围治理收敛。全量源码复核了 Python、UI、Rust 与 scripts，确认并修复以下问题；没有引入新的 GoF 模式。

## 已修复问题

1. **高：来源 ID 可带 glob 语法扩大删除范围。** `src/siku/api/models.py:401` 的 `LibraryRemoveRequest.source_id` 使用 `SOURCE_ID_PATTERN`；`src/siku/sync/removal.py:87` 在领域入口验证，`src/siku/vault_layout.py:31-43` 的文件定位拒绝非法 ID。`tests/test_sync_removal.py:544` 验证 `*` 返回 422 且原文件仍在。合法 8–64 位小写十六进制 ID 不变；OpenAPI snapshot 已更新，无数据迁移。回退会重新开放扩大删除范围的风险。
2. **高：待完成移除却没有暂存索引时，旧索引可能继续被写入，且重试原先也被守卫挡住。** `src/siku/sync/removal.py:45-67` 仅当重试来源编号与唯一待处理移除标记相同才允许继续。API 清理任务在持有写锁时做来源限定的检查，CLI 移除把同一来源编号传给统一守卫。其他写任务和不同来源的移除仍被拒绝。`tests/test_sync_removal.py` 覆盖普通写入阻止、错来源阻止和实际重试成功。
3. **高：Wiki 删除失败会被忽略并丢失重试依据。** `src/siku/sync/removal.py:70-76` 不再吞掉 `rmtree` 错误，让失败保留移除标记并返回错误。`tests/test_sync_removal.py:735` 验证清理失败向上抛出。
4. **高：不同 vault 写同一 data_dir 时可并发改同一批文件。** `src/siku/sync/locking.py:55-77` 按解析后的根目录排序并取得 vault/data_dir 锁，失败时逆序释放；HTTP、CLI、MCP 和后台任务共用。HTTP 恢复判断比较实际 data_dir 与应用管理目录，并覆盖来源登记入口。`tests/test_write_guard_alignment.py` 验证共享数据目录互斥和路径别名。
5. **高：异步任务在释放文件锁前就发布成功/失败状态。** `src/siku/api/library.py:229-260` 将执行结果先写入内部待发布状态，释放所有锁后才更新可见终态；任务描述用接收 `_Job` 的闭包替代弱类型参数元组，失败只走同一个收尾入口。`tests/test_api_sync.py:266` 在释放锁处暂停，确认新任务仍被拒绝。
6. **中：服务设置刷新会关闭仍被请求使用的检索 provider。** `src/siku/api/app.py:141` 的缓存条目增加请求租约；失效时停止给新请求发放旧服务，在途请求归还后才关闭。问答和搜索共用租约入口，测试覆盖失效期间旧请求与新请求各自持有服务。
7. **高：Wiki 换装可能让旧目录丢失，详情也可能从备份复活已移除条目。** `src/siku/wiki/render.py:110` 先把旧目录移到备份，再换入新目录；替换或索引发布失败会恢复旧目录。`src/siku/api/reading.py:318` 仅在主目录缺失时读取备份；主目录存在但条目不存在时，详情返回 404，和当前清单一致。`tests/test_wiki_render.py` 覆盖替换失败期间旧内容可读，以及旧备份不能复活已移除条目。
8. **中：Parquet 原子写入把整张表额外复制到内存。** `src/siku/graph/store.py:260` 改为同目录临时文件写入再 `os.replace`。`tests/test_graph_store.py:60` 验证写入失败保留旧文件并清理临时文件。
9. **中：UI 迟到响应覆盖新状态，图谱操作会互相占用同一个进行状态。** `ui/src/App.tsx:42`、`ui/src/use-ask-flow.ts:83` 用请求序号保护健康和 readiness；`ui/src/GraphView.tsx:147,165,190` 为搜索、展开、构建分别绑定操作状态。`ui/src/GraphView.test.tsx` 覆盖搜索、展开和构建交错执行，另有健康/readiness 迟到响应测试。
10. **中：桌面启动代次过期与当前代次没有旧进程都被当成同一结果。** `ui/src-tauri/src/main.rs:180` 用 `Result<Option<SidecarProcess>, ()>` 区分过期代次与当前代次无旧进程；启动清理对过期代次停止后续流程。Rust 单测 `previous_sidecar_cleanup_distinguishes_empty_from_stale_generation` 覆盖两种情况。
11. **中：多目录互斥把等待上限重复计算。** `src/siku/sync/locking.py` 的多锁入口和 API 任务管理器现在共用 `acquire_write_locks` 的单一截止时间；第二把锁只获得剩余时间。`tests/test_write_guard_alignment.py::test_multi_path_write_lock_uses_one_timeout_budget` 验证 1 秒总上限被分成 1 秒和 0.25 秒，而不是每把锁各等 1 秒。
12. **中：知识库更新后，旧提问建议会在新数据返回前继续显示。** `ui/src/use-ask-flow.ts` 将 `knowledgeEpoch` 纳入建议复位键；知识变化后立即清空旧建议并进入加载状态。`ui/src/use-ask-flow.test.tsx` 让第二次建议读取停住，验证旧内容先消失、随后新内容出现。
13. **低：三个构建脚本各自复制文件 SHA-256 实现。** `scripts/build_sidecar.py`、`scripts/pandoc_resources.py` 和 `scripts/generate_cask.py` 现在都转调 `src/siku/hashing.py:14` 的共享实现，保留原函数名作为薄封装。`tests/test_script_hashing.py` 验证三个入口结果一致。发布工作流以普通 `python3` 直接运行 Cask 脚本，所以脚本自行把仓库 `src` 加到导入路径；命令行行为不变。

## 结构判断

历史上各垂直功能连续落地，后经 `0c31935`（52 个文件）和 `d124fa1`（64 个文件）分别收敛跨模块重复与扩展点、写入口、类型。当前剩余问题主要是这些边界的交互条件，以及构建脚本未接入已有哈希函数；直接复用共享函数即可，未发现需要再建一层框架的证据。

检查了 GoF 23 种模式的适配点。Strategy 不适合当前任务执行：每类任务只有一个注入 runner，绑定参数的类型化闭包已足够；Factory 已用于供给装配，而本轮问题在服务租约生命周期，不在对象创建；Chain of Responsibility 不适合写守卫，因为锁和恢复检查是固定顺序，当前没有可独立扩展的多条规则链。没有强套模式。问题用类型化闭包、上下文租约、稳定锁序、备份恢复和独立请求序号解决。来源 ID 共同格式规则由同一正则片段生成；`_register_retrieval_routes` 不再接收未使用的服务工厂。

任务管理器的最小结构调整是绑定参数的 `Callable[[_Job], None]`，避免 runner 签名和 `tuple[object, ...]` 分开维护。目录写入保留现有布局和读取 API，仅增加短暂 `.previous` 备份；Parquet 只替换单文件写入点。锁超时按整次锁序列计算。合法 API 字段和成功响应形状不变。

## 未修改项与风险

- UI 重复检测报告现有 32 组重复片段，命令成功；报告位置都在既有测试夹具/样式等区域，本轮没有改动这些区域，也未发现新增修复代码造成的新重复。它们不属于本次已证实的运行缺陷，未扩大范围抽取公共组件。
- Wiki 目录与 `index.md` 是两个独立文件，文件系统没有可移植的非空目录原子替换；本方案恢复同步失败并缩小读取空窗，但不承诺跨多个文件的崩溃事务。旧备份在进程崩溃后可能暂留；只有主条目目录缺失时读取才回退到备份，主目录存在时详情不会返回备份中的旧条目。下一次写入会恢复或清理备份。
- 无数据库 schema 或响应字段迁移。请求的 `source_id` 收紧为项目既有的 8–64 位小写十六进制格式；发送非此格式编号的客户端需要改为使用资料库返回的来源编号。OpenAPI snapshot 已更新；回滚来源校验会重新开放危险 glob 输入。

## 验收记录

- Python：`uv run pytest --cov=siku --cov-report=term-missing` — 986 passed、2 deselected、91.31% coverage（89% 门槛通过）；`uv run pytest -m e2e` — 2 passed；`uv run mypy`、`uv run ruff check .`、`uv run ruff format --check .`、`uv run pylint src/siku` 通过。
- UI：`npm run test:cov` — 15 files、143 tests passed，行覆盖率 82.45%；`npm run lint`、`npm run format:check`、`npm run lint:css`、`npm run lint:arch`、`npm run lint:dead`、`npm run lint:dup`、`npm run build` 均通过。重复检测列出 32 组既有克隆；构建保留既有单包超过 500 kB 提示。`npm run size`：JS 262.19/265 kB、CSS 33.06/35 kB（brotli）；最终浏览器 E2E 和 axe 检查由全量门禁通过。
- Rust：`cargo fmt --manifest-path ui/src-tauri/Cargo.toml --check`、`cargo clippy --manifest-path ui/src-tauri/Cargo.toml --all-targets -- -D warnings -W clippy::pedantic`、`RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --manifest-path ui/src-tauri/Cargo.toml`、`cargo test --manifest-path ui/src-tauri/Cargo.toml`（13 passed）、`cargo deny --manifest-path ui/src-tauri/Cargo.toml check`、`cargo machete ui/src-tauri/Cargo.toml` 均通过；依赖审查仅报告重复依赖版本及 `field-offset 0.3.7` 已撤回的既有警告。
- 全量提交前门禁：最终运行 `uv run pre-commit run --all-files`，所有 hook 通过，含 secret 扫描、Python 类型/导入/依赖检查、OpenSpec、文档、UI、Rust、浏览器 E2E 与产物大小门禁。
- OpenSpec：`openspec validate --changes --strict` — 1 passed；`openspec validate --specs --strict` — 10 passed。
- 最后复核：`git diff --check` 无空白错误；未暂存、未提交、未推送。
