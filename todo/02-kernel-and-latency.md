# Kernel and latency

## Done

- The stock NixOS 6.18 LTS kernel (6.18.70), downloaded ready-built.
- Low-latency boot and memory settings.
- A choice of `default`, `latest` or `realtime` kernel.
- A small example module, `nixdaw`, which reports through `/proc/nixdaw`.
- `ntsync` loaded, for Wine.
- Taken from Impossible OS ideas: logs kept across reboots, a stop screen with a QR code, a watchdog, and protection when memory runs out.
- A Latency Checker: `sudo nixdaw-latency-check --seconds 60`, or **Latency Checker** in the menu. DPC (softirq) counts per process and thread, what queued them, interrupt handlers, wake-up times, buffer length and dropouts, as a report page.
- A tray icon for it, which can be left out (`tray.latencyChecker`).

## How it is built

| Part | File |
| --- | --- |
| Kernel choice and modules | `nixdaw/modules/kernel.nix` |
| Boot and memory settings, DAW mode service | `nixdaw/modules/performance.nix` |
| Logs, stop screen, watchdog | `nixdaw/modules/impossible.nix` |
| Example module (GPL-2.0) | `nixdaw/pkgs/kmod-nixdaw/` |
| Latency Checker: collecting, DPC tracing, audio figures, report page | `nixdaw/pkgs/nixdaw-tuning/latency_check.py`, `dpc.py`, `audio_latency.py`, `report_html.py` |
| Tray icon (C++ and Qt) | `nixdaw/pkgs/latency-tray/`, `nixdaw/modules/tray.nix` |

| Setting | Effect |
| --- | --- |
| `preempt=full` (not on `realtime`) | urgent work interrupts the kernel sooner |
| `threadirqs` | interrupt handlers get priorities |
| `rcu_nocbs=all` | RCU work runs in threads that audio can outrank |
| `vm.swappiness=10`, `vm.compaction_proactiveness=0` | samples stay in memory, no background reshuffling |
| `nohz_full=all` | off; `tuning.tickless` turns it on |

"DPC latency" is a Windows term. Linux has no DPCs: the Latency Checker counts softirqs, the closest thing. Reasons for every setting, and what was left out: [guide 08](../nixdaw/docs/08-performance.md). Kernel work: [guide 03](../nixdaw/docs/03-kernel.md).

## To do

- [ ] Measure on a real PC with a real project playing. Keep the report in `docs/latency/`.
- [ ] Check the Latency Checker's figures on that PC: an emulator has few real devices, so most DPCs there come from timers.
- [ ] Measure the real round-trip delay with a loopback cable. The checker only calculates it from the buffer size.
- [ ] Compare `default` and `realtime` on the same PC under the same load.
- [ ] Compile and boot the `realtime` kernel. It has never been compiled. It has no Intel `i915` graphics driver, so check your hardware first.
- [ ] Offer the realtime kernel as a second boot menu entry.
- [ ] Boot the `latest` kernel once. Only its configuration was checked.
- [ ] Decide on the settings the design asks for and this version lacks: limiting processor idle states at boot, USB autosuspend off, PCIe power saving off.
- [ ] Run a 30-minute `cyclictest` under load. The design's goal is under 500 µs worst case on the stock kernel.
- [ ] Replace or remove the example module when a real driver is needed.
