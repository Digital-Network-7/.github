<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

<p align="center">
  <a href="https://github.com/Digital-Network-7">English</a> · <strong>简体中文</strong>
</p>

第七网络（DN7）专注于开发开源的 Linux 服务器管理工具。

## [DN7 Panel](https://github.com/Digital-Network-7/DN7-Panel)

DN7 Panel 是一个用 Rust 编写的 Web 管理面板。只需在目标主机上运行一个静态链接的可执行文件，就能在浏览器里管理这台服务器。身份验证和管理操作都在本机完成。

**[快速开始](https://github.com/Digital-Network-7/DN7-Panel/blob/main/docs/README.zh-CN.md#快速开始)** · [下载最新版本](https://github.com/Digital-Network-7/DN7-Panel/releases/latest) · [查看界面](https://github.com/Digital-Network-7/DN7-Panel/blob/main/docs/README.zh-CN.md#页面截图)

### 用一个面板管理主机

- **排查性能问题**时，对照 CPU、内存和网络流量的历史曲线，查看容器日志，或在浏览器里打开主机和容器终端。
- **部署网站**时，用内置的容器运行时和反向代理发布应用或静态网站，再配置 HTTPS 和访问规则。
- **日常运维**中，直接编辑主机和容器内的文件，管理面板账户，通过审计日志追溯操作记录。

选择适合 Linux 主机的 `x86_64` 或 `arm64` 版本。首次运行时，按照向导配置访问地址和管理员账户。部署前请阅读[安全模型](https://github.com/Digital-Network-7/DN7-Panel/blob/main/docs/README.zh-CN.md#安全模型)。

### 参与开发

遇到问题时，请在 [Issues](https://github.com/Digital-Network-7/DN7-Panel/issues) 中附上面板版本、Linux 发行版和复现步骤。准备贡献代码时，可以先阅读[架构说明](https://github.com/Digital-Network-7/DN7-Panel/blob/main/ARCHITECTURE.md)，再提交包含测试结果的 [Pull Request](https://github.com/Digital-Network-7/DN7-Panel/pulls)。

DN7 Panel 采用 [AGPL-3.0-only](https://github.com/Digital-Network-7/DN7-Panel/blob/main/LICENSE) 许可证。
