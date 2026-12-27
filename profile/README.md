<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/Digital-Network-7/.github/blob/main/profile/README.zh-CN.md">简体中文</a>
</p>

**Digital Network Seven (DN7)** helps you manage Linux servers. Use DN7 Agent to inspect a host locally or connect it to a management service with a provisioned device identity.

**Linux preview** · [DN7 downloads](https://download.dn7.cn/en/) · [GitHub Release](https://github.com/Digital-Network-7/DN7-Agent/releases/tag/v0.1.0-preview.1)

Choose the AMD64 or ARM64 executable and signed update package. Confirm the release key independently before verifying the checksums and executable. Installation does not pair a device. Automatic updates default to off in the preview profile.

[Create a DN7 account in the WebApp](https://app.dn7.cn/). Choose a username, verify an external email address and set a password. Use your full `name@dn7.cn` address to sign in. Visit the [website](https://dn7.cn/) for a product overview.

Admin has a separate sign-in. Relays can register with Server over the internet and report heartbeats. Public terminal and file forwarding, incoming mail and payments remain closed.

[Reproduce the nine-project integration](https://github.com/Digital-Network-7/.github/blob/main/verification/README.md) with temporary accounts, test data and a restricted local OpenSSH service. Server manages personal inboxes.

## How the isolated integration works

1. Select a saved device and an identity in the browser. If the device requires host key review, check its fingerprint through a trusted channel first.
2. Server checks access and assigns a Relay. The browser connects directly to the approved Relay, with separate grants for terminals and file transfers.
3. Relay checks the target and host key before connecting to the approved SSH service. Revoking access stops the affected operations. The current lab Relay can see session content. Public access requires client-side SSH and end-to-end encrypted Agent channels.

Agent manages public and private hosts. It contacts Server on every start before connecting to the assigned Relay. Pairing, observations and standby work locally. Forwarding private sessions through Agent remains in development. The Mini Program still needs platform testing.

## Projects

| Project | Current work |
| --- | --- |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent) | Install an unprivileged Linux service, verify updates, pair a host and report observations to Server. |
| [DN7-Distribution](https://github.com/Digital-Network-7/DN7-Distribution) | Serve signed updates and installers. Run an independent time service so installed devices can validate packages without GitHub. |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp) | Manage devices and browser logins. Open SSH tabs, review host keys, use snippets and transfer files. |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server) | Manage accounts, inventory, access decisions, Relay assignments, personal plans, usage and [personal inboxes](https://github.com/Digital-Network-7/DN7-Server/blob/main/docs/mail.md). |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay) | Connect authorized terminals and transfer jobs to OpenSSH. Enforce limits, settle usage and close revoked sessions. |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp) | Develop the mobile device list, terminal and file tools. Node tests exercise the client logic against local services. |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin) | Review accounts, operator roles, authenticated Relay connections, node budgets and audit events. |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website) | Explore the product and compare proposed personal plans on a static site. |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core) | Keep the Rust and TypeScript implementations in sync with shared protocol tests and examples. |

## Get involved

Open an issue in the relevant repository with your use case, steps to reproduce and expected behavior. Keep account details, keys, access tokens, terminal transcripts, and email contents private.
