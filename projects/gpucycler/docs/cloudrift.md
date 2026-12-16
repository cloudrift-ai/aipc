# Integration with CloudRift (documentation only)

How an orchestrator that runs one VM per GPU uses the power service ([host-service.md](host-service.md)) to recover a dead GPU. CloudRift is the first such orchestrator in gpulab; this page says which calls it makes and when, and nothing about CloudRift's internals. **Nothing here is implemented.**

## The rule: cycle only a stopped VM's GPU

Recovery happens when the VM is reset, never under a running VM:

- A VM reset is a full stop. QEMU exits, so every vfio file descriptor on the GPU closes and the kernel releases the device.
- With the GPU free, the orchestrator asks the power service to probe it and, when needed, cycle it.
- Then it starts the VM again with the GPU's current addresses.

The power service refuses to cut power to a GPU that any process still holds open (`IN_USE`), so a mistake in the orchestrator can't remove a device from under QEMU.

## When CloudRift cycles a GPU

| Event | Probe | Cycle |
| --- | --- | --- |
| Between tenants (a VM ends and the next one will get the GPU) | Yes | Always: a cold cycle is the strongest reset, and it gives every tenant a card in its power-on state (no leftover state, and no reliance on the cards' own resets, some of which are known to leave a card dead) |
| A tenant resets or restarts their VM | Yes | By policy: when the probe says `dead` or `suspect`, or always if the policy says so (the cost is the off time, about 15–30 s) |
| The power service reports `health = dead` for a running VM | The service already probed it | Not under the running VM. CloudRift alerts the tenant and, by policy, stops the VM, then cycles before starting it again |
| `power_fault` (channel on, no draw) | | Never: take the GPU out of service and alert. It is a connector, lead or board fault |

## The calls, in order

For one VM on one GPU:

1. **Stop the VM** (a full stop: `virsh destroy`, or a graceful shutdown with a timeout first). Wait until `gpu.get` shows `service = free` (no holder). Allow up to 120 s: a dead card can make the kernel's release slow.
   - If the GPU was already judged `dead` before the stop, call `gpu.prepare_release` first. It turns off the kernel's function-level reset for that GPU's functions, which otherwise can keep QEMU's exit waiting for up to 60 s on a dead card.
2. **`gpu.probe {gpu}`.** Decide per the table above.
3. **`lease.acquire {gpu, owner: "cloudrift-<node>", ttl_s: 300}`.** One reconciler per GPU.
4. **`gpu.cycle {gpu, lease, request_id, reason}`**, then `op.wait {op_id, timeout_s: 180}`. Use a `request_id` that CloudRift stores with its own record of the VM, so a retry after a CloudRift restart returns the same operation instead of starting a second one.
5. **On `recovered`:** read the new function addresses from the result. Rebuild the VM's hostdev entries from them (unmanaged hostdevs, `managed='no'`, so libvirt never rebinds the card to a host driver), then start the VM. `lease.release`.
6. **On failure:** the power service has already retried once with a longer off time. CloudRift may run steps 2–4 once more after a pause. After N failures in a row (2 suggested), `gpu.set_service {out_of_service: true}`, start the VM without the GPU or leave it stopped (tenant policy), alert the operator, and stop scheduling on that GPU. Putting it back in service is a manual `gpu.set_service {out_of_service: false}` after a repair.
7. **Respect `RATE_LIMITED`** (default 3 cycles per GPU per hour): a card that dies that often is failing, and cycling it hides the failure.

The time a tenant sees is the stop (seconds, up to two minutes for a dead card), the cycle (the off time plus about 5–15 s of link training, rescan and checks) and the VM's boot.

## Guest reboots

By default a reboot from inside the guest is a reset inside QEMU, and the power service never sees it. To route guest reboots through the same path, set the domain's `<on_reboot>destroy</on_reboot>`: QEMU then exits when the guest reboots, libvirt reports the domain as shut off, and CloudRift treats it as a tenant reset (stop, probe, cycle by policy, start). Without the setting, a guest reboot works as it does today, and a GPU that a guest reboot can't recover is caught by the probe at the next stop.

## Optional: events

`events.subscribe` gives CloudRift `gpu.health`, `gpu.overpower` and `gpu.overtemp` events. Use them to alert and to decide whether to stop a VM; never to cycle a GPU whose VM is running. After a reconnect, re-read `gpu.list`: the events are hints, and the state is in `gpu.get`.

## Power readings

Under passthrough the host can't read a GPU's power or set its power cap. `gpu.power` returns the board's measurement of each GPU's input power and energy. CloudRift can use it for metering and to check that each card stays near its configured limit; when a card runs over its limit for longer than the policy allows, CloudRift decides what to do (tell the tenant to set the cap in the guest, or stop the VM). The power service only measures and reports.

## What CloudRift must not do

- Never call `gpu.cycle` while its VM runs, or force a cycle around `IN_USE`.
- Never rebind a cycled GPU's functions itself, or cache their addresses across a cycle.
- Never run a second reconciler on the same host without the lease (the lease makes a second one fail loudly instead of racing).
