# 提案

## 原因

`cargo audit` 当前报告四条 Rust 依赖告警：锁定的 `field-offset 0.3.7` 已被 crates.io 标记为 yanked；`zbus_names`、`zvariant`、`zvariant_derive` 三个 crate 已不再维护，上游没有可用的修复版本。`field-offset 0.3.8` 仍满足 GTK 对 `0.3` 系列的依赖范围，可以单独升级。

另外三条告警来自 Tauri v2 的 `tauri-plugin-single-instance 2.5.5`。上游 zbus 6 迁移 PR 仍待审查，当前锁到 zbus 6.2.1，低于本仓库要求的 6.9.0 安全版本线。直接采用会重新引入 RUSTSEC-2026-0724 对应的 DoS 风险。

## 变更内容

- 仅将 `ui/src-tauri/Cargo.lock` 中的 `field-offset` 更新到未被 yanked 的 0.3.8。
- 在路线图记录后续触发条件：Tauri 发布使用 zbus 6.9.0 或以上版本的稳定版 v2 single-instance 插件后，再处理三条 zbus 维护状态告警。
- 保留现有安全检查，不增加 advisory ignore。

## 非目标

- 不采用仍待审查的 Tauri 上游 PR，也不维护插件本地分支。
- 不升级到 Tauri 3，不替换单实例插件。
- 不忽略 RUSTSEC-2026-0370、RUSTSEC-2026-0371、RUSTSEC-2026-0372 或 RUSTSEC-2026-0724。
- 不改变桌面端行为或其他依赖版本。

## 能力规格

无新增或修改的用户行为能力。本次只维护依赖和记录后续升级条件，因此在 `.openspec.yaml` 中声明 `skip_specs: true`。

## 影响范围

- `ui/src-tauri/Cargo.lock`：只改一个传递依赖的补丁版本和校验和。
- `docs/ROADMAP.md`：增加依赖迁移触发条件。
- `docs/HANDOFF.md`：本地交接记录本次结果和未解决的上游告警；该文件被忽略，不入库。
- 相关决策：ADR-0002（Tauri 桌面壳边界与发布阶段）。
