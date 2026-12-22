# Set up on Windows 11 (WSL Ubuntu + Nix)

The ISO is a Linux system, so it is built inside WSL. These WSL steps follow the Microsoft and NixOS documentation; they were **not run on a Windows PC** while writing this. The builds and tests were run on plain Linux.

## What you need

| Item | Guidance |
|---|---|
| Windows 11 with virtualisation enabled in the PC firmware | needed for WSL 2 |
| Free disk space | 60 GB is a comfortable start: the system is about 11 GiB unpacked, each ISO 4 to 4.5 GiB |
| Memory | 16 GB recommended if you run the boot test (it gives the VM 4.6 GB) |
| USB stick | 8 GB or more |

## 1. WSL and Ubuntu

In PowerShell as administrator:

```powershell
wsl --install -d Ubuntu
wsl --version
```

WSL may use half of the PC's memory, and during a build it does: Linux keeps the files it reads in memory. In Task Manager that is `vmmemWSL`. If Windows gets slow, create `%UserProfile%\.wslconfig` and then run `wsl --shutdown`, which stops everything in WSL:

```ini
[wsl2]
memory=8GB
processors=4
```

8 GB is enough to build. The boot test starts a computer of 4.6 GB inside it, and the installation test one of 6 GB. ([Microsoft's list of settings](https://learn.microsoft.com/windows/wsl/wsl-config))

Enable systemd inside Ubuntu (`/etc/wsl.conf`):

```ini
[boot]
systemd=true
```

Then run `wsl --shutdown` in PowerShell and open Ubuntu again.

Reference: <https://learn.microsoft.com/windows/wsl/wsl-config>

## 2. Nix

In Ubuntu:

```bash
sudo apt update && sudo apt install -y curl git unzip xz-utils
curl --proto '=https' --tlsv1.2 -L https://nixos.org/nix/install | sh -s -- --daemon
# open a new terminal, then:
mkdir -p ~/.config/nix
echo 'experimental-features = nix-command flakes' >> ~/.config/nix/nix.conf
nix --version
```

Reference: <https://nixos.org/download/>

## 3. Hardware virtualisation for the test VM

```bash
ls -l /dev/kvm
sudo usermod -aG kvm "$USER"      # then: wsl --shutdown, and reopen
```

Without `/dev/kvm` everything still builds; only the boot test becomes very slow.

## 4. Get the project

**The quick way:** the zip made by `scripts/package-builder.sh` has *Install ISO DAW Builder.cmd*. It does steps 1 to 4 for you, asks before each change, and puts the builder in the Start menu. The rest of this step is the way by hand.

Clone it into the **Linux** file system, not under `/mnt/c` (much slower, and Windows does not keep Linux file permissions).

```bash
cd ~ && git clone https://github.com/SannyGrooves/Nix-DAW-OS
cd Nix-DAW-OS/nixdaw
git config --global user.name  "Your Name"          # once, so that commits work
git config --global user.email "you@example.com"
```

All commands in these guides run from this `nixdaw/` folder. The flake takes the released NixOS 26.11 packages; your `Nix-DAW` repository (a copy of `nixpkgs`) is not used.

## 5. Build and test

To brand the system first, run `scripts/studio.sh`, open the address it prints and press **Export bootable ISO**. Or build from the command line:

```bash
scripts/build-iso.sh /mnt/c/Users/<you>/Downloads     # release compression: 28 minutes on 2 cores
scripts/test-iso.sh
```

## 6. Write the USB stick and boot

1. **If the PC uses BitLocker, save the recovery key first** (<https://account.microsoft.com/devices/recoverykey>). Changing firmware settings can make Windows ask for it.
2. On Windows, write the `.iso` with **balenaEtcher**, or **Rufus** in *DD Image* mode. This erases the stick.
3. In the PC firmware, turn **Secure Boot off**: the NixOS ISO is not signed.
4. Boot from the stick using the firmware's boot menu key (often F12, F11, F9 or Esc).

The live system logs in as `nixos` without a password and does not lock. Nothing you change is kept after shutdown. Turn Secure Boot back on when you return to Windows.

Reference: <https://wiki.nixos.org/wiki/Installing_NixOS_from_a_USB_stick>

## 7. Install on a disk

Start the PC from the stick and choose **Install DAW-OS** in the menu, or run `sudo daw-os-install`. **Everything on the disk you choose is erased**, also Windows; it cannot be installed next to another system on the same disk. Back up first.

It shows each disk with its size and contents, and asks for the disk, your user name, computer name, password, time zone and keyboard. Nothing changes until you type the disk's name a second time. It needs a disk of at least 32 GB and an internet connection, because it downloads what the ISO does not hold.

Afterwards the project is in `/etc/nixos` on the new system. Change `profile.json` there, then:

```bash
cd /etc/nixos && sudo git add -A && sudo nixos-rebuild switch --flake .#installed
```

**If an update does not start:** on a PC with UEFI the start menu tries a new version three times and then goes back to the one before it. On an older PC with BIOS, choose the older version in the start menu yourself. An update that starts but misbehaves is undone with `sudo nixos-rebuild switch --rollback`.

The disk is not encrypted. This was tested on a virtual disk, not on a real PC.
