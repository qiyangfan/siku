# 设计

## 背景

`field-offset` 是 GTK 的 Linux 传递依赖。锁文件中的 0.3.7 属于 GTK 要求的 `0.3` 范围，但已被 yanked；0.3.8 仍属于同一兼容范围。三条不再维护的 crate 则由 `tauri-plugin-single-instance 2.5.5` 带入，该插件当前使用 zbus 5.9 以上版本。

Tauri 上游 PR #3759 正在把单实例插件迁移到 zbus 6.2.1，但 PR 仍待审查。本仓库的安全门禁要求 zbus 至少为 5.19.1：zbus 5.19.1 包含 RUSTSEC-2026-0724 的回移修复，而 zbus 6.9.0 之前的版本仍受该公告影响。已发布的 Tauri 3 alpha 也不适用：它要求 Tauri 3，且仍依赖 zbus 5.9。

## 目标与非目标

**目标：**

- 将锁文件中被 yanked 的 `field-offset` 升到兼容的 0.3.8。
- 保持剩余三条 zbus 告警可见，并记录安全的后续处理条件。

**非目标：**

- 不在仓库内移植或分叉单实例插件。
- 不改变 Tauri 运行时行为、插件回调或桌面端主版本。

## 决策

- 只用 `cargo update -p field-offset --precise 0.3.8` 更新 `ui/src-tauri/Cargo.lock`。不刷新其他依赖，也不改 GTK 已有的依赖范围。
- 在 ROADMAP 记录触发条件：Tauri 发布使用 zbus 6.9.0 或以上版本的稳定版 Tauri v2 single-instance 插件后，再升级插件并复核三条告警。
- 不采用仍待审查的 PR。该 PR 锁定 zbus 6.2.1，会重新引入 RUSTSEC-2026-0724；同时它还改动 Linux D-Bus 异步运行时和回调行为。也不采用 Tauri 3 alpha，不新增 advisory ignore。

## 风险与取舍

- 当前开发机是 macOS，未安装 Linux target，因此本机无法编译 GTK 的 Linux 依赖路径。用 Linux 目标依赖树确认 `field-offset 0.3.8` 已进入锁定闭包，并用本机 Tauri 编译检查、锁文件校验和 `cargo audit` 验证其余范围；Linux CI 仍是该平台的最终编译验证。
- 三条 unmaintained 告警会保留到上游提供符合安全版本线的稳定插件。告警继续显示，路线图记录后续触发条件，避免引入未审查代码。
- 回滚只需还原单个锁文件版本并删除路线图触发行；不涉及数据或运行时迁移。
