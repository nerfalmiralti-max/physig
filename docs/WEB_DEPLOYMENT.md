# Running the pendulum laboratory

## Local demonstration

Use the repository's scientific environment and Node 24. The two processes can run on the same computer. From the repository root start the service in one terminal.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

In another terminal start the built site.

```powershell
cd frontend
npm ci
npm run build
npm start
```

Open [the laboratory](http://localhost:3000), choose **Load example**, and select the suspension point at (96, 19) in the 192 × 144 image. Run the analysis, inspect the decision and uncertainty, then play the simulation or export the report. The example is a VP8 transcode of the project's synthetic demo. The API analyzes the actual uploaded bytes on every run. The browser sends the video when the user runs the analysis. After installation, both services and the existing CLI can operate locally without internet access.

## Vercel project settings

| Dashboard field | Value |
| --- | --- |
| Project | `physig` |
| Root Directory | `frontend` |
| Application / Framework Preset | **Next.js** |
| Node.js | **24.x** |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | Framework default |
| Include source files outside the Root Directory | Off |
| Environment variable | Set `NEXT_PUBLIC_API_URL` to the HTTPS origin of the separately running API before building each connected environment |

The frontend contains the lockfile, Next configuration and Tailwind build. Python configuration stays at repository root. The application uploads directly to the API origin. On the API host set `PHYSIQ_ORIGINS` to the exact frontend origins, including the preview hostname for preview tests. Build again after changing a public environment variable. Loopback addresses only work for a browser on the machine running the service. [Vercel monorepo settings](https://vercel.com/docs/monorepos)

## Backend host

Use the supplied Linux container on an existing CPU server with HTTPS and writable temporary storage. The host must accept a 32 MiB raw body, allow 60 seconds to receive it and up to 120 seconds for the worker. One service process admits one analysis at a time. The engine limits the video to 30 seconds and 3,600 frames. Test the actual codecs and maximum accepted inputs on the selected host before opening public access. [Container commands, API contract and limits](../backend/README.md)

The documented Hobby Function limits with Fluid Compute are 4.5 MB per request, 300 seconds and 2 GB RAM. Python functions have a 500 MB uncompressed bundle limit. The request limit conflicts with the browser workflow's 32 MiB capacity. The local Windows installations of OpenCV, NumPy, SciPy, Matplotlib and the two scientific DLL directories together occupy approximately 337 MiB. Linux image size and peak service memory depend on platform and workload. [Vercel Function limits](https://vercel.com/docs/functions/limitations)

## Verification

Run `python -m pytest -q` in the scientific environment with the backend requirements installed. From `frontend`, run `npm run build` and `npm run typecheck`. With both services running and a compatible Playwright Chromium installed, run `npm run test:e2e`. Alternatively set `PHYSIQ_TEST_BROWSER` to an installed Chromium or Edge executable. This exercises submission, error recovery, pivot coordinates, model ambiguity, future scores, simulation playback and JSON export. Scientific trial calibration and manual reference annotations are documented in the [offline protocol](REAL_WORLD_PROTOCOL.md).
