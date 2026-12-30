# 微信控制中心 · WeChat Control Center

一个基于 [AgentWechat](https://github.com/thisnick/agent-wechat/tree/v4.18.0) 的个人微信管理后台。通过浏览器查看 Windows 和 Linux Docker 节点的在线状态、管理微信群红包监听、核对领取记录，并将已核实的结果推送到自己的文件传输助手。

> [!WARNING]
> **项目已暂停维护。** 测试期间，使用的微信账号曾触发安全验证，具体原因未确认。本项目与腾讯、微信官方无隶属关系。第三方客户端及自动化操作存在账号受限的风险。建议先阅读代码、运行离线测试，不要用日常主账号做实验。

[界面预览](#界面预览) · [运行架构](#运行架构) · [离线测试](#离线测试) · [验证记录](#验证记录) · [Linux 部署说明](wechat-control-center/deploy/README.md)

## 界面预览

以下截图由仓库中的前端使用模拟数据离线渲染，金额、群编号和延迟仅用于展示。

![电脑端运行概览，包含领取金额、耗时趋势、监听状态和最近记录](docs/overview.png)

<details>
<summary>查看手机端和多节点管理界面</summary>

### 手机端

<img src="docs/mobile.png" width="340" alt="手机端运行概览与监听开关">

### 账号与节点

![Windows 和 Linux 节点的独立状态与批量控制](docs/nodes.png)

</details>

## 可以做什么

| 模块 | 功能 |
| --- | --- |
| 运行概览 | 分别显示微信登录状态、节点心跳、事件订阅和通知服务状态 |
| 账号与节点 | 切换账号、请求 Linux 登录二维码、批量启停、查看远程指令回执 |
| 群聊管理 | 以匿名编号展示有红包记录的群，支持排除指定群、切换仅监听模式 |
| 领取记录 | 按笔查看识别、发起请求、结果复查和重试时间线 |
| 数据统计 | 区分本人和他人发送的红包，按日统计核实金额、成功率和处理耗时 |
| 通知中心 | 文件传输助手即时通知、每日汇总、测试消息和发送状态查询 |

### 怎么读这些数据

- **节点在线**只表示节点能与管理中心通信。判断监听是否正常，还要看微信是否登录、事件订阅是否已连接。
- **自动领取金额**只汇总程序明确返回成功且能核实金额的记录。请求异常后才查到的本人领取记录单列为「后续已领」。自己发送的红包也会单独统计，领取总额不能当作净收入。
- **处理耗时**从监听程序收到事件算到请求返回。微信记录的时间和本机时间可能存在偏差，不能直接混用。
- **微信已接收**表示发送接口返回 accepted。手机实际收到消息或弹出提醒可能更晚。

## 运行架构

管理中心负责网页、配对和远程指令。每个独立运行节点管理一个微信账号，主动向中心发起 HTTPS 请求。节点本地处理事件和通知，服务之间不共享微信登录数据库。

~~~mermaid
flowchart TB
    UI["电脑浏览器 / 手机"] --> Center["Web 管理中心 · FastAPI"]
    Center --- Index[("节点状态与指令 · SQLite")]
    subgraph Local["Windows 本机"]
        Worker["监听进程"] --> Hub["本地 AgentWechat Hub"]
        Worker --> Ledger[("领取记录与通知队列")]
        Ledger --> Sender["异步通知进程"]
        Sender --> Hub
    end
    Center --> Worker
    subgraph Remote["独立 Linux Docker 节点"]
        Node["节点服务"] --> Native["容器内 AgentWechat Hub"]
        Node --- Store[("节点独立数据卷")]
    end
    Node -->|"HTTPS 上报并获取指令"| Center
~~~

**失联与停止的区别**：管理中心暂时不可用时，已启动的节点可以继续按现有配置运行。解除绑定也不会自动停止远端监听。停用时先停止监听，再检查进程和容器状态。

## 离线测试

使用 Python 3.14，在仓库根目录执行以下命令。三组测试使用标准库和模拟数据，无需微信账号、访问令牌或正在运行的 Hub。

~~~shell
cd group-monitor
python test_mock.py
python test_retry.py
cd ../wechat-control-center
python test_notice.py
~~~

| 测试 | 覆盖内容 |
| --- | --- |
| [test_mock.py](group-monitor/test_mock.py) | 多群事件、重复消息、私聊排除和红包类型判断 |
| [test_retry.py](group-monitor/test_retry.py) | 状态查询恢复、重试上限、已领取、拒绝及结果未知时停止重复提交 |
| [test_notice.py](wechat-control-center/test_notice.py) | 通知去重、金额与归属校验、静音、超时和待核实状态 |

管理端的 check.py 和 check_fleet.py 属于集成验收脚本，依赖运行中的测试环境和浏览器，会改变配对会话。不要把它们当作离线测试执行。

## 代码导航

| 入口 | 职责 |
| --- | --- |
| [group-monitor](group-monitor/) | Windows 桌面启停、群事件监听、领取状态复查 |
| [server.py](wechat-control-center/server.py) | 管理 API、手机配对、进程管理及状态汇总 |
| [bridge.py](wechat-control-center/bridge.py) | 节点注册、心跳、指令去重与执行回执 |
| [store.py](wechat-control-center/store.py) | SQLite 存储及本人领取记录核实 |
| [notify.py](wechat-control-center/notify.py) | 文件传输助手通知、发送队列及结果查询 |
| [static](wechat-control-center/static/) | 电脑和手机共用的前端页面 |
| [deploy](wechat-control-center/deploy/) | Linux 部署说明、运行节点脚本和 Hub 配置 |

Docker 运行节点使用 [deploy/group.py](wechat-control-center/deploy/group.py)。本次归档时它与 [Windows 监听脚本](group-monitor/group.py) 内容一致。

## 验证记录

以下结果来自归档前的测试环境，日期截至 2026-12-30。公开副本做过脱敏和离线检查，没有重新登录真实微信。

| 场景 | 验证结果 |
| --- | --- |
| Windows | 验证过多群实时事件、连续领取、本人金额核对、桌面启停及 Web 控制 |
| Linux Docker | 验证过扫码登录、认证、节点断线与恢复、远程指令及手机端收到文件传输助手消息 |
| 异常处理 | 真实环境出现过 HTTP 502，未能确认具体原因。修复后的异常分支以模拟测试为主 |
| 手机界面 | 浏览器模拟移动端完成配对、切换节点和页面检查 |
| 尚未验证 | Linux 真实群红包领取、多个微信账号长期同时在线、生产环境稳定性 |

## 部署与数据边界

- Windows 源码默认仅监听本机。WC_HOST 指定主机 IPv4，WC_NETWORK 指定允许访问的局域网网段，WC_TOKEN 指向本地令牌文件。管理端默认使用 8765 和 8766，Hub 使用本机回环地址的 6174。
- [Linux Docker 部署说明](wechat-control-center/deploy/README.md) 分别介绍管理中心和独立节点。一个节点使用独立的凭据目录、Compose 项目名和数据卷。
- 本机管理入口信任本机用户。中心管理员可以操作全部已绑定节点，尚未实现多租户权限隔离。请勿将管理入口或微信 Hub 暴露到公网。
- 群编号经过截短哈希处理。节点仍保存微信会话及本地业务记录，管理中心接收状态、统计和部分日志。请将这些数据视为敏感信息。
- 仓库不包含真实令牌、登录资料、账号数据库、个人聊天内容、运行日志、证书私钥或 Docker 数据卷。提交问题时请勿附带二维码、密钥或未脱敏日志。

## 依赖与许可

- [AgentWechat v4.18.0](https://github.com/thisnick/agent-wechat/tree/v4.18.0) 提供微信客户端及 Hub。仓库保留了[上游许可](wechat-control-center/deploy/AgentWechat-LICENSE.txt)。
- 界面图标来自 [Lucide](https://github.com/lucide-icons/lucide)，见[图标许可](wechat-control-center/deploy/lucide-LICENSE.txt)。

以上许可适用于相应第三方组件。本仓库自研部分暂未指定开源许可证。
