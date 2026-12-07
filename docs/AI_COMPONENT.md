# Bob localization and angular measurements

## What the model learns

The default video path uses a trained, linear support vector machine to decide which image patches contain a pendulum bob. It operates on one decoded BGR frame at a time on a CPU. The detector receives the manually measured pivot. It has no access to trajectory labels, time-series fits, motion equations, simulated positions or future frames.

1. OpenCV proposes local extrema of multiscale color contrast using two Gaussian blurs. The six candidate radii are 4, 6, 9, 13, 19 and 26 processing pixels. A local quadratic fit reduces center bias caused by downsampling. Candidates at the pivot and near the frame edges are excluded. Up to 16 peaks per scale proceed to classification.
2. Each proposal supplies a 17 × 17 BGR patch. Median central and exterior colors define a local direction of contrast in color space. Features measure color separation, angular variation of the contrast in four concentric rings, and spatial variation inside and outside the bob. Sorting the eight sector means within each ring reduces orientation sensitivity. The result is a 23-element feature vector.
3. The fitted classifier computes the margin `w · features + b`. A positive margin is required. Under the stationary-camera assumption, the tracker also compares accepted patch candidates with past views of the same pixels. It stores the opening frame and a previously observed frame at a different target position. It subtracts the local change in exterior color and tests whether the core changed more than the surrounding noise. The opening frames allow initialization. Later frames can return `unconfirmed_motion` when no positive candidate has visible change. Comparing with earlier views permits a briefly stationary bob at a turning point. Distance to the previous detection reduces the rank of faraway proposals. Distant competing detections with rank differences below 0.25 cause abstention. A contrast-weighted centroid supplies the final subpixel position.
4. Accepted detections carry a bounded visual score `margin / (1 + margin)`. The score describes distance from this classifier's decision boundary in its own units. Calibration of a probability of correctness would require independent labeled recordings. The separate classical mode uses grayscale Otsu segmentation, morphological opening and contour circularity. Its quality score is circularity. These two score scales have different meanings.

The learned margin is necessary for acceptance in the default path. The regression test replaces the weight vector by zero with a negative intercept and confirms that a bob detected by the classical method becomes an explicitly unreliable observation in the learned method.

## Training and provenance

`physiq/tracker.py` generates 4,800 labeled local patches using seed 47011. Half have a mildly shaded, near-circular foreground region. Color, radius, center offset, ellipticity, background gradient, noise, boundary softness, and the presence and angle of a thin rod vary. The remainder contain lines, edges, elongated rectangles, corners, crosses, blank texture, or disks with inappropriate position or scale. This training set uses an analytical signed-distance renderer operating only on isolated patches. The independent video renderer lives in `physiq/synthetic.py`.

For labels (y) equal to +1 or −1 and margin (s), training minimizes the mean of `max(0, 1 − y*s)²` plus `0.001*sum(w²)`. The intercept is unpenalized. SciPy L-BFGS-B receives the analytical gradient. NumPy executes the frozen weights during inference. This model requires local OpenCV and NumPy for tracking, with SciPy for retraining. GPU hardware, network inference, external datasets and third-party pretrained weights are unnecessary.

The shipped artifact is `physiq/models/bob_svm.json`. The checkout rebuild on Windows with NumPy 2.5.5, SciPy 1.18.1 and OpenCV 5.1.0 reproduced SHA-256 `a29e766cec5c0e7ce0eb20824f29ec6a7f16c7b26eb13295f9a03e52ae131cb0`. The input seed, generator count and dependency versions are embedded in the artifact. Other numeric backends or text line endings can change the checksum. Compare parameters as well as hashes across environments.

```powershell
.\.venv\Scripts\python.exe -m physiq.tracker --output artifacts/rebuilt_bob_svm.json
Get-FileHash -Algorithm SHA256 artifacts/rebuilt_bob_svm.json
.\.venv\Scripts\python.exe -m pytest -q tests/test_vision.py
```

The model and generator were implemented with coding-agent assistance for this project. The project owner has yet to specify redistribution licensing for the project source and generated weights. The numerical and vision libraries have separate licenses. [NumPy license](https://numpy.org/doc/stable/license.html) · [SciPy license information](https://scipy.org/about/) · [OpenCV license](https://opencv.org/LICENSE/)

## Timing, coordinates and missing data

The manual pivot uses pixel centers in the decoded image, including any rotation applied by the decoder. Positive x points right and positive y points down. Zero angle points down. Positive angle inclines toward image right. The angle is `atan2(x − pivot_x, y − pivot_y)`. An explicit downsize maintains the pixel-center mapping to the native dimensions. An optional uniform metres-per-pixel scale converts pivot-relative positions. This requires a reference in the plane of motion.

Times start at zero. The first choice is the increasing decoder position reported in milliseconds. The FFmpeg backend also exposes presentation ticks in an FPS time base. The program uses these when the first clock stalls and both raw readings are retained when available. A missing or non-increasing clock triggers an explicitly labeled one-frame FPS approximation. Without usable timing the analysis raises an error. Decoder timestamps describe the encoded stream. Physical camera-clock accuracy, rolling shutter and capture-to-playback rate require independent measurement. [OpenCV video timing properties](https://legacy-docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html)

Rows retain frame index, normalized time, time source, raw coordinates, visual quality, optional pivot-relative metres, radius, raw angle, accepted angle and status. Missing, ambiguous and visually unreliable frames have empty coordinates and angles. Rejected radius or angle jumps retain the measured coordinates and raw angle. Missing or rejected positions receive no interpolated angles. For each contiguous accepted segment the angle is unwrapped using the shortest signed angular change. A gap resets unwrapping. Consecutive motion greater than half a turn is ambiguous.

The causal radius check compares with up to 15 accepted measurements and begins after three. Its tolerance is the larger of 4 native px and 20% of the running median radius. A single angular change greater than the larger of 0.35 rad and 12 rad/s times the frame interval is flagged. Smoothing uses a trailing mean of the selected number of accepted angles and clears at gaps. Its default window of one preserves timing. Larger windows can delay the observed phase and reduce amplitude.

The whole-record diagnostic `observed_radius` gives the median raw detected radius and its 90th–10th percentile span divided by the median. At least five radii with relative span above 0.12 generate a warning. A misplaced pivot, perspective distortion, support motion and wrong detections can all contribute. This report uses the full recording only for diagnostics. Angle filtering and trained classification remain causal. Perspective and camera tilt cannot be recovered from this indicator alone.

## Local video budgets

The intended acquisition window is 5–30 seconds. Short clips can be decoded and may contain insufficient oscillation for identification. The CLI checks a local file extension and the 256 MiB file-size limit before opening a decoder. It checks available header dimensions and frame count after opening and before reading the first frame. The source frame limit is 9,437,184 pixels and at most 8,192 pixels per side. The working image limit is 2,073,600 pixels. A larger source requires an explicit `--max-width` and a bob that remains visible after scaling.

During streaming the application checks actual dimensions, a maximum of 3,600 frames and maximum span of 30 seconds between first and last frame. The limits accommodate ordinary HD and 4K source recordings with a smaller processing image. Exceeding a limit stops the analysis and reports the relevant setting or trim needed. A discrepancy between the decoded and declared counts raises a warning. OpenCV may allocate buffers while opening a file and can stop at a damaged region. A damaged tail with an unavailable or inaccurate header count can be indistinguishable from end of stream.

## Evidence and limits

A fresh seed (47223) generated 1,600 additional patches from the training generator. The frozen classifier accepted all 800 positive disks and rejected all 800 negative patches in that restricted family. This check measures same-generator separation. It does not measure detection under natural backgrounds, at unsupported scales or with unknown shapes.

The vision tests exercise unseen independently drawn dark, bright and chromatic bobs, occlusion, two identical targets, arbitrary working directory, angle unwrapping, smoothing, outlier rejection, native-pixel calibration, decoder fallback, and video round trips. MJPEG AVI and MPEG-4 Part 2 in MP4 and MOV containers ran on the tested Windows backend. Other smartphone codecs and variable-rate smartphone footage still require real recordings. For the independent rendered-video comparison, use the per-scenario position and angular errors together with visible-frame coverage, false detections during occlusion and processing latency. [Benchmark methodology and results](../EXPERIMENTS.md)

The intended scene contains one distinct near-circular bob, a fixed visible pivot, a stationary camera and approximately planar movement. The rod or string should be thin relative to the bob. Similar round clutter, strong shadows, severe motion blur, weak contrast, partial overlap and a bob cut off by the frame can cause misses or false detections. The temporal preference can follow an incorrect candidate. Score thresholds are engineering heuristics. Orientation, shape, apparent size and radial consistency do not establish object identity. Real-world tracking accuracy remains unmeasured.
