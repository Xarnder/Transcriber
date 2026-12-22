<script lang="ts">
  import { onMount } from "svelte";
  import Theme from "../../lib/Theme.svelte";
  import { request } from "../../lib/api";
  import { duration } from "../../lib/display";
  import {
    activeAt,
    groupWords,
    cue,
    type TimedText,
  } from "../../lib/playback";

  type Review = {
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
    const params = new URLSearchParams(location.search);
    fromHistory = params.get("from") === "history";
    id = Number(params.get("id"));
    if (!Number.isSafeInteger(id) || id <= 0) {
      error = "Choose a completed recording from Transcriptions.";
      return;
    }
    request("review", { id })
      .then((result: Review) => {
        draft = result.edited ?? result.doc.transcription.text;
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
  async function play(start?: number) {
    message = "";
    try {
      if (start !== undefined) player.currentTime = cue(start, lead);
      await player.play();
    } catch (e) {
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
        e.target.closest("input,textarea,select,video,audio,summary"))
    )
      return;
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
      if (kind === "edit") message = "Edit saved locally";
    } catch (e) {
      message = String(e);
    } finally {
      preparing = false;
    }
  }
</script>

<svelte:head>
  <title>{source?.filename ?? "Playback"} · Transcriber</title>
</svelte:head>
<svelte:window onkeydown={shortcuts} />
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
    </div>
    <div class="workspace">
      <section class="deck">
        {#if audio}
          <audio
            controls
            preload="metadata"
            bind:this={player}
            src={media}
            bind:currentTime={position}
            onerror={() => (failed = true)}
          ></audio>
        {:else}
          <!-- svelte-ignore a11y_media_has_caption -->
          <video
            controls
            playsinline
            preload="metadata"
            bind:this={player}
            src={media}
            bind:currentTime={position}
            onerror={() => (failed = true)}
          ></video>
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
        <details>
          <summary>Edit a copy</summary>
          <textarea aria-label="Edited transcript" bind:value={draft}
          ></textarea>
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
  video {
    background: #060b10;
    border-radius: 10px;
    width: 100%;
    max-height: 42vh;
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
    video {
      max-height: 30dvh;
    }
    .passage {
      display: block;
    }
    header {
      padding-bottom: 10px;
    }
  }
</style>
