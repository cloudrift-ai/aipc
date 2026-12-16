# Host power service (specification)

The host side of the GPU power cycler: a daemon, `gpucyclerd`, that owns every board on the host, detects dead GPUs, probes them and runs the cold-cycle sequence, plus `gpucyclerctl`, a thin command line over the same API. **Nothing here is implemented yet.** Ask the owner before writing it.

Scope: the cold path only. When a GPU dies, its VM is stopped (QEMU exits), the service probes the GPU and cycles it, and the VM starts again. There is no live detach or re-attach to a running VM. The service never calls libvirt; the orchestrator (CloudRift, see [cloudrift.md](cloudrift.md)) owns the VMs, and the service owns the GPU hardware. The split keeps a single writer for each kind of state.

## What it owns

- Every board, by its `/dev/serial/by-id/` path, opened with exclusive access (`TIOCEXCL`). A udev rule makes the boards' tty nodes root-only (or a dedicated `gpucycler` group, mode 0660).
- The map from each GPU to its board channel, its root port, its functions and its expected IDs, read from the configuration and checked against sysfs at start-up.
- The cold-cycle sequence and the vfio-pci binding of each GPU's functions.
- One rule it enforces itself whoever asks: it never cuts power to a GPU that any process still holds open.

## Configuration

`/etc/gpucycler/gpucycler.toml`:

```toml
[[board]]
serial = "GC0000000001"

[[gpu]]
name = "gpu0"                 # the name every API call uses
bdf = "0000:43:00.0"          # function 0 at install
ids = "10de:2b85"             # vendor:device of function 0
subsystem = "19da:xxxx"       # optional, checked after every cycle
board = "GC0000000001"
channel = 1
off_s = 10                    # default off time
link = "16GT/s x8"            # expected link after a cycle (at least this)
max_cycles_per_hour = 3
power_limit_w = 400           # over-power alert level sent to the board (LIMIT)
```

The service works out each GPU's root port from sysfs (the parent bridge of the topmost device below it) and its functions (every device below the root port). Cards with an on-card switch (AMD Navi, Intel Arc) have a switch upstream port as the topmost device; NVIDIA cards have function 0 there.

## GPU state

```json
{
  "gpu": "gpu0",
  "board": "GC0000000001", "channel": 1,
  "root_port": "0000:40:03.1",
  "topmost": "0000:43:00.0",
  "functions": ["0000:43:00.0", "0000:43:00.1"],
  "ids": {"vendor": "10de", "device": "2b85"},
  "service": "in_use",
  "health": "ok",
  "evidence": [],
  "holder": {"pid": 4242, "comm": "qemu-system-x86"},
  "power": {"on": true, "watts": 31.5, "energy_j": 123456789, "peak_1ms_w": 610.0, "connector_c": 41.0},
  "link": {"up": true, "speed": "16GT/s", "width": 8},
  "bars": {"0": "32M", "1": "32G", "3": "32M"},
  "op": null,
  "cycles_24h": 0, "failures_in_row": 0
}
```

- `service`: `in_use` (a process holds a vfio fd on one of its functions), `free` (bound to vfio-pci, nobody holds it), `cycling`, `failed` (the last cycle failed), `out_of_service`, `absent`.
- `health`: `ok`, `suspect`, `dead`, `power_fault`, `unknown`.
- `holder` comes from scanning `/proc/*/fd` for the group's `/dev/vfio/<group>` or the function's `/dev/vfio/devices/vfioN`. It is the source of truth for "in use"; any VM name shown with it is best effort.

## Detection

The service polls each GPU once a second while the channel is on and no operation is running on it. An L1 entry counts only when it persists for 3 samples over at least 5 s.

- **L1a:** the root port's Data Link Layer Link Active bit reads 0 (where the port reports it), or Link Disable is set without the service having set it.
- **L1b:** a hardware config read of function 0's vendor ID (the sysfs `config` file, never the cached `vendor` file) returns `0xffff`. A read that blocks past 1 s counts as unknown, not dead.
- **L1c:** a fatal or uncorrectable AER or DPC event on the root port or the GPU (uevents `ERROR_EVENT`, the `aer_dev_*` counters, the `ras:aer_event` tracepoint). One occurrence is enough.
- **L2 (triggers a probe):** a report forwarded by the orchestrator (`gpu.report_signal`, for example a guest's NVIDIA Xid 79, an Intel xe `cold-reset` wedge event or a failed amdgpu reset), a step in the board's power reading from a varying load to a flat value, or a VM paused in QEMU's `internal-error` state.

Verdict: `dead` if any L1 holds, `suspect` if only L2 holds, `power_fault` if the channel is on and draws under 2 W (a connector or board fault: never cycle it, take the GPU out of service). L1 is suppressed while the service runs its own operation on that GPU and for 10 s after the orchestrator reports a VM start or reset. The board's reading confirms each cycle: the draw falls to about 0 W while off and comes back to the card's idle draw.

## API

Newline-delimited JSON over `/run/gpucycler.sock` (root:gpucycler, 0660). Every caller is logged with its SO_PEERCRED identity. Every response has `ok`, `error` and `detail`. Mutating calls take a `request_id`; a repeat with the same id returns the first result.

| Call | Does | Errors |
| --- | --- | --- |
| `gpu.list`, `gpu.get {gpu}` | Read state | `NOT_FOUND` |
| `gpu.probe {gpu}` | Run the L1 checks now; returns `health` and `evidence` | `NOT_FOUND` |
| `gpu.prepare_release {gpu}` | Write an empty `reset_method` on every function, so the kernel won't spend up to 60 s trying a function-level reset on a dead card when QEMU releases it. Only when `health` is `dead` | `NOT_DEAD` |
| `gpu.cycle {gpu, lease, request_id, off_s?, reason}` | Run the cold-cycle sequence; returns an `op_id`. Needs `service` in `free` or `failed` | `IN_USE {holder}`, `BUSY {op_id}`, `LEASE_REQUIRED`, `LEASE_CONFLICT {owner}`, `OUT_OF_SERVICE`, `RATE_LIMITED`, `LOCKED_ON`, `BOARD_OFFLINE` |
| `op.get {op_id}`, `op.wait {op_id, timeout_s}` | Operation status and result | |
| `lease.acquire {gpu, owner, ttl_s}`, `lease.renew`, `lease.release` | One reconciler per GPU; `cycle`, `power` and `set_service` need it | `LEASE_CONFLICT` |
| `gpu.set_service {gpu, out_of_service, reason, lease}` | Take a GPU out of service or put it back | |
| `gpu.power {gpu}` | The board's live readings for that GPU: watts, joules, per-lane currents and voltages, peaks per window, connector temperature, the channel's counters | `BOARD_OFFLINE` |
| `gpu.report_signal {gpu, source, kind, detail}` | The orchestrator forwards guest evidence; may raise `suspect` and start a probe | |
| `events.subscribe {since_seq}` (optional) | A stream of events with a monotonic `seq`, replayed from `since_seq` | |

Events are hints: `gpu.health`, `gpu.holder`, `gpu.service`, `op.phase`, `op.done`, `gpu.power_fault`, `gpu.overpower`, `gpu.overtemp`. A consumer re-reads `gpu.get` after a reconnect, so a missed event never wedges it.

## The cold-cycle sequence

Each phase is journalled to disk before it acts, so a restart can finish or undo it. `op.phase` events name each one.

1. **Pre-check** (`queued`): lease held, no process holds any function, the board is online and the channel isn't locked on, under the rate limit. Snapshot the link speed and width, the AER status, the BAR sizes and the board's readings.
2. **Remove** (`removing`): write `1` to the topmost device's sysfs `remove` (this removes every function below it). If it doesn't return within 30 s, fail with `remove_stuck`; this is why the holder check is mandatory.
3. **Mask and disable the link** (`link_disabled`): save the root port's AER Uncorrectable Error Mask and set Surprise Down in it, then set Link Disable in its Link Control register and wait for Data Link Layer Link Active to read 0 (where the port reports it).
4. **Power off** (`power_off`): `CYCLE ch off_ms` to the board. The board discharges the outputs (under 0.5 V), holds them off and turns the channel back on by itself.
5. **Power on** (`power_on`): wait for the board's `!CYCLE ch on`, then 500 ms for the riser and card to settle.
6. **Link up** (`link_training`): clear Link Disable and poll Data Link Layer Link Active for up to 2 s.
7. **Clean up AER**: clear the root port's AER status bits and restore the saved mask.
8. **Rescan** (`rescanning`): set `drivers_autoprobe` to 0, rescan the root port, set `driver_override` to `vfio-pci` on every new function, probe them, set `drivers_autoprobe` back to 1 (on every error path too). A udev `driver_override` rule would lose the race against the kernel's own probe.
9. **Restore BAR sizes** (`restoring_bars`): a cold card comes back at its power-on BAR sizes, often 256 MB where the BIOS had enlarged it. With no driver bound, write each recorded size back to `resourceN_resize` before binding vfio-pci.
10. **Verify** (`verifying_ids`, `binding_vfio`): vendor, device and subsystem IDs as configured, config space not all ones, link speed and width at least the snapshot's, every function bound to vfio-pci, BARs assigned. The new function addresses are returned; the orchestrator builds its hostdev XML from them and never caches them (a card with an on-card switch can come back on different bus numbers).
11. **Done** with `result` = `recovered`, or retry once with twice the off time, then fail with `did_not_return`, `wrong_id`, `link_degraded`, `bars_lost` or `remove_stuck` and the evidence.

## Crash recovery

On start, for every GPU, the service reads the board (channel on or off), the root port (Link Disable, AER mask), sysfs (device present, driver bound) and its own journal. It converges to the safe state: board channel on, Link Disable clear, mask restored, rescanned and bound to vfio-pci. An interrupted operation is recorded as `failed{interrupted}`, or completed if the rest is a pure roll-forward. A repeat of the same `request_id` returns that result. A GPU left powered off by a crash is harmless (and the board would have turned it back on itself within `off_max_ms`), but the service still restores it.

## Install-time mapping check

`gpucyclerctl verify-mapping` (GPUs idle, no VMs):

1. Passive: every mapped channel draws a card's idle power and every unmapped channel draws none.
2. Destructive, one channel at a time: run the whole sequence and check that only the configured GPU's link went down and that only that channel's current fell to zero.
3. Record each GPU's identity (IDs and, where present, the PCIe Device Serial Number) and recheck it after every cycle, so a swapped cable is caught.

The passive check also runs at every start and every minute.

## Logging and metrics

- **Journal:** structured journald entries per phase, with the GPU, op id, request id and the caller's identity.
- **History:** one JSON record per operation in `/var/lib/gpucycler/history.jsonl`: every phase with its timestamps, AER status and link before and after, the board's readings before, during and after, the result. The fleet's first 1,000 stop, cycle and start runs come from this file.
- **Prometheus** on `127.0.0.1:9466/metrics`:
  - `gpucycler_power_watts{gpu,board,channel}`, `gpucycler_lane_current_amps{...,lane}`, `gpucycler_lane_voltage_volts{...,lane}`, `gpucycler_energy_joules_total{gpu}`
  - `gpucycler_power_peak_watts{gpu,window="100us|1ms|10ms|100ms|1s|10s"}`
  - `gpucycler_connector_celsius{gpu}`
  - `gpucycler_cycles_total{gpu,result}`, `gpucycler_cycle_seconds{gpu,phase}` (histogram)
  - `gpucycler_health{gpu,state}`, `gpucycler_service{gpu,state}`
  - `gpucycler_faults_total{gpu,lane}`, `gpucycler_overpower_total{gpu}`, `gpucycler_overtemp_total{gpu}`
  - `gpucycler_board_up{board}`, `gpucycler_board_counters{board,counter}` (the board's own flash counters)

Under VFIO the host can't read a GPU's power or set its power cap, so these metrics are the host's only per-GPU power reading. They show whether a tenant's card stays inside the node's power budget; they can't enforce it.

## Platform checks before relying on it

On the H12D-8D (EPYC 7702P), on one card first (the prototype's first job, see [bringup.md](bringup.md)):

- Who owns AER and DPC (`dmesg | grep -iE "_OSC|AER|DPC"`). With firmware-first error handling, masking Surprise Down in the root port may not stop the firmware treating the link-down as fatal.
- Whether the root ports report Data Link Layer Link Active (`LnkCap: LLActRep+`), have DPC, or are hot-plug capable (`SltCap: HotPlug+`, which would let `pciehp` act on the link-down itself).
- That the card comes back at the same address with the same BAR sizes, and that its slot 3.3 V really falls to 0 V while off.
