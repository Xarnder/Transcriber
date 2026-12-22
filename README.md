# Transcriber for Windows

Transcribe folders of video on your own NVIDIA GPU with [Cohere Transcribe 2](https://huggingface.co/CohereLabs/cohere-transcribe-2.0). Click a word to hear it in context, edit the transcript, and export text or subtitles. After setup, transcription works offline without an account or API key.

- Scan nested folders and queue selected videos. Pause, retry failures, or resume after restarting.
- Choose Full or Nano, automatic language detection or one of 14 languages, and verbatim or clean text.
- Export TXT and JSON with native word timestamps. Optionally generate SRT and WebVTT subtitles.
- Monitor GPU usage and processing speed in a local browser interface.

## Quick start

The installer explicitly requires an **RTX 4090**. There is no CPU fallback.

Install Git and use Windows 11 x64, a CUDA 13 capable NVIDIA driver, Python 3.12 with the py launcher, Node 24 with npm, curl.exe and FFmpeg with FFprobe. If FFmpeg is missing, the script tries WinGet for the current user. If package aliases are unavailable, reopen PowerShell after installation. Allow about 20 GB free SSD space for packages, downloads and models, plus space for any playback proxies.

```powershell
git clone https://github.com/Xarnder/Transcriber.git
cd Transcriber
.\install.ps1 -Nano
.\start.ps1
```

Omit `-Nano` to install only Full. Installation verifies CUDA, BF16 and the RTX 4090, creates an isolated Python environment under LocalAppData, installs pinned dependencies, downloads weights with SHA-256 verification, runs npm ci and builds the frontend. Normal launches work offline. The optional validation fixture downloads once on first use.

The tested stack uses Torch and TorchAudio 2.11.0+cu130 and Transformers 5.27.1. Native alignment needs a matching TorchAudio build. Optional Hub kernels are disabled for offline startup. The engine checks CUDA placement of all model parameters and rejects mismatched precision. Full model revision `e7a14c47621a0b2f905fe22e42f601ac0e218201` and Nano revision `d99838e261282b5198596c33d7a106ca66230ff0` were tested. A fresh download resolves the model repository revision and records it under the model folder. For a different cache, copy both model directories including their revision files before changing Settings.

## Start and stop

Open PowerShell in the project directory. On the configured machine run:

```powershell
.\start.ps1
```

The browser opens automatically at [127.0.0.1:8742](http://127.0.0.1:8742). FastAPI serves the compiled SvelteKit interface and API on this loopback address. Closing it leaves the queue running. To release the model and exit, run `.\stop.ps1`. Allow active extraction or a GPU batch to finish before restarting. Logs and SQLite state are under `%LOCALAPPDATA%\Transcriber`. Do not start a second worker on the same database.

## Workflow

1. Choose **Browse** and **Scan this folder**, or type an absolute folder and press Enter. Local fixed and removable drives are supported. Links, junctions and network paths are excluded. Use trusted video files. Supported extensions are MP4, MOV, MKV, AVI, WebM, M4V, WMV, MPEG and MPG.
2. Settings apply to newly queued jobs. Defaults are Full, English, verbatim, BF16, device 0 and automatic batching starting at eight. Auto language detection leaves the language field as auto. Clean mode can omit repetitions and fillers. The original recording stays untouched.
3. **Transcribe all** applies to the whole folder, including hidden filter results. With skip enabled, completed entries with the required files are skipped. Explicitly selecting completed videos or clicking Re-run regenerates the original output. Review settings before starting. Pause prevents the next video starting. Cancellation takes effect between extraction and inference or after the current batch. Saving finishes atomically per file.
4. The queue uses SQLite WAL. Failed jobs retry once by default. Refresh after changing files. Size and modification time identify changes. Interrupted jobs restart from the beginning of the affected video at launch. The completed video is the recovery checkpoint. One upcoming audio track may be prepared while the GPU works. VRAM exhaustion halves the current batch down to one. Processing time includes extraction even when overlapped. Dashboard speed and ETA use aggregate processing times, including completed entries in the displayed collection.
5. Click a completed filename to review. Click words or timestamps to seek. Space toggles playback and left/right seek five seconds outside inputs and native video controls. If playback fails, create an H.264/AAC proxy. Proxies remain in LocalAppData until removed. Edited text is saved separately in the edits directory by video ID and source modification time. Copy uses the editable text. Downloads and highlights always use the original alignment. Edits have no timing. Re-running replaces generated files and retains the edited copy for the same source version.
6. History shows the latest state of each tracked path. The application does not keep a full archive of previous inference runs.

## Output and timing

By default, `D:\Videos\Interview\one.mp4` produces `D:\Videos\Transcripts\Interview\one.txt` and `one.json` when the root is `D:\Videos`. Choose a custom directory or alongside mode in Settings. JSON is always written last. TXT, SRT and VTT can be switched independently. On collisions the video extension and then a numeric suffix distinguish filenames. Each file is written in its destination directory and renamed into place.

JSON 1.0 contains:

- `source` with filename, relative_path and duration_seconds from FFprobe.
- `transcription` with model, requested language, mode, full text, segments, words and alignment_issues. Word and segment start/end are seconds from the video timeline. Segments also have an integer id. Unalignable words are reported separately. No confidence values are invented. Disabling word export keeps segments available.
- `processing` with device, precision, load, extraction, inference, alignment, processing_time_seconds, chunks, batch, peak_vram_mib, audio_seconds_per_second and UTC completed_at. Stage times are in seconds. Peak allocation is measured by PyTorch. The CLI also prints elapsed time including output writes.

FFmpeg reads the first audio stream as mono 16 kHz float PCM. The official [Cohere Transcribe 2 model card](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) documents the processor's automatic quiet-point splitting and native timestamp heads. The engine uses apply_transcription_request, generate with alignment logits, decode and align_word_timestamps. The processor merges within batches. Previous attention-mask frame lengths and the audio stream start offset place successive batches on the video timeline. Timestamp resolution is 10 ms. Actual word boundary accuracy varies. Chinese and Japanese use token timing. A whole recording's waveform and features fit in system memory for the tested duration. Very long single recordings can require more RAM.

## Validation

Run benchmarks with other GPU workloads idle for clean comparisons.

```powershell
.\validate.ps1 -Both
.\validate.ps1 -Video "D:\Videos\Interview\one.mp4" -Both
```

Without a path the script creates an MP4 with a blank image and five repetitions of the [real English speech sample](https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples/resolve/main/fleurs_en_us_test_0346.wav) used by Cohere. It runs pytest including a separate physical GPU check with batch size two. The CLI runs cold and warm jobs and writes TXT and JSON to timestamped folders in `%LOCALAPPDATA%\Transcriber\benchmarks`. Cold includes model load, excluding Python process startup. The following measurements are individual runs on the RTX 4090, BF16 and batch size eight.

| Audio | Model | Warm seconds including writes | Peak allocated MiB | Normalized word differences |
|---|---|---:|---:|---:|
| 146.5 s | Full | 1.61 | 4673 | 1 / 250 |
| 146.5 s | Nano | 0.92 | 1433 | 3 / 250 |
| 1758 s | Full | 11.24 | 5004 | 6 / 3000 |

The reference is the example output in the official model card repeated to match the input. Differences use word-level edit distance after lowercasing and ignoring punctuation except apostrophes. This measures agreement with one example output. It is not an independent accuracy evaluation. The 60-repeat run used 54 chunks, 16.30 seconds cold and 11.24 warm. All 60 first-word starts matched 0.98 + 29.30 × repetition index to 10 ms precision. No overlapping words or reported alignment failures were observed. Performance on unique speech, music, noisy rooms and other languages remains unmeasured.

### Developer tests

```powershell
& "$env:LOCALAPPDATA\Transcriber\env\Scripts\python.exe" -m pytest -q
.\validate.ps1
.\start.ps1 -NoBrowser
Set-Location web
npm.cmd run check
npm.cmd run lint
npm.cmd test
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run e2e
```

The browser integration test uses a live GPU and the validation folder, re-transcribes the test video and saves a sample edit. Use default settings and an unpaused queue. The normal pytest suite uses mock inference. For a code change rebuild the frontend and restart the backend.

## Troubleshooting and privacy

- Check `nvidia-smi` and run the installer again if CUDA or TorchAudio cannot load. Close other GPU applications or reduce the batch size if a job runs out of VRAM.
- Check the job's error message and use FFprobe to confirm an audio stream. Use a writable output location and allow roughly 4 MB per minute of temporary audio per track. Retry a failed job after correcting the issue.
- If weights are missing, rerun installation. To repair a corrupted cache, move the affected model folder aside before installation.
- The server checks Host, Origin and browser fetch metadata and requires a custom header for mutations. It is intended for a trusted single-user PC. Do not expose or reverse-proxy the port. Local programs running as the user can access the API.
- Application storage is under LocalAppData by default. A source or output location inside OneDrive or another sync client may still be synced by Windows independently. Use a non-synced folder for private material.
