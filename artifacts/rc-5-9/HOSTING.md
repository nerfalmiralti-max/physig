# Operating evidence · isolated Render Free

**Decision on 17 December 2026.** Keep the existing isolated service for occasional short demonstrations. Prefer 5–10 s H.264 MP4 at 720p and 30 Hz, one user at a time. Bring the [offline build](../../docs/OFFLINE_DEMO.md) for live judging. No paid change was made. Long requests and bursts are outside the recommended envelope.

## Observations

All fixtures were synthetic. p5 and p10 are scaled portrait transformations of the included example. p15, p20 and p30 are separately rendered continuous motion. These are different inputs, so the rows do not isolate duration as the only causal variable. The p files are 720 × 1280 at 30 Hz. The final 5 s input is 1920 × 1080 at 60 Hz. No physical handset was involved. [Client and input checks](../../experiments/rc_probe.py) · [Reproduction](../../competition/reproducibility/README.md)

Client seconds run from sending the HTTP request until the response body is read. Upload seconds measure the API's receipt of the body, excluding upstream buffering. Worker margin is 120 minus the measured worker duration. CPU is the sum of the reported worker stage CPU seconds. Cgroup values are sampled MiB for the container and can miss spikes. They differ from summed process RSS because shared and cached pages are accounted for differently. Missing telemetry on failure stays missing.

### 14 December · [5a5bb0a](staging.jsonl)

| Generated clip | HTTP | Client s | Upload s | Worker s | Margin s | CPU s | Cgroup MiB | Observed | Model decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| p5.mp4 | 200 | 33.215 | 0.197 | 30.578 | 89.422 | 4.038 | 137.602 | 150/150 | ambiguous_models |
| p10.mp4 | 200 | 49.731 | 0.253 | 47.810 | 72.190 | 6.499 | 138.352 | 300/300 | ambiguous_models |
| p15.mp4 | 200 | 74.614 | 0.089 | 68.930 | 51.070 | 9.523 | 143.098 | 449/450 | supported_model |
| p20.mp4 | 200 | 103.181 | 0.142 | 91.915 | 28.085 | 12.758 | 165.090 | 599/600 | supported_model |
| p30.mp4 | 504 | 121.408 | — | — | — | — | — | — | timeout |
| p15.mp4 | 200 | 76.086 | 0.116 | 73.508 | 46.492 | 10.113 | 176.426 | 449/450 | supported_model |
| p5.mp4 | 200 | 33.213 | 0.165 | 30.390 | 89.610 | 4.036 | 170.555 | 150/150 | ambiguous_models |
| mp4-h264-1080-60.mp4 | 200 | 39.850 | 0.236 | 36.264 | 83.736 | 4.855 | 161.555 | 300/300 | ambiguous_models |

### 17 December · [4b2c7de](staging-release.jsonl)

| Generated clip | HTTP | Client s | Upload s | Worker s | Margin s | CPU s | Cgroup MiB | Observed | Model decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| p5.mp4 | 200 | 28.730 | 0.151 | 27.508 | 92.492 | 3.647 | 135.789 | 150/150 | ambiguous_models |
| p10.mp4 | 200 | 54.790 | 0.261 | 44.793 | 75.207 | 6.080 | 136.348 | 300/300 | ambiguous_models |
| p15.mp4 | 200 | 69.053 | 0.084 | 67.546 | 52.454 | 9.306 | 143.352 | 449/450 | supported_model |
| p20.mp4 | 200 | 91.824 | 0.058 | 82.021 | 37.979 | 11.414 | 143.688 | 599/600 | supported_model |
| p30.mp4 | 200 | 121.727 | 0.135 | 119.895 | 0.105 | 16.767 | 142.301 | 899/900 | supported_model |
| p15.mp4 | 200 | 72.929 | 0.088 | 63.331 | 56.669 | 8.762 | 144.699 | 449/450 | supported_model |
| p5.mp4 | 200 | 30.215 | 0.143 | 28.267 | 91.733 | 3.738 | 137.000 | 150/150 | ambiguous_models |
| mp4-h264-1080-60.mp4 | 200 | 42.452 | 0.229 | 33.930 | 86.070 | 4.554 | 128.258 | 300/300 | ambiguous_models |

The two bounded series completed 7/8 and 8/8 analysis requests over HTTPS. All seven successful matched rows had identical trajectory digests, scientific decisions and tracked forecast RMSE across deployments. The p30 request failed on 14 December. The next three requests completed and final health was available. On the new image p30 finished only 0.105 s inside the worker deadline, even though the client spent 121.727 s overall. Another three requests succeeded and the slot was idle at the end. This small sample cannot establish an uptime guarantee or a causal speed difference.

On both dates an unapproved browser origin returned 403, unknown method and empty body 422, health reported busy during processing and a concurrent request returned 429 with Retry-After 10. The tested concurrent refusal uses the single analysis slot. The separate Docker budget was verified by the local API suite and [live health](health-live.jsonl). We did not deliberately exhaust the public budget. The first [rollout sample](health-release.jsonl) still served the prior image. The next two checks reported the new revision in 0.301 and 0.361 s.

The [idle probe](after-idle.jsonl) followed a gap of about 11 h 42 min in our requests. The first check took 23.022 s and the next took 0.363 s. This is consistent with startup delay. We did not control other traffic or observe a platform sleep transition. An [earlier series](../engine-v3/stage-after.jsonl) had one 30 s success at 116.593 s. The subsequent 504 in the first table shows why nominal input limits are insufficient as a reliability claim.

### Browser and compute costs

The same ten-second video returned 300 observed angles and 60 held-out pairs in both [before](mobile-preview.json) and [after](mobile-release.json) browser sessions on the branch. Client times were 45.043 and 49.064 s. The latter worker spent 8.300 s on imports, 30.692 s on tracking, 2.100 s on analysis and 0.498 s on export. It reported 43.522 s total worker time, 138.324 MiB sampled cgroup maximum and 166.492 MiB sampled worker RSS. The remote browser used the configured HTTPS endpoint without a proxy or authentication bypass. It checked the report and trajectory download. This used Windows Edge in a Pixel 5 viewport with emulated touch.

On the [existing Windows profile](../engine-v3/profile-after.json), 300 frames required 15 global searches and 285 local attempts. Selected elapsed costs in seconds were imports 1.661, SVM load 0.000419, decoding 0.608, all resizes 1.862, camera checks 0.403, pyramid filters 0.930 and local search 0.864. These nested measurements overlap. CSV, JSON file and JSON response took 0.0127, 0.0090 and 0.0004 s, respectively. The combined report and temporary-directory block took 0.194 s. Replacing serialization is unlikely to resolve CPU-limited tracking. Keep the [current hybrid search](../../docs/ENGINE_UPGRADE.md), global rechecks, worker isolation, timestamp checks and every frame. A persistent native decoder would trade startup savings against crash recovery and memory isolation. No new acceleration claim or durable queue is justified by these runs.

## Resource and privacy boundaries

- The [API](../../backend/README.md) permits at most 32 MiB in 60 s and a separate 120 s analysis deadline. The [decoder](../../physiq/vision.py) bounds count at 3,600 frames, duration at 30 s, input area at 4096 × 2304 pixels, one dimension at 8192, and work area at 1920 × 1080. The web worker also limits width to 480. High resolution, variable frame times, rotation and codec support need actual device checks.
- One non-root Uvicorn worker admits one upload or analysis. Docker caps connection concurrency at 16 and shares eight admissions per rolling minute. Busy requests do not consume this allowance. The local [budget test](../../tests/test_api_upgrade.py) includes expiry. A restart clears the counter. Clients can omit Origin, and one client can consume the shared allowance. Before wider exposure enforce ingress controls and platform memory, disk and process caps. A malicious codec input remains a residual risk.
- Work runs in a subprocess in a per-request temporary directory. The 384 MiB worker RSS watchdog samples memory. Disconnect detection, cancellation and timeout trigger cleanup. A proxy can delay disconnect notification. No durable upload history or resume function exists. App diagnostics use a request ID and operational fields, with no payload or calibration header. The user controls browser persistence and downloaded JSON, which can contain reference descriptions. Platform transport logs have a separate retention policy. Use only approved anonymized media.

## Hosting choices reviewed on 17 December 2026

Listed resources and prices are provider details. Only the current staging and local setups have PHYSIQ measurements here. Charges can change with region, workspace, transfer, build and other usage.

| Option | Advertised capacity and cost | Request, storage and operating tradeoff |
|---|---|---|
| Existing Render Free | 0.1 CPU, 512 MB, $0 within allowance | Public HTTPS, Docker, ephemeral storage, idle after 15 minutes, 750 shared free instance hours per workspace per month. Cold starts and timeouts complicate live judging. Already configured. |
| Render paid compute | 0.5 CPU and 512 MB for $7 per month, or 1 CPU and 2 GB for $25 | Same container and HTTPS, no free idle policy. Ephemeral by default. The smaller option adds CPU without extra RAM. Benchmark it only after permission if the event needs a steady online service. |
| Google Cloud Run, request-based example | 1 vCPU, 1 GiB, concurrency one, minimum zero. Illustrative Tier 1 active rates $0.000024/vCPU-s and $0.0000025/GiB-s. | Public HTTPS with explicit public access. Docker, cold starts at zero, ephemeral writes count against memory. Default request timeout 300 s, configurable to 3600. HTTP/1 server caps requests at 32 MiB. Requires a billing setup, deployment permissions, registry, revised admission and monitoring. |
| Existing laptop | Actual hardware varies. No new hosting charge. | Prebuilt loopback services, local files and browser profile. No public HTTPS or Docker needed. Retain the same application deadline. Requires the prepared laptop, operator and rehearsal. |

[Render compute](https://render.com/docs/compute-plans) · [prices](https://render.com/pricing) · [free restrictions](https://render.com/docs/free) · [Docker](https://render.com/docs/docker) · [request timeouts](https://render.com/articles/why-does-my-render-app-time-out-after-30-seconds). Render documents a much longer platform request window. The observed 504 included the application's own 120 s error message. A provider change alone does not remove that deadline.

[Cloud Run pricing](https://cloud.google.com/run/pricing) gives monthly request-based allowances equivalent to 180,000 vCPU-s, 360,000 GiB-s and two million requests at the reference rates, shared by billing account. For illustration, 1,000 jobs at 50 active seconds per job on that configuration would consume 50,000 vCPU-s and 50,000 GiB-s, about $1.33 in compute at list rates before allowances and ancillary charges. That duration is an assumption, not a Cloud Run benchmark. [Timeouts](https://cloud.google.com/run/docs/configuring/request-timeout) · [limits](https://cloud.google.com/run/quotas) · [container contract](https://cloud.google.com/run/docs/container-contract).

For these successful inputs the time budget was more restrictive than observed memory. Unmeasured spikes still matter. If unrestricted public demand becomes necessary, first test a modest CPU increase against the same hashes, simultaneous users and actual phones. Do not promise a speedup, spend money or register a cloud billing account based on the comparison.
