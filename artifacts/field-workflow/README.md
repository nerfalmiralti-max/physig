# Sealed workflow rehearsal · 17 December 2026

**Synthetic only.** One rendered disk (seed 24311), one synthetic session and one set of generator labels. 192 × 144 pixels, 201 frames, 184 visible and 17 hidden. Four-pixel tolerance at source resolution. No human observer, physical apparatus, phone or independent laboratory was involved.

[Manifest](demo.json) · [Full report](report.json) · [Per-arm results](comparison.csv) · [Figure](comparison.svg) · [Protocol and metrics](../../docs/FIELD_STUDY.md)

| Arm | Visible frames with accepted center | Correct within tolerance | Accepted center RMSE, px | Future RMSE vs renderer, rad | Future RMSE vs tracker, rad |
|---|---:|---:|---:|---:|---:|
| Global disk | 184/184 | 184/184 | 0.43926 | 0.000921 | 0.003570 |
| Hybrid disk | 184/184 | 184/184 | 0.43926 | 0.000921 | 0.003570 |
| Nut on disk | 3/184 | 0/184 | 55.38382 | unavailable | unavailable |
| Classical | 120/184 | 120/184 | 0.43977 | 0.000358 | 0.003482 |

The small image forces full searches in hybrid mode. Matching outputs here are a regression check. The disk and classical paths selected the damped candidate. Fewer observations contribute to classical tracking. Its smaller future error on one release cannot rank methods. The experimental nut classifier correctly withheld a model for insufficient observations despite accepting incorrect centers. No physical gravity, calibration coverage, method superiority, confidence interval across sessions or performance on metal can be inferred.

## Repeat from the checkout root

Use the [recorded environment](../../competition/reproducibility/README.md), an empty ignored root and the SHA-256 printed by **your** demo. The input AVI digest was `bc7f9b7e53a38810c0b9c2968e0f3e1d0cf175ff2911fac8337e835a91845a69`. The archived manifest digest was `7d3961fda710b600be1133925660c096eb3f6449a92bb55395dfe39a49eee98c`. A new platform, revision, source line endings or encoder can change hashes. Retain both records and investigate differences before claiming exact reproduction.

```powershell
$py = '.\.venv\Scripts\python.exe'
$root = 'artifacts/real/rehearsal-new'
& $py -m experiments.field_study --root $root demo
$seal = (Get-FileHash "$root/manifests/demo.json" -Algorithm SHA256).Hash.ToLowerInvariant()
& $py -m experiments.field_study --root $root verify demo $seal
& $py -m experiments.field_study --root $root evaluate demo $seal replay
Get-ChildItem "$root/results/*/Example-*.csv" | Get-FileHash
```

At `4b2c7de` the verifier accepted one trial. An independent second invocation on the same machine reproduced every trajectory CSV byte for byte. The rows of comparison.csv matched after excluding only wall_s and cpu_s. Memory, runtime and SVG metadata may vary. This tests execution repeatability. An independent operator and a fresh locked set are still required.

| Trajectory | SHA-256 in both runs |
|---|---|
| global and hybrid | `6d9a188af8fdbb482bc5a8da9fd094d5bb3f00f01ca8599e72f193f15854c58d` |
| classical | `17d8075b6d9a24a2c641f38ecad48fe52b81be50d62beaad0274bf874abb384a` |
| nut | `529e37b98c94985de25dd9aaeec56d8840572d265b4b27863b3a1d1a56e5b864` |
