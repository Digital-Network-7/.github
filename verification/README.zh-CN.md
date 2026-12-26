# 复现 DN7 跨项目联调

[English](README.md) · **简体中文** · [项目导航](../profile/README.zh-CN.md)

[stack.json](stack.json) 记录八个产品仓库的一组兼容提交。即使分支继续更新，也能按提交号复现这次验证。通过只代表下列本机场景可用，发布版本和生产验收另行管理。

## 核对本地源码

将 `.github` 与清单里的八个 `DN7-*` 仓库放在同一父目录下。使用来源可信、历史完整的 Git 克隆，保留 Core 的附注标签 `v0.1.0-rc.1`。在本仓库根目录执行以下命令。

```sh
python3 -B verification/test_verify.py
python3 -B verification/verify.py --check
```

如果八个项目在别处，可给验证脚本传入 `--sources /absolute/path/to/parent`。脚本只接受完整的 SHA-256 Git 提交号，直接核对本地对象，当前分支和未提交修改不会影响选择。它还会核对终端标签及其与当前 Core 的祖先关系，并确认当前 Server 的历史包含[用于第 13 版数据库的提交](https://github.com/Digital-Network-7/DN7-Server/commit/8c42d28360550d08948603475c96fc9c438df26e9bc11a479765be1904269a38)。此模式不联网拉取、不构建或运行应用测试。

## 准备测试环境

使用 macOS 或 Linux 上的普通测试账户，事先评审锁定的代码，使用可信工具和缓存。脚本以当前用户的权限执行项目。临时目录能隔离测试数据，无法限制不受信任的代码。

- 安装带 SQLite 3.37 以上版本的 Python 3.9 或更高版本、支持 SHA-256 仓库的 Git、项目锁定的 Rust 工具链和本机构建环境。使用 Node.js 24.17 及以上的 24.x 版本与 npm。
- 安装 OpenSSL、OpenSSH 服务端、`sftp-server`、`ssh-keygen`、`ssh-agent` 和 `ssh-add`。保持 OpenSSH 的文件归属检查。macOS 使用系统分配给当前用户的临时目录，Linux 下测试程序会在测试账户主目录内创建临时授权目录。
- 为各 Rust 工作区预存锁定的 Cargo 依赖。请在单独的准备副本中按各项目说明先取出对应 Core 依赖，再运行 `cargo fetch --locked`。正式验证使用 `--frozen`。
- 在 WebApp、Admin、MiniApp、Website、Core 的 `contracts/v1` 和 Relay 的 `tools/lab/load` 目录中，用 `npm ci --ignore-scripts --no-audit --no-fund` 预存依赖。npm 会替换 `node_modules`，请使用可丢弃的准备副本。自定义缓存目录时可用 `NPM_CONFIG_CACHE` 指定绝对路径。
- 预先安装 Playwright 对应的 Chromium、Firefox 及系统依赖。自定义浏览器缓存目录时设置 `PLAYWRIGHT_BROWSERS_PATH`。Firefox 还需要能从 PATH 找到 Mozilla NSS 的 `certutil`，或者用 `DN7_NSS_CERTUTIL` 指定绝对路径。浏览器使用独立临时配置，不改常用浏览器和系统信任设置。

请在验证前完成下载。脚本将 Git 传输限制在本机文件，使用离线 Cargo 和 npm 缓存及已安装的浏览器。它不会安装系统软件，也不提供操作系统层的网络隔离。请先退出其他**测试实例**。测试需要独占回环端口，包括 4174、5173、17443、17445–17447、18443–18448、18700、19090–19093、19443 及临时端口。若端口被其他服务占用，请换用合适的测试环境。

## 联合验证

```sh
python3 -B verification/verify.py --run
```

[验证脚本](verify.py) 将指定提交取出到私有临时目录，拒绝符号链接和子模块，并让三个项目原有的 Core 准备脚本读取本次选定的本地历史。每个项目仍按自己的协议版本锁进行校验，当前构建共用全新的 Cargo 目标目录，旧版 Server 单独编译，以免覆盖同名程序。测试不会往开发工作区、本地分支或现有服务数据库写入数据。

| 范围 | 通过时覆盖的内容 |
| --- | --- |
| Core | 全特性测试、依赖清单、终端 Schema、文件协议字节边界，含 Placement V1 与 Network V1 在内的八组 Rust 与 TypeScript 互操作 |
| Server 与 Relay | 必跑回归覆盖数据库忙、后台任务恢复、历史、告警及终端关闭与中断。验证第 13 版数据库备份、升至第 27 版及独立恢复，监控保留时间双重核验，时钟变动后的退役与续租、迟到计量修正、满目录暂存项和终端输入积压，回环 OpenSSH、SFTP、上传与下载限额、指纹撤回、计量中断与预算停流。 |
| Agent | 心跳过期、重连决策、定时检查、采样中待命续租、同名网卡替换、缺少 CPU 数据时保留其他有效值、静态 ELF 检查器的正反例，双设备配对、新旧协议并行、待命续租、撤销、断线、双节点定时接替及离线错过退役后的告警与恢复。独立进程验证离线降级、续费和撤权的私网回执。 |
| 账号绑定 | 在同一临时 Server 上运行 Chromium 和 Firefox 的 WebApp 与 Node 中的小程序页面逻辑，检查双方明确同意、确认前不能登录、旧会话失效和原 UID 不变。必跑回归还核验辅助邮箱恢复跨重启、迟到的平台登录结果失效和跨北京时间年度重新确认。全程不发邮件、不连接外部平台。 |
| 跨端监控 | WebApp 与 MiniApp 解析同一份测试 Server 的 HTTP 响应，覆盖只缺接收或发送速率以及临界使用率。另外核对同一组 257 台设备及其待命状态，分三批读取，覆盖游标所指设备被撤销和停用账号中途回滚。 |
| WebApp | 静态检查、单元测试、生产构建、真实浏览器联调、两端登录撤销、终端标签、文件工具、Agent 配对、私网申请与提交后丢失响应的恢复 |
| MiniApp | Node 可移植逻辑及临时服务上的验证注册、账户资产、待命、私网申请与回执、终端、SFTP 和主机指纹复核 |
| Admin | 构建、单测和 Chromium、Firefox 场景，包括运维权限和预算复核 |
| Website | 构建、静态检查、双浏览器场景，并用锁定的 WebApp 和合成数据试生成全部 16 张产品预览。验证流程可运行且已有图片内容未改动，不要求不同机器逐像素一致。 |

首个失败会中止验证。输出仅含阶段名、耗时和结果。可按失败项目的本地说明在独立副本定位问题，避免上传 Cookie、终端内容、临时密钥或浏览器原始跟踪记录。中断后可以从相同提交重新开始。长时间负载验证有[单独的测试步骤](https://github.com/Digital-Network-7/DN7-Relay/blob/main/tools/lab/load/README.zh-CN.md)。

## 范围与更新

SSH 目标仅运行固定测试程序并使用临时凭据，Agent 覆盖待命与私网申请，独立进程仅处理失效通知。恢复演练只用合成数据，恢复旧快照可能带回过去的权限，实际使用前需另行核对处理。本流程未覆盖内网会话转发、真机及微信环境、实际收款、供应商真实账单、区域线路容量或生产部署。官网展示规划中的个人套餐。

评审新组合时，分别给 `--check` 和 `--run` 传入 `--candidate /absolute/path/to/candidate.json`。两个命令均不改写仓库中的清单。完整通过后才将同一文件复制到 `stack.json`，保留终端基线标签，运行脚本测试、复核正式清单并记录环境和结果。缺失或跳过指定回归用例均会失败。Linux 原生采集另需 Linux 环境。
