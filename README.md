# Transcriber for Windows

Transcribe audio and video locally with [Cohere Transcribe 2](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) on an NVIDIA RTX 4090. Click a word to hear it in context, edit a copy of the transcript, or watch a sequence of videos in fullscreen with synchronized subtitles. After setup, transcription works offline without an account or API key.

**[Download the ZIP](https://github.com/Xarnder/Transcriber/archive/refs/heads/main.zip)** · [Installation](#quick-start) · [AI Editor](#transcribe-ai-editor) · [Playback](#playback-and-editing) · [Autoplay](#playback-order-and-autoplay) · [Shortcuts](#keyboard-shortcuts) · [Benchmarks](#validation)

| Type | Supported formats |
| --- | --- |
| Audio | MP3, WAV |
| Video | MOV, MP4, MKV, AVI, WebM, M4V, WMV, MPEG, MPG |
| Transcript and subtitle exports | TXT, JSON, SRT, WebVTT |
| AI Editor exports | TXT, Markdown (.md) |

## Quick start

**Requirements** — Windows 11 x64, an RTX 4090 with a CUDA 13 capable driver, Python 3.12 with the Python launcher and Tkinter, Node.js 24 with npm, and curl.exe. The installer checks for the RTX 4090 explicitly. There is no CPU fallback. Allow about 20 GB of free SSD space for packages and models, plus room for any playback proxies.

1. Download and extract the entire ZIP. Keep the launcher in the project folder.
2. Double-click **`Transcriber.bat`**. On first use it installs both models and builds the browser interface. Leave the window open while it downloads several GB. If FFmpeg or FFprobe is missing, setup tries to install them with WinGet.
3. Open [Transcriber](http://127.0.0.1:8742) if your browser doesn’t open automatically. Use the same launcher next time. You can create a desktop shortcut to it.

Dark mode is on by default. The **Dark mode** switch saves your preference in the current browser. Open **Help & Guide** for instructions and troubleshooting inside the app.

### Manual installation and updates

```powershell
git clone https://github.com/Xarnder/Transcriber.git
cd Transcriber
.\install.ps1 -Nano
.\start.ps1
```

For an existing Git checkout, let active transcriptions finish, then run these commands from the project folder to update the server, install the isolated MCP dependencies and rebuild the interface.

```powershell
.\stop.ps1
git pull --ff-only
.\install.ps1 -Nano
.\start.ps1
```

Omit `-Nano` to install only Full. Setup verifies CUDA and BF16, creates an isolated Python environment under LocalAppData, installs dependencies, verifies model weights with SHA-256 and builds the frontend.

**Updating an existing installation:** Stop the server with `.\stop.ps1`. Run `git pull --ff-only` from a Git checkout or extract a fresh ZIP. Run `.\install.ps1 -Nano` from the updated folder to rebuild the interface, then double-click `Transcriber.bat`. The installer reuses cached models.

FastAPI serves the compiled SvelteKit interface and API on the loopback address. Closing the browser leaves the queue running. To release GPU memory and exit, run `.\stop.ps1` from PowerShell in the project folder. Allow any active extraction or GPU batch to finish before restarting. Logs and SQLite state are under `%LOCALAPPDATA%\Transcriber`.

## Transcribe a recording or folder

1. **Choose the input.** Use **Choose folder** to access pinned folders through Windows Quick access. Use **Browse** for individual files or the in-app directory list. You can also paste an absolute path and press Enter. Folder scans include nested directories on local fixed and removable drives. Links, junctions and network paths are excluded.
2. **Check Settings.** Defaults are Full, English, verbatim, BF16, GPU 0 and automatic batching starting at eight. Nano is smaller and faster in the tests below. Choose from 14 languages or use automatic detection. Clean mode can omit repetitions and fillers. Keep **Include words in JSON** enabled for word-level playback. Settings apply to newly queued jobs.
3. **Start a job.** Click **Start** on one row or check several files and choose **Transcribe selected**. **Transcribe all** includes files hidden by filters. Completed jobs with the required files are skipped by default. Explicitly selecting completed files or clicking **Re-run** replaces generated output for those recordings.
4. **Monitor progress.** The dashboard shows completed audio batches, processing speed, estimated time remaining and hardware usage. Pause prevents the next job from starting. Cancellation takes effect after extraction or the current batch.

### Queue recovery

The SQLite queue retries failed jobs once by default. After a restart, interrupted recordings start again from the beginning. Completed recordings are the recovery checkpoint. **History** shows the latest state for each tracked path. Refresh after changing source files so the app can compare sizes and modification times.

One upcoming audio track can be prepared while the GPU works. If GPU memory runs out, the engine halves the batch size down to one. Processing time includes extraction even when it overlaps inference on another recording. Dashboard speed and ETA use aggregate processing times, including completed entries in the displayed collection.

## Playback and editing

### Review a recording

Choose **Playback** or click a completed filename to open its dedicated playback page. For just the plain text, **Open TXT** opens the original export in your default Windows text editor when TXT was enabled for that job.

| Action | How it works |
| --- | --- |
| Hear a word | Click a word or segment timestamp. Playback starts 0.25 seconds before it. Choose **At the word**, 0.5 seconds or 1 second in the **Start** menu to adjust the lead-in. |
| Inspect timing | Hover over a word to see its start and end. The spoken word and current passage are highlighted during playback. |
| Find a passage | Search the transcript. Scrolling manually pauses **Follow playback**. Check it again to resume automatic scrolling. |
| Control playback | Outside text fields and media controls, press Space to play or pause and ← or → to seek five seconds. |
| Edit text | Expand **Edit a copy**, make changes and click **Save edit**. **Copy** uses the editable text. Downloads and timing remain tied to the original transcript. |

If only segment timestamps appear, enable **Include words in JSON** in Settings and re-run the recording. Words the model couldn’t align have no invented timestamps. For video formats your browser can’t play, choose **Create playback proxy** to create an H.264/AAC copy without modifying the original.

Edits are stored without timestamps under `%LOCALAPPDATA%\Transcriber\edits`, keyed by job ID and source modification time. Re-running the same source version retains the edited copy. Playback proxies remain in LocalAppData until removed.

### Playback order and autoplay

1. On **Transcriptions**, scan a folder with at least two videos and click **Reorder videos**.
2. Drag each row into position or use the up and down buttons. Click **Save order**. The order is saved in SQLite for that folder. New videos appear at the end. Sorting the table changes only the view. Click **Show playback order** to return to your saved sequence.
3. Open **Playback** for the video you want to start with. Turn on **Autoplay** beside **Next**, press Play, and enter **Fullscreen** once. Move the pointer to reveal the controls.

Autoplay advances through completed videos in the saved order, skipping audio files and unfinished jobs. It keeps the player fullscreen, preserves playback speed, and loads each video's subtitles and timing adjustment. It stops at the last video. If you have unsaved edits, autoplay pauses so you can save them before choosing **Next**.

Autoplay is off by default. Your browser remembers your choice. You can also use **Previous** and **Next** manually while playing or paused. Reordering never moves source files or changes the transcription queue.

### Fullscreen subtitles

Subtitles come from the original timed transcript, so you don't need to export SRT or VTT files first. Turning on autoplay enables subtitles. Use **Subtitles** to hide or show them independently. If the browser blocks fullscreen, the player expands to fill the browser window.

**Highlight** marks the current word with dark text on a yellow background. Switch it off for plain subtitles. Your browser remembers this setting across videos. Recordings with only segment timing display whole segments without the word highlight control.

**Adjust subtitle timing** with **Earlier** if the text appears late or **Later** if it appears early. Each click shifts the text by 0.1 seconds. For finer adjustments, enter a signed value in seconds and press Enter. For example, `-0.35` shows subtitles 350 ms earlier. **Reset** restores the original timing.

Your browser remembers the offset separately for each video. It changes only the subtitle overlay. Word navigation, exported files and original timestamps stay unchanged.

### Keyboard shortcuts

Use these shortcuts outside text fields and native media controls.

| Key | Action |
| --- | --- |
| Space | Play or pause |
| ← / → | Seek back or forward five seconds |
| P / N | Previous or next completed video |
| F / Esc | Toggle fullscreen or exit fullscreen |
| C | Show or hide subtitles |
| H | Toggle spoken-word highlighting |
| `[` / `]` | Shift subtitles 0.1 seconds earlier or later |

## Transcribe AI Editor

Optional batch editing uses your signed-in Codex account over a local MCP connection. It requires no separate API key or local editing model. **Codex may process selected text outside this PC.** Normal Codex approvals, account limits and context limits apply. Transcription and playback remain local.

### Connect once

1. Run setup and open **Settings → Connect to Codex**. Register the displayed STDIO command and script once in Codex, or use the supplied PowerShell command with the Codex CLI installed. Start a new chat and paste **Copy connection test**. Restart Codex if the server is missing. Update its script path if you move the project.
2. Confirm that Codex reports the app online and storage ready. The connection test reads no transcripts.

### Edit a batch

1. Open [Transcribe AI Editor](http://127.0.0.1:8742/?tab=editor), choose a recording folder, select completed rows and click **New version**. Start with original text, saved manual edits or an earlier column. Choose Summary, Rewrite, Importance ranking or Custom. Adjust the instructions and choose TXT or Markdown.
2. **Review batch** shows the selected files and destination. Missing inputs require explicit exclusion. **Try one first** holds the remaining rows until you choose **Process remaining**.
3. Create the version, use **Copy instructions for Codex** and paste into a local Codex chat. Approve the editor tools. Keep the batch reference private. Copying alone does not start a run. The MCP server exposes selected text through that reference and has no media, directory listing or arbitrary path tools.
4. Watch the grid update. Choose **Open result** to compare input and output, copy, download or open the file. Select a version header to inspect its instructions or open its folder. Use a new column for another edit. Timed playback always uses the original.
5. Pause stops new claims. If a chat stops, wait 30 minutes after its last activity or stop the chat and release stalled claims. Resume or retry failed rows, then paste **Copy resume instructions** into a fresh Codex chat. Completed files are skipped. Cancel closes unfinished work. Check long outputs for completeness and factual accuracy.

### Example workflow

Select three interviews and create **V1 · Summary** from the originals. Create **V2 · Importance ranking** from those same originals to score every point. For a shorter script based on the summaries, choose **V1 · Summary** as the source for **V3 · Rewrite**. Each recording now has three independent files. Open V3 to compare the script with the V1 summary that produced it.

By default files go under **AI Edits** inside the configured transcript destination. Local snapshots, drafts, results and batch history persist in `%LOCALAPPDATA%\Transcriber\editor.sqlite3`. Deleting an exported file leaves the saved copy available for restoration. Earlier versions use the stored result, so external file edits are not imported. Treat Markdown from Codex as untrusted when opening it in other programs.

## Model compatibility

The tested stack uses Torch and TorchAudio 2.11.0+cu130 and Transformers 5.27.1. Native alignment needs a matching TorchAudio build. Optional Hub kernels are disabled for offline startup. The engine checks CUDA placement of all model parameters and rejects mismatched precision. Full model revision `e7a14c47621a0b2f905fe22e42f601ac0e218201` and Nano revision `d99838e261282b5198596c33d7a106ca66230ff0` were tested. A fresh download resolves the model repository revision and records it under the model folder. For a different cache, copy both model directories including their revision files before changing Settings.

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

### AI Editor validation

The signed-in Codex CLI processed two synthetic transcripts through MCP using the prompt copied from the browser. The grid showed the first result before the second finished and retained both after reload. A fresh Codex session resumed a separate batch and skipped its saved file. These checks used the CLI with scoped test approvals. Desktop approval prompts were not tested.

The Windows test run passed 22 Python tests with GPU testing enabled, 8 frontend tests and 2 browser tests. The 40-item concurrency test used simulated workers. Run `test_editor.py` with pytest to check storage, retries, version history and recovery without using Codex.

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
