# Scientific service

From the repository root, install the engine and optional HTTP dependencies into the same environment.

```powershell
.\.venv\Scripts\python.exe -m pip install -e . -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --workers 1
```

The existing `python -m physiq` offline commands require only the engine dependencies. Set `PHYSIQ_ORIGINS` to the exact, comma-separated browser origins allowed to submit requests. The local defaults are `http://localhost:3000` and `http://127.0.0.1:3000`. Configure each hosted preview or production origin explicitly. CORS controls browser access. The service also accepts direct non-browser clients.

## HTTP contract

- `GET /health` returns service status and the upload byte budget. The upgrade also returns `busy`, `search`, classifier digests and `backend_revision` (the Render commit or a validated `PHYSIQ_REVISION`, null when unknown). Verify the revision on the actual host before testing.
- `POST /analyze?pivot_x=U&pivot_y=V&expected_width=W&expected_height=H` takes a raw video body with a video MIME type or `application/octet-stream`. Both normalized coordinates use the decoded image's first and last pixel centers as endpoints. Optional width and height must appear together. A disagreement with decoder dimensions rejects the analysis. For display rotation ambiguities, export the source with rotation baked into its pixels.
- A 200 response contains the complete engine `report` and a `trajectory` array. Blank CSV cells become JSON null. Read `report.scientific_decision` before interpreting conditional parameters. The default uses a measured image pivot, clip timebase, learned tracking, a 480-pixel processing width cap and chronological evaluation. Append `&method=nut` only for an explicitly chosen [experimental hollow-bob classifier](../docs/NUT_TRACKING.md). The original method is `learned`. The deployment variable `PHYSIQ_SEARCH=global` disables hybrid searches for the original classifier.
- Error responses for analysis contain a `detail` string. Unsupported formats return 415, size overflow 413, invalid pivots and decode errors 422, concurrent work 429, stalled uploads 408 and worker deadline 504. A client can submit a fresh request after an error. There is no job history.

## Optional independent measurements

The upgraded API accepts one `X-Physiq-Calibration` header containing at most 4096 ASCII characters of JSON. Existing clients can omit it. Values below illustrate the schema with synthetic units. Replace them with independent readings. Never supply filenames, credentials, or personal identifiers. The report includes these measurements.

```json
{"length_m":1.1,"length_source":"measured","length_bound_m":0.002,"geometry":"frontoparallel_assumed","pivot_bound_px":0.3,"position_bound_px":0.6,"clock":{"source":"independent","recorded_duration_s":5,"reference_duration_s":5.1,"relative_bound":0.001,"reference":"separate timer"},"vertical_rad":0.0005,"vertical_bound_rad":0.001,"initial_angle_rad":1.32,"initial_angle_bound_rad":0.02,"release_method":"manual","gravity_reference":{"value_m_s2":9.8,"bound_m_s2":0.01,"reference":"local survey"}}
```

The [parser](measurements.py) rejects duplicate fields, unknown options, nonfinite numbers, inconsistent bounds and incomplete scale pairs. Use either `meters_per_pixel` with optional `meters_per_pixel_bound`, or `reference_distance_m` and `reference_distance_px` with optional `reference_distance_bound_m` and `reference_distance_bound_px`. Geometry can be `unverified`, `frontoparallel_assumed` or `violated`. The release method (`manual`, `automatic` or `other`) and initial angle document the trial and do not constrain the fit. Vertical is measured from image down toward positive x in radians. Its bound contributes to individual angle limits. The fitted intervals remain conditional on the chosen vertical.

The engine estimates k = g/L. [Calibration rules](../docs/CALIBRATION.md) gate a conditional g = kL comparison with the supplied reference. The difference interval combines available fit, clock, length and reference bounds. A duration ratio cannot recover missing presentation times. FPS fallback with an external clock withholds gravity. The server cannot authenticate a clock, ruler or geometry assumption. The branch Preview sends a calibration header only when optional measurements are provided. The default remains the learned disk detector. The tracker selection and the measurement echo can be checked in the downloaded result. Use recorded timestamps for video seeks and calibrated time for physics.

## Operating envelope

Keep one process and one upload or analysis slot. There is no waiting queue or persistent result store. An occupied slot returns 429 with `Retry-After: 10`. A sampled child RSS over 384 MiB triggers termination and 503. This watchdog can miss spikes. Enforce container limits separately. The Docker command also caps Uvicorn concurrency at 16, so overload may fail before application admission. The Docker image enables `PHYSIQ_UPLOAD_BUDGET=on`. One process shares eight admissions per rolling minute. Requests rejected while busy do not consume a slot in this budget. The next excess admission returns 429 and a computed Retry-After delay. GET /health exposes uploads_per_minute (null when off). The budget resets on restart and does not impose a per-user quota. Apply request-rate controls at ingress before wider access.

Worker reports include per-stage elapsed and CPU times, tracking coverage, model digest, revision, input bytes, upload time and exit status. A private stage file records the last operation for failure diagnosis. Correlate a failure using the request ID. No endpoints expose the temporary files. On the single ephemeral instance, a durable asynchronous service would need separate ownership, expiration and recovery mechanisms. The current synchronous design discards the request on observed disconnect and requires resubmission after restart.

In the audit branch, POST responses include a generated X-Request-ID readable by an allowed origin. Server logs include request stage, byte count, worker status, available decoded metadata, elapsed time and decision. They exclude file names, video data, coordinates, headers and content hashes. Keep Uvicorn access logging disabled. When the client disconnects, the service terminates the isolated worker once it detects the disconnect. An upstream proxy may delay or hide a disconnect.

The API exports all trajectory rows and model results without generating temporary PNGs. Offline CLI exports retain plots. Service measurements add sampled parent, child and combined RSS and, where accessible, Linux cgroup usage during computation. The nominal sample interval is 100 ms. RSS sums can count shared pages twice and miss transient peaks. The cgroup may include cache. Neither number is exact per-request allocated memory. These fields are absent on older services.

One Uvicorn worker accepts one active upload or analysis. New work receives a busy response. The service streams up to 32 MiB to a fresh temporary directory with a 60-second upload deadline. Only AVI, ISO base media and Matroska-family signatures proceed to native decoding. The analysis child process has a 120-second wall-clock limit. The engine caps input at 3,600 frames and 30 seconds. Temporary video and output files are removed after a normal request, rejection or worker timeout. A process-level hard stop requires the hosting platform to discard its ephemeral volume. Health checks remain available during computation.

For a Linux container host, build from repository root. Configure HTTPS at the ingress, forward the raw upload directly, and allow at least 180 seconds for upload plus analysis. Start with 1 CPU, 1 GiB RAM and a 256 MiB writable temporary volume per worker; these are initial allocations to load-test with target codecs and resolutions. Limit memory, CPU, process count, ephemeral storage and request rate at the host. Run with an unprivileged user, a read-only image, no sensitive mounts and restricted outbound access. Decoder subprocess isolation is a failure-containment measure. A hardened public hostile-media service requires separate security and load testing.

```sh
docker build -f backend/Dockerfile -t physiq-engine .
docker run --rm --read-only --tmpfs /tmp:rw,size=256m --memory=1g --cpus=1 --pids-limit=128 --cap-drop=ALL --security-opt=no-new-privileges -p 127.0.0.1:8000:8000 -e PHYSIQ_ORIGINS=http://localhost:3000 physiq-engine
```

The image honors the host's `PORT` variable. A local container or an existing CPU host preserves the no-paid-service requirement. This component deploys separately from the Next.js project.
