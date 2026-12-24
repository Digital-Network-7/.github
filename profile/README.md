<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/Digital-Network-7/.github/blob/main/profile/README.zh-CN.md">简体中文</a>
</p>

**Digital Network Seven (DN7)** helps people manage their own Linux servers and devices. Choose a host in a browser, open an SSH terminal or use SFTP to browse and transfer files.

**Local integration.** Eight of the nine projects are part of the tested stack. DN7 Mail is still in design. [Run the integration checks](https://github.com/Digital-Network-7/.github/blob/main/verification/README.md) with temporary accounts and a restricted OpenSSH service on your machine. Use test data only. DN7 does not accept payments.

## How a connection works

1. Select a saved device and an identity in the browser. If the device requires host key review, check its fingerprint through a trusted channel first.
2. Server checks access and assigns a Relay. The browser connects directly to the approved Relay, with separate grants for terminals and file transfers.
3. Relay checks the target and host key before connecting to the approved SSH service. Revoking access stops the affected operations. DN7 uses a trusted Relay that can see session content.

On a private network, Agent contacts Server on every start before connecting to the assigned Relay. Pairing, observations and standby work locally. Forwarding private sessions through Agent remains in development. The Mini Program still needs platform testing.

## Projects

| Project | Current work |
| --- | --- |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp) | Manage devices and browser logins. Open SSH tabs, review host keys, use snippets and transfer files. |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server) | Manage accounts, inventory, access decisions, Relay assignments, personal plans and usage. |
| [DN7-Mail](https://github.com/Digital-Network-7/DN7-Mail) | **Planned.** Receive, search, and organize messages in a personal `@dn7.cn` inbox in the Web App. |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay) | Connect authorized terminals and transfer jobs to OpenSSH. Enforce limits, settle usage and close revoked sessions. |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent) | Pair an installation, report device observations and wait at the Relay assigned by Server. |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp) | Develop the mobile device list, terminal and file tools. Node tests exercise the client logic against local services. |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin) | Review accounts, operator roles, node budgets and audit events in a separate console. |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website) | Explore the product and compare proposed personal plans on a static site. |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core) | Keep the Rust and TypeScript implementations in sync with shared protocol tests and examples. |

## Get involved

Open an issue in the relevant repository with your use case, steps to reproduce and expected behavior. Keep account details, keys, access tokens, terminal transcripts, and email contents private.
