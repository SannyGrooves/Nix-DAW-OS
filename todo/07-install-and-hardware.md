# Install, updates and hardware

## Done

- A definition of an installed system, `nixdaw/hosts/installed.nix`: systemd-boot keeping 10 versions, automatic fallback after 3 failed boots, Btrfs root, user `studio`. It evaluates.
- Written [install steps](../nixdaw/docs/01-setup-windows11.md#7-installing-to-disk-not-tried) for the command line. **They have not been tried.**
- The live ISO includes NixOS's wide driver and firmware set.

## How it is built

The installed system uses the same `modules/` as the live ISO. It expects a Btrfs file system labelled `nixos` and a FAT32 boot partition labelled `BOOT`. The file made by `nixos-generate-config` goes next to `installed.nix`. A new version that fails to boot is skipped, and you can pick an older one in the boot menu.

## To do

Real hardware:

- [ ] Write the ISO to a USB stick with Rufus (*DD Image* mode) or balenaEtcher. If Windows uses BitLocker, save the recovery key first. Turn Secure Boot off.
- [ ] Boot it: graphics, sound, network, Wi-Fi, sleep.
- [ ] Test one recent PC and one more than ten years old, through UEFI and BIOS.
- [ ] Look in the boot menu's **Options** for a safe graphics entry, and add one if there is none.
- [ ] Keep a list of tested hardware in `docs/hardware.md`.
- [ ] Decide on NVIDIA's own driver and legacy versions.

Install and updates:

- [ ] Run the install steps in a virtual machine, and fix the guide where it is wrong.
- [ ] Add a graphical installer that never preselects a disk.
- [ ] Test that a broken update falls back to the previous version.
- [ ] Secure Boot with signed boot files; TPM measurement later.
- [ ] Settle how an installed system gets updates.
