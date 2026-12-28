# Proposal

## Why

`JobSpec` 已统一资料库任务的启动描述，但写前恢复行为仍由 `_spawn` 按任务种类判断。将该策略放进任务声明，可以避免后续增加特殊任务时继续修改共享启动流程，同时保持现有任务行为。

## What Changes

- 为 `JobSpec` 增加默认开启的 `recover_before_write` 策略。
- 由共享启动流程读取该策略；清理和单来源移除任务明确关闭通用恢复，保留它们各自的收尾与重试逻辑。
- 增加覆盖默认策略、任务配置和共享执行行为的回归测试。

## Non-goals

- 不改变 HTTP/CLI 契约、任务结果、恢复顺序、锁生命周期或清理/移除语义。
- 不合并清理与单来源移除的任务体，不引入策略注册表、状态机或其他设计模式。
- 不调整资料库任务以外的代码。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。此变更只调整内部策略的声明位置，不改变对外行为；按项目规范设置 `skip_specs: true`。

## Impact

涉及 `src/siku/api/library.py` 和资料库任务测试。依赖、数据格式、外部 API 均不变。设计边界遵循 ADR-0010 中移除与清理必须完成各自恢复收尾的约束。
