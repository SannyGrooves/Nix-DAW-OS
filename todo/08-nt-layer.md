# Windows NT layer in the kernel

## Done

- A design in [docs/03-nt-layer.md](../docs/03-nt-layer.md): a module called `impossible.ko` for objects, security, notifications, messages and EIF programs.
- That document holds code for a first version. The repository's README reports that it compiled against Linux 6.18.70 and 7.3.9 and passed its self-test in a virtual machine.

**None of it is in `nixdaw/`.** The working version uses what Linux and Wine already have: `ntsync`, cgroups and Wine itself.

## How it is designed to be built

- One loadable module, so the kernel stays the cached NixOS build.
- Waiting uses `ntsync`; it is not written again.
- No code is copied from Impossible OS. It is GPL-3.0-only and Linux is GPL-2.0-only.
- The real Impossible OS runs in a virtual machine: `nix run .#impossible-vm -- image.iso` (from `nixdaw/`).

## To do

- [ ] First decide whether this is needed: name a program that needs something Wine cannot do. The roadmap says to stop at notifications if there is none.
- [ ] Turn the code in the document into files and build it.
- [ ] Objects and handles (`imp_ob`).
- [ ] Security checks (`imp_se`).
- [ ] Names, then notifications (`imp_knf`).
- [ ] Run EIF programs (`eif-run`).
- [ ] Messages (`imp_alpc`) and a shared registry.
- [ ] Fuzz testing for 24 hours before it ships.
- [ ] Signing, so it loads with Secure Boot on.
