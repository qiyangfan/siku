# 提案：收敛检索索引成对工件操作

## Why

检索索引由 SQLite 与 LanceDB 两份派生工件组成，提交标记、暂存清理和发布顺序是共同的不变量；当前索引同步、查询校验、无模型来源消减分别维护这些规则，后续修复容易只覆盖其中一条路径。现在把机械操作收敛到一个检索领域模块，同时保留全量索引构建与来源消减各自不同的算法及恢复决策。

## What Changes

- 在检索领域建立共享索引工件操作：成对提交标记校验、暂存 SQLite/WAL/SHM 与向量目录清理、SQLite/LanceDB 成对替换。
- 让索引同步、查询前置校验、来源消减调用共享原语；来源消减的部分切换恢复仍由其现有恢复流程决定。
- 保留两种构建路径不同的记录数校验、元数据处理、模型调用策略、失败语义与错误文案。
- 增加或调整聚焦测试，锁定提交标记不匹配、旧索引保留、暂存清理、成对发布顺序及消减中断恢复语义。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无。对外索引、查询、移除行为不变；本 change 在 `.openspec.yaml` 声明 `skip_specs: true`。

## 现状证据

- `src/siku/retrieve/indexer.py` 定义临时工件清理、提交标记校验和成对替换。
- `src/siku/retrieve/service.py` 再次实现查询前的 SQLite/LanceDB 提交标记比较。
- `src/siku/retrieve/reduction.py` 再次实现提交标记校验、暂存对清理和成对替换；同时拥有不可合并进普通索引同步的无模型消减与中断恢复流程。
- 现有回归覆盖分布在 `tests/test_retrieve_sync.py`、`tests/test_retrieve_service.py` 与 `tests/test_sync_removal.py`，包括损坏标记、旧索引可用、模型无关消减和向量先切换后的恢复。

## 受影响决策

- ADR-0003：保持 SQLite 与 LanceDB 组成的自持嵌入式存储不变。
- ADR-0004：索引仍是从 Markdown 事实层产生的可重建派生物。
- ADR-0010：已确认移除继续使用现有暂存提交凭证与无模型恢复路径。
- ADR-0006 的检索排名、召回与 golden set 口径不变，不修改评测基线。

## Non-goals（不做清单）

- 不统一或重写全量索引构建、无模型来源消减和中断恢复的业务算法。
- 不改变 SQLite/LanceDB schema、提交标记格式、索引版本或 `source_hash` 语义。
- 不改变 API、CLI、错误码、用户可见文案、检索结果或任务状态。
- 不引入依赖，不建立通用事务框架、插件层或新的状态机。
- 不顺带重构资料库任务管理器、同步服务、WebUI、Tauri 壳或其他设计模式候选。
- 不调整检索参数或基线；不执行提交或推送。

## Impact

涉及 `src/siku/retrieve/indexer.py`、`src/siku/retrieve/service.py`、
`src/siku/retrieve/reduction.py`，可能新增一个职责明确的检索工件模块；同步更新三处相邻测试。无需迁移、外部 API 或依赖变更。验证以检索同步、查询校验和移除恢复相关测试为主；由于检索输入与排序算法不变，不要求重建 golden set 基线。
