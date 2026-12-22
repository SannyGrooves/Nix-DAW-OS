# 1. Set up Ubuntu on Windows (WSL)

## What you need

- Windows 11. Windows 10 (build 19044 or later) can show Linux windows too, but cannot run KVM inside WSL, so the OS runs more slowly.
- Virtualisation turned on in your PC's BIOS or UEFI settings.
- About 10 GB of free disk space. The built OS takes about 1.1 GB and the SDK tools and build about 1.1 GB, plus Ubuntu and its packages.

## Install

In **PowerShell, run as Administrator**:

```powershell
wsl --install -d Ubuntu-24.04
wsl --update
wsl -l -v
```

Restart if Windows asks. Ubuntu asks you to create a user name and password the first time. In the last command's output, `VERSION` must be `2`.

Use Ubuntu **24.04**. The OS project lists WSL2 with 24.04 or later as supported, but 26.04 needs an extra fix before the setup script accepts it (the script prints the command).

## Optional: give WSL more resources

Create `%UserProfile%\.wslconfig` in Windows (for example with `notepad $env:USERPROFILE\.wslconfig`):

```ini
[wsl2]
memory=8GB
processors=8
nestedVirtualization=true
```

Set `memory` and `processors` to suit your PC. By default WSL gets half of your memory and all processors. `nestedVirtualization` is on by default and is a Windows 11 setting. Apply changes with:

```powershell
wsl --shutdown
```

## Inside Ubuntu: extra tools

```bash
sudo apt update
sudo apt install -y git gdb pipx
pipx ensurepath
```

Close the terminal and open it again. `gdb` is the debugger. `pipx` lets the OS setup script install `ruff`, which its style check needs.

## Turn on KVM (makes the emulator much faster)

```bash
ls -l /dev/kvm
sudo usermod -aG kvm $USER
```

Then run `wsl --shutdown` in PowerShell and open Ubuntu again. If `/dev/kvm` does not exist, everything still works, only slower.

## Get the source code

Keep the code in your **Linux home folder**, not under `/mnt/c`. It builds much faster there, and it avoids Windows line endings in shell scripts.

```bash
mkdir -p ~/impossible && cd ~/impossible
git clone https://github.com/SannyGrooves/impossible-os.git
git clone https://github.com/SannyGrooves/ImpossibleSDK.git
git config --global user.name  "Your Name"
git config --global user.email "you@example.com"
```

Keep the two folders side by side. The SDK's helper tool looks for `impossible-os` next to it.

## Editing from Windows

- `explorer.exe .` opens the current Linux folder in File Explorer.
- With VS Code and its WSL extension, `code .` opens the folder. For code navigation, point clangd at `/usr/bin/clangd-19` (installed by the setup script). A clean build writes the `compile_commands.json` that clangd reads.

Next: [02-build-and-run.md](02-build-and-run.md)
