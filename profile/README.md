<p align="center">
  <img src="https://raw.githubusercontent.com/Digital-Network-7/.github/main/profile/assets/hero.svg" width="100%" alt="DN7 · Digital Network Seven">
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/Digital-Network-7/.github/blob/main/profile/README.zh-CN.md">简体中文</a>
</p>

**Digital Network Seven (DN7)** is building tools for people who manage their own Linux servers and devices. Our goal is to let you use the same saved devices in a browser and the WeChat Mini Program, whether you connect to a public server or a NAS on your home network.

## Projects

We are planning seven applications and one shared Rust library project, DN7 Core, for the first release.

| Project | Planned scope |
| --- | --- |
| [DN7-Website](https://github.com/Digital-Network-7/DN7-Website) | Discover DN7, compare personal plans, and find the right client. |
| [DN7-WebApp](https://github.com/Digital-Network-7/DN7-WebApp) | Open SSH terminals, manage files over SFTP, and monitor devices in a browser. |
| [DN7-MiniApp](https://github.com/Digital-Network-7/DN7-MiniApp) | Check a host and run saved SSH commands from a phone in WeChat. |
| [DN7-Server](https://github.com/Digital-Network-7/DN7-Server) | Manage accounts, devices, and subscriptions. Authorize sessions and assign relays. |
| [DN7-Relay](https://github.com/Digital-Network-7/DN7-Relay) | Carry SSH sessions, SFTP transfers, and live metrics between clients and hosts. |
| [DN7-Agent](https://github.com/Digital-Network-7/DN7-Agent) | Connect Linux devices on private networks and report their health between sessions. |
| [DN7-Admin](https://github.com/Digital-Network-7/DN7-Admin) | Give DN7 operators a console for accounts, billing, relay health, and audit logs. |
| [DN7-Core](https://github.com/Digital-Network-7/DN7-Core) | Share Rust protocol definitions, data types, and transport code across Server, Relay, and Agent. |

## How a connection will work

1. Choose a saved device and an SSH identity in the web app or mini program.
2. DN7 Server checks access and assigns a relay. The client connects directly to that relay.
3. For a public host, DN7 Relay connects to its SSH service. For a private device, DN7 Agent opens an outbound tunnel to the relay and forwards the session to the local SSH service.

An agent can report device health even when no SSH session is open. You still need to authenticate with the device’s SSH service after pairing.

## Get involved

Open an issue in the relevant repository and describe what you want to do and where you need help. Please keep passwords, private keys, and other credentials out of public discussions.
