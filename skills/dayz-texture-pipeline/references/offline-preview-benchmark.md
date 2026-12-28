# Offline preview benchmark: synthetic decorative panel

Scope: comparative whole-job check of pre-wave commit `14c6a9fb27bfda9434be8610c0d7d0de92c85eb6` versus merged `ea59fa92e62bfa83b8b20b1bba116121ead3e5fc`. Draft #410/#411 were excluded; #409 was optional diagnostic, neither timed nor invoked. This is one synthetic task with noisy timing—not an installed version, actual prop, universal improvement, quality guarantee, or live game result.

Environment: isolated Linux, Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0. Same arguments, input bytes, dependencies, working directory, and fresh output directories.

Fixture: 1024x1024 generic decorative panel; structured base color; normal in explicit DX convention with blue=32 for reconstruction; packed ORM; environment PNG 128 px. Generate the fixture using the recipe below. SHA-256 receipts require the same bytes and encoder versions: base `fd172841ad3bc0f561d2af77ba6da7fcb4c916dd8bc66385421934c799635fdf`; normal `aec08c0fb74869e714ccbf0265a94230c93da0c6ca25b986ebb9628af2041eb4`; ORM `8c9e199ca8392ccf5a6603df55f979bf1d6c271bf31d4b5e9c214b1fab595de5`; env `c155261487e349465bab38ad56d65059320929c15e22fa9d1d5b0d591c4cc90f`; evidence JSON `d118ad20932cfe9baf672d6b06cb91591081e62e7eaeac2ec2126c4544f6e8c5`; harness `727139258b851890434a2b8ddc3a8193b739926306a8da2ae2b8ab2283e8fdbd`.

Commands, run from the same directory against each snapshot:

```text
python pbr_to_dayz.py --base-color input/base.png --normal input/normal.png --normal-convention dx --orm input/orm.png --surface METAL --stem panel --out <fresh-output>
python super_preview.py <fresh-output>/panel.rvmat --env input/env.png --base-color input/base.png --orm input/orm.png --out <fresh-output>/preview.png
```

No `--size`, so the default ball size is 256; this run produces an 800x600 preview. No PAA conversion or DayZ involvement.

Method: one warm-up per snapshot (excluded), then seven paired alternating AB/BA process invocations. Measure each converter and preview subprocess with `time.perf_counter()` and its own Linux `os.wait4` child peak RSS (KiB). For each run, whole-job time is the sum of the two stage times, not the sum of the stage medians. Each displayed time and RSS is the median of seven runs for the corresponding snapshot. Change is `100 * (merged median / pre-wave median - 1)`; a faster pair has strictly lower elapsed time (or lower RSS for the memory rows).

| Stage | Pre-wave | Merged | Change | Faster pairs |
|---|---:|---:|---:|---:|
| Whole job | 4.0787 s | 3.9208 s | -3.87% | 6/7 |
| Conversion | 0.9621 s | 0.9969 s | +3.62% | 3/7 |
| Preview | 3.1079 s | 2.9239 s | -5.92% | 7/7 |
| Conversion peak RSS | 126312 KiB | 124020 KiB | -1.81% | 7/7 |
| Preview peak RSS | 181508 KiB | 181608 KiB | ~flat | — |

Conversion shows no demonstrated speedup. Preview dominates total time; the preview stage measures the complete CLI invocation, which imports shared converter code and calls its packed-ORM helper. This comparison does not isolate individual patches or attribute the preview-stage gain to preview-only changes. Helper gains do not sum into whole-job gains or imply FPS.

### Paired measurements

These are the measured stage values (seconds rounded to seven decimals; RSS in KiB). Odd pairs ran A then B; even pairs B then A. Use the per-run sums and per-snapshot medians above to reproduce the displayed table. Harness and full JSON hashes identify retained benchmark receipts; the table below provides the measured values needed for recalculation without those artifacts.

| Pair | A convert (s) | A preview (s) | A convert RSS | A preview RSS | B convert (s) | B preview (s) | B convert RSS | B preview RSS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.9944759 | 3.1987481 | 126332 | 181696 | 1.1640980 | 2.9991990 | 124024 | 181580 |
| 2 | 0.9342285 | 3.1572880 | 126248 | 181508 | 0.9129283 | 2.9165849 | 124020 | 181752 |
| 3 | 0.9620668 | 3.2362286 | 126316 | 181508 | 0.8512725 | 2.8823987 | 124108 | 181856 |
| 4 | 1.0680965 | 3.0106188 | 126312 | 181500 | 0.9969104 | 2.9238860 | 124016 | 181608 |
| 5 | 0.9037918 | 3.0436355 | 126348 | 181464 | 0.9994427 | 3.0278698 | 123912 | 181608 |
| 6 | 1.0147428 | 3.0327428 | 126292 | 181460 | 1.0318974 | 2.8882292 | 124028 | 181552 |
| 7 | 0.9448170 | 3.1079319 | 126280 | 181544 | 0.9453775 | 3.0103717 | 123980 | 181560 |

Equivalence: every pair produced 8 byte-identical outputs (5 PNG, 3 RVMAT); PNG pixel hashes, modes, and dimensions matched; diagnostics matched after only path/line normalization.

Reproducibility checklist:
- Freeze snapshots, dependencies, fixture bytes, commands, and defaults.
- Use fresh output directories; warm once; alternate paired runs.
- Record stage wall time and per-stage child peak RSS separately, including paired wins.
- Confirm byte, pixel, mode, dimension, and normalized diagnostic equivalence.
- Report timing noise and scope limits.

For further measurement, choose an authorized team-owned generic decorative prop and explicit normal convention, repeat the same paired comparison, and do not assert results beforehand.

## Synthetic input recipe

Generate the four input files using the same Linux environment, NumPy and Pillow builds; verify the SHA-256 values above before reproducing this exact fixture. A Windows smoke run with NumPy 2.5.2 and Pillow 13.0.0 successfully generated all four PNG files, but their byte hashes differed from the Linux receipts. For a new host-specific comparison, freeze the locally generated inputs across both snapshots and record their hashes rather than claiming reproduction of the original input bytes. The normal is deliberately synthetic and blue is deliberately too low, so this fixture exercises reconstruction; do not generalize its convention to unmeasured maps.

```python
import numpy as np
from PIL import Image
from pathlib import Path

p = Path("input")
p.mkdir()
n = 1024
y, x = np.mgrid[:n, :n]
rng = np.random.default_rng(42)
ripple = np.sin(x / 16) * np.cos(y / 19)
grain = rng.normal(0, 1.8, (n, n))
stripe = (x // 180 + y // 240) % 3
base = np.stack((85 + 32*stripe + 5*ripple + grain,
                 111 + 23*stripe + 5*ripple + grain,
                 133 + 15*stripe + 5*ripple + grain), axis=-1)
Image.fromarray(np.clip(np.rint(base), 0, 255).astype("uint8"), "RGB").save(p / "base.png")
nx = .16 * np.sin(x / 27)
ny = .14 * np.cos(y / 23)
normal = np.stack((127.5*(1+nx), 127.5*(1+ny), np.full_like(nx, 32)), axis=-1)
Image.fromarray(np.rint(normal).astype("uint8"), "RGB").save(p / "normal.png")
orm = np.stack((190 + 40*ripple, 90 + 65*(stripe == 1) + 10*ripple,
                35 + 170*(stripe == 2)), axis=-1)
Image.fromarray(np.clip(np.rint(orm), 0, 255).astype("uint8"), "RGB").save(p / "orm.png")
y, x = np.mgrid[:128, :128]
env = np.stack((80 + np.minimum(x, 127)*.7, 100 + np.minimum(y, 127)*.65,
                120 + np.minimum(x+y, 254)*.45), axis=-1)
Image.fromarray(np.rint(env).astype("uint8"), "RGB").save(p / "env.png")
```
