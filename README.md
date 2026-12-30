# 微信控制中心

**项目暂停维护。** 这是截至 2026-12-30 的私有源码存档。原账号曾收到微信安全验证，原因未确认。现有服务已停止。仓库不配置自动运行、部署流水线或定时任务。

## 项目结构

| 目录 | 内容 |
| --- | --- |
| group-monitor | Windows 监听程序、桌面控制脚本、事件过滤与重试模拟测试 |
| wechat-control-center | FastAPI 管理端、SQLite、节点通信和异步通知队列 |
| wechat-control-center/static | 电脑和手机共用的 Web 界面 |
| wechat-control-center/deploy | Linux 运行节点、依赖及 Docker 配置说明 |

管理中心接收节点上报的状态和统计，通过节点主动发起的 HTTPS 请求下发操作。微信会话保留在各节点。文件传输助手通知记录区分微信接受和手机实际送达。Windows 监听代码和部署副本在本次归档时一致。

## 验证范围

- Windows 已验证多群消息接收、真实拼手气红包领取、本人金额核对、桌面启停及网页控制。
- 发生过 HTTP 502。已加入状态复查及有限重试，异常分支以模拟测试为主。
- Linux Docker 已验证登录、节点上下线、远程控制和文件传输助手通知。测试消息在手机端收到，但出现过延迟。未验证 Linux 真实红包领取和多账号长期同时在线。
- 实测发生在归档前。脱敏后的版本只运行离线测试，未重新连接微信。

## 离线检查

在仓库根目录使用 Python 3.14。以下检查不需要登录、密钥或联网。

    cd group-monitor
    python test_mock.py
    python test_retry.py
    cd ../wechat-control-center
    python test_notice.py

check.py 和 check_fleet.py 是针对运行中服务的交互验收脚本，不属于离线检查。不要对真实账号自动执行。

## 存档边界

不含微信凭据、账号数据库、聊天内容、个人通知记录、访问证书、浏览器截图、真实节点配置、运行日志、安装包或 Docker 数据卷。历史数据和登录资料只保留在原设备上。请勿提交运行数据。

归档副本将 Windows 监听地址默认限制在本机，WC_HOST、WC_NETWORK 和 WC_TOKEN 替代原设备参数，其中 WC_TOKEN 是令牌文件路径。Docker 构建改为读取锁定的依赖清单，不附带二进制依赖缓存。参见 [部署记录](wechat-control-center/deploy/README.md)。

## 外部依赖

微信客户端由 [AgentWechat v4.18.0](https://github.com/thisnick/agent-wechat/tree/v4.18.0) 提供，不包含上游仓库。参考配置的许可见 deploy/AgentWechat-LICENSE.txt。界面图标依赖 Lucide，许可见 deploy/lucide-LICENSE.txt。
