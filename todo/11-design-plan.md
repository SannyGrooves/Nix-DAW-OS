# The design plan, phase by phase

The repository holds two lines of work:

1. **`nixdaw/`**, the working version, on NixOS 26.11.
2. **The code and plan in `docs/` and `development-prompt-daw-os.md`**, with other module names, a newer package set and the NT layer.

They are not merged. Decide this before building further:

- [ ] Continue `nixdaw/` and move the design's ideas into it (less work, and it boots today), or
- [ ] follow the design from phase 1 and use `nixdaw/` as a source of parts.

## Phases in development-prompt-daw-os.md

| Phase | Goal | State in `nixdaw/` | Main gap |
| --- | --- | --- | --- |
| 1 | Repository and small ISO | own version built | files from `docs/` not created; no GitHub Actions |
| 2 | Audio and performance | partly | no `jack2`, no maximum mode; no sound on real hardware |
| 3 | Realtime kernel | option only | never compiled or booted |
| 4 | Hardware support | what NixOS brings | no real computer tried |
| 5 | Desktop ISO | partly | two plug-in sets missing; no real recording test |
| 6 | Windows 11 look | basic | theme generator, launcher, quick settings, snap flyout |
| 7 | ISO builder tool | first part | see [06](06-branding-and-studio.md) |
| 8 | Installer and updates | defined only | no installer, no Secure Boot |
| 9 | NT layer | not included | see [08](08-nt-layer.md) |
| 10 | Release | not started | licence check, hardware list, release notes |

## Milestones in docs/07-roadmap.md

| Milestone | State |
| --- | --- |
| 1 Repository and small ISO | own version built |
| 2 Desktop ISO on real hardware | ISO built; hardware not tried |
| 3 SDK programs as a gate | samples ran; no gate that fails the build |
| 4 Windows 11 theme on Plasma | basic layout only |
| 5 Graphical ISO builder | first part |
| 6 NT layer | design only |
| 7 Installer, updates, Secure Boot | open |
| 8 ALPC and shared registry | open |
| 9 Own shell with Impossible UI | open |

## Questions the design leaves open

- [ ] Stable NixOS (26.11, used by `nixdaw/`) or the newer set the documents pin?
- [ ] Will other people receive the ISO? That decides how strict licences, signing and the name must be.
