# Scientific service

From the repository root, install the engine and optional HTTP dependencies into the same environment.

```powershell
.\.venv\Scripts\python.exe -m pip install -e . -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --workers 1
```

The existing `python -m physiq` offline commands require only the engine dependencies. Set `PHYSIQ_ORIGINS` to the exact, comma-separated browser origins allowed to submit requests. The local defaults are `http://localhost:3000` and `http://127.0.0.1:3000`. Configure each hosted preview or production origin explicitly. CORS controls browser access. The service also accepts direct non-browser clients.

## HTTP contract

- `GET /health` returns service status and the upload byte budget.
- `POST /analyze?pivot_x=U&pivot_y=V&expected_width=W&expected_height=H` takes a raw video body with a video MIME type or `application/octet-stream`. Both normalized coordinates use the decoded image's first and last pixel centers as endpoints. Optional width and height must appear together. A disagreement with decoder dimensions rejects the analysis. For display rotation ambiguities, export the source with rotation baked into its pixels.
- A 200 response contains the complete engine `report` and a `trajectory` array. Blank CSV cells become JSON null. Read `report.scientific_decision` before interpreting conditional parameters. The service uses a measured image pivot, the clip's timebase, learned tracking, a 480-pixel processing width cap, and the existing chronological evaluation. Independent clock and length measurements are available through the offline workflow.
- Error responses for analysis contain a `detail` string. Unsupported formats return 415, size overflow 413, invalid pivots and decode errors 422, concurrent work 429, stalled uploads 408 and worker deadline 504. A client can submit a fresh request after an error. There is no job history.

## Operating envelope

In the audit branch, POST responses include a generated X-Request-ID readable by an allowed origin. Server logs include request stage, byte count, worker status, available decoded metadata, elapsed time and decision. They exclude file names, video data, coordinates, headers and content hashes. Keep Uvicorn access logging disabled. When the client disconnects, the service terminates the isolated worker once it detects the disconnect. An upstream proxy may delay or hide a disconnect.

The API exports all trajectory rows and model results without generating temporary PNGs. Offline CLI exports retain plots. Service measurements add sampled parent, child and combined RSS and, where accessible, Linux cgroup usage during computation. The nominal sample interval is 100 ms. RSS sums can count shared pages twice and miss transient peaks. The cgroup may include cache. Neither number is exact per-request allocated memory. These fields are absent on older services.

One Uvicorn worker accepts one active upload or analysis. New work receives a busy response. The service streams up to 32 MiB to a fresh temporary directory with a 60-second upload deadline. Only AVI, ISO base media and Matroska-family signatures proceed to native decoding. The analysis child process has a 120-second wall-clock limit. The engine caps input at 3,600 frames and 30 seconds. Temporary video and output files are removed after a normal request, rejection or worker timeout. A process-level hard stop requires the hosting platform to discard its ephemeral volume. Health checks remain available during computation.

For a Linux container host, build from repository root. Configure HTTPS at the ingress, forward the raw upload directly, and allow at least 180 seconds for upload plus analysis. Start with 1 CPU, 1 GiB RAM and a 256 MiB writable temporary volume per worker; these are initial allocations to load-test with target codecs and resolutions. Limit memory, CPU, process count, ephemeral storage and request rate at the host. Run with an unprivileged user, a read-only image, no sensitive mounts and restricted outbound access. Decoder subprocess isolation is a failure-containment measure. A hardened public hostile-media service requires separate security and load testing.

```sh
docker build -f backend/Dockerfile -t physiq-engine .
docker run --rm --read-only --tmpfs /tmp:rw,size=256m --memory=1g --cpus=1 --pids-limit=128 --cap-drop=ALL --security-opt=no-new-privileges -p 127.0.0.1:8000:8000 -e PHYSIQ_ORIGINS=http://localhost:3000 physiq-engine
```

The image honors the host's `PORT` variable. A local container or an existing CPU host preserves the no-paid-service requirement. This component deploys separately from the Next.js project.
