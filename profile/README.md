<p align="center">
  <img src="./assets/hero.svg" alt="Digital Network 7 Banner" width="100%" />
</p>

<p align="center">
  <a href="https://dn7.cn"><img alt="Website" src="https://img.shields.io/badge/Website-dn7.cn-0B5FFF?style=for-the-badge&logo=google-chrome&logoColor=white"></a>
  <a href="https://github.com/Digital-Network-7"><img alt="GitHub Org" src="https://img.shields.io/badge/GitHub-Digital--Network--7-181717?style=for-the-badge&logo=github&logoColor=white"></a>
  <a href="https://github.com/Digital-Network-7/DN7-Panel"><img alt="DN7 Panel" src="https://img.shields.io/badge/DN7%20Panel-Open%20Source-22D3EE?style=for-the-badge&logo=github&logoColor=white"></a>
</p>

## Home of DN7 Panel

`Digital Network 7` builds and maintains `DN7 Panel`, an open-source Linux host
management panel designed to run directly on the machine it manages.

## What DN7 Panel Is

`DN7 Panel` is a small static Rust binary that turns a Linux host into a
managed node through an on-box web console.

- `One binary`: static musl builds for Linux `x86_64` and `arm64`.
- `No backend`: the console authenticates locally and operates on the host directly.
- `No runtime dependencies`: no required Docker, Nginx, OpenSSL, or system CLI dependency just to start the panel.
- `Self-managing`: installs to a stable path, daemonizes, adds boot autostart, and keeps itself alive with a supervisor.
- `Secure by default`: machine-bound encrypted secrets, challenge-response login, optional HTTPS, and optional TOTP 2FA.

## What It Manages

- `Monitoring`: CPU, memory, disk, network throughput, and history charts.
- `Terminal`: browser shell on the host and container shells through Docker exec.
- `Docker`: images, containers, logs, networks, volumes, file transfer, and backups.
- `Websites`: Nginx Docker-mode sites, proxy hosts, static sites, HTTPS, access lists, and reloads.
- `MySQL`: DN7-provisioned MySQL/MariaDB lifecycle, accounts, databases, port mapping, and backups.
- `Files`: browse, upload, download, and delete files on the host or inside containers.

## Quick Start

Download the latest static binary from the
[`DN7 Panel` releases](https://github.com/Digital-Network-7/DN7-Panel/releases),
then run it on your Linux host:

```sh
chmod +x dn7-panel
sudo ./dn7-panel
```

The panel installs itself under `/var/dn7/panel`, starts in the background by
default, and serves the web console on port `1080`.

## Open Source

`DN7 Panel` is licensed under `AGPL-3.0-only`. The source, architecture notes,
release assets, issues, and contribution workflow are public in the project
repository.

## Collaboration

We welcome focused collaboration through issues and pull requests.

- Report problems with reproducible steps and environment details.
- Propose improvements with expected impact and migration notes.
- Keep changes focused, tested, and easy to review.

## Links

- Website: `https://dn7.cn`
- GitHub: `https://github.com/Digital-Network-7`
- DN7 Panel: `https://github.com/Digital-Network-7/DN7-Panel`

---

<p align="center">
  DN7 Panel: one static binary, one on-box console, one managed Linux host.
</p>
