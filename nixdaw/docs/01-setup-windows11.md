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

WSL gives its virtual machine half of the PC's memory by default, with nested virtualisation on. To change this, create `%UserProfile%\.wslconfig`:

```ini
[wsl2]
memory=12GB
nestedVirtualization=true
```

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

## 7. Installing to disk (not tried)

The ISO has no graphical installer. `hosts/installed.nix` describes an installed system that expects a Btrfs file system labelled `nixos` and a FAT32 boot partition labelled `BOOT`. **Partitioning erases data; back up first, and follow the NixOS manual's installation chapter** (<https://nixos.org/manual/nixos/stable/#sec-installation>) up to mounting the target on `/mnt`. Then:

```bash
cp -rL /etc/nixdaw/flake /tmp/nixdaw && chmod -R u+w /tmp/nixdaw
nixos-generate-config --root /mnt --show-hardware-config > /tmp/nixdaw/hosts/hardware-configuration.nix
sudo nixos-install --flake /tmp/nixdaw#installed
sudo nixos-enter --root /mnt -c 'passwd studio'
```

Try this in a virtual machine before using a real disk.
