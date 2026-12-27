# Installation guide

Install the ISO DAW Builder on Windows 11 or Linux, make an ISO, and start it from a USB stick.

| You have | Use | What you do |
| --- | --- | --- |
| Windows 11 | [A. Windows installer](#a-windows-installer) | Double-click, and answer a few questions |
| Windows 11 with Ubuntu in WSL | [B. Ubuntu terminal](#b-ubuntu-terminal-in-wsl) | Copy three commands |
| Linux on the machine itself | [C. Linux](#c-linux) | Copy three commands |

All three install the same builder. It is a page in your own browser, served by your own computer. A and B both build in Linux inside Windows (WSL 2), so they share one installation if you use both.

**You need:**

| | At least | Better |
| --- | --- | --- |
| Processor | 64-bit Intel or AMD | 4 processors or more |
| Memory | 8 GB | 16 GB on a Windows PC, so that WSL can have 8 |
| Free disk space | 30 GB (on `C:` for Windows) | 60 GB |
| Internet | about 5 GB for the first build | |
| USB stick | 8 GB | |

## A. Windows installer

1. [Download iso-daw-builder.zip](https://github.com/SannyGrooves/Nix-DAW-OS/raw/main/iso-daw-builder/iso-daw-builder.zip) (3 MB) and extract all of it.
2. Double-click **Install ISO DAW Builder.cmd** and choose **1**. Windows may warn about an unknown publisher, because the installer is not signed.
3. **Only if WSL was not there yet:** restart the PC, open **Ubuntu** from the Start menu once to choose a user name and password, and double-click **Install ISO DAW Builder.cmd** again.
4. Start **ISO DAW Builder** from the Start menu. Keep its window open while you work.

The installer asks before it adds WSL or Nix. Next: [limit the memory of WSL](#limit-the-memory-of-wsl), then [make your ISO](#make-your-iso).

## B. Ubuntu terminal in WSL

No Ubuntu yet? In PowerShell as administrator, then restart if asked:

```powershell
wsl --install -d Ubuntu
```

`Ubuntu-24.04` works too. In Ubuntu:

```bash
sudo apt update && sudo apt install -y curl git
curl -fsSL https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/installer/linux/get.sh | bash
~/.local/bin/iso-daw-builder --open
```

The last command opens the page in your Windows browser. If nothing opens, copy the address it prints.

The second line downloads the newest builder and installs it in `~/iso-daw-builder`. It leaves a clone that you already have alone. You can also [read the script](../installer/linux/get.sh) first.

This way makes no icon in the Windows Start menu. Run the installer of [A](#a-windows-installer) if you want one.

## C. Linux

On Ubuntu 22.04 or newer, or Debian 12 or newer:

```bash
sudo apt update && sudo apt install -y curl git
curl -fsSL https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/installer/linux/get.sh | bash
~/.local/bin/iso-daw-builder --open
```

On another distribution, install Git, Python 3.10 or newer, curl and xz yourself; the rest is the same. The builder is also in your application menu.

Run these as your own user, not with `sudo` in front of `bash`. It asks for your password when it installs Nix. Building needs no password.

## Limit the memory of WSL

For A and B. WSL may take half of the PC's memory, and during a build it does; Task Manager shows it as `vmmemWSL`. To keep Windows quick, put this in `%UserProfile%\.wslconfig`:

```ini
[wsl2]
memory=8GB
processors=4
```

Then run `wsl --shutdown` in PowerShell once. That stops everything in WSL, also a running build. 8 GB is enough to build and for the boot test. ([All settings, from Microsoft](https://learn.microsoft.com/windows/wsl/wsl-config))

## The maintenance menu

It installs or repairs, updates from GitHub, deletes temporary and unused files, and checks the computer. It also works when the builder does not start.

| Where | How to open it |
| --- | --- |
| Windows | **ISO DAW Builder Maintenance** in the Start menu, or double-click **Install ISO DAW Builder.cmd** in the download |
| Linux or Ubuntu | `~/.local/bin/iso-daw-builder --menu` |

**Delete temporary and unused files** shows everything with its size, and asks before each group:

| Group | What it is |
| --- | --- |
| Temporary files | What an installation, update, upload, boot test or export left behind when it stopped |
| Older folders | Folders the installer put aside. When one holds something that the builder does not have, you have to type `DELETE` |
| Unused installers | Programs and plug-ins from earlier ISOs that are not in your settings any more |
| Old builds | Files of Nix, often the most space. The next export downloads about 5 GB again |

Your settings, and installers that the settings name, always stay. If the settings themselves are missing, no installer is deleted. In WSL the space comes free for Linux; the file on your Windows disk that holds Linux does not get smaller by itself.

## Check, update, remove

In Linux or Ubuntu:

| Command | What it does |
| --- | --- |
| `~/.local/bin/iso-daw-builder --check` | Looks at memory, disk, Nix, virtualisation and the connection, and says how to repair what is wrong. Changes nothing |
| `~/.local/bin/iso-daw-builder --update` | Gets the newest version from GitHub. Close the builder first |
| `~/.local/bin/iso-daw-builder --clean` | Deletes temporary and unused files, after questions. `--clean --list` only shows them |
| `~/.local/bin/iso-daw-builder --remove` | Removes the builder and keeps your settings in `~/iso-daw-builder-settings`. Add `--everything` to delete those too |

After installing with **A**, update with **ISO DAW Builder Maintenance** in the Start menu, and remove under **Settings > Apps > ISO DAW Builder**.

The builder shows its version at the top of its page. When it starts, it asks GitHub for the newest version number and shows a line when yours is older; it sends nothing about you or your settings. An older builder does not have what came later: the MacOSStyle theme needs 1.6.0 or newer.

An update keeps your settings, pictures, added programs and history. Removing leaves exported ISO files, WSL, Ubuntu and Nix in place. The builder is in `~/iso-daw-builder`, so you may delete the folder you downloaded.

## Make your ISO

Go through the pages on the left, then choose **Export bootable ISO**. The first build takes the longest. The ISO goes to your Windows Downloads folder, or to the folder you choose.

Without the page, for people who change the code:

```bash
cd ~/iso-daw-builder                                  # or nixdaw/ in your clone
scripts/build-iso.sh /mnt/c/Users/<you>/Downloads     # 28 minutes on 2 processors, after the downloads
scripts/test-iso.sh                                   # the full boot test
```

[Guide 04](04-iso-builder.md) lists every setting.

## Write the USB stick and boot

1. **If the PC uses BitLocker, save the recovery key first** (<https://account.microsoft.com/devices/recoverykey>). Changing firmware settings can make Windows ask for it.
2. On Windows, write the `.iso` with **balenaEtcher**, or **Rufus** in *DD Image* mode. This erases the stick.
3. In the PC firmware, turn **Secure Boot off**: the NixOS ISO is not signed.
4. Boot from the stick using the firmware's boot menu key (often F12, F11, F9 or Esc).

The live system logs in as `nixos` without a password and does not lock. Nothing you change is kept after shutdown. Turn Secure Boot back on when you return to Windows.

Reference: <https://wiki.nixos.org/wiki/Installing_NixOS_from_a_USB_stick>

## Install on a disk

Start the PC from the stick and choose **Install DAW-OS** in the menu, or run `sudo daw-os-install`. **Everything on the disk you choose is erased**, also Windows, unless you choose the free space of that disk ([next to Windows](04-iso-builder.md#next-to-windows)). Back up first.

It shows each disk with its size and contents, and asks for the disk, your user name, computer name, password, time zone and keyboard, whether to encrypt the disk, and whether to change what the maker of the ISO chose, such as the file system ([guide 04](04-iso-builder.md#installing)). Nothing changes until you type the disk's name a second time. It needs a disk of at least 32 GB and an internet connection, because it downloads what the ISO does not hold.

Afterwards the project is in `/etc/nixos` on the new system. Change `profile.json` there, then:

```bash
cd /etc/nixos && sudo git add -A && sudo nixos-rebuild switch --flake .#installed
```

**If an update does not start:** on a PC with UEFI the start menu tries a new version three times and then goes back to the one before it. On an older PC with BIOS, choose the older version in the start menu yourself. An update that starts but misbehaves is undone with `sudo nixos-rebuild switch --rollback`.

**If you encrypt the disk,** you type its password at every start, on the keyboard you chose. A wrong one can be typed again, and waiting does no harm. Nobody can recover that password. Make the copy of the start of the disk that the installer shows at the end, on a USB stick.

## Problems

Run `~/.local/bin/iso-daw-builder --check` first. If installing itself failed, install again: since version 1.5.1 the installer recovers a half-finished installation, gives the old folder another name, and uses your settings from it.

| You see | Do this |
| --- | --- |
| The ISO does not have your last changes | Look at its date. If there was an ISO with that name in the folder already, builders before 1.6.3 left the old one there. Give each export its own **Version** under **Name and look** |
| WhiteSur or Tahoe is not in the ISO, or **MacOSStyle theme** is not on the page **Icons and theme** | The builder is older than 1.6.0. [Update it](#check-update-remove), choose the theme again and export a new ISO |
| "iso-daw-builder exists and is something else" | An installer older than 1.5.1. Download the zip again, or use the commands of [B](#b-ubuntu-terminal-in-wsl) |
| "The builder is not complete" or "start.sh: not found" | Choose **1** in [the maintenance menu](#the-maintenance-menu), or install again |
| "destination path 'Nix-DAW-OS' already exists" | You have a clone already. The commands of [B](#b-ubuntu-terminal-in-wsl) do not need one |
| "uses WSL 1" | `wsl --set-version Ubuntu 2` in PowerShell, then install again |
| "systemd is off" | Put the lines `[boot]` and `systemd=true` in `/etc/wsl.conf` in Ubuntu, run `wsl --shutdown` in PowerShell, and open Ubuntu again |
| The boot test is very slow | Turn on virtualisation in the PC's firmware settings, and do not set `nestedVirtualization=false` in `.wslconfig`. Until then use the quick test |
| "Your user may not use hardware virtualisation yet" | `sudo usermod -aG kvm $USER`, then log in again (WSL: `wsl --shutdown`) |
| Windows gets slow during a build | [Limit the memory of WSL](#limit-the-memory-of-wsl) |
| "cp: error writing /tmp/...: No space left on device" while updating | An installer older than 1.6.3, with many plug-ins. Your files are still there. Download the zip again, or use the commands of [B](#b-ubuntu-terminal-in-wsl) |
| Your settings are gone | Install again and answer **y** when it offers a copy. The copies are in `~/.local/share/iso-daw-builder/settings`. Added programs and plug-ins are not in them. To take a program off the list, use **Remove** in the builder, and do not delete files in its folder |
| The disk is full | **Maintain > Clean up** in the builder, or **3** in [the maintenance menu](#the-maintenance-menu) |
| The browser stays empty | Read the last lines in the builder's own window |

## What was tried

- **Way C** in a clean Ubuntu 24.04 container on 23 December 2026: installing, `--check`, starting, `--update` and `--remove` worked, and the builder calculated a complete build. Nix was installed there without systemd, and the ISO itself was not built in that test.
- A half-finished installation was recovered in a clean Ubuntu 26.04 container on 24 December 2026.
- **Way B** has the same commands. Opening the Windows browser was tested with a stand-in, not on Windows.
- **Way A:** the script passes its tests on a Windows machine at GitHub, with a stand-in for WSL. A complete installation on a real Windows PC was not recorded.
- **The disk installation** was tested on a virtual disk, not on a real PC.
