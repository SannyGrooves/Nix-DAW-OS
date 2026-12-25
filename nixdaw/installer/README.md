# ISO DAW Builder

Edit DAW-OS in your browser and export a bootable ISO.

## Install on Windows 11

1. Unpack the zip file to a normal folder, for example in Documents.
2. Double-click **Install ISO DAW Builder.cmd** and choose **1**.
3. Answer the questions. The installer uses Linux inside Windows (WSL) and a build tool called Nix. If one is missing, it asks before it installs it.
4. If WSL was new: restart the PC, open **Ubuntu** once to choose a user name and password, and run the installer again.

Then start **ISO DAW Builder** from the Start menu. A window opens and your browser shows the page. Keep the window open while you work.

| Needed | Amount |
| --- | --- |
| Windows | 11, or 10 version 2004 and newer, 64-bit Intel or AMD, virtualisation on |
| Disk space on C: | at least 30 GB free, 60 GB is comfortable |
| Memory | 8 GB, or 16 GB for the full boot test |
| Internet | about 5 GB for the first build |

Windows may warn about an unknown publisher, because the installer is not signed.

## Install on Linux

```bash
source/installer/linux/install.sh
~/.local/bin/iso-daw-builder --open
```

It needs a 64-bit PC and Python 3.10. On Windows this works in the Ubuntu terminal too, and the page opens in your Windows browser.

## Update

Close the builder. Windows: open **ISO DAW Builder Maintenance** in the Start menu and choose **2**. Linux: `~/.local/bin/iso-daw-builder --update`. Your settings, pictures, added programs and history stay. Changes you made to other files are saved in Git first: `git -C ~/iso-daw-builder log`.

## Clean up or repair

The same menu, on Linux `~/.local/bin/iso-daw-builder --menu`, also repairs the builder and deletes temporary files and unused installers. It works when the builder does not start, and asks before it deletes something.

## Remove

Windows: **Settings > Apps > ISO DAW Builder**. Linux: `~/.local/bin/iso-daw-builder --remove`. Exported ISO files, WSL, Ubuntu and Nix stay.

## Where things are

| What | Where |
| --- | --- |
| The project | `~/iso-daw-builder` in Linux. From Windows: `\\wsl.localhost\Ubuntu\home\<you>\iso-daw-builder` |
| Exported ISO files | the folder you choose; at first your Windows Downloads folder |
| Guides | `docs/` in the project |

## If something goes wrong

In Linux or Ubuntu, `~/.local/bin/iso-daw-builder --check` looks at the computer and says how to repair what is wrong.

| You see | Do this |
| --- | --- |
| "The builder is not complete" or "start.sh: not found" | Run the installer again. It keeps your settings, and gives an unfinished folder another name |
| "uses WSL 1" | Run the command it shows in PowerShell, then install again |
| Windows gets slow, `vmmemWSL` uses much memory | Guide 01 in `docs/`: *Limit the memory of WSL* |
| The browser stays empty | Look at the builder's own window; its last lines give the reason |
| The boot test is very slow | Turn on virtualisation in the PC's firmware settings. Until then use the quick test |
| "The disk is full" | **Maintain > Clean up**, or **3** in the maintenance menu |
