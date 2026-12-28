# Tasks

## 1. 修复可直接升级的告警并记录上游阻塞

- [x] 1.1 将 `ui/src-tauri/Cargo.lock` 中 `field-offset` 从 0.3.7 更新到 0.3.8；运行 `cargo audit`，确认 yanked 告警消失且 zbus 三条告警仍可见。
- [x] 1.2 在 `docs/ROADMAP.md` 增加触发条件：Tauri 发布使用 zbus 6.9.0 或以上的稳定版 single-instance 插件后再迁移；核对不新增 advisory ignore。

## 2. 验证依赖闭包与桌面兼容

- [x] 2.1 运行仓库的 Rust 安全与依赖检查，确认锁文件通过且只剩已记录的三条上游 unmaintained 告警。
- [x] 2.2 运行本机可用的 Tauri Rust 编译检查与锁文件验证，并检查 `git diff --check`；记录 Linux GTK 目标若未能在本机编译的限制。
