# Windows demonstration without a hosted API

Prepare one laptop in advance. Keep the checkout, generated bundle, installed environments, browser, original example and a copy of your export together. Use the same browser profile and origin to retrieve a previously saved result. Clearing site data or using a temporary profile can remove or hide it.

## Prepare while connected

From the repository root on Windows with 64-bit CPython 3.14, Node.js 24 and Edge installed, run the following in PowerShell. Skip environment creation for a prepared installation. Close existing local PHYSIQ servers before building.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py314.txt -r backend/requirements.txt -e .
Set-Location frontend
npm.cmd ci
Set-Location ..
$env:PHYSIQ_TEST_BROWSER='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
.\PHYSIQ-Offline.cmd --build --check
.\PHYSIQ-Offline.cmd --smoke
```

Set the browser variable to the actual executable for automated checks or install Playwright Chromium in advance. Normal interactive launch uses the default browser. The launcher installs nothing. It checks Node, the scientific imports, both classifiers, exclusive loopback ports 3000 and 8000, and a digest covering source, static assets, build identifier and local API URL. It disables Next telemetry, restricts the API origin to the local site and selects hybrid tracking. The cloud admission budget is disabled locally. Building here replaces the Next build in this checkout. Always prepare a separate hosted build with its own URL.

## At the stand

1. Disconnect Wi-Fi and Ethernet for the dress rehearsal. Run `.\PHYSIQ-Offline.cmd --check`. With ports free and the prepared bundle in place, double-click [PHYSIQ-Offline.cmd](../PHYSIQ-Offline.cmd). If browser launch is unavailable run with `--no-browser` and open [the local lab](http://127.0.0.1:3000/lab). Keep the console open.
2. Choose **Load example**, **Use example pivot**, leave the standard tracker selected and start analysis. Label the demonstration synthetic. For an approved recording pick the actual pivot and supply only independent measurements. Check observation count, decision, holdout and uncertainty before interpreting the curve.
3. Inspect Presentation Mode, save the result, open the fitted simulator, return to the saved result, reload and download JSON. Open the file and verify it contains the report and trajectory. Save files outside temporary browser storage. Avoid showcasing any unapproved personal footage.
4. Finish or cancel processing. Return to the console and press Enter. The launcher stops its own child processes. Run `--check` again to verify both ports are available.

## Recovery

If the bundle is stale, close the previous window with Enter and run `--build --check` while all local dependencies are installed. A normal launch can rebuild a missing or stale bundle. If a port is busy, close the known local instance or consult the machine owner. Never terminate unrelated programs. Restore missing dependencies during preparation. If a file will not decode, keep the original, try the built-in example and log the failure. Inspect the real decision even if the HTTP request succeeded.

## Verified scope

On 2026-12-17 the [automated test](../frontend/e2e/offline.test.mjs) ran against both local services with all external browser requests blocked, zero such requests observed. The default learned path processed 201 frames with 41 forecast comparisons, tracked RMSE 0.00295943 rad. Presentation, save, fitted simulator, reload and matching JSON download passed. The local build stamp began `cfd18f96c41a7f83`. An interactive no-browser run exited with Enter and the subsequent launcher preflight passed. This is browser-level isolation. Physical network disconnection, projector setup and repeat operation on the event laptop still need an on-site rehearsal.
