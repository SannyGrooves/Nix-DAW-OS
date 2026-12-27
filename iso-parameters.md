# ISO parameters: everything a NixOS image lets you change

What can be set when building a NixOS or Linux ISO, what each setting gives you, and which ones are worth adding to the ISO DAW Builder.

Written 26 December 2026 for ISO DAW Builder 1.7.1 (column "Now": 1.12.1) and the NixOS release that this project pins (26.11, `1fbe61b5b277`). NixOS has 26,323 options in that release. This file lists the ones that matter for an image. All of them can be searched at <https://search.nixos.org/options>.

## The short version

The builder already covers branding, desktop, theme, audio basics, Windows programs and plug-ins. The largest gaps are in the boot menu, the kernel, sound-card settings, graphics drivers and the installer.

**Add these first.** They give the most for the least work:

| # | Feature | Why |
|---|---|---|
| 1 | **Several start entries on one ISO**: standard, realtime kernel, safe graphics. *Done in 1.10.0* | NixOS builds this in (`specialisation`). One stick can then start on difficult computers and compare kernels |
| 2 | **A field for your own NixOS settings**. *Done in 1.9.0* | Puts every NixOS option within reach, without waiting for a page in the builder ([section 15](#15-testing-records-and-maintenance)) |
| 3 | **Zen kernel** as a fourth kernel. *Done in 1.8.0* | Full preemption and a 1000 Hz timer, ready built, so nothing to compile |
| 4 | **Sound-card settings**: headroom, period size, no suspend, Pro Audio | Fixes crackles and wake-up clicks for one card without touching the rest |
| 5 | **Graphics driver choice**, with NVIDIA. *Done in 1.13.0* | One stick can hold NVIDIA's own driver as a second start entry |
| 6 | **Smaller image** switches: manuals, ZFS, installer tools. *Done in 1.8.0* | Measured: together they save only about 85 MB. The large parts are firmware, Wine and graphics |
| 7 | **Installer choices**: encryption, file system, swap, boot loader. *Done in 1.14.0* | The installer made one unencrypted Btrfs disk before |

**Do not build on these.** Older guides still name them, but they are gone or do not work in this release:

| Old advice | Now |
|---|---|
| `linuxPackages_rt`, `linuxPackages_lqx` (Liquorix), `linuxPackages_hardened` | Removed from NixOS. Realtime is a build option of the normal kernel, as DAW-OS already does it |
| `services.scx.enable` | Removed. The replacement is `services.scx-loader.enable` |
| `boot.initrd.systemd.enable = false` | Removed. The start-up stage is always systemd |
| `isoImage.isoName`, `isoImage.isoBaseName` | Renamed to `image.fileName` and `image.baseName` |
| `nixos-generators` | Retired by its makers. NixOS makes the other formats itself ([section 14](#14-other-kinds-of-image)) |
| `boot.loader.grub.*` to change the ISO's menu | Only `memtest86` and `forcei686` have an effect. The ISO has a menu of its own, set through `isoImage.*` |

## How to read the tables

- **Setting**: the NixOS option, or the kernel parameter for `boot.kernelParams`.
- **Values**: what it accepts. The NixOS default is in **bold**.
- **Now**: *yes* = you can choose it in the builder. *Fixed* = DAW-OS sets it, without a choice. *No* = not used.
- **Add?**: **1** first, **2** later, **3** for experts only, **–** leave it alone. After it, a proposed key for `profile.json`.

## 1. The ISO file

| Setting | Values | What it gives you | Now | Add? |
|---|---|---|---|---|
| `image.baseName` | text | Name of the ISO file | yes | – |
| `isoImage.volumeID` | up to 32 characters | Label of the stick. The start-up looks for the disc **by this label**, so two sticks with the same label in one computer can mix up | yes | – |
| `isoImage.edition` | text, **empty** | Edition in the default name and label | fixed | – |
| `isoImage.squashfsCompression` | `zstd`, `xz`, `gzip`, `lz4` with a level, or `null`. **`zstd` level 19** | File size against build time and start speed | yes, 4 choices (1.8.0) | – ; `iso.compression` |
| `isoImage.compressImage` | true, **false** | Packs the whole ISO again as `.iso.zst`. It must be unpacked before use, and gains little | no | – |
| `isoImage.makeEfiBootable` | true, false | Starts on UEFI computers | fixed: on | – |
| `isoImage.makeBiosBootable` | **true** on x86 | Starts on old BIOS computers | fixed: on | **3** `iso.bios` |
| `isoImage.makeUsbBootable` | true, false | The same file works on a stick and on a disc | fixed: on | – |
| `isoImage.contents` | list of files | Plain files on the stick, readable in Windows: a read-me, licences, a manual | yes (1.17.0) | – ; `iso.files` |
| `isoImage.storeContents` | list of packages | Packages carried along but not installed, for installing without internet | no | **3** `iso.offlinePackages` |
| `isoImage.includeSystemBuildDependencies` | true, **false** | All sources and build tools, to rebuild everything offline. Makes the image very much larger | no | **3** `iso.fullOffline` |
| `system.nixos.variantName`, `system.nixos.variant_id` | text | Edition name in the system information, such as "Studio" | yes (1.8.0) | – ; `branding.edition` |
| `system.nixos.distroName`, `system.nixos.label` | text | Name and version in the menu and system files | yes | – |

"Application ID" and "publisher" inside the ISO are always `nixos`: they are written into the NixOS build script. Changing them needs a changed copy of that script.

### Compression, measured

Measured for this file: 515 MiB of programs (the LSP plug-ins with everything they need), packed with the same command NixOS uses, on 4 processor cores.

| Setting | Packing | Size | Unpacking, 1 core | Use |
|---|---|---|---|---|
| no compression (`null`) | 0.5 s | 515 MiB | 0.4 s | only for tests |
| `lz4` | 1.0 s | 260 MiB | 0.4 s | packs and unpacks fastest, large file |
| `zstd -Xcompression-level 3` | 1.0 s | 186 MiB | 0.8 s | the builder's `fast` |
| `gzip -Xcompression-level 1` | 2.7 s | 217 MiB | 3.2 s | worse than `zstd` in every way |
| `zstd -Xcompression-level 6` | 1.9 s | 179 MiB | 0.9 s | nearly the same size as level 12 |
| `zstd -Xcompression-level 12` | 4.5 s | 178 MiB | 0.9 s | **proposed `balanced`** |
| `zstd -Xcompression-level 15` | 12.5 s | 177 MiB | 0.7 s | no gain over 12 |
| `zstd -Xcompression-level 19` | 44.1 s | 166 MiB | 1.0 s | the builder's `release` |
| `xz -Xdict-size 100%` | 42.7 s | 157 MiB | 6.6 s | smallest, but starts programs slowly |

A sample shows the proportions, not the exact figures of your ISO. They do fit: `fast` is 12% larger than `release` here, and the real ISOs are 4.5 and 4.0 GiB. So `balanced` was expected to give an ISO between those two. Measured on real ISOs of builder 1.8.0 it is 4.63 GiB, against 4.86 GiB for `fast`. The sample packs about ten times faster than `release`. Unpacking matters as well: it happens every time a program starts from the stick.

## 2. Boot menu and start-up

| Setting | Values | What it gives you | Now | Add? |
|---|---|---|---|---|
| `specialisation.<name>.configuration` | any settings | **An extra entry in the ISO's menu**, with its own kernel, settings or desktop. Shared files are stored once; another kernel adds its modules and start-up files | yes (1.10.0) | – ; `boot.entries` |
| `isoImage.configurationName` | text | Name of each of those entries | yes (1.10.0) | – ; with the above |
| `isoImage.showConfiguration` | **true**, false | Hides an entry | no | – |
| `isoImage.prependToMenuLabel` | text | Text before the name, such as "Start " | yes (1.8.0) | – ; `branding.menuPrefix` |
| `isoImage.appendToMenuLabel` | text | Text after the name | yes | – |
| `boot.loader.timeout` | seconds, or `null` to wait; the ISO uses **10** | How long the menu waits. Use 1 or more: the BIOS menu reads 0 as "wait for ever" | yes (1.8.0) | – ; `boot.timeout` |
| `isoImage.grubTheme` | theme folder or `null` | Look of the UEFI menu | yes, from branding | – |
| `isoImage.efiSplashImage` | picture | UEFI menu background without a theme | yes, from branding | – |
| `isoImage.splashImage` | picture | BIOS menu background | yes, from branding | – |
| `isoImage.syslinuxTheme` | text | Colours and place of the BIOS menu | fixed, uses your accent | – |
| `isoImage.forceTextMode` | true, **false** | Text menu, for computers with a broken graphic menu. Pressing `t` does the same once | yes (1.10.0) | – ; `boot.textMenu` |
| `boot.loader.grub.memtest86.enable` | true, false | Memory test in the menu | yes (1.8.0) | – ; `boot.memtest` |
| `boot.plymouth.enable` | true, **false** | Start-up picture in place of text | yes (1.8.0) | – ; `boot.splash` |
| `boot.plymouth.theme`, `boot.plymouth.themePackages` | **`bgrt`**, `spinner` and others; more in the package `adi1090x-plymouth-themes` | Start-up animation | yes (1.8.0) | – ; `boot.splashTheme` |
| `boot.plymouth.logo` | PNG | Logo on the start-up picture | yes, from branding | – |
| `boot.consoleLogLevel`, `quiet` | 0 to 7, **4** | Fewer or more messages while starting | yes (1.8.0) | – ; `boot.messages` |
| `boot.initrd.compressor` | **`zstd`**, `lz4`, `xz` and others | Size and speed of the start-up file | no | – |

### Already in the menu under "Options"

NixOS adds these to every ISO. They cannot be chosen one by one:

| Entry | Kernel parameter | Use |
|---|---|---|
| Copy ISO files to RAM | `copytoram` | Take the stick out after starting, and no waiting for it while recording. Needs free memory for the whole ISO |
| No modesetting | `nomodeset` | Black screen with some graphics cards |
| Debug console output | `debug` | Find out why it does not start |
| Disable display-manager | `systemd.mask=display-manager.service` | Text only |
| Rotate the screen (three) | `fbcon=rotate:1` to `3` | Tablets |
| Serial console | `console=ttyS0,115200n8` | Computers without a screen |

`live.nixos.passwd=...` typed at the menu gives the live user a password. Your own menu entries for other systems are not possible through settings; `specialisation` is the only way to add entries.

## 3. Kernel

### Which kernel

Versions are those in the pinned release. "Ready" means that the cache of NixOS has it, checked for this file.

| Kernel | Version | Ready | Timer and preemption | For | Now |
|---|---|---|---|---|---|
| `linuxPackages` | 6.18.70, long support | yes | 1000 Hz, `lazy`; DAW-OS sets `full` | Everyone | yes, `default` |
| `linuxPackages_latest` | 7.3.10 | yes | as above | Very new hardware | yes, `latest` |
| the same with `PREEMPT_RT` | 6.18.70 | no, compiles for a long time | fully preemptible | Lowest worst-case delay. No Intel `i915` graphics | yes, `realtime` |
| `linuxPackages_zen` | 7.3.10 | yes | 1000 Hz, `full` | Desktop and audio | yes, `zen` (1.8.0) |
| `linuxPackages_xanmod` | 6.18.69 | yes | **250 Hz**, `lazy` | Games and throughput. For audio a step back from the default | – |
| `linuxPackages_xanmod_latest` | 7.3.10 | yes | **250 Hz**, `lazy` | as above | – |
| `linuxPackages_6_12` | 6.12.123 | yes | 1000 Hz, `voluntary`; DAW-OS sets `full` | When a new kernel breaks a device | **3** |
| `linuxPackages_testing` | 7.4-rc7 | yes | as the default | Testers | – |
| CachyOS, [community flake](https://github.com/xddxdd/nix-cachyos-kernel) | follows CachyOS | from its own cache | many variants, also `rt-bore` | Experiments. You would trust another party's kernel and cache | **3** |

### Building your own

| Setting | Values | What it gives you | Now | Add? |
|---|---|---|---|---|
| `boot.kernelPackages` | see above | The kernel | yes | – |
| `boot.kernelPatches` | patches, and `structuredExtraConfig` | Any kernel build option. **Every change means compiling the kernel** | fixed, for `realtime` | **3** `kernel.options` |
| `boot.extraModulePackages` | packages from the kernel's set | Drivers outside the kernel: `nvidia_x11`, `rtl8821cu` and other Wi-Fi, `v4l2loopback`, `xone` | yes (1.13.0) | – ; `hardware.extraDrivers` |
| `boot.kernelModules` | names | Load a driver at every start | fixed: `ntsync` | **3** |
| `boot.blacklistedKernelModules` | names | Never load a driver, for example one that disturbs audio | yes (1.13.0) | – ; `kernelSettings.blockModules` |
| `boot.extraModprobeConfig` | text | Settings of drivers ([section 6](#6-audio)) | fixed | **2** through audio keys |
| `nixpkgs.hostPlatform` with `gcc.arch` | `x86-64-v3` and others | Programs built for newer processors. **Nothing comes from the cache**, so all of NixOS is compiled | no | – |

### Kernel parameters for low latency

All go in `boot.kernelParams`.

| Parameter | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `preempt=` | `none`, `voluntary`, `lazy`, `full` | How soon urgent work may interrupt the kernel. `full` is best for audio | fixed: `full` | – |
| `threadirqs` | on or absent | Interrupt handlers get priorities | fixed: on | – |
| `rcu_nocbs=` | processors, `all` | Moves clean-up work into threads | fixed: `all` | – |
| `nohz_full=` | processors, `all` | No timer tick on a core with one task | yes, `tuning.tickless` | – |
| `intel_idle.max_cstate=`, `processor.max_cstate=` | 0 and up | Deepest sleep of the processor. 1 is light sleep | yes, `tuning.power` | – |
| `idle=` | `poll`, `halt`, `nomwait` | `poll`: never sleep. Hot | yes, `tuning.idlePolling` | – |
| `skew_tick=1` | 0, 1 | Cores do not tick at the same moment | fixed with `maximum` | – |
| `nmi_watchdog=0` | 0, 1 | One periodic interrupt less | fixed with `maximum` | – |
| `usbcore.autosuspend=-1` | seconds, -1 is never | USB devices never sleep | fixed with `maximum` | – |
| `pcie_aspm.policy=` | `default`, `performance`, `powersave` | Power saving of PCI Express | fixed with `maximum` | – |
| `nosmt` | on or absent | Turns off the second thread of each core. Steadier timing, less total power | yes (1.13.0) | – ; `tuning.smt` |
| `irqaffinity=` | processors | Keeps interrupts on chosen cores | no | **3** `tuning.irqCores` |
| `isolcpus=` | processors | Reserves cores. The kernel's documentation calls it deprecated, and a DAW cannot use those cores by itself | no | – |
| `mitigations=off` | `auto`, `off` | Drops protection against processor flaws such as Spectre, for some speed | no | **3** `tuning.mitigations`, with a warning |
| `transparent_hugepage=` | `always`, `madvise`, `never` | Large memory pages. Joining pages can cause short stalls | no | **3** `tuning.hugePages` |
| `split_lock_detect=off` | `off`, `warn`, `fatal` | Stops the slowing down of badly written programs, mostly Windows ones | no | **3** |
| `tsc=reliable`, `clocksource=` | | Which clock the kernel trusts. Only for a faulty clock | no | – |
| `amd_pstate=` | `active`, `passive`, `guided`, `disable` | Speed control of AMD processors | no | **3** |

[A talk at FOSDEM 2026](https://archive.fosdem.org/2026/events/attachments/BDLTM7-get-the-most-out-of-linux-for-music-production/slides/267505/get_the_m_wf1d0r3.pdf) about music on Linux names the processor governor, SMT, processor wake-up delay, realtime priorities and the choice of kernel as things that help. It puts the realtime kernel, the timer frequency and threaded interrupts without further set-up under "zero to little impact". So measure with the Latency Checker before adding more switches.

### Kernel parameters for difficult computers

Good material for a "safe mode" entry:

| Parameter | Helps with |
|---|---|
| `nomodeset` | Black screen at the start |
| `pci=nomsi` | Interrupt problems with some cards |
| `noapic`, `acpi=off` | Very old or faulty firmware. Last resort |
| `iommu=pt`, `intel_iommu=off`, `amd_iommu=off` | Devices that fail behind the IOMMU |
| `video=` | Force a screen size, for example `video=HDMI-A-1:1920x1080@60` |
| `module_blacklist=` | Start without one driver |
| `usbcore.quirks=` | One troublesome USB device |
| `irqpoll` | "nobody cared" interrupt messages |

### Schedulers and services

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `services.scx-loader.enable`, `services.scx-loader.config` | `default_sched`: `scx_bpfland`, `scx_lavd`, `scx_flash` and others | Another processor scheduler, changed while running. Adds about 285 MiB unpacked | no | **3** `tuning.scheduler`; not tested with audio here |
| `services.system76-scheduler.enable` | true, **false** | Gives the front window and PipeWire priority | no | **3**; may work against DAW mode |
| `services.ananicy.enable` | true, **false** | Priorities by program name | no | – ; same reason |
| `services.irqbalance.enable` | true, **false** | Spreads interrupts over cores. DAW mode sets sound interrupts itself | no | – |
| `powerManagement.cpuFreqGovernor` | `performance`, `schedutil`, `powersave` | Processor speed control | yes, `tuning.power` | – |
| `services.tlp.enable`, `services.tuned.enable`, `services.auto-cpufreq.enable` | true, **false** | Battery life on laptops. Use at most one | yes (1.13.0) | – ; `tuning.laptop` |
| `services.thermald.enable` | true, **false** | Heat control on Intel laptops | no | **2** only for Intel, so in your own NixOS settings |

## 4. Memory and storage

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `boot.kernel.sysctl` | any kernel setting | `vm.swappiness`, `vm.dirty_bytes`, `fs.inotify.max_user_watches` and so on | fixed: a few | **3** `kernel.sysctl` |
| `boot.kernel.sysfs` | any | The same for `/sys`, such as large pages | no | – |
| `zramSwap.enable`, `zramSwap.memoryPercent`, `zramSwap.algorithm` | **false**, **50**, **`zstd`** | Compressed swap in memory. Useful for the live system on small computers | yes (1.13.0) | – ; `memory.zram` |
| `boot.zswap.enable` | true, **false** | Compressed cache before swap on disk. Not together with zram | no | – |
| `boot.tmp.useTmpfs`, `boot.tmp.tmpfsSize` | **false**, **50%** | Temporary files in memory | no | **3** |
| `hardware.block.defaultScheduler`, `hardware.block.defaultSchedulerRotational` | `none`, `kyber`, `mq-deadline`, `bfq` | Order of disk work. `bfq` can keep a hard disk responsive while a DAW streams samples | yes (1.13.0) | – ; `storage.scheduler` |
| `services.fstrim.enable` | **true** | Keeps SSDs fast | default | – |
| `boot.supportedFilesystems` | `ext4`, `btrfs`, `xfs`, `ntfs`, `exfat`, `zfs`, `apfs` and others | Disks the live system can read. Removing ZFS saves little space | yes (1.8.0) | – ; `storage.filesystems` |
| `boot.swraid.enable` | true, false | Linux software RAID | on, from the installer base | – |
| `services.earlyoom.enable`, `systemd.oomd.enable` | **false**, **true** | Ends a program before memory runs out | fixed: `oomd` | – |

## 5. Hardware and drivers

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `hardware.enableRedistributableFirmware` | true, false | Firmware for Wi-Fi, graphics and sound | fixed: on | – |
| `hardware.enableAllFirmware` | true, **false** | Also firmware that may not be passed on freely. Needs `unfree` | no | **3** `hardware.allFirmware` |
| `hardware.enableAllHardware` | true, **false** | All disk drivers at the start | fixed: on | – |
| `hardware.cpu.intel.updateMicrocode`, `hardware.cpu.amd.updateMicrocode` | true, **false** | Processor corrections | fixed: on | – |
| `services.xserver.videoDrivers` | `nvidia`, `amdgpu`, **`modesetting`** | `nvidia` installs NVIDIA's own driver. Needs `unfree`. The cache has the open part for the kernel; the older drivers are compiled on your PC | yes (1.13.0) | – ; `hardware.graphics` |
| `hardware.nvidia.open` | true, false | NVIDIA's open kernel module, for RTX and GTX 16 cards or newer | yes (1.13.0) | – ; with the above |
| `hardware.nvidia.branch`, `hardware.nvidia.package` | production (620.73), `legacy_580`, `legacy_470` and older | Which driver fits which card | yes (1.13.0) | – ; with the above |
| `hardware.nvidia.prime.offload.enable` | true, **false** | Laptops with two graphics chips. Needs the bus numbers of that one laptop, so it belongs in the installer, not in the ISO | no | **3** |
| `hardware.graphics.extraPackages` | packages | Video acceleration and OpenCL, such as `intel-media-driver` | yes (1.13.0) | – ; `hardware.videoAcceleration`, `hardware.mesa` |
| `hardware.graphics.package` | **`mesa`** 26.3.2 | The free drivers for AMD, Intel and NVIDIA, 64-bit and 32-bit, with OpenGL and Vulkan | fixed: on | – |
| `hardware.amdgpu.legacySupport.enable` | true, **false** | The newer driver for AMD cards of the HD 7000 and R9 200 time | no | **3** |
| `hardware.amdgpu.opencl.enable` | true, **false** | OpenCL on AMD, for video editors. Large | no | **3** |
| `hardware.bluetooth.enable`, `hardware.bluetooth.powerOnBoot` | **false**, **true** | Bluetooth | yes (1.13.0) | – ; `hardware.bluetooth` |
| `networking.networkmanager.wifi.powersave` | true, false, `null` | Wi-Fi without power saving: steadier network audio | yes (1.13.0) | – ; `tuning.wifiAwake` |
| `services.fwupd.enable` | true, **false** | Firmware updates | fixed: on | – |
| `hardware.opentabletdriver.enable` | true, **false** | Drawing tablets | yes (1.13.0) | – ; `hardware.devices` |
| `programs.streamdeck-ui.enable` | true, **false** | Elgato Stream Deck as a DAW remote | yes (1.13.0) | – ; `hardware.devices` |
| `services.hardware.openrgb.enable`, `hardware.openrazer.enable`, `services.ratbagd.enable` | true, **false** | Lights and buttons of keyboards and mice | no | **3** `hardware.devices` |
| `hardware.xone.enable`, `hardware.xpadneo.enable`, `hardware.steam-hardware.enable` | true, **false** | Game controllers | no | **3** |
| `services.hardware.bolt.enable` | true, **false** | Permission for Thunderbolt devices, among them audio interfaces | on, with GNOME | – |
| `hardware.facter.reportPath` | file | Drivers from a hardware report of one computer, made by `nixos-facter` | no | **3** "ISO for this PC" |
| `virtualisation.vmware.guest.enable`, `services.qemuGuest.enable`, `virtualisation.hypervGuest.enable` | true, false | Better behaviour inside a virtual machine | on, from the installer base | **2** `iso.vmTools`, to switch off |

## 6. Audio

### PipeWire

These go in `services.pipewire.extraConfig.pipewire`:

| Property | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `default.clock.rate` | 44100 to 192000 | Sample rate | yes, `audio.rate` | – |
| `default.clock.allowed-rates` | list | Rates it may switch to without converting | yes (1.11.0) | – ; `audio.allowedRates` |
| `default.clock.quantum` | frames | Normal buffer. 128 at 48 kHz is 2.7 ms | yes, `audio.quantum` | – |
| `default.clock.min-quantum`, `default.clock.max-quantum` | frames | Limits for programs that ask for another buffer | yes (1.8.0) | – ; `audio.minQuantum`, `audio.maxQuantum` |

And next to it:

| Setting | What it does | Now | Add? |
|---|---|---|---|
| `services.pipewire.extraConfig.pipewire` with `context.modules` | Virtual cables, noise removal, an equaliser for your room, 7.1 on headphones, sound over the network | yes (1.11.0) | – ; `audio.modules` |
| `services.pipewire.extraConfig.pipewire-pulse` | Buffers of ordinary desktop programs | no | **3** |
| `services.pipewire.extraConfig.client` with `resample.quality` | 0 to 14, **4**. Higher is cleaner and costs more processor time | yes (1.11.0) | – ; `audio.resampleQuality` |
| `services.pipewire.jack.enable` | JACK programs reach PipeWire without the `pw-jack` command. **Deprecated**: it affects every program. Menu entries that start with `pw-jack` do the same safely | through menu entries (1.11.0) | – ; `audio.jackByDefault` |
| `services.pipewire.raopOpenFirewall` | AirPlay speakers | no | **3** |
| `security.rtkit.enable` | Realtime priority for PipeWire | fixed: on | – |
| `security.pam.loginLimits` | Realtime priority and locked memory for the group `audio` | fixed: 95, unlimited | – |

### Per sound card

These are rules in `services.pipewire.wireplumber.extraConfig`. The builder offers them as "My sound card", on the page Audio:

| Property | Default | What it does | Add? |
|---|---|---|---|
| `api.alsa.headroom` | 0 | Extra room in the buffer. Raise it when a card crackles | yes (1.11.0); `soundCard.headroom` |
| `api.alsa.period-size` | 0 (automatic) | Block size of the card | yes (1.11.0); `soundCard.periodSize` |
| `api.alsa.period-num` | 0 (as many as possible) | Number of blocks | yes (1.11.0); `soundCard.periods` |
| `api.alsa.disable-tsched` | false | Follow the card's interrupts, not a timer | yes (1.11.0); `soundCard.irqMode` |
| `api.alsa.disable-batch` | false | Can lower the delay of USB cards | yes (1.11.0); `soundCard.disableBatch` |
| `session.suspend-timeout-seconds` | 3 | 0: the card never sleeps, so no click or lost first note | yes (1.11.0); `soundCard.neverSleep` |
| `audio.rate`, `audio.format` | automatic | Fix one card to one rate or format | yes (1.11.0); `soundCard.rate`, `soundCard.format` |
| `device.profile` = `pro-audio` | off | All inputs and outputs as they are, without mixing | yes (1.11.0); `soundCard.proAudio` |
| `node.description` | from the card | A readable name | yes (1.11.0); `soundCard.name` |

### Drivers and older cards

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `snd_hda_intel` `power_save=` | seconds, 0 is off | No sleeping of built-in sound | fixed with `maximum` | – |
| `snd_hda_intel` `model=` | from the kernel's list | Built-in sound without headphones or microphone | no | **3** |
| `snd_hda_intel` `enable_msi=`, `position_fix=`, `bdl_pos_adj=` | numbers | Crackles on old chips | no | **3** |
| `snd_usb_audio` `implicit_fb=1` | 0, 1 | USB interfaces that crackle or drift because of their clock | yes (1.11.0) | – ; `soundCard.implicitFeedback` |
| `snd_usb_audio` `quirk_flags=`, `device_setup=` | numbers | Corrections for one USB device | no | **3** |
| `snd_usb_audio` `lowlatency=` | **1** | Already on in the kernel | default | – |
| `hardware.alsa.cardAliases` | names | Fixed order and names of cards | a name, in PipeWire (1.11.0) | – ; `soundCard.name` |
| `hardware.alsa.enablePersistence` | true, false | Keeps mixer levels | fixed: on | – |
| `hardware.alsa.config` | text | Your own `asound.conf` | no | **3** |

### JACK and network audio

| Setting | What it does | Now | Add? |
|---|---|---|---|
| `services.jack.jackd.enable`, `services.jack.jackd.extraOptions` | A JACK server that owns one card | yes (1.11.0) | – ; `audio.jackPeriods` |
| `services.jack.loopback.enable` | Desktop sound beside JACK, through a loopback | yes (1.11.0) | – ; `audio.jackDesktopSound` |
| packages `sonobus`, `jacktrip`, `jamulus` | Playing together over the internet | yes (1.11.0) | – ; the choice "Playing together" |

[musnix](https://github.com/musnix/musnix) is a well-known NixOS module for the same purpose. DAW-OS already does most of what it does: governor, swappiness, limits, plug-in folders, realtime kernel. What it has on top is `rtirq`, `rtcqs` (a system check), `das_watchdog`, and access for the audio group to `/dev/cpu_dma_latency`, `rtc0` and `hpet`. `rtcqs` and the access to `cpu_dma_latency` are in since 1.11.0: `audio.systemCheck`.

## 7. Music software

All are in the pinned release. "Size" is the program with everything it needs, unpacked. Programs share many parts, so the ISO grows by less. "Unfree" needs `"unfree": true`; such programs may not always be passed on in an ISO you share.

| Kind | Packages | Now |
|---|---|---|
| DAWs, free | `ardour` 9.10 (1129 MiB), `lmms` (1638), `qtractor` (678), `zrythm` 1.0 (1899), `rosegarden`, `muse`, `stochas` | search |
| DAWs, unfree | `reaper` 7.86, `bitwig-studio` 6.1, `renoise` 3.5 | search |
| Trackers | `furnace`, `milkytracker`, `schismtracker`, `famistudio` | search |
| Synths | `surge-xt` (672), `cardinal` (2128), `dexed`, `odin2`, `helm`, `geonkick`, `yoshimi`, `zynaddsubfx`, `bespokesynth`; unfree: `vital`, `vcv-rack` | search |
| Samplers and drums | `sfizz-ui`, `drumgizmo`, `hydrogen`, `fluidsynth`, `qsynth`; unfree: `decent-sampler` | search |
| Effects | `lsp-plugins`, `calf`, `x42-plugins`, `zam-plugins`, `dragonfly-reverb`, `airwindows`, `chow-tape-model`, `uhhyou-plugins`, `noise-repellent`, `distrho-ports` | search |
| Guitar | `guitarix` (452), `gxplugins-lv2`, `neural-amp-modeler-lv2`, `proteus` | search |
| Patch bays and mixers | `qpwgraph`, `helvum`, `coppwr`, `raysession`, `patchance`, `pwvucontrol`, `alsa-scarlett-gui`, `ffado-mixer` | partly fixed |
| Sound for the room | `easyeffects`, `jamesdsp` | search |
| Notation and editing | `musescore` (1366), `audacity` 4 (1162), `tenacity`, `sonic-visualiser` | search |
| Live coding | `supercollider`, `sonic-pi`, `puredata`, `plugdata`, `csound`, `chuck`, `faust` | search |
| DJ | `mixxx`, `giada` | search |
| Video and pictures | `obs-studio` (2059), `kdePackages.kdenlive` (2882), `blender` (4942), `gimp` (1891) | search |

**Since 1.11.0** the builder has ready-made choices, with their size: Recording, Electronic, Guitar, Live coding, DJ and Playing together.

## 8. Windows programs

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `wineWow64Packages.*` | `stable` 11.0, `staging` 11.21, `waylandFull` 11.0 | Which Wine. `staging` has more fixes and more risk | yes (1.12.0) | – ; `windows.wine` |
| `yabridge`, `yabridgectl` 5.1.1 | on, off | Windows plug-ins in Linux DAWs. NixOS builds it with its own Wine, 9.21, so plug-ins have a separate folder | yes, `windows.vstBridge` | – |
| `wineasio` | on, off | ASIO for Windows DAWs | yes (1.12.0) | – ; `windows.asio` |
| Wine's registry, `LogPixels` | 96 to 192 | Size of Windows programs on sharp screens | yes (1.12.0) | – ; `windows.scale` |
| `dxvk` 3.1, `vkd3d-proton` 3.0 | on, off | Direct3D through Vulkan. Some plug-in windows need it, some break | `dxvk` in `windows.parts` | – |
| winetricks parts | many | Visual C++, fonts and more. The builder knows six | yes, `windows.parts` | **2** more parts, such as `dotnet48`, `gdiplus` |
| `boot.binfmt.registrations` | on, off | Start `.exe` files directly | fixed: on | – |
| `ntsync` | on, off | Windows-style waiting in the kernel, faster | fixed: on | – |
| `bottles`, `lutris`, `heroic` | packages | A separate Wine for each program | yes (1.12.0) | – ; `windows.manager` |
| `programs.steam.enable`, `programs.gamemode.enable`, `programs.gamescope.enable` | true, **false** | Games. Steam is unfree | no | **3** `extras.games` |
| `virtualisation.libvirtd.enable`, `programs.virt-manager.enable` | true, **false** | Real Windows in a virtual machine, with your own licence | no | **3** `extras.virtualMachines` |

## 9. Desktop and looks

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `services.desktopManager.gnome.enable`, `services.desktopManager.plasma6.enable`, `services.xserver.desktopManager.xfce.enable` | | The three desktops of DAW-OS. XFCE is the lightest | yes, `desktop` (XFCE: 1.12.1) | – |
| `services.desktopManager.cosmic.enable`, `services.xserver.desktopManager.cinnamon.enable`, `services.xserver.desktopManager.mate.enable`, `services.xserver.desktopManager.lxqt.enable`, `services.desktopManager.budgie.enable`, `services.desktopManager.pantheon.enable` | true, **false** | Other desktops. LXQt is as light as XFCE | no | **3** |
| `programs.hyprland.enable`, `programs.niri.enable`, `programs.sway.enable`, `programs.labwc.enable` | true, **false** | Window managers for the keyboard. They come without settings or a look | no | **3** |
| Colours, fonts, icons, pointer, panel, glass, macOS style | | | yes, `theme.*`, `icons.*` | – |
| `services.displayManager.autoLogin.enable` | true, false | Sign in without a password. On for the live system | yes (1.14.0) | – ; `install.autoLogin` |
| `services.displayManager.defaultSession` | name | Which session starts | no | – |
| `services.desktopManager.gnome.extraGSettingsOverrides`, `programs.dconf.profiles` | any GNOME setting | Night light, scaling, window buttons, hot corner | a short list (1.12.0) | – ; `desktopSettings` |
| `environment.gnome.excludePackages`, `environment.plasma6.excludePackages`, `environment.xfce.excludePackages` | packages | Leaves out programs of the desktop | yes (1.12.0) | – ; `desktopRemove` |
| `fonts.packages`, `fonts.enableDefaultPackages` | packages | More scripts. `noto-fonts-cjk-sans` for Chinese, Japanese and Korean is 62 MiB | yes (1.12.0) | – ; `fonts.extra` |
| `fonts.fontconfig.hinting.style`, `fonts.fontconfig.subpixel.rgba` | **`slight`**, **`none`** | Sharpness of text | no | **3** |
| `xdg.mime.defaultApplications` | program per file type | What opens a WAV, MP3 or MIDI file | yes (1.12.0) | – ; `defaultApps` |
| `services.orca.enable`, `services.speechd.enable` | true, **false** | Screen reader and speech | on, with GNOME | – |
| `programs.firefox.policies`, `programs.firefox.languagePacks` | many | Start page, extensions, no telemetry, browser language | yes (1.12.0) | – ; `browser` |
| `services.flatpak.enable`, `programs.appimage.enable`, `programs.appimage.binfmt` | true, **false** | Programs from Flathub, and AppImage files that start with a click | yes (1.8.0) | – ; `extras.flatpak`, `extras.appimage` |

## 10. Language, user and network

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `time.timeZone`, `i18n.defaultLocale`, `services.xserver.xkb.layout` | | Time zone, language, keyboard | yes, `locale.*` | – |
| `i18n.extraLocaleSettings` | per kind | English menus with Dutch dates and A4 paper | yes (1.8.0) | – ; `locale.formats` |
| `i18n.extraLocales` | list, or `"all"` | More languages to choose after the start | yes (1.12.0) | – ; `locale.more` |
| `services.xserver.xkb.options` | such as `caps:escape`, `compose:ralt` | Special keys | yes (1.12.0) | – ; `locale.keyboardOptions` |
| `i18n.inputMethod.enable`, `i18n.inputMethod.type` | `ibus`, `fcitx5` | Typing Chinese, Japanese and Korean | yes (1.12.0) | – ; `locale.inputMethod` |
| `time.hardwareClockInLocalTime` | true, **false** | Right time next to Windows on the same computer | no | **1** in the installer |
| `networking.hostName` | | Name of the computer | yes, `name` | – |
| `users.users.<name>.initialHashedPassword` | hash | Password of a user in the image. **Anyone with the ISO can read it** | live user has none | – |
| `users.users.<name>.openssh.authorizedKeys.keys` | public keys | Sign in from another computer without a password | no | **3** `remote.sshKeys` |
| `services.openssh.enable` | true, false | Remote access. On in NixOS's own ISOs, off in DAW-OS | fixed: off | **3** with the above |
| `networking.networkmanager.ensureProfiles.profiles` | | Wi-Fi set up beforehand. **The password can be read in the ISO** | no | – |
| `networking.firewall.allowedTCPPorts`, `networking.firewall.allowedUDPPorts` | numbers | Openings for network audio. The firewall is on | yes (1.12.0) | – ; `network.openPorts` |
| `networking.proxy.default` | address | School or company network | no | **3** |
| `services.avahi.enable`, `services.printing.enable` | true, false | Finding devices on the network, printing | yes (1.12.0) | – ; `extras.printing` |
| `programs.kdeconnect.enable`, `programs.localsend.enable` | true, **false** | Phone and file sharing. TwinDesk covers this | no | – |

### Keeping things between live starts

The live system forgets everything when it stops. NixOS has no switch for this, but the builder could add it (**2**, `live.persistence`): a second partition on the stick with a fixed label, mounted on the home folder when it is there. NixOS accepts such a mount in the DAW-OS image; it has not been started. The memory for changes to programs (`/nix/.rw-store`) can get a size limit in the same way.

## 11. Installing on a disk

`daw-os-install` asks for the disk, user, computer name, password, time zone and keyboard. It always makes a start partition and one Btrfs partition, and erases the disk.

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| `boot.initrd.luks.devices` | per disk | **Encryption** with a password at the start | yes (1.14.0) | – ; `install.encrypt` |
| `boot.initrd.luks.devices.<name>.bypassWorkqueues` | true, **false** | Less delay for encrypted SSDs | yes (1.14.0) | – ; with the above |
| `boot.initrd.systemd.fido2.enable`, `boot.initrd.systemd.tpm2.enable` | on by default | Unlock with a key or the computer's TPM chip | no | **3** |
| `fileSystems`, or [disko](https://github.com/nix-community/disko) (in NixOS as a package, 1.13) | Btrfs, ext4, XFS, more disks | Layout as a file. `disko-install` does the whole installation from it | fixed: Btrfs | **1** `install.layout` |
| `services.snapper.configs`, `services.btrfs.autoScrub.enable` | | Snapshots of your projects, so you can go back | yes (1.14.0) | – ; `install.snapshots` |
| `swapDevices` | size | Swap on disk. Needed for hibernation | yes (1.14.0) | – ; `install.swap` |
| Next to Windows | | Installing in free space, without erasing | yes (1.15.0) | – ; `install.besideWindows` |
| `boot.loader.systemd-boot.enable`, `boot.loader.grub.enable`, `boot.loader.limine.enable`, `boot.loader.refind.enable` | | Which start menu the installed system has | yes (1.14.0) | – ; `install.bootLoader` |
| `boot.loader.systemd-boot.windows` | | Windows in the start menu | yes (1.15.0) | – ; with "next to Windows" |
| `boot.loader.limine.style.wallpapers`, `boot.loader.grub.theme` | | Your branding in the installed start menu | yes (1.14.0) | – ; `install.bootLoader` |
| `boot.loader.systemd-boot.configurationLimit` | number | How many older versions stay in the menu | fixed: 10 | **3** |
| `boot.loader.systemd-boot.bootCounting.enable` | true, **false** | Goes back by itself after a failed update | fixed: on | – |
| `system.autoUpgrade.enable` and `.dates`, `.flake`, `.allowReboot` | | Updates by themselves. Not wanted during a session, so with a fixed time and no restart | yes (1.14.0) | – ; `install.autoUpdate` |
| `calamares-nixos` | package, 2072 MiB unpacked | NixOS's own graphical installer. It writes a standard NixOS, **not DAW-OS**, unless its scripts are rewritten | no | **3**; a window around `daw-os-install` is less work |
| `boot.initrd.systemd.repart.enable`, `systemd.repart.enable` | | Makes or grows partitions at the first start | no | **3** |
| Installing without questions | answers in a file | For several of the same computers. The options are there for tests already | tests only | **2** `install.answers` |

## 12. Security and privacy

| Setting | Values | What it does | Now | Add? |
|---|---|---|---|---|
| Secure Boot, live ISO | | **Not possible in general.** There is no NixOS start file signed with a key that computers know ([discussion, November 2026](https://discourse.nixos.org/t/nixos-uefi-signed-iso-files/80995)). Only with your own key in each computer | no | – |
| `boot.loader.limine.secureBoot.enable`, `.autoGenerateKeys`, `.autoEnrollKeys.enable` | true, **false** | Secure Boot **for the installed system**, with your own keys. Part of NixOS | yes (1.14.0) | – ; `install.secureBoot` |
| [lanzaboote](https://github.com/nix-community/lanzaboote) | separate project | The same for systemd-boot | no | alternative |
| `networking.firewall.enable` | **true** | Blocks connections from outside | default | – |
| `security.apparmor.enable` | true, **false** | Limits for programs. Few ready-made rules in NixOS | no | **3** |
| `security.sudo.wheelNeedsPassword` | **true**, false | The live user needs no password | fixed | – |
| `security.lockKernelModules`, `security.protectKernelImage` | true, **false** | Stricter kernel. The first breaks devices plugged in later | no | – |
| `environment.memoryAllocator.provider` | **`libc`**, `mimalloc`, `scudo` and others | Other memory handling. The secure ones are slower | no | – |
| `networking.stevenblack.enable` | true, **false** | Blocks advertising addresses | no | **3** |
| `services.journald.settings` | | How long logs are kept | fixed: kept | – |

## 13. Smaller images and faster builds

| Setting | Effect | Now | Add? |
|---|---|---|---|
| `documentation.enable`, `documentation.nixos.enable`, `documentation.man.enable` | Leaves out manuals. The installer base forces the first two on, so they need `lib.mkForce false`. GNOME and KDE link the manuals of programs all the same, so `/share/man` has to be removed as well | yes (1.8.0) | – ; `iso.manuals` |
| `boot.supportedFilesystems.zfs = false` | Leaves out ZFS | yes (1.8.0) | – ; `storage.filesystems` |
| `environment.defaultPackages` | GParted, Firefox, Vim, graphics test programs | yes (1.8.0) | – ; `iso.rescueTools` |
| `services.speechd.enable`, `fonts.enableDefaultPackages`, `xdg.sounds.enable` | Small savings | default | **3** |
| `hardware.enableRedistributableFirmware = false` | A large saving, but Wi-Fi, graphics and sound fail on many computers | on | – |
| `system.forbiddenDependenciesRegexes` | Stops the build when something unwanted gets in | no | **2** check in the builder |
| `system.etc.overlay.enable`, `services.userborn.enable`, `system.nixos-init.enable` | A start-up without Perl or Bash. New, and the first is marked experimental | no | – |
| `nix.settings.substituters`, `nix.settings.trusted-public-keys` | A cache of your own (Cachix, Attic), so that the realtime kernel is compiled once and downloaded afterwards | yes (1.13.0) | – ; page Maintain |
| `nix.settings.max-jobs`, `nix.settings.cores` | How hard the building PC works | yes (1.13.0) | – ; page Maintain, not in the profile |
| `nix.buildMachines` | Builds on another PC | no | **3** |

What takes space can be seen with `nix path-info -rsSh` or the program `nix-tree`. **Add, priority 1:** show the 20 largest parts after each build.

## 14. Other kinds of image

The same settings can give more than an ISO. NixOS makes these through `system.build.images.<name>`; the command is `nixos-rebuild build-image --image-variant <name>`.

| Name | Result | Use for DAW-OS |
|---|---|---|
| `iso`, `iso-installer` | Disc or stick | Now |
| `raw-efi`, `raw` | Disk image, written to a stick or SSD | yes, `raw-efi` (1.17.0): a stick that keeps your work |
| `qemu-efi`, `qemu` | QCOW2 for QEMU and Proxmox | **3**: trying it out |
| `virtualbox`, `vagrant-virtualbox`, `vmware`, `hyperv` | Ready-made virtual machine. `hyperv` works with Windows 11 Pro | yes, `hyperv` and `virtualbox` (1.17.0): try DAW-OS inside Windows |
| `kexec` | Starts from a running Linux without a stick | – |
| `sd-card` | Card for ARM boards | – ; DAW-OS is x86 only |
| `proxmox`, `lxc`, `amazon`, `azure`, `google-compute`, `oci` and other cloud formats | Servers | – |
| `image.repart.*` | Partitions made by systemd, with a checked, read-only system (`image.repart.verityStore.enable`) | **3**: for updates as whole images |
| Network start (`netboot`) | Start over the network | **3**: classrooms |

These build from a normal system, not from the live one: `hosts/iso.nix` cannot be used for them unchanged. A virtual machine is for looking around, not for low-latency audio.

## 15. Testing, records and maintenance

| Feature | How | Now | Add? |
|---|---|---|---|
| Start test in a virtual machine | `tests/smoke.py` | yes | **2** also test each extra menu entry |
| The same result twice | `flake.lock`; compare with `diffoscope` | lock yes, compare no | **3** |
| List of all software | `software_list.py`; `sbomnix` writes the standard formats CycloneDX and SPDX | in releases, and `CycloneDX` beside each ISO (1.17.0) | – |
| Known security problems | `vulnix` | no | **3** report after an update: it downloads a large list, and also names problems that do not matter here |
| What changed since the last ISO | `nix store diff-closures`, `nvd` | on update | – |
| Signature | SSH key; `minisign` or `cosign` are others | in releases | – |
| Forced checks | `assertions`, as in `lib/profile.nix` | yes | – |
| Several profiles side by side | One `profile.json` per edition | yes (1.9.0) | – ; `profiles/<name>.json` |
| Your own NixOS module | A file `payload/custom.nix`: every option of NixOS without waiting for the builder | yes (1.9.0) | – ; `customModule` |

The last one matters most for experts: with one text field in the builder, all 26,323 options are within reach, and the builder needs a page only for the common ones.

## 16. What a builder has to guard against

| Rule | Reason |
|---|---|
| Use `lib.mkForce` for what the installer base sets | It sets manuals, SSH, file systems, menu time and more itself |
| All menu entries need the same `isoImage.volumeID` | NixOS stops the build otherwise |
| ZFS off with the kernels `zen`, `latest`, `realtime` | ZFS often lags behind new kernels |
| Warn before `realtime`, NVIDIA and any `structuredExtraConfig` | They are compiled on your PC |
| No passwords, Wi-Fi keys or licences in any setting | Anyone with the ISO can read them |
| Show "may not be shared" with unfree programs, firmware and plug-in installers | Licences |
| One power service at a time: DAW mode, TLP, TuneD, auto-cpufreq | They undo each other |
| Settings for one computer (NVIDIA Prime, core numbers, sound-card names) in the installer or marked "for this PC" | Another PC would fail or ignore them |
| Say what is measured and what is not | Many tuning tips have no effect |

## 17. Proposed `profile.json`

The phases, and the final names of some keys, are in [update.md](update.md). Where the two differ, that file counts.

Only new keys, with the defaults that keep today's image. Keys of priority 1 and the most useful of 2:

```json
{
  "kernel": "default",
  "boot": {
    "timeout": 10,
    "splashTheme": "bgrt",
    "memtest": true,
    "entries": []
  },
  "iso": {
    "compression": "release",
    "manuals": true,
    "rescueTools": true,
    "files": [],
    "offlinePackages": []
  },
  "storage": { "filesystems": ["btrfs", "ext4", "ntfs", "exfat", "xfs", "zfs"] },
  "hardware": { "graphics": "auto", "bluetooth": true, "devices": [] },
  "audio": {
    "minQuantum": 32,
    "maxQuantum": 2048,
    "jackByDefault": false,
    "resampleQuality": 4,
    "card": { "match": "", "headroom": 0, "periodSize": 0, "neverSleep": false, "proAudio": false }
  },
  "windows": { "wine": "stable", "scale": 100 },
  "locale": { "formats": "", "more": [] },
  "extras": { "flatpak": false, "appimage": false },
  "install": { "encrypt": "ask", "layout": "btrfs", "swap": 0, "bootLoader": "auto" },
  "customModule": ""
}
```

`boot.entries` could then hold, for example:

```json
[
  { "name": "Zen kernel", "kernel": "zen" },
  { "name": "Safe graphics", "parameters": ["nomodeset"] }
]
```

Each key needs the same four parts as the present ones: a default and a check in `lib/profile.nix`, the same check in `tools/studio/rules.py`, a control on the page, and a test.

### The same in Nix

A part of it as it would look in a module. NixOS accepts this file together with `hosts/iso.nix`: the complete plan for the ISO was worked out without errors. The ISO itself was not built.

```nix
{ lib, pkgs, ... }:
{
  # Start menu: one ISO, three ways to start.
  boot.loader.timeout = lib.mkForce 5;
  isoImage.prependToMenuLabel = "Start ";
  specialisation.zen.configuration = {
    isoImage.configurationName = "Zen kernel";
    boot.kernelPackages = lib.mkForce pkgs.linuxPackages_zen;
  };
  specialisation.safe.configuration = {
    isoImage.configurationName = "Safe graphics";
    boot.kernelParams = [ "nomodeset" ];
  };

  # Smaller, and quicker to build. ZFS often lags behind a kernel as new as Zen.
  isoImage.squashfsCompression = lib.mkForce "zstd -Xcompression-level 12";
  documentation.enable = lib.mkForce false;
  documentation.nixos.enable = lib.mkForce false;
  boot.supportedFilesystems.zfs = lib.mkForce false;
  boot.supportedFilesystems.exfat = true;

  # Files that Windows can read on the stick.
  isoImage.contents = [
    {
      source = pkgs.writeText "READ-ME.txt" "Start the computer from this stick.";
      target = "/READ-ME.txt";
    }
  ];

  # Sound cards: never sleep, a little extra room in the buffer.
  services.pipewire.wireplumber.extraConfig."51-daw-os-card"."monitor.alsa.rules" = [
    {
      matches = [ { "node.name" = "~alsa_output.*"; } ];
      actions.update-props = {
        "api.alsa.headroom" = 64;
        "session.suspend-timeout-seconds" = 0;
      };
    }
  ];

  # More ways to get programs.
  services.flatpak.enable = true;
  programs.appimage = {
    enable = true;
    binfmt = true;
  };
}
```

### Order of work

| Step | Contents | Why in this order |
|---|---|---|
| 1 | `boot.timeout`, `iso.compression: balanced`, `iso.manuals`, `storage.filesystems`, `extras.*`, `kernel: zen` | Small changes, no compiling, quick to test |
| 2 | `customModule`, several profiles | Opens everything else for experts |
| 3 | `boot.entries` | Needs the start test for every entry |
| 4 | `audio.card.*`, `audio.minQuantum`, `windows.scale`, software bundles | Needs tests with real sound cards |
| 5 | `hardware.graphics` with NVIDIA, a cache of your own | Long compile times, licences |
| 6 | `install.*`: encryption, layout, next to Windows, Secure Boot | Can erase disks, so the most testing |
| 7 | `raw-efi`, `hyperv` and `virtualbox` images | New hosts beside `hosts/iso.nix` |

## 18. How this was checked, and sources

- **Option names**: every NixOS option in the tables was looked up by a script in the options list of the pinned release, or in the ISO module for `isoImage.*`. Package names were looked up in its package list, and sizes and "ready" in the cache of NixOS.
- **Kernel parameters**: looked up in the documentation of kernel 6.18, or in the driver's source where they are not listed there.
- **Present values** ("Now"): read from this project's modules, and for GNOME from the worked-out configuration of the live ISO.
- **New settings together**: NixOS worked out complete plans for the DAW-OS image with extra menu entries (Zen, safe graphics, `scx_bpfland`), no manuals, no ZFS, NVIDIA 620.73 with the open module, a mount that keeps the home folder, Flatpak, AppImage and sound-card rules; and for the installed system with encryption, Limine with Secure Boot, and snapshots.
- **Compression**: measured, with nothing else running.

Not checked: no ISO was built or started with the new settings, and nothing was measured with a sound card. Effects on sound come from the sources below.

- NixOS 26.11 source, options list and package list of the pinned release: [releases.nixos.org](https://releases.nixos.org/nixos/26.11/nixos-26.11.3221.1fbe61b5b277). The ISO itself: `nixos/modules/installer/cd-dvd/iso-image.nix`, `installation-cd-base.nix`, `installation-cd-graphical-base.nix`, `nixos/lib/make-iso9660-image.nix`; other images: `nixos/modules/image/images.nix`
- Kernel 6.18: [kernel parameters](https://github.com/torvalds/linux/blob/v6.18/Documentation/admin-guide/kernel-parameters.txt), [sound drivers](https://github.com/torvalds/linux/blob/v6.18/Documentation/sound/alsa-configuration.rst), [memory settings](https://github.com/torvalds/linux/blob/v6.18/Documentation/admin-guide/sysctl/vm.rst), [realtime configuration](https://docs.kernel.org/core-api/real-time/kernel-configuration.html)
- PipeWire: [properties](https://man.archlinux.org/man/extra/pipewire/pipewire-props.7.en)
- [musnix](https://github.com/musnix/musnix), [FOSDEM 2026 talk on music production](https://archive.fosdem.org/2026/events/attachments/BDLTM7-get-the-most-out-of-linux-for-music-production/slides/267505/get_the_m_wf1d0r3.pdf), [nixos-generators](https://github.com/nix-community/nixos-generators), [disko-install](https://github.com/nix-community/disko/blob/master/docs/disko-install.md), [lanzaboote](https://github.com/nix-community/lanzaboote), [CachyOS kernels for NixOS](https://github.com/xddxdd/nix-cachyos-kernel), [NixOS wiki on live images](https://wiki.nixos.org/wiki/Creating_a_NixOS_live_CD/en)
- This project: `nixdaw/lib/profile.nix`, `nixdaw/modules/`, `nixdaw/hosts/`, `nixdaw/docs/08-performance.md`
