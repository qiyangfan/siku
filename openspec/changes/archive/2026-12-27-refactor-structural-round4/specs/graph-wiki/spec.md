# 图谱与 wiki 能力增量：空语料的两面行为

## ADDED Requirements

### Requirement: 图谱构建空语料的两面行为

图谱构建在空语料（零检索块）时 SHALL 在两个入口面保持各自的既定行为，且该分叉
SHALL 显式文档化而非隐性漂移：

- CLI 面（`siku graph`）：空语料时 SHALL 顺带生成空 wiki 总目（零社区、零 LLM
  调用，缺 key 也可完成），使「先建图谱再看空 wiki」链路在终端一步可达；
- HTTP 面（`POST /api/graph`）：SHALL 只构建图谱并在响应中返回 `empty_corpus`
  字段，SHALL NOT 产生 wiki 副作用——WebUI 的「先图谱后 wiki」两段式引导依赖
  该字段由客户端决策下一步。

#### Scenario: CLI 空语料顺带生成空总目

- **GIVEN** vault 中没有可抽取的检索块
- **WHEN** 用户执行 `siku graph`
- **THEN** 系统产出零节点空图谱并顺带生成空 wiki 总目，成功退出

#### Scenario: HTTP 空语料只返回字段不产生副作用

- **GIVEN** vault 中没有可抽取的检索块
- **WHEN** 客户端调用 `POST /api/graph`
- **THEN** 响应携带 `empty_corpus=true`，图谱产物落盘，wiki 目录不被触碰
