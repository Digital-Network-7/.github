<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/Digital-Network-7/.github/blob/main/profile/README.zh-CN.md">简体中文</a>
</p>

**Digital Network Seven (DN7)** is building tools for people who manage their own Linux servers. Our goal is to let you use the same saved hosts in a browser and the WeChat Mini Program to open SSH sessions, transfer files, and check server health.

## Projects

All six projects are in the planning stage. Each README outlines the first release and describes a typical use case.

| Project | Planned scope |
| --- | --- |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website) | Discover DN7, compare personal plans, and find the right client. |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp) | Manage servers from a browser with SSH terminals, SFTP, and monitoring. |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp) | Check a host and run saved SSH commands from a phone in WeChat. |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server) | Manage accounts, server inventory, subscriptions, and relay assignments. |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay) | Carry SSH sessions, SFTP transfers, and live metrics between clients and hosts. |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin) | Give DN7 operators a console for accounts, billing, relay health, and audit logs. |

## How a connection will work

1. Choose a saved host in the web app or mini program.
2. DN7 Server checks access and assigns a relay.
3. The client connects directly to DN7 Relay, which carries SSH and SFTP traffic to and from the host.

## Get involved

Open an issue in the relevant repository and describe what you want to do and where you need help. Please keep passwords, private keys, and other credentials out of public discussions.
