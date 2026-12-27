# Windows programs and the Impossible SDK

## What the image does

| Piece | What it is for |
|---|---|
| Wine 11 (`wineWow64Packages.stable`) | Runs 64-bit and 32-bit Windows programs |
| `/dev/ntsync` | Kernel support Wine uses for Windows-style waiting and locking |
| `binfmt_misc` | `./program.exe` starts without typing `wine` |
| `nixdaw-wine` | Wine, plus a one-time setup of the Wine folder: the Selawik font and the ASIO driver |
| WineASIO | Low-latency ASIO driver for Windows DAWs, 64-bit only (see [`08-performance.md`](08-performance.md)) |
| Launchers | Each entry in `profile.json` → `apps` appears in the Start menu |
| `wine-vst` + yabridge | Windows VST plugins inside Linux DAWs (see `07-audio.md`) |

The first Windows program started in a session takes a while, because Wine creates its folder (`~/.wine`, about 540 MB here). On a live ISO that folder is in RAM and is lost at shutdown.

## Building an SDK program for the image

Build on WSL Ubuntu with the SDK's own pinned tools, not inside NixOS:

```bash
git clone https://github.com/SannyGrooves/ImpossibleSDK && cd ImpossibleSDK
git apply ~/Nix-DAW-OS/nixdaw/patches/impossiblesdk-wine.patch   # needed on Wine, see below
python3 tools/bootstrap.py          # downloads llvm-mingw, CMake, Ninja
python3 tools/build.py --no-test    # results in build/linux/
cp build/linux/gallery.exe ~/Nix-DAW-OS/nixdaw/payload/
```

Then list it in `profile.json`:

```json
"apps": [ { "name": "Impossible Gallery", "file": "gallery.exe" } ]
```

For your own program, use `tools/new_app.py` and `tools/app_build.py` from the SDK.

## Two changes the SDK needs on Wine

`patches/impossiblesdk-wine.patch` contains both. It was made against commit `3ab4f3cf` and is **not applied to your repository**. The commands above apply it to your local copy. On a fresh copy of that commit they built without errors.

### 1. Text does not appear

The window and gallery samples load a font file themselves, and only accept a family named "Segoe UI" or "Consolas". Wine has neither, so the controls draw with no text.

The patch adds a third choice, **Selawik**: Microsoft's open-source substitute for Segoe UI, which the SDK already pins. The image copies it into the Wine folder. Do the same in your own programs, or ship a font next to the program and load it with `im_win_fonts_find_family_in_dir`.

With the patch and the font, the gallery showed its button, switch, text box and list with their text.

### 2. Asking for the time crashes

`im_local_time()` imports `SystemTimeToTzSpecificLocalTimeEx`, which Wine 11.0 does not have. The program stops:

```
wine: Call ... to unimplemented function kernel32.dll.SystemTimeToTzSpecificLocalTimeEx, aborting
```

The SDK always passes "current time zone", so the older `SystemTimeToTzSpecificLocalTime` gives the same answer, and Wine has it. The patch switches to it and adds the name to tier 0 in `abi/tiers.json`.

This changes the SDK's contract: by the SDK's own rule, Impossible OS then has to implement that function too. The other choice is to add the `Ex` function to Wine.

## What was run on Wine 11

| SDK program | Result |
|---|---|
| `hello-console` | Runs. Redirected or piped output is exact UTF-8; in a terminal, Wine shows the emoji as two `�` characters |
| `hello-cxx` | Runs: constructors, exceptions, thread-local values |
| `selftest` | All base checks pass (files, memory, arguments, text) |
| `ui-tests`, `unicode-tests`, `image-tests` | Exit 0 |
| `gallery` | Window opens; text needs change 1 |
| Local time | Fails without change 2, works with it |

These are not the SDK's full Python test suite, which needs real Windows. Wine needs a UTF-8 locale for file names with accents; NixOS sets one.

## Not covered

- Direct3D (tier 6): Wine translates it to OpenGL by default. DXVK is not included, and no GPU program was run.
- Screen readers: the SDK's automation bridge stays off on Wine (one function missing).
- Windows drivers, anti-cheat systems and copy protection that needs a Windows kernel do not work on Wine.
- Microsoft fonts are not included and must not be put into an image you share.

## Windows plug-ins in bulk

**Install Windows plug-ins** in the Start menu lists the installers that the ISO builder put on the image. **Add files** takes others, for example from a USB stick. Tick the ones you want, or **Select all**, and press **Install**.

- **Where:** for Linux music programs they go in `~/.wine-vst`, and yabridge makes them visible to Ardour and others. For Windows music programs they go in `~/.wine`.
- **Without questions:** Inno Setup, NSIS, WiX, InstallShield, Advanced Installer and `.msi` installers run with their standard choices, and their licence terms are accepted for you. Other installers show their own window. Untick it to see every window.
- **Skip this one** stops an installer that hangs and goes on with the next.
- In a terminal: `nixdaw-plugins install --all`, or `nixdaw-plugins install file.exe file.msi`.

They are not installed while the ISO is built: installers need a desktop, and many tie the plug-in to the computer it runs on. On the live ISO an installed plug-in is gone after a restart, so install DAW-OS on a disk first.

### Installing by itself at the first start

In the builder, tick **Install by itself** for the installers that DAW-OS has to run without you. It starts about 15 seconds after the first sign-in and shows one notification with its progress. You can use the computer meanwhile, but wait with recording.

- **For Linux music programs, for Windows programs, or for both.** Choose Windows programs for a Windows DAW such as FL Studio, and for plug-ins that you use in it.
- **Silent switches.** The builder recognises the usual kinds of installer and shows their switches in grey. Type your own to replace them, for example `/S /D=C:\Synth`. If the kind is unknown and you type nothing, DAW-OS leaves that installer for you.
- **Once.** What is installed is not installed again. What failed is tried at three sign-ins, and then left for you. An installer that is not ready after 20 minutes is stopped, and the next one starts.
- **Each user** of the computer gets the programs at their own first sign-in, because Wine keeps programs per user.
- **On the live ISO** it happens at every start, into memory. Turn off **Also when DAW-OS runs from the USB stick** for large programs. Without enough free space nothing is started.
- **What happened** is in `~/.local/share/nixdaw/first-start.log`. To do it by hand: `nixdaw-plugins first-start`.

Programs that ask for a serial number or a sign-in still do so when you open them.

### Windows parts

The same page has helpers that some installers and plug-ins need: Visual C++ 2015-2022, 2013 and 2010, Microsoft fonts, the Direct3D compiler and DXVK. Wine has its own version of most of them, so add one only when something does not work without it. They are not on the ISO: winetricks downloads them from their makers at the first start. Without internet they wait for the next sign-in.

Later, in a terminal: `nixdaw-winetricks linux vcrun2022` for plug-ins in Linux programs, or `nixdaw-winetricks windows vcrun2022` for Windows programs. It takes every name that winetricks knows.

### Wine for Ableton Live or Cubase

These two need changes to Wine that Wine itself does not have yet. Choose **Windows programs → Wine**, or set `windows.wine`:

| Choice | What it is | Made for |
|---|---|---|
| `ableton` | Wine 11.13 from [ableton-linux](https://github.com/shibco/ableton-linux) | Live 11 and 12 |
| `cubase` | Wine 11.17 staging with the changes of [vstenv](https://github.com/dguedry/vstenv) | Cubase 14 to 16 |

- The first build compiles it, which takes an hour or more. After that it is kept.
- It takes the place of the usual Wine for all Windows programs. Windows plug-ins inside Linux programs keep the Wine of yabridge.
- Neither program was tried with it: that needs a licence. The makers of both programs do not support Wine.
- vstenv can also hide from a program that it runs in Wine. DAW-OS leaves that out.
- What is known not to work is in [incompatible-need-fix.md](../../todo/incompatible-need-fix.md).

### What does not work

32-bit plug-ins with yabridge, installers that need other files next to them (`setup-1.bin`, `.cab`), and some copy protection and licence managers. In a test with the same versions of Wine and yabridge as on the image, Surge XT 1.3.4, ChowMatrix 1.3.0 and two small test installers installed without questions, and yabridge set up Surge XT and ChowMatrix. Playing them in a music program was not tested.
