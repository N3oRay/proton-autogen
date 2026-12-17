# 🧩 Proton-Autogen — Run Windows EXE Files on Linux with Proton or Wine
![Linux](https://img.shields.io/badge/platform-Linux-blue)
![Python](https://img.shields.io/badge/python-3.x-yellow)
![GitHub release](https://img.shields.io/github/v/release/N3oRay/proton-autogen)
![License](https://img.shields.io/badge/license-MIT-green)
![Test](https://github.com/N3oRay/proton-autogen/actions/workflows/tests.yml/badge.svg)
![Debian/ARCH Package](https://github.com/N3oRay/proton-autogen/actions/workflows/package.yml/badge.svg)

![Relases Downloads](https://img.shields.io/github/downloads/N3oRay/proton-autogen/total)
![Lifetime Clones](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/N3oRay/proton-autogen/main/traffic/clones-badge.json)

Proton-Autogen is a lightweight tool that lets you launch Windows applications and games on Linux using Proton (or Wine), **without creating Steam shortcuts or managing prefixes manually**.

Once an application is launched, Proton-Autogen uses almost no system resources.

---
🎬 Quick Demo - run Windows EXE on Linux

[▶️ Watch presentation on YouTube by Dualry G](https://www.youtube.com/watch?app=desktop&v=hgDTHGT3Xdw)

Thanks to Dualry G for creating and sharing this great demo.

<p align="left">
  <img src="docs/screenshots/demo.gif" width="550" alt="Proton-Autogen Demo">
  <img src="docs/screenshots/V3.4.4-2.jpg" width="550" alt="Proton-Autogen Demo">
</p>

## ✨ Why Proton-Autogen ?

**Run Windows applications on Linux with less setup and fewer manual steps.**

* 🚀 **One-Click Launching** — Launch Windows .exe files directly from your file manager.
* 🖱️ **Drag-and-Drop Support** — Drop .exe files directly into the graphical interface to start the launch workflow.
* 🔍 **Automatic Runtime Detection** — Automatically detect available Proton installations and simplify runtime selection.
* 🎮 **Proton & Wine Support** — Launch Windows applications using Proton or Wine, depending on your configuration.
* 🖥️ **Desktop Integration** — Seamlessly integrate with Nemo, Nautilus, and Dolphin for a smoother Linux desktop experience.
* ⚙️ **Custom Launch Profiles** — Configure and manage application-specific launch settings.
* 📥 **Game & Configuration Import** — Import supported games and configurations through the command line, graphical interface (UX), or Console UI, including supported sources such as Lutris
* 💾 **Game Save Management** — Manage and preserve game saves and related data as part of your gaming workflow.
* 🎨 **Improved User Experience** — Benefit from interface refinements, consistent theming, and improved keyboard accessibility.
* 🛠️ **Built-in Diagnostics** — Generate diagnostic reports to help troubleshoot launch issues.
* 🪄 **Less Manual Configuration** — Automate repetitive setup tasks and spend less time configuring your environment.
* 🐧 **Linux-Native Experience** — Bring Windows application launching into your existing Linux workflow.

**Proton-Autogen makes running Windows applications on Linux simpler, more manageable, and less repetitive.**

## 🚀 Overview

Proton-Autogen automatically detects available Proton installations, configures the required runtime environment, and launches Windows applications using Proton with Wine fallback support.

No manual Steam shortcut creation or prefix configuration is required.

Simply:

* Right-click a `.exe`
* Select **Open with Proton-Autogen**
* Launch the application

---

## ✨ Features

See an example of generated profiles here: [Profile Output Example](docs/profiles.md)
See more info: [Features](docs/features.md)

---

### Integration - Nautilus, Nemo, Dolphin
Right-click any Windows executable and select:

```text
Open with Proton-Autogen
```

---

## 🧪 Usage

### Terminal

```bash
proton-autogen game.exe
```

### Graphical interface:

```bash
proton-autogen --ux
```

## 🛠️ Troubleshooting

If an application does not launch, generate a diagnostic report:

```bash
proton-autogen --diag
```
### Example Output:
See the full example output here: [Example Output](docs/examples.md)



---
## 📦 Downloads

[Latest releases notes and download the latest version.](https://github.com/N3oRay/proton-autogen/releases/tag/v3.4.6)

## 📦 Installation & Updates

### 📦 **Arch Linux / CachyOS users:** Proton-Autogen is now available on the AUR.

Install it with:

 ```bash
 paru -S proton-autogen
 ```


### Ubuntu / Linux Mint / Pop!_OS (Recommended)

The recommended installation method is the official Proton-Autogen PPA.

### Recommended installation (Ubuntu / Linux Mint / Pop!_OS)

```bash
sudo add-apt-repository ppa:n3oray/proton-autogen
sudo apt update
sudo apt install proton-autogen
```

### Debian 13 (Trixie) — Installation via PPA Ubuntu Noble
```bash
sudo add-apt-repository ppa:n3oray/proton-autogen
sudo sed -i 's/trixie/noble/g' /etc/apt/sources.list.d/n3oray-ubuntu-proton-autogen-trixie.list
sudo apt update
sudo apt install proton-autogen

```
### Debian / Ubuntu — Installation via paquet DEB
Download the latest `.deb` release from GitHub:
```bash
sudo apt install ./proton-autogen_*.deb
```
### Build Debian package manually

```bash
git clone https://github.com/N3oRay/proton-autogen.git
cd proton-autogen
dpkg-buildpackage -b -us -uc
sudo apt install ../proton-autogen_*.deb
```

### See the manual :
#### Installation guide:
[Install Guide](docs/install.md)

Review the installer before running it
```bash
less install.sh
```

#### Uninstallation guide:
[Uninstall Guide](docs/uninstall.md)



### Install manual  (Arch,Endeavouros,Cachyos,Garuda,Manjaro,Arcolinux,Rebornos,Debian,Ubuntu,Linuxmint,Pop,Elementary,Zorin,Fedora,Nobara)
```bash
git clone https://github.com/N3oRay/proton-autogen.git
cd proton-autogen
chmod +x install.sh
./install.sh
```
This installs:

* `/usr/bin/proton-autogen`
* Integrated with Nemo (Cinnamon), Nautilus (GNOME), and Dolphin (KDE Plasma).


## Flatpak

Proton-Autogen is also available as a Flatpak.

For installation from source, see:

[Flatpak installation guide](docs/INSTALL_FLATPAK.md)



### Config
The configuration is fully automatic.
```bash
cat ~/.config/proton-autogen/proton-autogen.conf
ls ~/.config/proton-autogen/games
```

---

## ⚠️ Requirements

### Required

* Python 3.x
* A working Proton installation

Supported locations:

```text
~/.steam/root/compatibilitytools.d
~/.steam/debian-installation/compatibilitytools.d
~/.local/share/Steam/compatibilitytools.d
```

### Optional

- [ProtonPlus](https://github.com/Vysp3r/ProtonPlus)
- [GameMode](https://github.com/FeralInteractive/gamemode) - [MangoHud](https://github.com/flightlessmango/MangoHud) - [GameScope](https://github.com/ValveSoftware/gamescope)
- [Proton-CachyOS](https://github.com/CachyOS/proton-cachyos) / [GE-Proton](https://github.com/GloriousEggroll/proton-ge-custom)
- [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)

```bash
sudo apt install gamemode mangohud
```
---

## 🧠 How It Works

1. Detect available Proton installations
2. Prefer GE-Proton when available
3. Launch executable through Proton
4. Fall back to Wine if Proton runtime tools are unavailable
5. Optionally enable GameMode

No Steam shortcut creation is required.

---

## 🚧 Known Limitations

* Not every Windows application works under Proton
* Some launchers require additional configuration
* Proton compatibility depends on the selected Proton version
* Certain applications may still require Wine tweaks

---

## 🛣️ Roadmap
[Roadmap Docs](docs/roadmap.md)

---

## 🤝 Contributing

Bug reports, feature requests, and contributions are welcome.

Please use GitHub Issues for discussions and reports.

---

## 👤 Author

**N3oray**
<p align="left">
  <img src="docs/screenshots/neoray.png" width="271" alt="Proton-Autogen Demo">
</p>
GitHub: [@N3oRay](https://github.com/N3oRay)

---

## 📜 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.


## 📈 Project Activity

[Activity info](docs/activity.md)

## ❤️ Support the project

Proton-Autogen is free and open source.
It is developed independently.

If you find it useful, please consider supporting its continued development:

- [Open Collective](https://opencollective.com/proton-autogen)
- [Ko-fi](https://ko-fi.com/n3oray)

→ Full details and sponsorship tiers: [docs/SPONSORING.md](docs/SPONSORING.md)
→ Current supporters: [SUPPORTERS.md](SUPPORTERS.md)

### Partners

<a href="https://ekimia.fr/?aff=1558" target="_blank">
  <img src="https://ekimia.fr/wp-content/uploads/2014/09/cropped-ekimia-32x32.jpg" alt="Ekimia" width="28">
  <strong>Ekimia</strong>
</a> — Linux computers and free software solutions
