<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

<p align="center">
  <a href="https://github.com/Digital-Network-7">English</a> · <strong>简体中文</strong>
</p>

**第七网络（DN7）** 正在为个人用户开发 Linux 服务器和设备管理工具。我们希望你在浏览器和微信小程序中共用一份设备列表，既能管理公网服务器，也能访问家里的内网 NAS。

## 项目导航

首阶段仍在规划中，涵盖七个应用项目和一个 Rust 公共库项目 DN7 Core。

| 项目 | 首阶段计划 |
| --- | --- |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website/blob/main/README.zh-CN.md) | 了解 DN7、比较个人套餐，选择适合自己的客户端。 |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp/blob/main/README.zh-CN.md) | 在浏览器中使用 SSH 终端、通过 SFTP 管理文件并查看设备状态。 |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp/blob/main/README.zh-CN.md) | 在微信中快速检查主机状态，执行常用 SSH 指令。 |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server/blob/main/README.zh-CN.md) | 管理账户、设备和订阅，校验会话权限并分配中继节点。 |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay/blob/main/README.zh-CN.md) | 在客户端与目标主机之间转发 SSH 会话、SFTP 文件和实时监控数据。 |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent/blob/main/README.zh-CN.md) | 帮助内网 Linux 设备接入 DN7，在没有终端会话时也能上报设备状态。 |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin/blob/main/README.zh-CN.md) | 为平台运营人员提供账户、账单、节点健康和审计管理界面。 |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core/blob/main/README.zh-CN.md) | 为 Server、Relay 和 Agent 提供共享的 Rust 协议定义、数据类型和传输代码。 |

## 连接如何建立

1. 在网页客户端或小程序中选择已保存的设备和 SSH 身份。
2. DN7 Server 校验访问权限并分配中继节点，客户端直连该节点。
3. 对于公网主机，DN7 Relay 直接连接目标 SSH 服务。对于内网设备，DN7 Agent 主动与该中继节点建立通道，将会话转发至本机 SSH 服务。

即使没有打开 SSH 会话，Agent 也可以上报设备状态。设备完成配对后，登录时仍需通过 SSH 认证。

## 参与讨论

欢迎在相应仓库的 Issues 中描述你的使用场景和希望解决的问题。请勿在公开讨论中粘贴密码、私钥或其他凭据。
