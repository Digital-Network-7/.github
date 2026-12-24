<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

<p align="center">
  <a href="https://github.com/Digital-Network-7">English</a> · <strong>简体中文</strong>
</p>

**第七网络（DN7）** 是面向个人用户的 Linux 服务器和设备管理工具。你可以在浏览器中选择主机、打开 SSH 终端，也可以在同一台主机上用 SFTP 浏览和传输文件。

**本地联调。** 九个项目中已有八个纳入联合验证，DN7 Mail 仍在设计中。[按固定版本复现测试](https://github.com/Digital-Network-7/.github/blob/main/verification/README.zh-CN.md)，可在本机用临时账户和受限的 OpenSSH 服务验证完整的浏览器流程。仅使用测试数据，暂不接受真实凭据或付款。

## 连接如何建立

1. 在工作台选择设备和登录身份。对启用了主机密钥复核的设备，先通过可信渠道核对指纹。
2. Server 检查权限并分配 Relay。浏览器直接连接获准的 Relay，终端和文件传输分别授权。
3. Relay 核对目标与主机密钥后，连接预先批准的 SSH 服务。撤回授权会中止相关操作。DN7 采用可信中继架构，Relay 可以接触会话内容。

内网设备上的 Agent 每次启动都先请求 Server，再连接本次分配的 Relay。目前可以配对、上报和待命。经 Agent 转发内网会话仍在开发中，小程序也尚未完成微信环境验证。

## 项目导航

| 项目 | 当前进展 |
| --- | --- |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp/blob/main/README.zh-CN.md) | 管理设备与登录会话，复核主机指纹，使用多标签 SSH 终端、快捷指令和文件传输。 |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server/blob/main/README.zh-CN.md) | 管理账户、资产、会话授权、中继分配、个人套餐与用量。 |
| [DN7-Mail](https://github.com/Digital-Network-7/DN7-Mail/blob/main/README.zh-CN.md) | **规划中。** 在 Web App 内使用个人 `@dn7.cn` 收件箱接收、搜索和整理邮件。 |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay/blob/main/README.zh-CN.md) | 为授权的终端与传输任务连接 OpenSSH，执行限速、用量结算和会话撤销。 |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent/blob/main/README.zh-CN.md) | 完成安装实例配对，上报设备状态，并连接 Server 指派的 Relay 待命。 |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp/blob/main/README.zh-CN.md) | 开发移动端设备列表、终端和文件工具，通过 Node 对接本地服务验证客户端逻辑。 |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin/blob/main/README.zh-CN.md) | 在独立的管理控制台查看账户、运维权限、节点预算和审计事件。 |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website/blob/main/README.zh-CN.md) | 浏览产品介绍，对比规划中的个人套餐。 |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core/blob/main/README.zh-CN.md) | 用共享协议、测试和样例核对 Rust 与 TypeScript 两端的行为。 |

## 参与讨论

欢迎在相应仓库提交 Issue，说明使用场景、复现步骤和预期结果。请勿附上账户信息、密钥、访问令牌、终端记录或邮件内容。
