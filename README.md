# CMInfo
<p align="center">
  <img src="icon.ico" width="100" alt="CMInfo Logo">
</p>

<h1 align="center">CMInfo</h1>

<p align="center">
  <b>System information tool with modern UI and CPU benchmark</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License">
  <img src="https://img.shields.io/badge/UI-CustomTkinter-orange" alt="UI">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey" alt="Platform">
</p>

<p align="center">
  Lightweight • Fast • Open Source • Bilingual
</p>

---

## What is CMInfo?

**CMInfo** is a clean and modern desktop app that shows detailed information about your computer and lets you run a real CPU benchmark — all in a beautiful interface.

No bloat. No ads. Just useful system data and performance testing.

---

## Features

| Module | What you get |
|--------|----------------|
| **System** | OS, architecture, hostname, uptime, user |
| **CPU** | Name, cores, frequency, live usage per core |
| **Memory** | RAM + Swap with progress bars |
| **Disks** | All partitions, used/free space |
| **GPU** | NVIDIA, Windows and Linux detection |
| **Network** | Interfaces, IPv4, IPv6, MAC |
| **Battery** | Level, charging status, time remaining |
| **Benchmark** | Single-Core & Multi-Core score |

Also includes:
- Dark / Light / System theme
- Portuguese & English
- Custom icon
- One-click Windows launcher + desktop shortcut

---

## Quick Start

### Windows (easiest)

1. Download / clone the project  
2. Double-click **`run.bat`**  
3. Done.

Want a desktop shortcut? Run **`criar_atalho.bat`**.

### Manual

```bash
git clone https://github.com/YOUR_USERNAME/cminfo.git
cd cminfo
pip install -r requirements.txt
python main.py
```

---

## CPU Benchmark

Test your processor in two modes:

- **Single-Core** → pure single-thread performance  
- **Multi-Core** → uses all logical cores  

You get:
- Score (higher is better)
- Execution time
- Operations per second

The benchmark runs in a background thread, so the UI never freezes.

---

## Language

Switch anytime in the sidebar:

**Português**  ↔  **English**

Everything updates instantly.

---

## Project Structure

```text
cminfo/
├── main.py              # Application
├── requirements.txt     # Dependencies
├── icon.ico             # App icon
├── run.bat              # Windows launcher
├── criar_atalho.bat     # Creates desktop shortcut
├── LICENSE
└── README.md
```

---

## Built with

- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) — modern UI
- [psutil](https://github.com/giampaolo/psutil) — system metrics
- [py-cpuinfo](https://github.com/workhorsy/py-cpuinfo) — CPU details
- Pillow

---

## License

MIT License. Free to use, modify and distribute.

---

## Support the project

If CMInfo is useful to you, leave a **star** on the repository.

It helps a lot.
