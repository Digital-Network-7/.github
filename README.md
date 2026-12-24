<p align="center">
  <img src="profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

**English** · [简体中文](README.zh-CN.md)

# DN7 organization profile and integration checks

The [Digital Network Seven profile](https://github.com/Digital-Network-7) describes all nine projects. The [integration manifest](verification/stack.json) pins tested revisions of eight of them. [DN7-Mail](https://github.com/Digital-Network-7/DN7-Mail) is still in design and is outside the current verification scope.

| Resource | English | 简体中文 |
| --- | --- | --- |
| Project overview | [Organization profile](profile/README.md) | [组织主页](profile/README.zh-CN.md) |
| Brand banner | [Digital Network Seven](profile/assets/hero.svg) | [第七网络](profile/assets/hero.zh-CN.svg) |
| Local verification | [Setup and coverage](verification/README.md) | [准备与覆盖范围](verification/README.zh-CN.md) |

## Check local revisions

Clone the eight projects listed in the manifest alongside this repository. From the root of this repository, run the following command.

```sh
python3 -B verification/verify.py --check
```

This reads the pinned Git objects and the Core tag. It leaves all checkouts untouched. See the [verification guide](verification/README.md) before running application code.

When updating [the profile](profile/README.md), keep the language switch and project scope in sync. To update the stack, record the complete reviewed commit IDs, run the regression suite and document anything still requiring platform or provider tests.
