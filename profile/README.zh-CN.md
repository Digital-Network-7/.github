<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

<p align="center">
  <a href="https://github.com/Digital-Network-7">English</a> · <strong>简体中文</strong>
</p>

**第七网络（DN7）** 正在为个人用户开发一套 Linux 服务器管理工具。我们的目标是让你在电脑浏览器和微信小程序中共用一份服务器列表，随时打开 SSH 终端、传输文件或查看主机状态。

## 项目导航

六个项目目前处于规划阶段。各仓库的 README 介绍了首阶段的功能范围和使用场景。

| 项目 | 首阶段计划 |
| --- | --- |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website/blob/main/README.zh-CN.md) | 了解 DN7、比较个人套餐，选择适合自己的客户端。 |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp/blob/main/README.zh-CN.md) | 在浏览器中使用 SSH 终端、管理 SFTP 文件并查看服务器状态。 |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp/blob/main/README.zh-CN.md) | 在微信中快速检查主机状态，执行常用 SSH 指令。 |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server/blob/main/README.zh-CN.md) | 管理账户、服务器资产和订阅，为客户端分配中继节点。 |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay/blob/main/README.zh-CN.md) | 在客户端与目标主机之间转发 SSH 会话、SFTP 文件和实时监控数据。 |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin/blob/main/README.zh-CN.md) | 为平台运营人员提供账户、账单、节点健康和审计管理界面。 |

## 连接如何建立

1. 在网页客户端或小程序中选择一台服务器。
2. DN7 Server 校验访问权限并分配中继节点。
3. 客户端直连 DN7 Relay，由该节点在客户端与目标主机之间传输 SSH 和 SFTP 数据。

## 参与讨论

欢迎在相应仓库的 Issues 中描述你的使用场景和希望解决的问题。请勿在公开讨论中粘贴密码、私钥或其他凭据。
