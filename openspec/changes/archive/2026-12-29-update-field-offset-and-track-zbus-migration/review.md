# 复核记录

## 范围口径

复核本 change 的全部内容：`ui/src-tauri/Cargo.lock`、`docs/ROADMAP.md`、OpenSpec 提案/设计/任务文件；没有检查范围外代码。

## 结论

未发现新的依赖、安全或行为问题。锁文件只将 GTK Linux 依赖闭包中的 `field-offset` 从 0.3.7 升至兼容的 0.3.8。三条 zbus 维护状态告警仍由当前稳定版 Tauri v2 single-instance 插件引入；上游没有可安全采用的稳定修复版。未新增 advisory ignore。

## 证据与验证

- `git diff` 显示 `ui/src-tauri/Cargo.lock` 只改了 `field-offset` 的版本和校验和，没有刷新其他依赖。
- `cargo tree --locked --target x86_64-unknown-linux-gnu --manifest-path ui/src-tauri/Cargo.toml -i field-offset` 显示锁定的 `field-offset 0.3.8` 仍由 GTK 0.19.0 引入。
- `cargo audit --file ui/src-tauri/Cargo.lock --ignore RUSTSEC-2026-0724` 扫描 439 个 crate 后仅报告三条允许的 unmaintained 告警：RUSTSEC-2026-0370（zvariant 5.15.1）、RUSTSEC-2026-0371（zbus_names 4.3.5）、RUSTSEC-2026-0372（zvariant_derive 5.15.1）；field-offset 的 yanked 告警已消失。三条 advisory 均无修复版本。
- 安全 workflow 的 zbus 版本门禁通过，锁定版本为 5.19.1；`cargo metadata --locked --manifest-path ui/src-tauri/Cargo.toml --format-version 1 --no-deps` 通过。
- 本机 macOS `cargo check --locked --manifest-path ui/src-tauri/Cargo.toml` 通过（3.04 秒）。本机没有 Linux Rust target，故未本地编译 GTK Linux 路径。
- `git diff --check` 与 `openspec validate --changes --strict` 通过。未运行测试套件：改动仅为传递依赖锁定版本与维护记录，没有程序逻辑变化。

## 取舍与后续

Tauri single-instance 上游 PR #3759 仍待审查，并锁定受 RUSTSEC-2026-0724 影响的 zbus 6.2.1；未采用该 PR 或 Tauri 3 alpha。ROADMAP 已记录后续条件：Tauri 发布使用 zbus 6.9.0 或以上版本的稳定版 v2 single-instance 插件后，升级并复核三条告警，再移除已不需要的 RUSTSEC-2026-0724 ignore。无 spec delta，未修改 ADR。
