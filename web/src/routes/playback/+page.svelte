<script lang="ts">
  import { onMount, tick } from "svelte";
  import { replaceState } from "$app/navigation";
  import SubtitleVideo from "../../lib/SubtitleVideo.svelte";
  import Theme from "../../lib/Theme.svelte";
  import { request } from "../../lib/api";
  import { duration } from "../../lib/display";
  import {
    activeAt,
    groupWords,
    playbackOrder,
    type PlaylistEntry,
    cue,
    type TimedText,
  } from "../../lib/playback";

  type Review = {
    playlist: PlaylistEntry[];
    doc: {
      source: { filename: string; duration_seconds: number };
      transcription: {
        text: string;
        words: TimedText[];
        segments: TimedText[];
        alignment_issues: unknown[];
      };
    };
    edited: string | null;
    formats: string[];
  };
  let review = $state.raw<Review>();
  let player = $state<HTMLMediaElement>()!,
    pane = $state<HTMLDivElement>()!;
  let id = $state(0),
    fromHistory = $state(false),
    media = $state(""),
    message = $state(""),
    error = $state(""),
    draft = $state(""),
    query = $state("");
  let lead = $state(0.25),
    position = $state(0),
    following = $state(true),
    preparing = $state(false),
    failed = $state(false);
  let source = $derived(review?.doc.source);
  let playlist = $derived([...(review?.playlist ?? [])].sort(playbackOrder));
  let index = $derived(playlist.findIndex((entry) => entry.id === id));
  let switching = $state(false),
    editing = $state(false);
  let saved = $state("");
  let editPanel = $state<HTMLDetailsElement>()!;
  let autoplay = $state(false),
    subtitles = $state(true),
    playbackNotice = $state("");
  const autoplayKey = "transcriber.autoplay";
  function toggleAutoplay() {
    autoplay = !autoplay;
    if (autoplay) subtitles = true;
    playbackNotice = "";
    try {
      localStorage.setItem(autoplayKey, String(autoplay));
    } catch {
      message = "Autoplay preference applies only to this session.";
    }
  }
  async function skip(step: number, automatic = false) {
    const next = playlist[index + step];
    if (!next || index < 0 || switching) return;
    if (automatic && (draft !== saved || editing || preparing)) {
      playbackNotice =
        "Autoplay paused. Finish editing or preparing this video, then choose Next.";
      return;
    }
    if (preparing || editing) return;
    if (draft !== saved && !confirm("Discard unsaved edits and change video?"))
      return;
    switching = true;
    playbackNotice = "";
    message = "";
    try {
      const result: Review = await request("review", { id: next.id });
      if (!player || (automatic && (!autoplay || !player.ended))) return;
      const resume = automatic || !player.paused || player.ended;
      const rate = player.playbackRate;
      player.pause();
      player.defaultPlaybackRate = rate;
      id = next.id;
      review = result;
      draft = saved = result.edited ?? result.doc.transcription.text;
      editPanel.open = false;
      position = 0;
      query = "";
      failed = false;
      media = "/file/" + id + "/source";
      const url = new URL(location.href);
      url.searchParams.set("id", String(id));
      replaceState(url, {});
      await tick();
      if (pane) pane.scrollTop = 0;
      if (resume) await play();
    } catch (e) {
      playbackNotice = String(e);
    } finally {
      switching = false;
    }
  }
  let audio = $derived(/\.(mp3|wav)$/i.test(source?.filename ?? ""));
  let transcript = $derived(review?.doc.transcription);
  let groups = $derived(
    transcript ? groupWords(transcript.segments, transcript.words) : [],
  );
  let filtered = $derived(
    groups.filter((g) =>
      g.text.toLowerCase().includes(query.trim().toLowerCase()),
    ),
  );
  let current = $derived(groups[activeAt(groups, position)]);
  let word = $derived(current?.items[activeAt(current.items, position)]);
  let clock = (s: number) =>
    duration(s) +
    "." +
    String(Math.floor(s * 100 + 0.00001) % 100).padStart(2, "0");
  onMount(() => {
    try {
      autoplay = localStorage.getItem(autoplayKey) === "true";
    } catch {
      // Keep autoplay opt-in when browser storage is unavailable.
    }
    const params = new URLSearchParams(location.search);
    fromHistory = params.get("from") === "history";
    id = Number(params.get("id"));
    if (!Number.isSafeInteger(id) || id <= 0) {
      error = "Choose a completed recording from Transcriptions.";
      return;
    }
    request("review", { id })
      .then((result: Review) => {
        draft = saved = result.edited ?? result.doc.transcription.text;
        media = "/file/" + id + "/source";
        review = result;
      })
      .catch((e) => (error = String(e)));
    return () => player?.pause();
  });
  $effect(() => {
    if (!following || !pane || !current || query) return;
    const row = pane.querySelector<HTMLElement>(".active");
    if (!row) return;
    const box = pane.getBoundingClientRect(),
      target = row.getBoundingClientRect();
    if (target.top < box.top || target.bottom > box.bottom)
      pane.scrollTop += target.top - box.top - box.height * 0.32;
  });
  // Start on play instead of waiting for the first timeupdate. A short
  // opening word can be over before the browser emits that event.
  function trackClock(element: HTMLMediaElement) {
    let frame = 0;
    function sync() {
      position = element.currentTime;
    }
    function tick() {
      sync();
      frame = requestAnimationFrame(tick);
    }
    function stop() {
      cancelAnimationFrame(frame);
      sync();
    }
    function start() {
      playbackNotice = "";
      cancelAnimationFrame(frame);
      tick();
    }
    const listeners = {
      play: start,
      pause: stop,
      ended: stop,
      emptied: stop,
      seeking: sync,
      seeked: sync,
      loadedmetadata: sync,
      timeupdate: sync,
    };
    for (const [event, handler] of Object.entries(listeners))
      element.addEventListener(event, handler);
    return () => {
      cancelAnimationFrame(frame);
      for (const [event, handler] of Object.entries(listeners))
        element.removeEventListener(event, handler);
    };
  }
  async function play(start?: number) {
    message = "";
    try {
      if (start !== undefined) player.currentTime = cue(start, lead);
      await player.play();
    } catch (e) {
      if (e instanceof DOMException && e.name === "NotAllowedError") {
        playbackNotice =
          "Your browser paused playback. Press Play to continue.";
        return;
      }
      if (!(e instanceof DOMException && e.name === "AbortError"))
        message = audio
          ? "Unable to play this audio file. Check the original recording."
          : "Cannot play this file. Try Create playback proxy.";
    }
  }
  function shortcuts(e: KeyboardEvent) {
    if (
      !player ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      (e.target instanceof HTMLElement &&
        e.target.closest("input,textarea,select,summary,[contenteditable]"))
    )
      return;
    if (!audio && (e.code === "KeyP" || e.code === "KeyN")) {
      e.preventDefault();
      if (!e.repeat) skip(e.code === "KeyP" ? -1 : 1);
      return;
    }
    if (e.target instanceof HTMLMediaElement) return;
    if (e.code === "Space") {
      if (
        e.target instanceof HTMLElement &&
        e.target.closest("button:not(.word,.stamp)")
      )
        return;
      e.preventDefault();
      if (!e.repeat) {
        if (player.paused) play();
        else player.pause();
      }
    } else if (e.code === "ArrowLeft" || e.code === "ArrowRight") {
      e.preventDefault();
      player.currentTime = Math.max(
        0,
        player.currentTime + (e.code === "ArrowLeft" ? -5 : 5),
      );
    }
  }
  async function action(kind: string) {
    if (switching || preparing || editing) return;
    editing = kind === "edit";
    message = "";
    const text = draft;
    try {
      if (kind === "proxy") {
        preparing = true;
        message = "Creating playback proxy…";
      }
      await request(kind, kind === "edit" ? { id, text } : { id });
      if (kind === "proxy") {
        player.pause();
        failed = false;
        media = "/file/" + id + "/proxy";
        message = "Playback proxy ready";
      }
      if (kind === "edit") {
        saved = text;
        playbackNotice = "";
        message = "Edit saved locally";
      }
    } catch (e) {
      message = String(e);
    } finally {
      preparing = false;
      editing = false;
    }
  }
</script>

<svelte:head>
  <title>{source?.filename ?? "Playback"} · Transcriber</title>
</svelte:head>
<svelte:window onkeydown={shortcuts} />
{#snippet navigation()}
  <div class="video-nav" role="group" aria-label="Video navigation">
    <button
      disabled={index <= 0 || switching || preparing || editing}
      aria-keyshortcuts="P"
      title={"Previous video (P) · " +
        (playlist[index - 1]?.rel ?? "Start of list")}
      onclick={() => skip(-1)}
    >
      ← Previous
    </button>
    <span>{index + 1} / {playlist.length}</span>
    <button
      disabled={index < 0 ||
        index >= playlist.length - 1 ||
        switching ||
        preparing ||
        editing}
      aria-keyshortcuts="N"
      title={"Next video (N) · " + (playlist[index + 1]?.rel ?? "End of list")}
      onclick={() => skip(1)}
    >
      Next →
    </button>
    <button
      class="autoplay"
      role="switch"
      aria-label="Autoplay"
      aria-checked={autoplay}
      title="Play the next completed video in your saved order"
      onclick={toggleAutoplay}
    >
      Autoplay {autoplay ? "on" : "off"}
    </button>
  </div>
{/snippet}
<header>
  <div class="brand"><span>▮╽▮</span> Transcriber</div>
  <a href={fromHistory ? "/?tab=history" : "/"}>
    ← Back to {fromHistory ? "History" : "Transcriptions"}
  </a>
  <div class="right"><Theme /></div>
</header>
<main>
  {#if error}<p class="alert">{error}</p>
  {:else if review && transcript && source}
    <div class="row heading">
      <h1>{source.filename}</h1>
      <small>Playback · {duration(source.duration_seconds)}</small>
      {#if !audio && index >= 0}{@render navigation()}{/if}
    </div>
    <div class="workspace">
      <section class="deck">
        {#if audio}
          <audio
            controls
            preload="metadata"
            bind:this={player}
            src={media}
            {@attach trackClock}
            onerror={() => (failed = true)}
          ></audio>
        {:else}
          <SubtitleVideo
            bind:enabled={subtitles}
            {playbackNotice}
            {navigation}
            {groups}
            {position}
            {failed}
            recording={id + "." + source.duration_seconds}
          >
            <!-- svelte-ignore a11y_media_has_caption -->
            <video
              onended={() => {
                if (autoplay) skip(1, true);
              }}
              controlslist="nofullscreen"
              controls
              playsinline
              preload="metadata"
              bind:this={player}
              src={media}
              {@attach trackClock}
              onerror={() => (failed = true)}
            ></video>
          </SubtitleVideo>
          {#if playbackNotice}<p role="status">{playbackNotice}</p>{/if}
        {/if}
        {#if failed}<p class="alert">
            {audio
              ? "Unable to load this recording."
              : "This video could not load. Try creating a playback proxy."}
          </p>{/if}
        <div class="row controls">
          <output>{clock(position)}</output>
          <label class="right">
            Start <select bind:value={lead} aria-label="Playback lead-in">
              <option value={0}>At the word</option>
              <option value={0.25}>0.25 s before</option>
              <option value={0.5}>0.5 s before</option>
              <option value={1}>1 s before</option>
            </select>
          </label>
        </div>
        <div class="row exports">
          {#if review.formats.includes("txt")}<button
              onclick={() => action("open-txt")}
            >
              Open TXT
            </button>{/if}
          {#if !audio && media.endsWith("/source")}<button
              disabled={preparing}
              onclick={() => action("proxy")}
            >
              Create playback proxy
            </button>{/if}
        </div>
        <div class="row downloads">
          <small>Download original</small>
          {#each review.formats as ext (ext)}<a
              href={"/file/" + id + "/" + ext}
              download
            >
              {ext.toUpperCase()}
            </a>{/each}
        </div>
        <details bind:this={editPanel}>
          <summary>Edit a copy</summary>
          <textarea
            aria-label="Edited transcript"
            bind:value={draft}
            disabled={switching}></textarea>
          <p>
            Word timing follows the original. Edits are saved separately without
            timestamps.
          </p>
          <button onclick={() => navigator.clipboard.writeText(draft)}>
            Copy
          </button>
          <button class="primary" onclick={() => action("edit")}>
            Save edit
          </button>
        </details>
        <div role="status">{message}</div>
      </section>
      <section class="transcript">
        <div class="row">
          <h2>Transcript</h2>
          <label class="right">
            <input type="checkbox" bind:checked={following} /> Follow playback
          </label>
        </div>
        {#if transcript.words.length}
          <p>Click any word to play from there. Hover to see its exact time.</p>
        {:else if groups.length}
          <p>
            Click a timestamp to play a segment. For word navigation, enable
            “Include words in JSON” in Settings and re-run this recording.
          </p>
        {/if}
        {#if transcript.alignment_issues.length || !groups.length}
          <details open>
            <summary>
              Original text · some timing unavailable
            </summary>{transcript.text || "No speech detected."}
          </details>
        {/if}
        {#if groups.length}
          <input
            type="search"
            placeholder="Find in transcript"
            aria-label="Find in transcript"
            bind:value={query}
          />
          <div
            class="passages"
            role="region"
            aria-label="Timed transcript"
            bind:this={pane}
            onwheel={() => (following = false)}
            ontouchmove={() => (following = false)}
          >
            {#each filtered as group (group)}
              <div class={{ passage: true, active: group === current }}>
                <button
                  class="stamp"
                  title={clock(group.start)}
                  onclick={() => play(group.start)}
                >
                  {duration(group.start)}
                </button>
                <div>
                  {#each group.items as w (w)}
                    <button
                      class={{ word: true, spoken: word === w }}
                      title={clock(w.start) + " – " + clock(w.end)}
                      onclick={() => play(w.start)}
                    >
                      {w.text}
                    </button>
                  {:else}{group.text}{/each}
                </div>
              </div>
            {:else}<p>No matching passages.</p>{/each}
          </div>
        {/if}
      </section>
    </div>
  {:else}<p>Loading transcript…</p>{/if}
</main>

<style>
  .video-nav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-left: auto;
    white-space: nowrap;
  }
  .video-nav span {
    font-variant-numeric: tabular-nums;
    font-size: 13px;
  }
  .video-nav button {
    padding: 8px 11px;
  }
  .autoplay[aria-checked="true"] {
    background: var(--accent);
    color: light-dark(white, #08281f);
    border-color: transparent;
  }
  header {
    padding-block: 14px;
  }
  header a {
    color: #95ead3;
    text-decoration: none;
  }
  .heading {
    margin-bottom: 20px;
  }
  h1 {
    overflow-wrap: anywhere;
    font-size: 23px;
  }
  .workspace {
    display: grid;
    grid-template-columns: minmax(0, 5fr) minmax(0, 6fr);
    gap: 22px;
    align-items: start;
  }
  .controls {
    margin: 12px 0 20px;
  }
  label {
    margin: 0;
    color: var(--muted);
    font-size: 13px;
  }
  label select {
    display: inline-block;
    width: auto;
    margin: 0 0 0 6px;
    padding: 7px;
  }
  output,
  .stamp {
    font-variant-numeric: tabular-nums;
  }
  output {
    font-size: 18px;
    font-weight: 600;
  }
  .downloads {
    padding-block: 16px;
    border-bottom: 1px solid var(--border);
  }
  summary {
    color: var(--ink);
    padding-block: 6px;
  }
  .transcript {
    display: flex;
    flex-direction: column;
    max-height: calc(100dvh - 180px);
    min-height: 320px;
    overflow: auto;
  }
  .passages {
    overflow: auto;
    min-height: 150px;
    margin-top: 16px;
    overscroll-behavior: contain;
  }
  .passage {
    display: grid;
    grid-template-columns: 76px minmax(0, 1fr);
    padding: 12px 8px;
    align-items: baseline;
    line-height: 1.85;
    border-radius: 8px;
    font-size: 16px;
  }
  .passage.active {
    background: var(--inset);
  }
  .word,
  .stamp {
    border: none;
    background: transparent;
    padding: 1px 3px;
    font: inherit;
    line-height: 1.65;
    max-width: 100%;
    overflow-wrap: anywhere;
    border-radius: 5px;
  }
  .stamp {
    color: var(--accent);
    font-size: 13px;
    font-weight: 600;
  }
  .word:hover,
  .stamp:hover {
    background: var(--border);
    color: var(--accent);
  }
  .word.spoken {
    background: var(--accent);
    color: light-dark(white, #08281f);
  }
  @media (max-width: 900px) {
    .workspace {
      grid-template-columns: 1fr;
      gap: 12px;
    }
    .transcript {
      max-height: 60dvh;
    }
    section {
      padding: 15px;
    }

    .passage {
      display: block;
    }
    header {
      padding-bottom: 10px;
    }
  }
</style>
