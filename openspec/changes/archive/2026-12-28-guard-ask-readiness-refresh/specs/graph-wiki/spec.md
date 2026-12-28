# Spec Delta

## ADDED Requirements

### Requirement: Wiki 条目替换期间保留旧版本可读

Wiki 条目目录更新 SHALL 以可恢复方式替换旧版本。新版本完全就位前，旧版本 SHALL 保持可读；若新版本替换失败，旧版本 SHALL 恢复为有效版本。

#### Scenario: 新目录替换失败

- **GIVEN** 旧 wiki 条目目录存在且新版本已写入暂存目录
- **WHEN** 新目录无法替换旧目录
- **THEN** 旧目录保持完整可读，构建报告失败

#### Scenario: 新目录替换成功

- **GIVEN** 新 wiki 条目目录已完整写入暂存目录
- **WHEN** 新目录接替旧目录
- **THEN** 读取者看到旧版或新版完整目录，不会看到缺失的条目目录

#### Scenario: 当前目录缺少旧版条目

- **GIVEN** 当前条目目录存在，但其中没有社区 A，旧备份目录仍有社区 A
- **WHEN** 读取者请求社区 A 的详情
- **THEN** 读取返回条目不存在，且不得从旧备份返回已移除内容

### Requirement: 图谱 Parquet 写入不复制整表到内存

图谱构建 SHALL 将 Parquet 表写入与目标文件同一文件系统中的暂存文件，再原子替换目标文件；写入 SHALL NOT 先将完整 Parquet 文件复制到内存缓冲区。

#### Scenario: Parquet 写入与替换成功

- **GIVEN** 图谱表已生成
- **WHEN** 表写入目标 Parquet 文件
- **THEN** 实现先写同目录暂存文件再原子替换目标，且不创建整文件大小的内存副本

#### Scenario: Parquet 暂存写入失败

- **GIVEN** 目标 Parquet 文件已有有效版本
- **WHEN** 暂存文件写入失败
- **THEN** 目标文件保持原样，失败的暂存文件被清理
