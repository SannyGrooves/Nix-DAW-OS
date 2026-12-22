# DAW-OS architecture

This page shows how the **working version** in [`nixdaw/`](nixdaw/) is put together. The larger design in [`docs/`](docs/01-architecture.md), with its Windows NT layer `impossible.ko`, is not part of it yet.

## 1. The running system

```mermaid
flowchart TB
  programs["<b>Programs</b><br/>Ardour, Carla, qpwgraph, LSP, Calf, Surge XT<br/>Windows programs you add"]
  windows["<b>Windows support</b><br/>Wine 11, WineASIO, yabridge<br/>.exe files start through binfmt_misc"]
  desktop["<b>Desktop</b><br/>KDE Plasma 6, centred taskbar, your branding"]
  services["<b>System services</b><br/>PipeWire for ALSA, PulseAudio and JACK<br/>DAW mode, which tunes the machine while a DAW runs"]
  kernel["<b>Linux 6.18, the stock NixOS build</b><br/>preempt=full, threadirqs, rcu_nocbs=all<br/>ntsync and a small example module"]
  hardware["<b>PC and audio interface</b>"]

  programs -- "Windows programs" --> windows
  programs -- "Linux programs" --> services
  windows --> services
  desktop --> services
  services --> kernel
  kernel --> hardware
```

## 2. From settings to bootable ISO

```mermaid
flowchart LR
  you(["You"]) --> studio["Branding tool<br/>tools/studio<br/>127.0.0.1 only"]
  studio -- writes --> profile["profile.json"]
  studio -- writes --> art["branding/<br/>logo, wallpaper, boot picture"]
  you -- adds --> payload["payload/*.exe"]
  profile --> check["lib/profile.nix<br/>checks and defaults"]
  check --> system["modules/ and hosts/iso.nix"]
  art --> system
  payload --> system
  lock["flake.lock<br/>pinned nixpkgs"] --> system
  system --> build["scripts/build-iso.sh<br/>nix build"]
  build --> iso[("name-version-x86_64.iso<br/>and .sha256")]
```

## 3. Boot

```mermaid
flowchart LR
  firmware["Firmware"] -- UEFI --> grub["GRUB menu<br/>your theme"]
  firmware -- "legacy BIOS" --> isolinux["isolinux menu<br/>your picture"]
  grub --> initrd["Kernel and initrd<br/>find the disc by its label"]
  isolinux --> initrd
  initrd --> splash["Start-up screen<br/>your logo"]
  splash --> login["Live user signs in by itself"]
  login --> desk["Desktop<br/>your wallpaper and Start button"]
```

## 4. Audio path and DAW mode

```mermaid
flowchart LR
  win["Windows DAW"] --> asio["WineASIO"] --> jack["PipeWire"]
  lin["Linux DAW"] --> jack
  jack --> alsa["ALSA driver"] --> card["Audio interface"]
  watch["DAW mode service<br/>sees a DAW start"] --> irq["sound interrupts to priority 90"]
  watch --> sleep["no deep processor sleep"]
  watch --> gov["performance governor"]
```

When the last music program closes, the service puts the earlier values back.

## 5. Where each part lives

```text
nixdaw/
├── flake.nix, flake.lock      what gets built, from which package versions
├── profile.json               your settings, including "branding"
├── branding/                  your artwork (empty: the built-in artwork is used)
├── payload/                   Windows programs to put on the ISO
├── lib/profile.nix            checks profile.json
├── modules/
│   ├── branding.nix           name, boot splash, About page
│   ├── kernel.nix             kernel choice and modules
│   ├── audio.nix              PipeWire, DAWs, plugins
│   ├── performance.nix        low-latency settings and DAW mode
│   ├── windows.nix            Wine, WineASIO, yabridge
│   ├── desktop.nix            Plasma and shortcuts
│   └── impossible.nix         runner for Impossible OS in a virtual machine
├── hosts/                     live ISO, test ISO, installed system
├── pkgs/                      branding art, DAW mode, theme, font, kernel module
├── tools/studio/              the branding tool
├── scripts/                   studio.sh, build-iso.sh, test-iso.sh
└── tests/                     boot test with screenshots
```

## 6. Design and working version

| Part of the design in `docs/` | In the working version |
| --- | --- |
| Linux stays the kernel | Yes |
| Windows programs run through Wine first | Yes |
| `.exe` starts by name through `binfmt_misc` | Set up and checked in the emulator |
| Branding: boot menu text, boot picture, disc label, file name (feature E11) | Yes, plus name, logo and wallpaper |
| Export bootable ISO with a checksum | Yes, without the built-in boot test and record file |
| Low-latency audio and ASIO for Windows DAWs | Yes, not measured on real hardware |
| Windows 11 look and features | Partly: centred taskbar, four shortcuts, dark and light |
| `impossible.ko`, the NT layer | No |
| Package search, updates, library and the rest of DAW-OS Studio | No |
