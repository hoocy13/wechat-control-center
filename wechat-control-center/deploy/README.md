# 微信控制中心 · Linux 部署

环境为 Linux x86_64 与 Docker Compose v2。使用可信私网，限制管理端口来源，不向公网开放。本文的 IP 为示例。

## 构建

从仓库根目录进入 wechat-control-center 子目录。首次构建需联网拉取基础镜像，Python 依赖按锁定版本在线安装。

    docker build -t wechat-control:local .

## 管理中心

若使用现有 Windows 控制中心，直接进入节点部署。另建独立 Linux 中心时，将地址改为服务器实际私网 IPv4。

    export WC_HOST=192.168.1.100 WC_PORT=8766
    docker compose -p wc-admin -f compose.center.yml up -d
    docker compose -p wc-admin -f compose.center.yml exec center cat /app/data/admin.code

最后一条只在可信终端执行，管理码请妥善保管。访问 https://主机私网IP:8766 ，核实证书后使用管理码登录。可在主机运行下列命令核对 SHA-256 指纹。

    docker compose -p wc-admin -f compose.center.yml exec center python -c "import ssl,hashlib;print(hashlib.sha256(ssl.PEM_cert_to_DER_cert(open('/app/data/local.pem').read())).hexdigest(':'))"

## 独立运行节点

在中心「账号与节点」添加节点。下载 node.key 和 center.pem 到该节点的私有目录。首次部署在同目录生成 wx.token（32 字节以上的随机值，可使用 openssl rand -hex 32）。容器以 UID 10001 运行，该目录和三个文件应仅限该 UID 读取，目录权限 0700，文件权限 0600。准备容器将凭据写入独立的持久卷。请勿将凭据放入源码库或聊天。

    export WC_CENTER=https://192.168.1.100:8766
    export WC_SECRETS=/opt/wc-secrets/node01
    docker compose -p wc-node01 -f compose.node.yml up -d
    docker compose -p wc-node01 -f compose.node.yml logs --tail 10 node

每增加一个账号，使用不同的项目名（例如 wc-node02）、独立凭据目录和接入密钥。无需映射 Hub 端口。管理中心和节点都使用 SQLite 持久卷。中心管理员可操作全部绑定节点，尚未做多租户隔离。

## 验收与停用

切换到节点，获取登录二维码，用手机确认。不要在多个运行节点重复登录同一个微信。建议用独立测试账号。确认微信在线后先切换仅监听，再选择需要的群聊和领取模式。文件传输助手可发送单条测试通知。微信接受发送不等于手机收到推送。节点每 3 秒上报，超过 18 秒未上报标记离线，远端展示最近 300 条记录及 50 行日志。节点停止或重建后应检查登录并手动恢复监听。

网页停止监听后，可使用相同环境变量执行以下命令以停止容器并保留数据卷。只解除绑定不会停止节点。

    docker compose -p wc-node01 -f compose.node.yml down

自签名证书有效期 360 天，首次生成时绑定固定地址。换证后需向各节点同步新的 center.pem。Linux 与 Windows 管理中心的绑定关系、历史和会话相互独立。
