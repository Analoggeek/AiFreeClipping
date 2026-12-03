# Installation & offline setup

## v6.2.0 installers

The published [AI Clipper Pro v6.2.0 release](https://github.com/Analoggeek/AiFreeClipping/releases/tag/v6.2.0) includes direct downloads for every supported target:

- **Windows x64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Windows-x64.exe)
- **Windows ARM64:** [Installer (.exe)](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Windows-arm64.exe)
- **macOS Intel:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-x64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-x64.zip)
- **macOS Apple Silicon:** [DMG](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-arm64.dmg) · [ZIP fallback](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-macOS-arm64.zip)
- **Linux x64:** [AppImage](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Linux-x86_64.AppImage) · [Debian/Ubuntu DEB](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/AI-Clipper-Pro-6.2.0-Linux-amd64.deb)
- [SHA256 checksums](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/SHA256SUMS.txt) · [Manifest](https://github.com/Analoggeek/AiFreeClipping/releases/download/v6.2.0/manifest.json)

**v6.2.0 resume & reliability:** Pause, cancel, restart and resume transcription-driven clipping without discarding completed audio checkpoints. Fast mode reduces decoder/alignment work; verified completed batch/project exports are reused, and only validated temporary renders become final MP4s. See [the performance and resume audit](PERFORMANCE.md) for evidence and limitations.

**Previous v6.0.8 CPU performance target:** Choose 50%, 80% or 90% in Settings to set the app's CPU work budget for clip renders and exports. Higher targets may allow more parallel renders or FFmpeg threads; actual CPU use and completion speed are workload-dependent.

**Previous v6.0.7 hotfix:** Maximum quality follows yt-dlp's adaptive format selector. If the source still provides no compatible format, the app shows actionable retry and browser-cookie guidance; YouTube availability remains outside the app's control.

Installers are built by `scripts/release-all.sh` and `.github/workflows/release.yml`. Each includes the React UI, Electron shell, PyInstaller-bundled Python engine, FFmpeg, platform icons, app assets and faster-whisper data files including Silero VAD. The Windows ARM64 installer uses the x64 Python engine under Windows' x64 compatibility layer because the currently supported Python dependency set lacks a complete `win_arm64` wheel set. macOS DMGs are read-only and each DMG/ZIP is checked for a runnable, architecture-matched app bundle.

If Finder reports that a disk image is unreadable, verify its checksum against the release's `SHA256SUMS.txt`; if it still will not mount, use the matching macOS ZIP and move `AI Clipper Pro.app` to Applications.

## Data directory

Data lives in `~/.AiFreeClipping/` (`%USERPROFILE%\.AiFreeClipping` on Windows):

```text
downloads/  projects/  clips/  assets/  exports/  cache/  models/  db.sqlite3
# Atomic transcript/export checkpoints live below cache/checkpoints/.
```

Set `AIFREECLIP_HOME` to relocate this folder.

## First-run hardware-matched model setup (online once)

On first launch, the app detects system RAM and GPU memory, then offers or automatically starts the recommended offline set:

1. **Whisper Small or Medium** — local transcript features for clip scoring and review context. It is not used to produce subtitles or burned-in text. Medium is selected from 16 GB RAM for stronger multilingual accuracy; Small keeps low-memory systems lighter.
2. **Gemma 3 4B, Gemma 2 7B or Gemma 3 12B** — local clip-title refinement and reranking, sized to available RAM and accelerator. The app downloads and starts Ollama when needed.
3. **YOLOX Nano ONNX** — a compact detector for player/gameplay tracking with ByteTrack.

Open **Local Models** to review recommendations or install models again. SDXL/ComfyUI and Piper remain optional; an existing SDXL checkpoint can be selected from its current folder. During clip analysis, Whisper progress follows each video's audio position and shows the active model/device and elapsed inference time. In **Settings → Transcription speed**, choose Fast (beam 1, default), Balanced (beam 3) or Accurate (beam 5). Fast uses segment timing; Balanced and Accurate enable word timing and may improve accuracy at the cost of speed. Device selection follows the installed CTranslate2 backend: standard Apple Silicon installers use CPU/int8, and MPS is used only by a build that explicitly supports its experimental backend.

The initial model download needs internet access. Once models are installed, analysis, clipping, editing and rendering can work offline. Optional cloud image generation and stock-media services still need their respective keys and network access. YouTube is supported as a source-download site through yt-dlp; the app has no YouTube channel-upload integration. In **Downloads** or **Playlists**, you can optionally enable browser cookies for YouTube to use the session from a signed-in browser profile on this computer. Cookie access does not bypass YouTube challenges or guarantee that a download will work.

## Fully offline machine

1. On a connected machine, run the installer and install the models you need.
2. Copy `~/.AiFreeClipping/` (or at least `cache/`, `models/` and `db.sqlite3`) to the offline machine.
3. Install Ollama locally on the offline machine (offline installer package if available) and keep it running if using Gemma.
4. Leave cloud-image and stock-media keys empty in Settings. YouTube source downloads require an internet connection; imported local media works offline.

## Source install

Requires Node.js 22.12+ and Python 3.11+.

```bash
npm install
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
# Optional Torch/YOLO vision models for development:
pip install -r backend/requirements-vision.txt
python scripts/generate-icons.py
npm start                            # browser studio (no Electron required)
npm run dev:app                      # Electron window; auto-falls back to browser studio
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `AIFREECLIP_HOME` | `~/.AiFreeClipping` | Data location |
| `AIFREECLIP_PORT` | random (Electron) / 8787 (CLI) | Engine port |
| `AIFREECLIP_TOKEN` | generated | Override API token |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Ollama endpoint |
| `OLLAMA_MODEL` | `gemma2:7b` | Local LLM |
| `WHISPER_MODEL` | `small` | Whisper model used by analysis |
| `WHISPER_DEVICE`, `WHISPER_COMPUTE` | auto | `cpu`/`cuda` (`int8`/`float16`); `mps` only works with a custom CTranslate2 build compiled with its experimental MPS backend; standard installers use CPU on Apple Silicon |
| `WHISPER_BEAM_SIZE` | `3` | Transcription beam: `1` is faster, `5` favors accuracy; setting can also be changed in Settings |
| `COMFYUI_URL` | `http://127.0.0.1:8188` | Local image generation |
| `FFMPEG_BINARY`, `FFPROBE_BINARY` | auto | Custom binaries |
| `FORCE_SOFTWARE_ENCODER=1` | unset | Use libx264 even on GPU machines |
| `DISABLE_CLOUD_FEATURES=1` | unset | Force local-only image provider |
