<p align="center">
  <img src="profile/assets/hero.zh-CN.svg" width="100%" alt="DN7 · 第七网络">
</p>

[English](README.md) · **简体中文**

# DN7 组织主页与跨项目验证

[第七网络组织主页](https://github.com/Digital-Network-7)介绍九个项目及各自的开发进度。[联合验证清单](verification/stack.json)锁定了其中八个项目的已测试版本。[DN7-Mail](https://github.com/Digital-Network-7/DN7-Mail/blob/main/README.zh-CN.md) 仍在设计中，暂不参与联调。

| 内容 | English | 简体中文 |
| --- | --- | --- |
| 项目概览 | [Organization profile](profile/README.md) | [组织主页](profile/README.zh-CN.md) |
| 品牌横幅 | [Digital Network Seven](profile/assets/hero.svg) | [第七网络](profile/assets/hero.zh-CN.svg) |
| 本地复验 | [Setup and coverage](verification/README.md) | [准备与覆盖范围](verification/README.zh-CN.md) |

## 核对本地版本

将清单中的八个项目克隆到本仓库的同级目录后，在本仓库根目录运行以下命令。

```sh
python3 -B verification/verify.py --check
```

命令只读已锁定的 Git 对象和 Core 标签，保留原工作区。执行应用代码前请先阅读[验证说明](verification/README.zh-CN.md)。

更新[组织主页](profile/README.zh-CN.md)时，两种语言的入口和项目范围同步调整。更新版本组合时，填写评审过的完整提交号，执行回归测试，并说明还需要哪些平台或供应商侧验证。
