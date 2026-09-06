# 分布式系统核心架构设计规范

## 1. 架构总览
本系统采用云原生微服务架构，核心目标是保障高并发、低延迟与高可用性（99.99% SLA）。
整体拓扑由以下四个核心分层组成：
- **接入层 (API Gateway)**：基于 Envoy 实现路由转发、TLS 终结、JWT 鉴权与全局限流。
- **业务服务层 (Business Services)**：无状态容器化微服务，通过 gRPC 进行高性能内网通信。
- **分布式缓存层 (Distributed Cache)**：Redis Cluster 架构，采用一致性哈希分布节点。
- **持久存储层 (Database Layer)**：主从复制 + 分库分表的关系型数据库与分布式对象存储。

## 2. 缓存一致性保障策略
在面对高并发写请求时，系统统一遵循 **Cache-Aside（旁路缓存）模式**：
- **读取数据**：先查询 Redis，若命中则立即返回；若未命中，则回源查询数据库，并将结果回写至 Redis，设置合理的过期时间（TTL）。
- **更新数据**：先更新数据库事务，提交成功后，**删除缓存（Invalidate Cache）**，严禁在更新数据库前删除缓存或直接更新缓存。
- **并发双写防脏读**：引入延迟双删（Delayed Double-Delete）机制或基于 Canal 监听 MySQL Binlog 异步清理 Redis 缓存。

## 3. 分布式共识与协调机制
系统元数据与配置中心（如 Service Registry）采用 **Raft 共识算法**：
- **Leader 选举**：节点初始为 Follower 状态，当超时未收到 Leader 心跳时转换为 Candidate 发起投票。获得多数派（Quorum, N/2 + 1）选票的节点晋升为 Leader。
- **日志复制**：客户端请求全部由 Leader 接收，Leader 将变更写入本地 WAL 日志并向所有 Follower 并行广播 AppendEntries 请求。当日志被多数节点持久化后，Leader 提交日志并向客户端返回成功。

## 4. 容错与熔断降级规范
为防止分布式服务雪崩效应（Cascading Failures），必须实施断路器模式（Circuit Breaker）：
- **Closed 状态**：正常通行。
- **Open 状态**：在滑动时间窗口内，当错误率超过 50% 且请求数达到阈值时，断路器自动跳闸（Open），所有后续请求直接被快速拒绝并触发本地降级逻辑（Fallback）。
- **Half-Open 状态**：熔断经过冷却时间（如 15 秒）后，断路器允许少量测试探测流量通过。若探测请求成功率达到 100%，则自动恢复为 Closed 状态；否则重置冷却计时并维持 Open 状态。
