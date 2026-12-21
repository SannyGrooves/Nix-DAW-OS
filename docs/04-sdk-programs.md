# SDK and Windows programs

An Impossible SDK program is an ordinary 64-bit Windows `.exe`. On DAW-OS it runs under Wine without changes.

The SDK's PDF lists the work needed before its programs run on Impossible OS: real `kernel32` entry points, then `user32` and `gdi32`, then an engine adapter. With Wine the first two are available today.

## What was measured

The tier list, `abi/tiers.json`, was compared with the names Wine's DLLs export. It holds 208 distinct imported functions and 25 looked up at run time.

| Wine | Missing names |
| --- | --- |
| 11.0, `wineWow64Packages.stable` | 2: `SystemTimeToTzSpecificLocalTimeEx` (tier 0), `UiaDisconnectAllProviders` (tier 1) |
| 11.23, `wineWow64Packages.stagingFull` | none |

An exported name can still be a stub, so this proves loading, not behaviour. The 57 Direct3D methods were not checked.

Three programs were then built with the SDK's pinned toolchain and run:

| Program | Wine 11.0 |
| --- | --- |
| `hello-console.exe`, 3 KB | prints `Hello from Impossible SDK: café 🚀`, exit code 0 |
| `selftest.exe` | exit code 0 |
| `hello-window.exe` | opens and paints its gradient; not compared with Windows |

`selftest.exe` failed with exit code 16 until the locale was UTF-8. Without one, Wine could not create a file named `café.txt`. DAW-OS always sets a UTF-8 locale, and services that start Windows programs must set `LANG` too.

## The NixOS module

```nix
# file: modules/nt.nix
{ config, lib, pkgs, ... }:
let
  cfg = config.dawos.nt;
in
{
  options.dawos.nt = {
    enable = lib.mkEnableOption "running Windows programs" // { default = true; };
    package = lib.mkPackageOption pkgs [ "wineWow64Packages" "stable" ] { };
  };

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ cfg.package pkgs.winetricks ];

    # Start any PE file with Wine: ./program.exe, or a double click.
    boot.binfmt.registrations.pe = {
      recognitionType = "magic";
      offset = 0;
      magicOrExtension = "MZ";
      interpreter = "${cfg.package}/bin/wine";
    };
  };
}
```

With `binfmt_misc`, `./hello-console.exe` works from any shell. Wine keeps its `C:` drive in `~/.wine`.

Use `stable` by default. A program that needs one of the two missing names needs the staging version:

```nix
dawos.nt.package = pkgs.wineWow64Packages.stagingFull;
```

## Tiers

| Tier | Provided by | Before calling it supported |
| --- | --- | --- |
| 0 Console | Wine `kernel32` | SDK console tests pass |
| 1 Window | Wine `user32`, `gdi32` | Window, DPI, pointer and pen tests pass on Wayland |
| 2 Documents | Wine | Clipboard and drag and drop work between Wine and native programs |
| 3 Media | Wine `winmm` over PipeWire | Playback and recording without dropouts. The SDK itself has no sound code yet |
| 4 Network | Wine `ws2_32`, `bcrypt`, `crypt32` | Connection tests pass. The SDK has no network code yet |
| 5 Desktop | Wine | Global hotkeys and window listing. Wayland deliberately limits these, so expect gaps |
| 6 GPU | DXVK over Vulkan | The SDK's GPU part draws and compares equal |

## Building SDK programs

Use the SDK's own tools. They download a pinned compiler and check its hash:

```bash
git clone https://github.com/SannyGrooves/ImpossibleSDK
cd ImpossibleSDK
python3 tools/bootstrap.py
python3 tools/build.py
```

These tools download ready-made Linux programs, which plain NixOS refuses to start. Run them in Ubuntu under WSL, or enable `programs.nix-ld.enable` on NixOS. Both `nix-ld` and packaging the toolchain for Nix are untested here.

## Audio programs

| Need | Component |
| --- | --- |
| Windows VST plug-ins in a Linux workstation program | `yabridge` 5.1.1 and `yabridgectl` |
| Windows workstation program with an ASIO driver | `wineasio` |
| Native programs | Ardour, REAPER, Bitwig Studio, Carla, all in Nix-DAW |

```nix
# file: modules/audio.nix
{ config, lib, ... }:
let
  cfg = config.dawos.audio;
in
{
  options.dawos.audio = {
    quantum = lib.mkOption {
      type = lib.types.ints.between 16 8192;
      default = 128;
      description = "PipeWire buffer size in frames.";
    };
    rate = lib.mkOption {
      type = lib.types.ints.positive;
      default = 48000;
      description = "PipeWire sample rate in hertz.";
    };
  };

  config = {
    security.rtkit.enable = true;
    services.pipewire = {
      enable = true;
      alsa.enable = true;
      alsa.support32Bit = true;
      pulse.enable = true;
      extraConfig.pipewire."92-dawos" = {
        "context.properties" = {
          "default.clock.rate" = cfg.rate;
          "default.clock.quantum" = cfg.quantum;
          "default.clock.min-quantum" = 32;
          "default.clock.max-quantum" = 2048;
        };
      };
    };
    # Real-time priority and locked memory for members of "audio".
    security.pam.loginLimits = [
      { domain = "@audio"; type = "-"; item = "rtprio"; value = "95"; }
      { domain = "@audio"; type = "-"; item = "memlock"; value = "unlimited"; }
    ];
    powerManagement.cpuFreqGovernor = lib.mkDefault "performance";
  };
}
```

At 48,000 Hz a buffer of 128 frames lasts 2.7 ms. That is a starting point: lower it only when `pw-top` shows no errors under load.

## Compatibility gate

Add a check that fails when a Nix-DAW update removes a function the SDK needs:

1. Read `abi/tiers.json`.
2. List the exports of each DLL in Wine's `x86_64-windows` folder with `objdump -p`.
3. Fail on a missing name that is not in a short, reviewed list of known gaps.
4. Run `hello-console.exe` and `selftest.exe` in the virtual machine test.
