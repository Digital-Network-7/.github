<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/Digital-Network-7/.github/blob/main/profile/README.zh-CN.md">简体中文</a>
</p>

**Digital Network Seven (DN7)** builds open-source tools for people who manage their own Linux servers.

## [DN7 Panel](https://github.com/Digital-Network-7/DN7-Panel)

DN7 Panel is a web console that runs on the Linux host it manages. A single static Rust binary serves the interface, authenticates users, and runs commands locally. You can manage a server without setting up a separate control plane.

**[Quick start](https://github.com/Digital-Network-7/DN7-Panel/blob/main/README.md#quick-start)** · [Download the latest release](https://github.com/Digital-Network-7/DN7-Panel/releases/latest) · [See the console](https://github.com/Digital-Network-7/DN7-Panel/blob/main/README.md#screenshots)

### Manage a host from your browser

- **Investigate slowdowns.** Compare CPU, memory, and network history, inspect container logs, or open a terminal on the host or inside a container.
- **Publish a site.** Use the built-in container runtime and reverse proxy to serve an app or a static site, then configure HTTPS and access rules.
- **Manage files and access.** Edit files on the host and inside containers, manage panel accounts, and search the audit log.

Choose the Linux build for your host (`x86_64` or `arm64`). Run it on the host and follow the setup wizard to configure the console address and admin account. Review the [security model](https://github.com/Digital-Network-7/DN7-Panel/blob/main/README.md#security-model) before deploying.

### Contribute

[Report a bug](https://github.com/Digital-Network-7/DN7-Panel/issues) with your panel version, Linux distribution, and steps to reproduce it. For code changes, start with the [architecture guide](https://github.com/Digital-Network-7/DN7-Panel/blob/main/ARCHITECTURE.md) and include test results in your [pull request](https://github.com/Digital-Network-7/DN7-Panel/pulls).

DN7 Panel is licensed under [AGPL-3.0-only](https://github.com/Digital-Network-7/DN7-Panel/blob/main/LICENSE).
