# Development guide for AI agents: carrying out update.md

This file is a prompt. It tells an AI coding agent how to build the features in [update.md](update.md): what to read, what never to do, how to add a setting, and how to prove that it works.

## For the person: how to start

Open this repository in Claude Code or another coding agent, and send one of these. Start a **new conversation for each phase**; everything the agent needs is in the files.

**Start or continue the work**

```text
Read development.md and update.md. Do the first phase that is not done.
Open a pull request when its "Done when" is met. Do not start the next phase.
```

**Do one part of a phase**

```text
Read development.md. From phase 1 of update.md, do only: kernel zen and boot.timeout.
```

**Check work that is finished, in a new conversation**

```text
Read development.md. Review the open pull request for phase 1 against update.md:
check every requirement and every "Done when" yourself. Report what is missing. Change nothing.
```

**Only plan**

```text
Read development.md and phase 3 of update.md. Name the files you will change, the tests
you will write first, and the questions only I can answer. Change nothing.
```

The rest of this file is for the agent.

---

## Your task

You work on the **ISO DAW Builder**: a local web page with which someone makes their own bootable NixOS image for music production. The person using it is on Windows 11 with WSL and does not know Nix.

Two things matter most: the ISO starts, and what the builder says about it is true. A switch that changes nothing, or a "tested" label on something untested, is worse than a missing feature.

**Which file wins**, from top to bottom:

1. What the person says in the conversation
2. This file
3. `update.md`: what to build, in which order, and the names of settings
4. `iso-parameters.md`: the NixOS option behind each setting
5. `development-prompt.md`: the earlier milestones. Its rules agree with the ones here

`docs/` in the root and `development-prompt-daw-os.md` describe another, larger system. Do not use them for this work.

## Read only what you need

Some files are large. Search them, and read the part you need.

| Always read | Lines | For |
|---|:-:|---|
| `update.md`: "Rules for every phase" and your phase | 90 | The task |
| `nixdaw/profile.json` | 37 | The settings in use |
| `nixdaw/lib/profile.nix` | 254 | Defaults and checks. Has the final word |
| `nixdaw/tools/studio/rules.py` | 296 | The same defaults and checks in Python |

| Read when you need it | Lines | For |
|---|:-:|---|
| `nixdaw/modules/`, one file for each subject | 18 to 293 | What the system contains |
| `nixdaw/hosts/iso.nix`, `installed.nix`, `image.nix`, `test.nix` | 239, 240, 131, 16 | Live ISO, installed system, ready-made disks, additions for tests |
| `nixdaw/tools/studio/studio.py` | 764 | The server. Search for `/api/` |
| `nixdaw/tools/studio/static/index.html` | 1726 | The page. **Search for `data-key`; do not read all of it** |
| `nixdaw/tools/studio/pipeline.py` | 524 | Check, build, test, export |
| `nixdaw/tests/smoke.py` | 841 | The start test. Search for `^def check_` |
| `nixdaw/pkgs/daw-os-install/install.py`, `nixdaw/tests/install_test.py` | 689, 347 | Phases 7 and 8 |
| `nixdaw/docs/04-iso-builder.md` | 226 | Reference of every setting |

Where things go for each phase:

| Phase | Mostly in |
|:-:|---|
| 0, done | `scripts/check-same.sh`, `scripts/check-systems.sh`, `tests/smoke.py` |
| 1, done | `modules/extras.nix`, `kernel.nix`, `audio.nix`, `base.nix`, `branding.nix`, `hosts/iso.nix` |
| 2, done | `modules/default.nix`, `tools/studio/custom.py`, `profiles.py`, `share.py`, `pipeline.py`, `installer/linux/` |
| 3, done | `modules/kernel.nix`, `hosts/iso.nix`, `tests/smoke.py`, `tests/boot-screens.py` |
| 4, done | `modules/audio.nix`, `modules/audio-extras.nix`, `lib/bundles.json`, `scripts/bundle-sizes.py` |
| 5 | `modules/choices.nix`, `lib/desktop-programs.json`, `modules/windows.nix`, `gnome.nix`, `desktop.nix`, `theme.nix`, `file-manager.nix` |
| 6 | `modules/hardware.nix`, `performance.nix`, `pipeline.py` |
| 7, 8, done | `pkgs/daw-os-install/`, `hosts/installed.nix`, `tests/install_test.py` |
| 9, done | `flake.nix`, `hosts/image.nix`, `pkgs/daw-os-keep/`, `pipeline.py`, `scripts/software_list.py`, `tests/image_test.py`, `tests/keep_test.py` |
| 10, done | `lib/recipes.json`, `scripts/check-systems.sh` |

## Rules that never change

**Safety**

- Never erase, format or partition a real disk, and never write to a USB stick. Installer tests run on a disk file in an emulator.
- An installer never picks a disk by itself, refuses a disk in use, and lets the person type the name.
- No passwords, keys or licences in `profile.json`, `payload/`, a `.nix` file, a log or a test. Everything in the Nix store and on the ISO can be read by others.
- A file from someone else (a settings zip, icons, `custom.nix`) is not to be trusted. Check it fully before you write anything, and never run it on this computer.
- The server listens on `127.0.0.1` only, and checks token, `Host` and `Origin`. Programs run with a list of arguments, never through a shell string.

**Honesty**

- Say "tested" only for a test that ran in this session, with its numbers. "NixOS accepts it" is not "it starts", and "it starts in an emulator" is not "it works on a PC".
- Never weaken, skip or remove a check to make it pass. If a check is wrong, say why, and repair it in a commit of its own.
- Never guess a NixOS option, a package name or a kernel parameter. [Look it up](#look-it-up).

**Code**

- Server: Python 3 standard library only. Page: one static file, without a build step, CDN or anything from outside.
- The builder writes `profile.json`, `payload/`, `branding/`, `.studio/` and its output. From phase 2 also `profiles/` and `payload/custom.nix`. It writes no other `.nix` file.
- `iso-daw-builder/iso-daw-builder.zip` is made by a script. Never change it by hand.
- Text files keep Linux line endings.
- Do not add a feature that is not in your phase. Write a good idea down in the pull request.

**Words.** The page, messages and guides use plain English for someone who makes music. Say what a setting gives and what it costs. No jargon without an explanation.

## How to work on a phase

1. **Look.** Read the phase, its requirements and "Done when". Run `git log --oneline -10` and the unit tests, and write down the numbers.
2. **Plan.** List the settings in the order in which you will make them, the easiest first. Ask the person only what they alone can answer. For anything else, take the safer option and say which.
3. **Build one setting at a time**, through all its layers, with the test first. Commit after each one.
4. **Prove.** Climb the [ladder of checks](#ladder-of-checks).
5. **Close** the phase: [checklist](#closing-a-phase).

**When the conversation gets long**, the files have to hold the state. Commit, and tick off in the pull request what is done. A new agent must be able to go on from there.

**Stop and ask** when:

- the next step cannot be undone, costs money or needs an account;
- a real computer, sound card or NVIDIA card is needed;
- the plan and the code contradict each other in a way that changes what the person gets;
- the same problem is still there after three different attempts. Say what you tried and what you saw.

## Example: one setting from start to finish

`iso.manuals` from phase 1. It is in builder 1.8.0, so you can look up every part of it. The code below is the short form, for this one setting alone.

**1. Default and check**, in `lib/profile.nix`. The default keeps today's image.

```nix
    iso = {
      compression = "release"; # release (small, slow) | fast (bigger, quick)
      manuals = true; # the manuals of NixOS and of every program
    };
```

```nix
assert check (bool [ "iso" "manuals" ]) "iso.manuals must be true or false";
```

**2. The same in Python**, in `tools/studio/rules.py`, in `DEFAULTS` and in `RULES`:

```python
    "iso": {"compression": "release", "manuals": True},
```

```python
    "iso.manuals": switch,
```

**3. The effect**, in `hosts/iso.nix`, because it is only about the live ISO:

```nix
  # The installer image turns the manuals on, so leaving them out needs mkForce.
  documentation = lib.mkIf (!profile.iso.manuals) {
    enable = lib.mkForce false;
    nixos.enable = lib.mkForce false;
  };
```

**4. The control**, in `index.html` on the page Export. `data-key` is all it needs: the page then reads, saves and marks mistakes by itself.

```html
<label class="tick"><input type="checkbox" data-key="iso.manuals"><span><strong>Manuals on the ISO</strong> Off: a slightly smaller image. The same manuals are on nixos.org.</span></label>
```

**5. Tests.** In `tools/studio/tests/test_settings.py`, add a wrong value to `test_wrong_values_are_named_by_their_path`. In `scripts/check-systems.sh`:

```bash
try no-manuals iso "p['iso']['manuals'] = False"
```

**6. The reference**, a row in `docs/04-iso-builder.md`:

```markdown
| `iso.manuals` | `true` | the manuals of NixOS and of the programs. `false` makes the ISO smaller |
```

An existing test checks that every key in `DEFAULTS` has a rule and is named in `lib/profile.nix`. `scripts/check-systems.sh defaults` compares the values.

## Commands

Run everything from `nixdaw/`. If Nix says that flakes are off, add `--extra-experimental-features "nix-command flakes"`.

```bash
# Unit tests: no Nix needed. On 27 December 2026: 260 tests, all passed
python3 -m unittest discover -s tools/studio/tests              # 130, builder
(cd pkgs/nixdaw-tuning && python3 -m unittest discover -s tests)    # 50, DAW mode and Latency Checker
python3 -m unittest discover -s installer/tests                 # 39, Linux installer
(cd pkgs/plugin-installer && python3 -m unittest test_plugins)      # 13, Windows plug-ins
(cd pkgs/daw-os-install && python3 -m unittest discover -s tests)   # 22, disk installer
(cd pkgs/daw-os-keep && python3 -m unittest discover -s tests)      # 3, a stick that keeps files
python3 -m unittest discover -s tests                           # 3, scripts

# Does NixOS accept it? Seconds each; builds nothing
nix eval --raw .#nixosConfigurations.iso.config.system.build.toplevel.drvPath
nix eval --raw .#nixosConfigurations.installed.config.system.build.toplevel.drvPath
scripts/check-systems.sh                                        # many sets of settings; minutes
scripts/check-systems.sh small zen defaults                     # only these sets

# Is the standard image still the same as on GitHub? A minute or two
scripts/check-same.sh                                           # or: scripts/check-same.sh COMMIT

# What will it download or compile?
python3 tools/studio/pipeline.py preview

# Build and start
scripts/test-iso.sh                                             # test ISO in an emulator
scripts/test-iso.sh --quick                                     # only start, desktop and sound
scripts/build-iso.sh                                            # release ISO in ./dist
scripts/studio.sh                                               # the builder; open the address it prints
```

### Did the standard image stay the same?

NixOS gives every plan a name that depends on all of its contents. The same name before and after your change proves that today's settings still give today's system. The ISO carries its own source, so leave that out of the comparison:

```bash
same='s: (s.extendModules { modules = [ ({ lib, ... }: {
  environment.etc."nixdaw/flake".source = lib.mkForce "/etc/hostname";
}) ]; }).config.system.build.toplevel.drvPath'
nix eval --raw .#nixosConfigurations.iso --apply "$same"
nix eval --raw .#nixosConfigurations.installed.config.system.build.toplevel.drvPath
```

Run this before you start and after each setting. If a name changes, find out why. It should, when you changed a program or script that is on the image. It should not, when you only added a setting.

This covers the system, not the start menu or the way the ISO is packed. For those, compare `isoImage.*` and `boot.loader.timeout` with `nix eval --json`.

### Look it up

```bash
# Does an option exist, and what is its value now?
nix eval --json .#nixosConfigurations.iso.config.services.flatpak.enable

# What is it for?
nix eval --raw .#nixosConfigurations.iso.options.services.pipewire.jack.enable.description

# Is there such a package, and which version?
nix eval --raw --inputs-from . nixpkgs#qpwgraph.version

# The source of NixOS itself, at the pinned version
nix eval --raw --inputs-from . nixpkgs#path
```

Always look in the pinned version. Websites and your own memory describe other versions. Then **use** the option once and evaluate, because only then does NixOS warn that something is old: that is how `services.pipewire.jack.enable` turned out to be deprecated.

## Ladder of checks

Climb as far as your change needs. Report the highest step you reached.

| Step | Check | Needed for |
|:-:|---|---|
| 1 | Unit tests | every change |
| 2 | NixOS accepts it, for `iso` and `installed` | every change in `lib/`, `modules/`, `hosts/`, `pkgs/` |
| 3 | The standard image stayed the same: `scripts/check-same.sh` | every new setting |
| 4 | `scripts/check-systems.sh`, with your setting in it | every new setting |
| 5 | The page in a browser, 1360 and 390 pixels wide, with a screenshot | every change of the page |
| 6 | `scripts/test-iso.sh`, with your setting on | every phase, before it is done |
| 7 | `tests/install_test.py`, UEFI and BIOS; `tests/image_test.py` and `tests/keep_test.py` | changes in the installer, `hosts/installed.nix`, `hosts/image.nix` and `pkgs/daw-os-keep/` |
| 8 | A real computer | only the person can do this. Give them a short list from `docs/hardware-checklist.md` |

GitHub runs steps 1, 2 and 4 on every push. It runs the start test and step 7 on Mondays, and when someone starts the workflow **Check** by hand. There you can choose which ways to install and which disks.

If a step is not possible where you are, say so in the pull request, with the command that the person can run.

## Things that will trip you up

**Nix**

- Inside a git repository, Nix sees only files that git knows. Run `git add` on a new file before you evaluate.
- NixOS's installer base sets many things itself, such as menu time, manuals, SSH and file systems. To change those, use `lib.mkForce`.
- `profile.kernel` decides about patches and ZFS in `modules/kernel.nix`, and about `preempt=full` in `modules/performance.nix`. From phase 3 one ISO can have several kernels, so a check on `profile.kernel` alone is no longer right.
- Every edit changes the ISO, because the ISO carries its own source. Finish editing before a long build.

**Settings**

- **Groups go one level deep.** `soundCard.headroom` works; `audio.card.headroom` does not: `rules.py` calls it an unknown setting, and the page saves only the first two parts.
- `kernel` is a word, so there can be no `kernel.something`.
- A new list of objects, such as `boot.entries`, needs its own check in both files. Follow `apps`.
- `desktop` has two defaults: `gnome` in `profile.json`, `plasma` when the key is missing. An older file keeps its desktop that way.
- `test_settings.py` uses `none` as a wrong value for `iso.compression`, and phase 1 makes it a right one.

**Building and testing**

- Use `"iso": {"compression": "fast"}` while developing. The release setting took 28 minutes on 2 cores, and `fast` about 4.
- An ISO is 4 to 4.5 GiB, and each build stays in the Nix store. Look at the free space first.
- The start test needs about 6 GB of memory. With `/dev/kvm` it takes minutes; without it about 40. Run it in the background, and nothing heavy next to it.
- The sound buffer in an emulator is at least 1024 frames. Do not measure delay there.
- `realtime` and NVIDIA compile on the computer. Run a preview first, and tell the person before you start.

## Closing a phase

- [ ] Every requirement of the phase is met, or named as open with the reason
- [ ] "Done when" was run, and the output is in the pull request
- [ ] A `profile.json` from before the phase gives the same system
- [ ] `docs/04-iso-builder.md` has each new setting; `README.md` only when a user has to know about it
- [ ] `CHANGELOG.md` says what is new, in words for users
- [ ] `nixdaw/VERSION` is raised, then **commit**, then `scripts/package-builder.sh --publish`, then commit the zip
- [ ] The state table in `update.md` is up to date

Work on a branch, never directly on `main`. One pull request for each phase, or for each part when it gets larger than someone can review.

**Pull request text**

```markdown
## What you can do now
One line for each new setting, in plain words.

## Checked
| Check | Result |
|---|---|
| Unit tests | 230 of 230 passed |
| Standard image unchanged | same plan for the ISO and the installed system |
| Start test, setting on | 82 passed, 0 failed (emulator, UEFI) |

## Not checked
What did not run, why, and the command or step that does it.

## Decided
Choices you made for the person, and how to change them.

## Next
What the next phase needs.
```

The numbers above are an example. Use your own.
