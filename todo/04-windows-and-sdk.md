# Windows programs and the Impossible SDK

## Done

- Wine 11 with `ntsync`. `./program.exe` starts without typing `wine`.
- `nixdaw-wine`, which sets up the Wine folder once with the Selawik font and the ASIO driver.
- Your own `.exe` files in `payload/`, listed under `apps`, appear in the Start menu.
- yabridge for Windows VST plug-ins in Linux DAWs.
- A patch that lets SDK programs run properly on Wine.
- On an earlier image, SDK console and window samples ran.

## How it is built

| Part | File |
| --- | --- |
| Wine, WineASIO, fonts, launchers, `.exe` handling | `nixdaw/modules/windows.nix` |
| Selawik font | `nixdaw/pkgs/selawik.nix` |
| SDK changes | `nixdaw/patches/impossiblesdk-wine.patch` |
| Your programs | `nixdaw/payload/` |

yabridge is tied to its own older Wine, so its plug-ins live in a separate folder (`~/.wine-vst`, command `wine-vst`). SDK programs are built in WSL with the SDK's own tools, then copied to `payload/`: [guide 05](../nixdaw/docs/05-windows-and-sdk.md).

## To do

- [ ] Send the SDK patch to the SDK repository, or keep applying it by hand. It was made against commit `3ab4f3cf`.
- [ ] Decide which way to close the time-function gap: the SDK patch, or adding the function to Wine. The patch adds a function to tier 0 that Impossible OS would then have to provide.
- [ ] Install and load a real Windows VST plug-in through yabridge.
- [ ] Double-click an `.exe` on the desktop. Only the command line was tested.
- [ ] Test Direct3D with a graphics card; consider adding DXVK.
- [ ] Check the SDK's later commits. The design documents read a newer one than the patch.
- [ ] Make the SDK screen-reader bridge work (one function is missing in Wine).
- [ ] On Impossible OS itself: provide the `kernel32` functions so SDK programs run there.
