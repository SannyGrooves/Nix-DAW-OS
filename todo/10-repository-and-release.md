# Repository, web page and release

## Done

- The code, guides, diagrams and web page are on `main` of [Nix-DAW-OS](https://github.com/SannyGrooves/Nix-DAW-OS) (commit `41837f9`).
- [README.md](../README.md) with a quick start, screenshots and what was checked.
- [ARCHITECTURE.md](../ARCHITECTURE.md) with diagrams.
- A marketing page in [site/](../site/index.html).

## How it is built

The web page is one HTML file with its pictures in `site/img/` and its font (Archivo, OFL) in `site/fonts/`. It needs no build step. Screenshots come from the emulator.

## To do

Licence:

- [ ] Add a `LICENSE` file. The repository is public and has none, so others have no permission to reuse it.
- [ ] Keep the kernel module GPL-2.0. Check what applies to anything taken from Impossible OS (GPL-3.0-only).
- [ ] Before sharing an ISO, check the licence of everything on it and include the source offer.

Publishing:

- [ ] Turn on GitHub Pages, or host the page elsewhere. It is not online now.
- [ ] Make a release with the ISO's SHA-256. The file is too large for a GitHub release, so it needs another host.
- [ ] Settle the name: the folder says `nixdaw`, the system `DAW-OS`, the repository `Nix-DAW-OS`.
- [ ] Move or remove the path in `development-prompt-daw-os.md` that points at one particular PC.
- [ ] Decide whether the two PDFs and the WSL guides belong in the repository.

## Guide lines that are out of date

- [ ] `nixdaw/scripts/studio.sh` points to `docs/02-setup.md`; the file is `docs/01-setup-windows11.md`.
- [ ] `nixdaw/docs/02-architecture.md` says the builder tool is not built. Part of it is.
- [ ] `nixdaw/docs/06-desktop.md` mentions a NixOS snowflake on the Start button and a gradient wallpaper. Both now come from the branding.
- [ ] `nixdaw/docs/04-iso-builder.md` gives `nixdaw` as the default `name` and says it names the ISO. The default is `daw-os`, and `branding.fileName` names the ISO. It also leaves out that `build-iso.sh` adds `branding/`.
