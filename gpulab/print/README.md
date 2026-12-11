# Print plates

One plate on the first-generation Qidi X-Plus: AIPC's PSU bracket, oriented and sliced with the same profiles as on AIPC's PSU bracket plate. The board and the seven riser boards stand on metal standoffs screwed to the deck and need no printed parts.

| Plate | Part | Prints | Material and profile |
| --- | --- | ---: | --- |
| [01_psu_bracket](01_psu_bracket.3mf) | PSU bracket | 1 | HT-PLA-GF, `printer:ht-pla-gf-psu.json`, 0.4 mm hardened nozzle |

The notes and print audit for the bracket are in [AIPC's print README](../../aipc/print/README.md). If AIPC already printed a spare, it fits here unchanged.

G-code is not committed. From the repo root:

```bash
make gcode BUILD=gpulab
```
