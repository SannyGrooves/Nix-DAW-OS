# ISO DAW Builder

Edit DAW-OS in your browser and export a bootable ISO.

## Install on Windows 11

1. Unpack the zip file to a normal folder, for example in Documents.
2. Double-click **Install ISO DAW Builder.cmd**.
3. Answer the questions. The installer uses Linux inside Windows (WSL) and a build tool called Nix. If one is missing, it asks before it installs it.
4. If WSL was new: restart the PC, open **Ubuntu** once to choose a user name and password, and run the installer again.

Then start **ISO DAW Builder** from the Start menu. A window opens and your browser shows the page. Keep the window open while you work.

| Needed | Amount |
| --- | --- |
| Windows | 11, or 10 version 2004 and newer, 64-bit Intel or AMD, virtualisation on |
| Disk space on C: | at least 30 GB free, 60 GB is comfortable |
| Memory | 8 GB, or 16 GB for the full boot test |
| Internet | about 4 GB for the first build |

Windows may warn about an unknown publisher, because the installer is not signed.

## Install on Linux

```bash
source/installer/linux/install.sh
~/.local/bin/iso-daw-builder --open
```

It needs a 64-bit PC, Python 3.10 and Git.

## Update

Run the installer of the new version. Your settings, pictures, added programs and history stay. Changes you made to other files are saved in Git first: `git -C ~/iso-daw-builder log`.

## Remove

Windows: **Settings > Apps > ISO DAW Builder**. Linux: `~/iso-daw-builder/installer/linux/uninstall.sh`. Exported ISO files, WSL, Ubuntu and Nix stay.

## Where things are

| What | Where |
| --- | --- |
| The project | `~/iso-daw-builder` in Linux. From Windows: `\\wsl.localhost\Ubuntu\home\<you>\iso-daw-builder` |
| Exported ISO files | the folder you choose; at first your Windows Downloads folder |
| Guides | `docs/` in the project |

## If something goes wrong

| You see | Do this |
| --- | --- |
| "uses WSL 1" | Run the command it shows in PowerShell, then install again |
| Windows gets slow, `vmmemWSL` uses much memory | Limit WSL: guide 01 in `docs/`, step 1 |
| The browser stays empty | Look at the builder's own window; its last lines give the reason |
| The boot test is very slow | Turn on virtualisation in the PC's firmware settings. Until then use the quick test |
| "The disk is full" | **Maintain > Clean up** |
