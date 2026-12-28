# Spec Delta

## ADDED Requirements

### Requirement: 正在使用的搜索服务不会被缓存刷新关闭

搜索或问答请求正在使用缓存中的服务时，设置更新或缓存清理 SHALL NOT 关闭该请求正在使用的 provider。服务退出使用后，若已被标记为过期，SHALL 被关闭并从缓存移除。

#### Scenario: 设置更新与搜索并发

- **GIVEN** 搜索请求已取得一个缓存服务并正在使用其 provider
- **WHEN** 设置保存使该服务失效
- **THEN** 当前请求可正常完成，服务在请求释放后关闭，后续请求取得新服务

#### Scenario: 闲置服务被设置更新

- **GIVEN** 缓存服务没有正在进行的请求
- **WHEN** 设置保存使该服务失效
- **THEN** 服务立即关闭并从缓存移除
