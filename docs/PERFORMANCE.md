# Performance and reliability audit

Last audited: **3 December 2026**. Release: **v6.2.0**.

## v6.2.0 resumable workflows and ASR workload reduction

| Area | Implementation | Evidence / limit |
|---|---|---|
| Transcription durability | Atomic checkpoints store completed segments and cursor. Pause flushes before stopping; resume restores matching work after cancellation or engine restart. | Regression tests cover interruption, resume, duplicate prevention and completed-cache model-load bypass. |
| Checkpoint correctness | Source/model/output signatures include path, size, nanosecond mtime and head/tail content hash; inference/export settings are fingerprinted. | Corrupt JSON, changed fingerprints, same-size replacement and external output changes are rejected in tests. |
| Actual ASR work | Fast defaults to beam 1 and segment timing, avoiding beam search and DTW word alignment. CPU threads are configurable up to 16; Balanced/Accurate retain word timing. | These reduce decoder/alignment work, but real speed depends on weights, hardware, audio and thermals. No universal multiplier or two-hour 4K timing is claimed without target-device weights and measurements. |
| Export resume | Batch clips checkpoint only validated completed outputs; matching completed project exports are reusable. | Native FFmpeg H.264/AAC render, atomic promotion and verified reuse passed. Interrupted current clip/timeline work safely re-renders; partial MP4 append is not claimed. |
| Output safety | Unique temporary MP4 plus validation plus atomic final rename. Pause/cancel propagate to FFmpeg. | A regression proves interrupted render cannot replace an existing verified final file or leave a partial output. |

### Reproducing the real-world speed report

Use the same source and installed Whisper weights, clear only the relevant transcript checkpoint between measured runs, and compare **Fast** against **Balanced** while recording `transcription_seconds`, model/device, audio duration and thermal state. Do not compare a cached run with an uncached run as an inference benchmark. A 4K source's pixels do not enter Whisper; video-downscaling claims are not a substitute for measuring audio decode and model inference.

## v6.1.0 baseline audit

This pass covered the React/Electron UI, FastAPI job lifecycle, downloader, SQLite access, media probing, scoring, rendering, model/TTS execution, release scripts and dependency audit. It focused on changes that preserve existing output and API behavior while removing avoidable work.

## Implemented improvements

| Area | Improvement | User impact |
|---|---|---|
| Clip discovery | Transcript titles and tracked-crop slices are now built only for final selections; crop boundaries use binary search. | Avoids repeatedly scanning a complete long-video transcript/tracking path for thousands of overlapping candidates. |
| Event-loop responsiveness | Scoring, hardware snapshots, media registration and TTS inference run outside the async event loop where appropriate. | Heavy local work does not unnecessarily stall unrelated API requests and job updates. |
| Job lifecycle | Application jobs use a persistent dedicated loop with clean shutdown; SSE delivery and cancellation are thread-safe across API/worker loops. | Jobs no longer depend on an individual HTTP request loop, including slow/threaded operations. |
| Media metadata | A bounded 256-entry probe cache keys entries by executable, resolved path, size and nanosecond mtime. | Repeated clips/timeline segments from one source do not spawn redundant `ffprobe` processes; changed files are re-probed. |
| Hardware HUD | Static GPU/tool detection is cached per engine launch and CPU usage is sampled without a 150 ms blocking sleep. | Lower polling latency and fewer repeated subprocesses/heavy imports. |
| Job history | The operations API returns at most 100 recent jobs by default (callers can request up to 1,000). | Prevents unbounded JSON/database work on every UI refresh. |
| Downloads | Output files are matched by entry ID and before/after file stats; existing paths are deduplicated. Probe/thumbnail work is offloaded. | Concurrent jobs cannot accidentally register another job's newest file, and repeated downloads do not create duplicate rows. |
| Download progress/cancel | High-frequency hooks are coalesced and marshalled to the job event loop; cancelled jobs interrupt yt-dlp through its progress hook. | Fewer SQLite/SSE writes and less hidden network/disk work after cancellation. |
| Batch export | Render failures are isolated per clip and returned as warnings alongside successful outputs. | One missing/broken clip no longer discards the rest of a batch. |
| React rendering | Active page elements and navigation callbacks are memoized; health and job polling recover from temporary engine failures. | Hardware/job refreshes do not needlessly re-render the heavy editor, and slow engine startup no longer requires a manual reload. |
| Transport security | Certificate verification is never silently disabled. | Model/media downloads fail with actionable guidance instead of using insecure TLS. |
| Dependencies | `cross-spawn` and `tar` overrides select patched versions. | `npm audit` reports zero known vulnerabilities at audit time. |
| Test/release reliability | Root pytest configuration, portable Python launcher and release-workflow regression steps were added. | `npm test` works from a clean root checkout and installer builds run backend/timeline tests. |

## Reproducible scoring benchmark

A synthetic two-hour source with 720 ten-second transcript segments, 7,201 visual samples and 7,201 crop keys was run against the original and optimized scorer with identical inputs (`count=5`, `min_duration=15`, `max_duration=60`):

```text
Original scorer:  287.536 s
Optimized scorer:   1.017 s (repeat: 1.224 s)
Selected outputs:   identical (all fields compared)
```

This is a targeted synthetic regression benchmark, not a promise of a universal speedup. Real discovery time also includes Whisper, vision inference, decoding, storage and the selected hardware/models.

## Verification commands

```bash
npm ci
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt  # use .venv\Scripts\pip on Windows

npm test                 # backend API/service/render regression suite
npm run test:timeline    # timeline placement tests
npm run build            # TypeScript + optimized Vite production bundle
npm audit --audit-level=high
```

Verified for v6.2.0 in this workspace: **183 backend tests**, TypeScript/Vite production build, clean-install dependency audit with **0 known vulnerabilities**, and a real native FFmpeg render/cache-reuse smoke. The earlier v6.1.0 baseline passed **174 backend tests and 4 timeline tests**; the timeline gate remains mandatory for this release. The full backend suite also passed while the production build ran concurrently, reproducing the load that previously exposed request-loop job cancellation.

A real Uvicorn HTTP smoke test additionally passed with an isolated temporary data home: unauthenticated requests returned 401; a synthetic MP4 was imported, rendered through `/api/exports/batch`, polled to `done`, delivered through a terminal SSE stream that closed correctly, and downloaded byte-for-byte. The real H.264/AAC export was 1.2 seconds and 85,586 bytes.

## Hardware-dependent validation still required

CI and unit/integration tests cannot guarantee every physical device path. Before a release, smoke-test the target machine's NVENC or VideoToolbox encoder, CUDA/MPS-capable Whisper build, long real-world downloads, large playlists and available RAM/VRAM. The renderer retains software H.264 fallback for automatically selected hardware encoders.
