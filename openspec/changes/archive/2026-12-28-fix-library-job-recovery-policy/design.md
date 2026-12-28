# Design

## Context

见 `proposal.md`。`JobSpec` 已承载任务种类、runner、阶段和进度；`_spawn` 仍以任务种类决定是否调用 `_recover_before_write`。
ADR-0010 及 `library-sync`、`http-api` 主规格要求已确认移除可重试，且全量清理须完成 `user_removed` 收尾。

## Goals / Non-Goals

**Goals:**

- 让写前恢复策略随任务声明传入共享线程启动流程。
- 保持普通任务先执行通用恢复，清理和移除任务按原有路径继续。

**Non-Goals:**

- 不改变任何任务的外部可见行为或任务种类模型。
- 不抽象任务体、终态收尾或恢复实现。

## Decisions

- 在 `JobSpec` 增加 `recover_before_write: bool = True`，由 `_begin_job` 将完整 spec 交给 `_spawn`；线程 wrapper 读取
  `spec.recover_before_write`，然后调用 `spec.runner(job)`。
- `start_purge` 与 `start_remove` 显式设为 `False`。这两类任务本身负责完成待移除收尾；继续在共享入口按 `kind` 判断会保留原来的扩展缝隙。
- 普通任务不设置该字段，沿用默认值。没有必要引入策略对象或注册表，因为当前只有一个布尔策略，且变化只在任务声明处。

## Risks / Trade-offs

- [若清理或移除误设为 `True`，通用检查可能在任务体重试前拒绝任务] → 回归测试断言这两类 spec 明确关闭该检查，并保留现有清理/移除测试。
- [若普通任务误设为 `False`，可能跳过中断恢复] → 默认值保持 `True`，测试覆盖默认值和 wrapper 执行。

## Migration Plan

无需数据或接口迁移。先添加失败的回归测试，再改 `JobSpec`、`_begin_job`、`_spawn` 与两个特例入口；通过资料库任务回归测试后结束。回滚时恢复原 `_spawn` 的按 kind 检查即可。
