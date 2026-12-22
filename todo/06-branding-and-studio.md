# Branding and the export tool

## Done

- Name, version, menu word, website, disc label and ISO file name.
- Logo, wallpaper and boot picture, with original defaults (a waveform mark and wave lines).
- The brand in the boot menu, start-up screen (live ISO), Start button, About page and system name.
- A local web tool: edit the brand, upload pictures, **Check settings**, **Export bootable ISO** with a live log and a Stop button.
- A tick box in the tool that puts the Latency Checker in the system tray of the image (on by default).

## How it is built

| Part | File |
| --- | --- |
| Pictures from the settings | `nixdaw/pkgs/branding/default.nix` |
| System name and About page | `nixdaw/modules/branding.nix` |
| Disc label, menu, file name | `nixdaw/hosts/iso.nix` |
| Tool server (Python, standard library only) | `nixdaw/tools/studio/studio.py` |
| Tool page | `nixdaw/tools/studio/static/index.html` |

Start it with `scripts/studio.sh` and open the address it prints. It listens on `127.0.0.1` port 8642, needs the token in that address, checks `Host` and `Origin`, never runs a shell string, and runs one job at a time. It writes `profile.json` and `branding/`, nothing else.

| Request | Purpose |
| --- | --- |
| `GET /api/state`, `PUT /api/profile` | read and save name, brand, colours and tray tools |
| `POST`, `DELETE /api/asset/<logo, wallpaper, bootImage>` | pictures: PNG or JPG, or SVG for the logo, up to 10 MB |
| `POST /api/check` | validate without building |
| `POST /api/export`, `GET /api/job`, `POST /api/job/cancel` | build, follow, stop |

The picture rules are in the tool and in `lib/profile.nix`. Change both together.

## To do

The milestones for building this into a full app are in [development-prompt.md](../development-prompt.md).

Tool, in the order [nixdaw/features.md](../nixdaw/features.md) suggests:

- [ ] Choose one specification. The root [features.md](../features.md) and `nixdaw/features.md` differ, also on the licence.
- [ ] Add Windows programs to `payload/` from the page.
- [ ] More tray tools, if wanted: add each to `TRAY` in `studio.py`, to `tray` in `lib/profile.nix` and to `modules/tray.nix`.
- [ ] Search and add Linux packages.
- [ ] Audio, kernel and compression settings on the page.
- [ ] Run the boot test as part of export, and mark an untested ISO as such.
- [ ] Write a record file beside each ISO (settings, versions, checksum, test result).
- [ ] Update packages, compare, and undo.
- [ ] History and a library of built ISO files.
- [ ] Try the tool from a Windows browser with the server in WSL.

Branding:

- [ ] Turn the start-up screen on for installed systems; `boot.plymouth.enable` is false there.
- [ ] Brand the installed system's boot menu.
