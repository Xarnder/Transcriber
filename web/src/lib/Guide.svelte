<h1>Help &amp; Guide</h1>
<div class="guide">
  <section>
    <h2>Transcribe your first recording</h2>
    <ol>
      <li>
        <strong>Choose a file or folder.</strong> Click Choose folder to use
        pinned folders in Windows Quick access. Use Browse for individual
        recordings or the in-app folder list. Supported inputs include MOV, MP4,
        MKV, MP3 and WAV. You can also paste a path like
        <code>D:\Videos</code> and press Enter. The scan includes nested folders.
      </li>
      <li>
        <strong>Try one recording.</strong> Click Start on its row. The first job
        loads the model onto your GPU. Progress updates as batches of audio finish.
      </li>
      <li>
        <strong>Check the result.</strong> Click Playback or the completed filename.
        Select a word or timestamp to hear that part of the recording.
      </li>
      <li>
        <strong>Run the rest.</strong> Check specific rows to transcribe a selection.
        With nothing selected, Transcribe all covers the whole folder, including filtered
        rows. Completed files are skipped by default.
      </li>
    </ol>
  </section>
  <section>
    <h2>Playback and editing</h2>
    <p>
      On Transcriptions, scan a folder with two or more videos. Click
      <strong>Reorder videos</strong>, drag the rows or use the up and down
      buttons, then click <strong>Save order</strong>. This order belongs to the
      scanned folder and does not change the transcription queue.
    </p>
    <p>
      Use Previous and Next during playback or in fullscreen. They skip audio
      and unfinished videos. Playback continues if it was playing and stays
      paused if you paused it.
    </p>
    <p>
      Turn on <strong>Autoplay</strong> beside Next to continue in your saved order
      with live subtitles. Start the first video and enter fullscreen once. Playback
      stays fullscreen through the last completed video. Unsaved edits pause autoplay.
      This browser remembers your choice.
    </p>
    <div><kbd>P</kbd> Previous video</div>
    <div><kbd>N</kbd> Next video</div>
    <p>
      Click any timed word to play from a quarter second before it. Choose At
      the word for an exact start, or increase the lead-in for context. Hover
      over a word for its start and end times. Scrolling the transcript manually
      turns off Follow playback. Check it again to resume following.
    </p>
    <p>
      Click Open TXT to open the saved original transcript in your default
      Windows text editor. This button appears for completed jobs with TXT
      export enabled. Search the original transcript to find a phrase. The
      highlighted passage follows playback. Save edit stores a separate copy on
      this computer. Downloads and timestamps still refer to the original. Use
      Copy to take the edited text elsewhere.
    </p>
    <p>
      Click outside the text fields and playback controls to use these
      shortcuts.
    </p>
    <div><kbd>Space</kbd> Play or pause</div>
    <div><kbd>←</kbd> Back 5 seconds</div>
    <div><kbd>→</kbd> Forward 5 seconds</div>
  </section>
  <section>
    <h2>Fullscreen subtitles</h2>
    <p>
      Open Playback for a completed video. Start the video and click Fullscreen.
      Subtitles use the original transcript and highlight the current word when
      word timing is available. Move the pointer to bring the controls back.
    </p>
    <p>
      If the text appears too late, click Earlier. If it appears too soon, click
      Later. Each click shifts the text by 0.1 seconds. You can also enter
      seconds directly and press Enter. Reset returns to the original timing.
      This browser remembers the offset for each video. Exports and transcript
      timestamps stay unchanged.
    </p>
    <div><kbd>F</kbd> Enter or leave fullscreen</div>
    <div><kbd>C</kbd> Show or hide subtitles</div>
    <div>
      <kbd>H</kbd> Toggle spoken-word highlighting without hiding subtitles. Your
      browser remembers this preference across videos with word timing.
    </div>
    <div><kbd>[</kbd> Show 0.1 seconds earlier</div>
    <div><kbd>]</kbd> Show 0.1 seconds later</div>
  </section>
  <section>
    <h2>Settings and files</h2>
    <p>
      Start with Full for accuracy or try Nano for speed. Choose a known
      language or auto for detection. Verbatim keeps fillers and repetitions.
      Clean smooths them out. Save settings before queuing new jobs.
    </p>
    <p>
      By default, find your files in <code>Transcripts</code> inside the selected
      folder. Subfolders follow the source layout. TXT is for reading, JSON includes
      timing data, and SRT and VTT are optional subtitles.
    </p>
    <p>
      Transcription runs locally. For private recordings, choose folders outside
      cloud sync services.
    </p>
  </section>
  <section>
    <h2>Transcribe AI Editor</h2>
    <p>
      Use Connect to Codex to register the local MCP server and test it in a new
      chat. Editing can send selected text to Codex. Only choose material you
      have permission to share.
    </p>
    <ol>
      <li>
        Select completed recordings, choose New version, then pick an original,
        manual edit or earlier version as input.
      </li>
      <li>
        Choose a preset or write instructions. Review the files and destination.
        Try one first lets you inspect a sample before releasing the rest.
      </li>
      <li>
        Create the version and paste Copy instructions for Codex into your chat.
        Approve the editor tools. Open result compares the saved file with its
        input.
      </li>
      <li>
        If interrupted, release stalled claims after stopping the previous chat,
        then copy the instructions again. Saved rows are skipped. Generated text
        has no word timings.
      </li>
    </ol>
  </section>
  <section>
    <h2>Troubleshooting</h2>
    <details>
      <summary>Why is the queue still running?</summary>
      <p>
        Closing the tab leaves the server running. Pause stops the next job from
        starting. Cancel takes effect after extraction or the current batch. Run <code>
          stop.ps1
        </code> from PowerShell in the project folder to shut down. Interrupted files
        restart from the beginning on the next launch.
      </p>
    </details>
    <details>
      <summary>Why did a recording fail?</summary>
      <p>
        Check the error on its row. Confirm that the file plays with audio, the
        destination is writable and the drive has free space. Refresh after
        changing a file, then click Retry.
      </p>
    </details>
    <details>
      <summary>What if GPU memory runs out?</summary>
      <p>
        Close other GPU applications. Set batch size to 1 in Settings, save and
        retry. If CUDA is unavailable, check the NVIDIA driver and run <code>
          install.ps1
        </code> again.
      </p>
    </details>
    <details>
      <summary>Why won’t my video play?</summary>
      <p>
        Choose Create playback proxy in the review window. It makes a
        browser-compatible copy on your local drive and leaves the source
        untouched.
      </p>
    </details>
  </section>
</div>

<style>
  .guide {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
    gap: 18px;
    margin-top: 22px;
    max-width: 1240px;
    line-height: 1.65;
  }
  h2 {
    font-size: 18px;
  }
  ol {
    padding-left: 22px;
    margin-bottom: 0;
  }
  li {
    padding-left: 6px;
    margin-top: 12px;
  }
  li::marker {
    color: var(--accent);
    font-weight: 700;
  }
  p,
  li,
  details {
    color: var(--muted);
    font-size: 14px;
  }
  strong,
  summary {
    color: var(--ink);
  }
  kbd,
  code {
    background: var(--inset);
    color: var(--ink);
    padding: 2px 6px;
    border-radius: 5px;
  }
  kbd {
    display: inline-block;
    min-width: 62px;
    text-align: center;
    border: 1px solid var(--border);
    margin: 4px 8px 4px 0;
  }
  details {
    border-top: 1px solid var(--border);
    padding-top: 12px;
  }
  summary:hover {
    color: var(--accent);
  }
</style>
