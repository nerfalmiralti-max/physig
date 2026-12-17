# Reproduce the pendulum candidate

**Release code** [4b2c7de](https://github.com/nerfalmiralti-max/physig/commit/4b2c7de6f42597e739a3cbfa7067e73c9a7bfd02) on codex/motion-workspace. Both Next and Docker ran this revision. Follow-up evidence commits can update the branch alias without changing application code. The dated [figure register](../figures/sources.json) uses the earlier 42a03d4 evidence. The Python and browser runs below were on Windows. The hosted worker ran in a Linux container. No new Linux CI result is asserted.

## Install and check identity

Use a clean checkout of the named revision for application reproduction. Keep these later evidence files alongside it. Follow [offline setup](../../docs/OFFLINE_DEMO.md). Windows CPython 3.14.7 used NumPy 2.5.5, SciPy 1.18.1, OpenCV headless 5.1.0.95 and Matplotlib 3.11.2. See [environment](../../requirements-win-py314.txt), [HTTP dependencies](../../backend/requirements.txt), [container](../../backend/Dockerfile) and [frontend lock](../../frontend/package-lock.json). Use Node 24 with Next 16.5.1, React 19.3.1, TypeScript 5.9.3 and Playwright 1.65.2. The Docker base tag and indirect Python dependencies are not a byte-for-byte image lock. Record the image digest and installed versions for any new qualification.

| Model bytes | SHA-256 |
|---|---|
| [Disk SVM](../../physiq/models/bob_svm.json) | `a29e766cec5c0e7ce0eb20824f29ec6a7f16c7b26eb13295f9a03e52ae131cb0` |
| [Nut](../../physiq/models/nut_v1.json), Windows checkout | `6ce8a4097e278f6a62d5787ce3f900730d47dbdbd11056ae90b7cbe19c48fa36` |
| Nut, Linux LF | `96a8b4a7944c2c9aa31af64213747b630894a882c9765dd42297353651a8706b` |

Converting CRLF to LF in memory reproduced the Linux digest for nut. Keep raw hashes for actual runs. Never change bytes inside a sealed experiment. Check [live model identity](../../artifacts/rc-5-9/health-live.jsonl).

## Local regression

From the root run `.\.venv\Scripts\python.exe -m pytest -q` and `.\PHYSIQ-Offline.cmd --build --smoke`. For interactive browser tests, leave `.\PHYSIQ-Offline.cmd --no-browser` running in one window and in a second PowerShell window use the commands below with no remote URL override. Return to the first console and press Enter after all tests end.

```powershell
$env:PHYSIQ_TEST_BROWSER='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
Set-Location frontend
npm.cmd run typecheck
npm.cmd run test:simulation
npm.cmd run test:e2e
npm.cmd run test:recovery
node --test e2e/calibration.test.mjs
Set-Location ..
```

Windows baseline 42a03d4 had 158 Python passes. On 17 December the [suite](../../artifacts/rc-5-9/python-tests.json) had 169 passes. Type checking, Next production build, four simulation checks, eleven browser workflows, one recovery, one calibration and one offline scenario passed. A Node module-type warning is non-fatal. [Hardware test commands](../../hardware/lab01/README.md) include the separate CAD dependency, host C++ test and firmware compile.

For the [field rehearsal](../../artifacts/field-workflow/README.md) trace generated video → [manifest](../../artifacts/field-workflow/demo.json) → sealed renderer labels and thresholds → [results](../../artifacts/field-workflow/report.json) → [figure](../../artifacts/field-workflow/comparison.svg). The [protocol](../../docs/FIELD_STUDY.md) requires fresh independent sessions and a separate custodian for a physical claim. Reproduce the [historical benchmark](../../EXPERIMENTS.md) separately.

## Anonymous staging check

Use an empty test output directory in a review checkout, one operator and idle staging. The following commands send only the supplied generated example and portrait MP4 to the isolated service. The mobile profile emulates a Pixel 5 in Chromium. The local paths in the [codec manifest](../../artifacts/codec-probe/manifest.json) expect two copied synthetic assets. For exact fixtures use the evidence checkout, or copy these assets from it. The HTTP series uses these same inputs plus the checked-in 5, 15, 20 and 30 s clips. Do not repeatedly run the series on a shared host.

```powershell
$fixtures = 'frontend/test-results/codecs'
New-Item -ItemType Directory -Force $fixtures | Out-Null
Copy-Item artifacts/engine-v3/clips/p10.mp4 "$fixtures/mp4-h264-portrait-long.mp4"
Copy-Item artifacts/rc-5-9/mp4-h264-1080-60.mp4 $fixtures
$env:PHYSIQ_TEST_URL='https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app'
$env:PHYSIQ_EXPECT_REVISION='4b2c7de6f42597e739a3cbfa7067e73c9a7bfd02'
$env:PHYSIQ_TEST_BROWSER='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
Set-Location frontend
node --test --test-name-pattern='branch navigation|seven direct routes' e2e/workflow.test.mjs
node --test e2e/calibration.test.mjs
node e2e/incident.mjs branch mp4-h264-portrait-long
Set-Location ..
```

Only when a new authorized timing series is needed, run `.\.venv\Scripts\python.exe -m experiments.rc_probe frontend/test-results/measurement-new.jsonl $env:PHYSIQ_EXPECT_REVISION`. Use an unused filename. Check every status, including timeout and final health. Exit success on its own does not establish reliable service. The [operating report](../../artifacts/rc-5-9/HOSTING.md) lists sampling limits.

## Isolated rollback

Stop tests and save request IDs and logs. In Render choose **physiq-engine-stage**, Manual Deploy, a specific previously tested commit `5a5bb0abba3c910f999782fa41f4386a3d5a7da7`. This rollback removes the shared budget, so restrict testing. Check the live revision and digests. For the frontend restore the previously ready 42a03d4 application through a reviewed revert on the same Preview branch, preserving the exact branch origin and API override. Keep the [deployment settings](../../docs/WEB_DEPLOYMENT.md). Confirm anonymous navigation, standard tracking and a matching export after rollback. If availability is uncertain, use the offline copy. Production uses a different API and is excluded from this procedure.
