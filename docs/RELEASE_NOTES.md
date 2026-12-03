# Release notes

## v6.2.0 — resumable AI workflows and faster transcription

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.2.0-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.2.0-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/manifest.json)

### Highlights

- **Pause / Resume / Stop for clipping and exports.** Transcription progress is checkpointed atomically and can resume after cancellation or an app/engine restart. Resume recreates the operation with its original payload and returns a new job ID.
- **Checkpoint safety.** Transcript reuse is scoped to source content, model weights, language, decoder/device and chunk settings. Export reuse additionally validates cut/effect settings, encoder, final output signature and playable H.264/AAC streams. Changed inputs never silently reuse stale results.
- **Faster long-video ASR defaults.** Fast mode now uses greedy beam 1 and segment timing, avoiding beam-search and DTW word-alignment overhead. CPU inference can use up to 16 configurable threads instead of the conservative four-thread default. Balanced/Accurate retain word timestamps. Only source audio is decoded for Whisper; 4K video resolution is not an ASR workload multiplier.
- **Verified export resume.** Batch jobs skip fully completed, fingerprint-matching MP4s. A completed matching timeline export is also reused. Interrupted current clip/timeline renders start again from a clean temporary file—partial MP4s are never presented as completed output.
- **Atomic output promotion.** FFmpeg renders into unique `.partial.mp4` paths and only validated complete files replace final outputs, including when paused or cancelled.
- **New supplied purple identity** across the app mark, native Windows/macOS/Linux icons, splash and website. The README and website now document real resume behavior and performance trade-offs.

### Validation and limits

- **183 backend tests**, including interrupted ASR resume, duplicate prevention, cache invalidation, atomic checkpoint corruption handling, pause/job recreation and partial-render protection.
- Native FFmpeg H.264/AAC smoke, atomic output promotion and verified export-cache reuse passed; TypeScript production build and timeline tests are required release gates.
- No universal transcription speedup is claimed. Actual inference time depends on selected Whisper weights, hardware, audio and thermals. A physical two-hour 4K workload should be benchmarked on the target machine; this workspace did not have Whisper weights available for that measurement.

## v6.1.0 — faster discovery and resilient background jobs

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.1.0-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.1.0-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/AI-Clipper-Pro-6.1.0-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.1.0/manifest.json)

### Changes

- Accelerate clip discovery by binary-searching tracked-crop boundaries and constructing transcript excerpts, titles and crop slices only for final selections. In a targeted two-hour synthetic benchmark, scoring dropped from **287.536 seconds to 1.017 seconds** with identical selected outputs; real discovery still includes transcription, vision and hardware-dependent processing.
- Run application jobs on a persistent dedicated loop so they no longer depend on an HTTP request loop. Cancellation and SSE notifications are thread-safe, terminal event streams close correctly, and engine shutdown cancels pending work cleanly.
- Keep the API responsive by offloading scoring, feature construction, Piper synthesis, hardware snapshots and media registration. Cache bounded stat-keyed media probes and static hardware/tool detection, and remove the blocking CPU-sampling delay from hardware polling.
- Bound job-history responses to 100 recent jobs by default (up to 1,000 on request), memoize active React pages/navigation callbacks, and recover health/job polling after temporary engine failures.
- Match downloaded files by entry ID and before/after stats, deduplicate existing library paths, coalesce high-frequency progress updates and interrupt cancelled yt-dlp downloads inside their worker progress hook.
- Isolate batch-export failures per clip and return successful outputs with `count`, `total` and actionable warnings instead of discarding the entire batch. Clipper and Export surfaces display those warnings.
- Preserve explicit Rec.709 frame metadata through clip and timeline filter graphs so hardware encoders such as VideoToolbox retain the intended color tags. Recognize MPS-capable Whisper correctly and keep Ollama runtime executable selection consistent with the target OS.
- Never silently disable TLS certificate verification, update vulnerable transitive npm packages, and make backend/timeline tests mandatory in installer release workflows, with concise failure diagnostics surfaced in GitHub checks.
- Verified with **174 backend tests**, **4 timeline tests**, a production UI build, zero known npm vulnerabilities and a real Uvicorn HTTP smoke covering authentication, media import, FFmpeg rendering, job polling, terminal SSE and file download. See `docs/PERFORMANCE.md` for details and hardware-validation caveats.

## v6.0.8 — adjustable CPU performance targets

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.8-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.8-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/AI-Clipper-Pro-6.0.8-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.8/manifest.json)

### Changes

- Add a saved **50% / 80% / 90% CPU performance target** in Settings, defaulting to 80%.
- Apply the selected CPU work budget to Auto Edit and batch-render concurrency, individual clip rendering, and timeline exports by adjusting worker/thread limits.
- Higher targets may allow more work in parallel, but actual CPU utilization and completion speed depend on the device, media, encoder/GPU, thermals and other workloads.

## v6.0.7 — more resilient maximum-quality downloads

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.7-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.7-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/AI-Clipper-Pro-6.0.7-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.7/manifest.json)

### Changes

- Let yt-dlp select its own adaptive default format for **Maximum quality**, so its current FFmpeg and combined-stream handling determines the best available download. The 1080p and 720p selector behavior is unchanged.
- Replace raw “Requested format is not available” download errors with guidance to try another browser-cookie setting or retry later; keep the underlying failure in backend logs. YouTube can still restrict formats or require verification.

## v6.0.6 — transparent clip analysis and optional YouTube browser-cookie support

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.6-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.6-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/AI-Clipper-Pro-6.0.6-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.6/manifest.json)

### Changes

- Show real Whisper transcription progress by video and audio position, including the active model/device and elapsed inference time, instead of leaving discovery at a coarse 3% while the transcript is generated. Progress is mapped across each video's transcription and visual-analysis stages.
- Add **Fast / Balanced / Accurate** decoding controls in Settings (beam 1 / 3 / 5). Balanced beam 3 is the default; lower beams trade a little transcript accuracy for faster decoding. Word timestamps remain enabled, and each source is still analysed sequentially once rather than transcribed once per requested clip.
- Select Whisper's actual CTranslate2 backend (CUDA or an MPS-enabled build when available, otherwise CPU) rather than mistaking PyTorch's Metal availability for Whisper acceleration. Standard packaged Apple Silicon builds use CPU/int8 unless a custom CTranslate2 build enables experimental MPS support.
- Add optional browser-cookie authentication for YouTube in Downloads and Playlists. yt-dlp reads matching cookies locally for the request and the app does not store cookie contents; YouTube may still challenge or block a session.
- Distinguish download-queue startup failures from background download failures, log the underlying worker exception, and translate common YouTube sign-in/cookie errors into actionable app messages.

## v6.0.5 — restore packaged speech and visual analysis

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.5-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.5-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/AI-Clipper-Pro-6.0.5-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.5/manifest.json)

### Changes

- Bundle faster-whisper's Silero VAD ONNX asset in every desktop engine, and retry transcription without VAD if that optional asset is missing.
- Make optional OpenCV sampling fall back to FFmpeg when OpenCV is unavailable or cannot decode frames; correctly parse FFmpeg scene metadata and refresh cached visual analyses.
- Recognize localized fast-speech bursts relative to the source baseline while continuing to reject steady, low-signal filler.

## v6.0.4 — dependable clip discovery-to-MP4 workflow

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.4-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.4-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/AI-Clipper-Pro-6.0.4-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.4/manifest.json)

### Changes

- Return persisted clip IDs, status and output fields with each discovery job so the results screen can show and render the exact moments that were just found.
- Open AI results automatically when analysis finishes, keep the analysis button busy until the background job ends, and make empty/failed analyses visible instead of leaving the user on settings.
- Label batch rendering **Render MP4s**; clarify that discovery returns cut points and rendering creates downloadable video files.
- Refresh results after single or batch renders, show the MP4 download links as soon as files are ready, and report render success, failure and cancellation.
- Keep failed or incomplete runs honest; only successfully rendered files are marked ready for download.

## v6.0.3 — evidence-led viral moment discovery

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.3-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.3-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/AI-Clipper-Pro-6.0.3-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.3/manifest.json)

### Changes

- Replace the fixed-base-18 score with feature-based scoring from transcript hooks, speech bursts and visual activity spikes; windows without evidence are no longer proposed.
- Use segment transcript text when word-level timestamps are missing, so a recognized transcript is not silently discarded.
- Compare speech and motion against each video's own baseline, avoid amplifying near-static visual noise, and refresh cached activity analyses created by the previous scorer.
- Remove fixed clip-count caps from the UI, API and scorer. Requests accept any positive count; the app returns distinct qualifying moments it finds and explains when the source cannot support the requested number instead of adding weak filler.
- Show the requested-versus-found shortfall and unavailable-analysis details in the results UI.

## v6.0.2 — reliable MP4 rendering and source-accurate reframing

### Downloads

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.2-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.2-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/AI-Clipper-Pro-6.0.2-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.2/manifest.json)

### Changes

- Upgrade the desktop shell to patched Electron 45.5 and electron-builder 26.18, enable sandboxing in both desktop windows, update vulnerable build-time dependencies, and declare the Node 22.12+ development requirement; `npm audit` is clean.
- Seek directly to each clip's source time before decoding, with accurate keyframe seeking and timestamp re-basing in both clip and timeline exports. This avoids repeatedly decoding the beginning of long source videos for later clips.
- If automatically selected VideoToolbox/NVENC encoding fails or produces an incompatible video stream, retry with software H.264; explicitly forced encoder choices remain respected.
- Remove the fixed H.264 level 4.1 tag. Source-resolution 1440p/4K exports now let the encoder signal a level matching their frame size, avoiding invalid level metadata that can make decoders reject the video.
- Verify each output's H.264/AAC streams, dimensions, duration and MP4 container using ffprobe or the bundled FFmpeg probe fallback before saving it as rendered.
- Clarify progress text so it reports encoded output time rather than implying wall-clock elapsed time.
- Add end-to-end FFmpeg tests that render from non-keyframe source offsets, verify selected frames and audio, and decode complete outputs.

## v6.0.1 — more responsive, reliable rendering

### Download the installers

The published [AI Clipper Pro v6.0.1 release](https://github.com/Analoggeek/AiFreeClipping/releases/tag/v6.0.1) includes direct downloads for every supported target:

- **Windows x64:** [AI-Clipper-Pro-6.0.1-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-6.0.1-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.1-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.1-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/AI-Clipper-Pro-6.0.1-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.1/manifest.json)

### Changes

- Bound Auto Edit and batch-export concurrency to a shared per-render CPU budget, including FFmpeg's codec, simple-filter and complex-filter thread pools, to reduce oversubscription on large batches.
- Downscale blur-fill backgrounds before blurring, then upscale them behind the full-quality foreground.
- Add completed Auto Edit clips to the editable timeline as they finish, continue after an individual FFmpeg render failure with a warning, and let users stop a batch while keeping completed work.
- Confirm before Auto Edit batches larger than 12 clips and explain that 720p can reduce export time.
- Add regression coverage for render budgets, blur-fill filter quality, and incremental results when an individual render fails.

## v6.0.0 — streamlined local editing and cross-platform installers

### Download the installers

Direct downloads for the published v6.0.0 release:

- **Windows x64:** [AI-Clipper-Pro-6.0.0-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-6.0.0-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-6.0.0-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-6.0.0-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/AI-Clipper-Pro-6.0.0-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.0.0/manifest.json)

### Changes

- Remove caption/subtitle editing, subtitle downloads, social-copy fields, and text-overlay rendering. Whisper remains an internal transcript signal for clip scoring and review context; exported videos do not include generated subtitles.
- Remove YouTube OAuth, channel authorization and upload support. YouTube remains available as a yt-dlp source-download site.
- Keep the video, sticker and audio timeline tracks, source cropping/composition, Auto Edit, local asset workflows and MP4 exports. Old project caption tracks and text-render metadata are cleaned when projects are loaded or saved.
- Keep clip titles as metadata and editable labels; they are not rendered as text overlays.
- Improve download cleanup and flexible timeline placement, and update Ollama model asset mapping/streaming extraction and supported installer compression.
- Publish a verified installer matrix for Windows x64/ARM64, macOS Intel and Apple Silicon DMG/ZIP, and Linux x64 AppImage/DEB. The Windows ARM64 installer uses the x64 Python engine under Windows' compatibility layer.

## v5.2.6 — offline captions and a flexible Editor (historical; caption features retired in v6.0.0)

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.6-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.6-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.6-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.6-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/AI-Clipper-Pro-5.2.6-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.6/manifest.json)

### Changes

- Add offline Whisper captioning that reuses a saved local transcript first, installs word-level captions on matching timeline clips, and keeps each word's text and timing editable. Missing local weights produce an actionable message instead of a model download during transcription.
- Preserve the existing caption-template experience and add **136 selectable looks** across **44 font families**, searchable in the Inspector's Templates tab, with styling shared by preview and export.
- Make the Media, Shorts preview, Inspector and Timeline areas resizable by dragging their dividers; resize the Shorts player from its corner handle. Layout choices persist locally, work in the responsive stacked layout, and can be restored with **Reset layout** without changing project or caption edits.
- Carry caption style, placement and size into Auto Edit when requested, without replacing the target project's aspect ratio or resolution.
- Keep the selected caption style and seam-aware placement consistent through timeline rendering, individual rendering and Auto Edit.

## v5.2.5 — verified installers for every platform

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.5-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.5-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.5-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.5-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/AI-Clipper-Pro-5.2.5-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.5/manifest.json)

### Changes

- Rebuild every supported Windows, macOS, and Linux installer from the same v5.2.5 source, with one CPU architecture per Windows/macOS matrix job so each package contains the matching local engine.
- Verify Windows PE headers and Linux AppImage/DEB structure; for both macOS architectures, mount/copy the DMG and extract the ZIP, then confirm the app's Electron Framework binary is present, linked by the app executable, and matches the target CPU.
- Download every published installer and compare it against its SHA-256 manifest before the release workflow succeeds.
- Keep both macOS architecture ZIPs as first-class alternatives if a local DMG download is damaged or will not mount. For v5.2.4 installations reporting a missing Electron Framework, remove the old app and replace it with the matching v5.2.5 ZIP.

## v5.2.4 — macOS disk-image reliability hotfix

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.4-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.4-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.4-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.4-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/AI-Clipper-Pro-5.2.4-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.4/manifest.json)

### Changes

- Rebuild macOS disk images as **read-only, uncompressed UDRO** images, removing the compression layer and adding stricter mount-time verification for the reported unreadable-disk issue.
- Keep the signed-off install path explicit: CI checks the DMG format, verifies and mounts the image, copies the `.app`, and validates the matching ZIP for both Intel and Apple Silicon builds.
- Publish both macOS ZIPs as first-class alternatives, with direct links and checksum guidance. If a DMG still fails to mount, verify the downloaded SHA-256 and use the matching ZIP.

## v5.2.3 — composition controls, editable captions and hardware-matched models

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.3-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.3-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.3-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.3-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/AI-Clipper-Pro-5.2.3-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.3/manifest.json)

### Changes

- **Adjustable compositions:** resize player/gameplay split panels and choose no, clean, neon or double outlines; the Clipper, Editor, individual renders, batch exports and timeline renderer share the same settings.
- **Better clip copy:** transcripts seed concise social captions; an optional local Gemma pass refines titles and captions without changing source timing. Edit and save the hook/title and social caption on each result.
- **Selectable burned-in captions:** choose hype, karaoke, minimal or premium styles. The selected style, color look and audio settings carry into individual and batch exports.
- **Day/night theme:** toggle between dark and light appearance; the choice persists between launches.
- **Editor timecode:** the playhead and total duration now sit inside the video frame, above transport controls.
- **Front-screen branding and motion:** the overview uses the app icon, and the interface receives smoother theme and control transitions.
- **Hardware-aware model setup:** recommends Whisper Small/Medium and Gemma 3 4B, Gemma 2 7B or Gemma 3 12B based on RAM and detected GPU memory; YOLOX Nano remains part of the compact local set, while SDXL stays optional.

## v5.2.2 — streamlined Editor and local media imports

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.2-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.2-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.2-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.2-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/AI-Clipper-Pro-5.2.2-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.2/manifest.json)

### Changes

- **Simplified Editor:** the asset panel now contains only **Clips** and **Media**; Stock, AI Art, and SFX tabs and shortcuts have been removed.
- **Clip preview and replacement:** selecting an AI clip immediately focuses it in the preview and replaces the previous video selection on the timeline instead of appending another clip. Auto Edit layers linked to the replaced clip are cleaned up.
- **Local media imports:** import supported video files directly from the Editor's Media panel, then add imported videos to the editable timeline.
- **Cleaner handoff:** opening a clip from Clipper no longer creates a duplicate project before the Editor loads it.

## v5.2.1 — stale-media recovery during clip discovery

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.1-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.1-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.1-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.1-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/AI-Clipper-Pro-5.2.1-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.1/manifest.json)

### Changes

- **Stale media selection recovery:** the Clipper refreshes its selected IDs against the current library and checks again before analysis, so removing a video no longer leaves a dead selection that fails the job.
- **Partial batch resilience:** clip discovery skips media that disappeared after selection, continues with available videos, and reports a warning. If none remain, it returns a clear refresh-and-select message instead of a raw missing-ID error.

## v5.2.0 — shot-aware subject tracking for portrait clips

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.2.0-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.2.0-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.2.0-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.2.0-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/AI-Clipper-Pro-5.2.0-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.2.0/manifest.json)

### Changes

- **Smart portrait framing:** when a portrait clip uses the full frame and the local detector finds a subject, the crop follows one stable tracked subject, resists small detector jitter and snaps on scene cuts instead of panning across them. Manually marked regions and multi-panel layouts keep their existing crop behavior; sources without a usable track retain the existing render fallback.
- **Consistent saved crop paths:** the analyzed path is clipped to each candidate's exact source-time window and carried through individual render, Auto Edit, batch export, editor preview and timeline export.
- **Whole-video analysis sampling:** the bounded vision sample budget is distributed over long sources instead of stopping at the first 900 decoded frames.
- **No interface redesign:** the existing Clipper, region selection and Editor workflows remain in place.

## v5.1.8 — dependable editor playback, editable Auto Edit and explicit AI art

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.1.8-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.1.8-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.1.8-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.1.8-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/AI-Clipper-Pro-5.1.8-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.8/manifest.json)

### Changes

- **Single Auto Edit action:** the Editor has one Auto Edit button beside Export; its style, format, resolution, music, captions, SFX, stickers and blur-fill preferences now live in Settings.
- **Real editable output:** Auto Edit applies speed/color treatment and returns its source cut, selected crops/layout, timed captions, music, sound effects and stickers as editable tracks in a saved project, alongside its rendered MP4s.
- **Reliable preview playback:** the canvas preview seeks and plays at each clip's actual speed, changes between timeline clips, and renders the same color treatment and selected composition as export.
- **Media cleanup:** remove items directly from the Editor's media library; successful deletion immediately removes the row and clears its selection.
- **Honest AI Art:** request up to three alternatives, choose one to add, and see partial-provider failures. If no image model is available, generation reports that instead of silently substituting decorative fallback art.
- **Player/gameplay composition parity:** the chosen top/bottom or side-by-side region order is retained on discovered clips and shared across preview, Auto Edit and timeline export.
- **UI cleanup:** removed the “Saved locally,” “Clip edit,” and “Timeline editor” labels.

## v5.1.7 — source-quality exports, composition parity and resilient Auto Edit

### Download the installers

- **Windows x64:** [AI-Clipper-Pro-5.1.7-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.1.7-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.1.7-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.1.7-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/AI-Clipper-Pro-5.1.7-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.7/manifest.json)

### Changes

- **Composition parity:** Clipper and Editor previews now share crop/region composition rules with FFmpeg exports, including stacked player/gameplay layouts and picture-in-picture.
- **Quality and folders:** source quality is the default; selected resolution and aspect carry through clip, batch, Auto Edit and project exports. New exports are grouped into date-named folders under the configured export folder.
- **Resilient Auto Edit:** missing sources are skipped with warnings, transcription failures fall back to the saved candidate transcript or a title card, and titles/captions/crops/effects persist for later batch exports.
- **Persisted local models:** saved Whisper, Ollama, Vision and Piper selections and local weights are reused after restarting the app.
- **Polish:** the splash screen uses the packaged brand mark, and finished operations auto-dismiss after five seconds.
- **Branding remains opt-in:** exports have no app watermark by default; only a user-configured channel logo is applied.

## v5.1.6 — QuickTime-ready exports, custom branding and creator workflow

### Download the installers

Download the installer for your platform from the links below:

- **Windows x64:** [AI-Clipper-Pro-5.1.6-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.1.6-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.1.6-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.1.6-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/AI-Clipper-Pro-5.1.6-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.6/manifest.json)

### Changes

- **Region selection is real:** custom focus regions are drawn against the source video's contained frame, shown in a live side crop preview, carried with each generated clip, and applied to both clip and timeline MP4 renders.
- **Editor clip workflow:** the Editor now lists generated AI clips in its Clips tab; click one to add its source cut and saved focus region straight to the timeline.
- **Library cleanup:** remove downloaded videos with an explicit confirmation. Imported originals are kept, and downloaded source files are retained when another library item or saved project still references them.
- **SDXL checkpoint selection:** choose a `.safetensors` or `.ckpt` file already on disk, or point the app at a ComfyUI checkpoints folder, without redownloading large model weights.
- **QuickTime color fix:** FFmpeg's neutral contrast is now `1.0` (not `0`), and exports declare Rec.709 color with limited-range `yuv420p`; old saved contrast values are normalized so existing clips do not export flat/washed out.
- **Optional channel watermark:** app branding is no longer burned into exports. Clip, batch, auto-edit and timeline exports stay unbranded unless you select a PNG/JPG/WEBP logo in Settings; remove it any time.
- **Reliable MP4 downloads:** exports are H.264 High Profile, Rec.709 `yuv420p`, AAC and fast-start MP4s; download responses carry an explicit `.mp4` filename so macOS browsers do not save them as `file.txt`.
- **Safer clip management:** Publish supports Select all, rendered-only selection, bulk export and bulk deletion. Shared outputs are kept until the last clip/project reference is removed, and new render names include unique clip/project IDs.
- **Operations widget:** shows the full recent operation list without a border; close completed operations or cancel live ones. Cancellation now stops FFmpeg and removes partial output files.

## v5.1.4 — crash-proof settings, user folders and automatic editing

### Download the installers

GitHub keeps binaries in the collapsible **Assets** section at the bottom of this release. These links go straight to the files:

- **Windows x64:** [AI-Clipper-Pro-5.1.4-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.1.4-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.1.4-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.1.4-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/AI-Clipper-Pro-5.1.4-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.4/manifest.json)

### Changes

- **No more Settings crash:** folder/settings responses are normalized before rendering, so a missing or null value can never break the view.
- **No more SSL download failures:** every in-app HTTPS request now uses the bundled `certifi` CA store with a standard-library fallback, so model and media downloads work behind custom certificate chains.
- **Choose your folders:** Models, Downloads and Rendered clips can each be pointed at any folder you own with a native folder picker; model weights and runtimes honor the chosen location.
- **Hardware-aware auto setup:** on first launch the app detects RAM/GPU and downloads, activates and saves the best offline model pack automatically, with one visible progress line per action.
- **Exact clip counts:** the AI scorer keeps searching non-overlapping windows and enforces the requested number of clips across all selected videos.
- **Automatic edit section:** cut clips appear immediately in the editor, where you can auto-edit all of them (images, captions, motion, SFX, crop focus) or render any single clip directly.
- **True timeline sync:** a fixed track-label gutter and zero-based ruler make the playhead, scrubbing and the starting line agree at every zoom level; the mouse can scrub anywhere along the timeline.
- **Storage HUD:** app-folder usage appears beside the hardware meters, and live operation progress appears directly under the navigation.

## v5.1.3 — automatic models, faster startup, pro timeline and multi-region AI

### Download the installers

GitHub keeps binaries in the collapsible **Assets** section at the bottom of this release. These links go straight to the files:

- **Windows x64:** [AI-Clipper-Pro-5.1.3-Windows-x64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-Windows-x64.exe)
- **Windows ARM64:** [AI-Clipper-Pro-5.1.3-Windows-arm64.exe](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-macOS-x64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-macOS-arm64.dmg) · [ZIP](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-macOS-arm64.zip)
- **Linux AppImage:** [AI-Clipper-Pro-5.1.3-Linux-x86_64.AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-Linux-x86_64.AppImage)
- **Linux Debian/Ubuntu:** [AI-Clipper-Pro-5.1.3-Linux-amd64.deb](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/AI-Clipper-Pro-5.1.3-Linux-amd64.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/SHA256SUMS.txt) · **Manifest:** [manifest.json](https://github.com/Analoggeek/AiFreeClipping/releases/download/v5.1.3/manifest.json)

### Changes

- **Instant startup:** the desktop app now shows an animated splash immediately and loads the React workspace in lazy route chunks while the local engine boots in the background.
- **Fully automatic models:** one click now downloads, installs, activates and saves the model. Ollama itself is downloaded and started automatically for Gemma; Whisper, YOLOX, Piper and SDXL save into `~/.AiFreeClipping` and become the active model in Settings. A **Set up all recommended** button does the whole pipeline in one job.
- **Multi-region AI clipping:** mark several focus areas in the same video — gameplay above/player below, player above/gameplay below, square player over full gameplay, or side-by-side. Video is decoded once, all selected regions are scored, and the AI picks moments using the fused activity.
- **Professional editor:** all editing actions are icon-only in the timeline toolbar; play/pause and 5-second jump controls sit directly below the preview; the playhead scrubs in sync with the ruler and tracks and auto-scrolls with zoom.
- **macOS reliability:** DMGs and ZIPs are built without signing, stripped of AppleDouble/extended-attribute metadata, and verified in CI by mounting and copying the bundle.

## v5.1.2 — stable downloads, compact HUD and root-level site

- **Downloader fixed:** `JobManager.update()` now accepts positional progress/message arguments, so any legacy progress callback works. Download jobs no longer fail mid-run.
- **Model downloads fixed:** the primary card button now downloads **and** installs directly in the app; external links use Electron's proper `openExternal` handler. API-key status reflects keys saved in Settings.
- **Blank-screen guard:** React error boundary plus Electron renderer recovery reloads a crashed view instead of leaving an empty window.
- **Correct version:** the sidebar and health endpoint now show the real app version (from `package.json` / Electron), not `1.0.0`.
- **Cleaner layout:** live hardware usage moved into a compact sidebar panel below Settings and above the version line; duplicate center panels removed. App logo is now a small refined 3D mark.
- **Website at repository root:** the animated marketing site is now `index.html`, `site.css`, `site.js` and `assets/` at the repo root; the React app entry is `app.html`. Site rebuilt with clearer sections and direct installer links.
- **README rewritten:** quick start, model table, hardware tips, structure and troubleshooting in one place.

## v5.1.1 — reliable startup & redesigned site

- **Startup fixed:** added a browser studio launcher (`npm start`) that works without Electron; `npm run dev:app` now falls back to it automatically when the Electron binary is unavailable. Vite accepts proxied preview hosts.
- **Packaged app fix:** the Windows/macOS/Linux engine binary is now matched by both platform **and** architecture, so x64 and ARM64 installers no longer pick the wrong bundled runtime.
- **Website redesigned:** a new immersive static site with an animated hero, bento feature grid, interactive screenshot tabs, tech marquee, hardware section, model/API links and direct installer downloads.
- **Clearer docs:** README and installation guide now lead with the one-command browser start.

## v5.1.0 — 3D studio, one-click model setup & hardware awareness

- **One-click model setup:** every local model card now has a real download URL and a one-click installer that saves weights into `~/.AiFreeClipping/cache`. Cloud models show a direct **Get API key** button (Gemini/Nano Banana, YouTube, Pexels, Pixabay).
- **YOLOX without Torch:** the packaged app downloads the 4 MB YOLOX Nano ONNX model and runs it with OpenCV DNN + the built-in ByteTrack-style tracker. Gemma/Whisper/YOLOX all work offline after the first download.
- **Hardware HUD:** the dashboard and Models page show live CPU, RAM, disk, GPU/encoder and parallel-worker counts. Per-clip render results record the exact hardware used and can be copied with one click.
- **Copy effects to all:** tune one clip, then press **Copy effects to all** to apply the same captions, SFX, speed, color, aspect and reframing settings to every candidate in one request.
- **Fully optimized exports:** batch renders now run in parallel (configurable with `RENDER_WORKERS`), ffmpeg uses all available threads, and NVENC / VideoToolbox is selected automatically when available.
- **New 3D identity:** redesigned neon 3D clapperboard logo across the desktop app, packaging icons and website.
- **Animated responsive website:** a fully static, animated marketing site with live release download links, model/API links and interface screenshots.
- **App polish:** motion, 3D hover depth, focus states, model cards and mobile/desktop responsive layouts throughout.

## v5.0.0 — complete local AI studio

The first full release of **AI Clipper Pro — made by analoggeek**.

### Highlights

- **Downloader:** highest-quality single downloads and full playlists with item selection, subtitles, custom folders and a persistent local media library.
- **AI discovery:** faster-whisper word timings, YOLOX/YOLO11 + ByteTrack activity tracking and Gemma 2 7B reranking combine into ranked viral clip candidates. Player/gameplay region selection is supported.
- **Enhancements:** auto captions with four presets, procedural royalty-free sound effects, stickers, music beds, 9:16 blurred-background reframing, speed/color controls and branding.
- **Editor:** CapCut-style multi-track timeline with split/trim/inspector, local imports, copyright-friendly stock search (Pexels/Pixabay/Openverse), Nano Banana or local ComfyUI SDXL image generation and keyboard shortcuts.
- **Publishing:** one-click 1080p batch export with `+faststart`, downloadable MP4s and optional resumable YouTube uploads through the user's own OAuth app.
- **Release automation:** one-command installer builds for Windows x64/ARM64, macOS Intel/Apple Silicon and Linux x64 via `scripts/release-all.sh` and the GitHub Actions matrix, with SHA256 checksums.

### Offline behavior

The engine binds to `127.0.0.1` with a per-launch token. Model weights download once, then inference, clipping, editing and rendering work offline. Cloud features are opt-in and use user-supplied keys.

### Installers

| Platform | Artifact |
|---|---|
| Windows x64 / ARM64 | `AI-Clipper-Pro-5.0.0-Windows-x64.exe`, `...-arm64.exe` |
| macOS Intel | `AI-Clipper-Pro-5.0.0-macOS-x64.dmg` |
| macOS Apple Silicon | `AI-Clipper-Pro-5.0.0-macOS-arm64.dmg` |
| Linux x64 | `AI-Clipper-Pro-5.0.0-Linux-x64.AppImage`, `...-x64.deb` |

Installers include the Electron UI, a slim PyInstaller Python runtime, FFmpeg and platform icons. Speech and Gemma model packs are installed from the app's **Local Models** page; Torch-based YOLO vision is available in source installs via `backend/requirements-vision.txt`, while packaged builds use the built-in local motion detector until a vision model is supplied.
