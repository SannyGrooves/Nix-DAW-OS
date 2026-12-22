# 6. First goal: run an SDK program on the OS

The smallest SDK sample, `hello-console.exe`, prints one line. Making it work on Impossible OS proves the whole chain: loading, imports, calling into the kernel and exiting.

## Reproduce today's result

Build the SDK first ([05](05-sdk.md)), then:

```bash
cd ~/impossible/impossible-os
bash scripts/build.sh
cp ../ImpossibleSDK/build/linux/hello-console.exe build/sysroot/
rm build/system-disk.img && make system-disk     # rebuild the disk with the file on it
rm -f build/OVMF_VARS_4M.fd
bash scripts/run-qemu.sh
```

In the OS's Command Prompt window, type `hello-console.exe`. `build.sh clean` removes the copied file, so copy it again after a clean build.

**What happened when tried:**

```text
exec: Loading PE32+ binary (3072 bytes)
pe: import resolution complete -- 1 DLLs, 2 resolved, 3 stubbed
except: dispatch user exception code=0xc0000005, first_chance=1
wer: fault report code=0xc0000005, addr=0x0
```

The window then says the program "is not recognized". That message is misleading: the program did load and start. It crashed calling address 0.

## Why

The sample imports five functions from `kernel32.dll`:

| Function | What the loader puts in its slot today |
| --- | --- |
| `ExitProcess` | A system call number |
| `WriteFile` | A system call number |
| `GetStdHandle` | 0 |
| `GetConsoleMode` | 0 |
| `WriteConsoleW` | 0 |

A program needs the **address of code** in every slot. A number is not callable either, so all five need work.

## What has to be built

1. Real user-mode `kernel32` entry points mapped into the program, which translate the Windows calling convention into OS system calls.
2. The loader writes the addresses of those entry points into the import slots.
3. Console behaviour for `GetStdHandle`, `GetConsoleMode` and `WriteConsoleW` (text arrives as UTF-16).
4. A clean exit through `ExitProcess`.

Where to look:

| File | What is there |
| --- | --- |
| `src/kernel/pe.c` | `s_kernel32_exports[]`, the current name table |
| `include/kernel/pe.h` | `PE_STUB_THUNK_ADDR`, the 0 written for unknown names |
| `src/kernel/pe_validate.c` | The import table walk |
| `todo/10-platform-services/TODO-08-win32-api-surface.md` | The project's plan for `kernel32`, section 2 |
| `todo/10-platform-services/TODO-13-program-needs.md` | What tier 0 needs, section 1 |

Keep the export table sorted by name: the lookup is a binary search.

**Done when** the greeting from `samples/console/main.c` appears in the window, the program exits with code 0, and you have added a kernel or user-mode test for it.

## Track progress

```bash
cd ~/impossible/ImpossibleSDK
python3 tools/studio/studio.py imports build/linux/hello-console.exe --os ../impossible-os
python3 tools/studio/studio.py needs --os ../impossible-os
```

The first lists the five functions, the second all 210 across the seven tiers. "Done" means the item is ticked in the OS roadmap, not that the code was tested.

## Work already started: the bridge branch

```bash
cd ~/impossible/impossible-os
git fetch origin
git switch claude/sdk-bridge
make sdk-parts
```

This branch holds a copy of the SDK in `src/libs/impossible-sdk/` and roadmap items for the functions. `make sdk-parts` compiles the SDK's portable code with the OS's own compiler settings: all 33 checks passed. It does not add the code to the OS image, and it does not yet provide any `kernel32` function. The branch also built in full and passed the boot test. The branch is still changing, so check its latest commits first. Return with `git switch main`.

## After the console sample

| Order | Step |
| --- | --- |
| 1 | The rest of tier 0 |
| 2 | `user32` and `gdi32` for tier 1, so window programs start |
| 3 | An adapter so Impossible UI can use the OS's own drawing engine (26 functions in the SDK's `abi/engine.json`) |

This order is a suggestion from reading both projects, not the project's own plan.
