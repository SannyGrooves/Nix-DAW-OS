# 3. Test and debug

Run these in `~/impossible/impossible-os`.

## Tests

| Command | What it does | Seen here |
| --- | --- | --- |
| `bash scripts/test-smoke.sh` | Build, boot without a window, check it reaches `C:\>` | Passed, about 1.5 minutes |
| `TIMEOUT=420 bash scripts/test.sh SUITE=mm QUIET=1` | One area | 2,666 kernel and 17 user-mode tests passed, 40 seconds |
| `TIMEOUT=420 bash scripts/test.sh QUIET=1` | Everything | 98,129 kernel and 17 user-mode tests passed, 2 minutes |

- Areas for `SUITE=`: `mm fs sched ob security ipc boot abi storage exec x86 desktop ex nls knf except quota`
- The full serial output is in `build/test.log`.
- The default time limit is 60 seconds; `TIMEOUT` raises it on a slow machine.
- The project's notes warn that the full run can hang without KVM. It finished here without KVM. If it hangs for you, enable KVM or run one area at a time.
- Afterwards, run `rm -f build/OVMF_VARS_4M.fd` before booting by hand.

## Debugger

```bash
rm -f build/OVMF_VARS_4M.fd
bash scripts/debug.sh
```

This starts the OS paused and opens `gdb`. At the `(gdb)` prompt:

| Type | Meaning |
| --- | --- |
| `c` | Continue |
| `bt` | Show the call stack |
| `info registers` | CPU registers |
| `quit` | End the session |

Add your own stop with `bash scripts/debug.sh --breakpoint=vfs_open`.

**Stopping on a crash.** The script lists five default stops, but `panic`, `general_protection_fault_handler` and `double_fault_handler` are not in the built kernel, so only `kernel_main` and `page_fault_handler` trigger. To stop on a fatal crash, add the two real entry points:

```bash
bash scripts/debug.sh --breakpoint=KeBugCheckEx --breakpoint=KeBugCheckExFrame
```

`debug.sh` needs a window. Without one, use two terminals:

```bash
# terminal 1
bash scripts/run-qemu.sh --debug --headless

# terminal 2
gdb -nx -ex 'symbol-file build/kernel.exe' \
        -ex 'target remote localhost:1234' \
        -ex 'break kernel_main'
```

- If a breakpoint never triggers with KVM on, use `hbreak` in place of `break`.
- The `.gdbinit` in the repository root points at `build/kernel.elf`, which the build does not create. `-nx` skips it.

## Adding code

- New `.c` files under `src/kernel`, `src/libc`, `src/libs` and `src/desktop` are picked up by the build automatically. Some third-party folders are excluded.
- Everything compiles with `-Wall -Wextra -Werror`, so a warning stops the build.
- User programs are listed by hand: see the `userland:` target in the `Makefile`.

## Adding a kernel test

Create `src/kernel/test/test_widget.c`, in this shape:

```c
static void test_widget_rejects_null(void) {
    TEST_ASSERT_EQ(widget_open(NULL), STATUS_INVALID_PARAMETER, "NULL name refused");
}

void test_register_widget(void) {
    test_suite_register_cat("widget_rejects_null", test_widget_rejects_null, TEST_CAT_OB);
}
```

`widget_open` stands for your own function. Then, in `src/kernel/test/test_runner.c`, declare `extern void test_register_widget(void);` and call `test_register_widget();` next to the other registrations. Copy the `#include` lines from a neighbouring test. Full reference: `docs/infrastructure/kernel-test-harness.md`.

## Before you commit

1. `bash scripts/build.sh` ends with `BUILD OK`.
2. `bash scripts/test.sh` passes, and the OS still boots.
3. Undo the files the build rewrites, unless you mean to commit them:
   ```bash
   git restore docs/test-coverage
   ```
4. `bash scripts/lint.sh` is the style check. It **already fails before your changes**: 1 error on `main` and 5 on `claude/sdk-bridge`. Compare against that.
5. Commit messages use the form `scope: description`.

The repository's Git hooks are **off** in a fresh clone. `scripts/install-hooks.sh` turns them on. They enforce the original project's own rules, including review checks, and can refuse a commit or push, so read the script first.

Next: [04-os-code-map.md](04-os-code-map.md)
