<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

<p align="center">
  <a href="https://github.com/Digital-Network-7">English</a> · <strong>简体中文</strong>
</p>

**第七网络（DN7）** 帮助你管理 Linux 服务器。使用 DN7 Agent 在本机查看系统指标，或在配置设备身份后连接管理服务。

**Linux 预览版** · [DN7 下载站](https://download.dn7.cn/) · [GitHub Release](https://github.com/Digital-Network-7/DN7-Agent/releases/tag/v0.1.0-preview.1)

AMD64 和 ARM64 均提供可执行程序与签名升级包。请先独立核对验签公钥，再验证清单和程序。安装不会自动配对，预览配置默认关闭自动更新。

[前往 WebApp 创建 DN7 账户](https://app.dn7.cn/)。选择用户名、验证外部辅助邮箱并设置密码，之后使用完整的 `name@dn7.cn` 地址登录。产品介绍见[官网](https://dn7.cn/)。

管理台使用独立登录。Relay 可经公网向 Server 登记并上报心跳。用户终端与文件中继、公网收信和付费仍关闭。

九个项目可[按固定版本复现联调](https://github.com/Digital-Network-7/.github/blob/main/verification/README.zh-CN.md)。使用临时账号、测试数据和受限的本机 OpenSSH 服务。个人邮箱由 Server 管理。

## 隔离联调如何连接

1. 在工作台选择设备和登录身份。对启用了主机密钥复核的设备，先通过可信渠道核对指纹。
2. Server 检查权限并分配 Relay。浏览器直接连接获准的 Relay，终端和文件传输分别授权。
3. Relay 核对目标与主机密钥后，连接预先批准的 SSH 服务。撤回授权会中止相关操作。此联调模式下 Relay 可以接触会话内容。正式接入须先验证客户端 SSH 和 Agent 端到端加密。

Agent 面向公网和内网服务器，每次启动都先请求 Server，再连接本次分配的 Relay。目前可以配对、上报和待命。经 Agent 转发内网会话仍在开发中，小程序也尚未完成微信环境验证。

## 项目导航

| 项目 | 当前进展 |
| --- | --- |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent/blob/main/README.zh-CN.md) | 使用普通账号安装和验证更新，完成主机配对，向 Server 上报已授权的指标。 |
| [DN7-Distribution](https://github.com/Digital-Network-7/DN7-Distribution/blob/main/README.zh-CN.md) | 分发安装程序和签名升级包，独立提供可信校时。设备更新无需访问 GitHub。 |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp/blob/main/README.zh-CN.md) | 管理设备与登录会话，复核主机指纹，使用多标签 SSH 终端、快捷指令和文件传输。 |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server/blob/main/README.zh-CN.md) | 管理账户、资产、会话授权、中继分配、个人套餐、用量与[个人邮箱](https://github.com/Digital-Network-7/DN7-Server/blob/main/docs/mail.zh-CN.md)。 |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay/blob/main/README.zh-CN.md) | 为授权的终端与传输任务连接 OpenSSH，执行限速、用量结算和会话撤销。 |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp/blob/main/README.zh-CN.md) | 开发移动端设备列表、终端和文件工具，通过 Node 对接本地服务验证客户端逻辑。 |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin/blob/main/README.zh-CN.md) | 在独立的管理控制台查看账户、运维权限、Relay 认证与在线状态、节点预算和审计事件。 |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website/blob/main/README.zh-CN.md) | 浏览产品介绍，对比规划中的个人套餐。 |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core/blob/main/README.zh-CN.md) | 用共享协议、测试和样例核对 Rust 与 TypeScript 两端的行为。 |

## 参与讨论

欢迎在相应仓库提交 Issue，说明使用场景、复现步骤和预期结果。请勿附上账户信息、密钥、访问令牌、终端记录或邮件内容。
