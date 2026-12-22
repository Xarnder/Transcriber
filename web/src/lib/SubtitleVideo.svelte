<script lang="ts">
  import { onMount, type Snippet } from "svelte";
  import { captions, clampOffset, subtitleAt } from "./subtitles";
  import type { TimedText } from "./playback";

  let {
    children,
    enabled = $bindable(true),
    playbackNotice,
    navigation,
    groups,
    recording,
    position,
    failed,
  }: {
    children: Snippet;
    enabled: boolean;
    playbackNotice: string;
    navigation: Snippet;
    groups: (TimedText & { items: TimedText[] })[];
    recording: string;
    position: number;
    failed: boolean;
  } = $props();
  let stage = $state<HTMLDivElement>()!,
    highlight = $state(true),
    offset = $state(0);
  let fullscreen = $state(false),
    expanded = $state(false),
    idle = $state(false);
  let warning = $state(""),
    timer: ReturnType<typeof setTimeout>;
  const large = $derived(fullscreen || expanded);
  const key = $derived("transcriber.subtitleDelay." + recording);
  const cues = $derived(captions(groups));
  const hasWords = $derived(cues.some((cue) => cue.items.length > 0));
  const highlightKey = "transcriber.highlightSpokenWord";
  const active = $derived(subtitleAt(cues, position, offset));

  function toggleHighlight() {
    highlight = !highlight;
    try {
      localStorage.setItem(highlightKey, String(highlight));
    } catch {
      warning = "Highlight preference applies only to this session.";
    }
    reveal();
  }

  function adjust(ms: number) {
    offset = clampOffset(ms);
    try {
      localStorage.setItem(key, String(offset));
    } catch {
      warning = "Timing changes apply only to this session.";
    }
    reveal();
  }
  function reveal() {
    idle = false;
    clearTimeout(timer);
    if (large)
      timer = setTimeout(() => {
        idle = true;
      }, 3000);
  }
  function changed() {
    fullscreen = document.fullscreenElement === stage;
    if (fullscreen) stage.focus({ preventScroll: true });
    reveal();
  }
  $effect(() => {
    try {
      offset = clampOffset(Number(localStorage.getItem(key)));
    } catch {
      offset = 0;
    }
  });
  onMount(() => {
    try {
      highlight = localStorage.getItem(highlightKey) !== "false";
    } catch {
      /* Session only */
    }
    // Return pointer focus to the player so Space plays instead of pressing the last timing button again.
    function afterClick(event: MouseEvent) {
      if (
        event.detail > 0 &&
        event.target instanceof Element &&
        event.target.closest("button")
      )
        stage.focus({ preventScroll: true });
    }
    stage.addEventListener("click", afterClick);
    document.addEventListener("fullscreenchange", changed);
    return () => {
      stage?.removeEventListener("click", afterClick);
      document.removeEventListener("fullscreenchange", changed);
      clearTimeout(timer);
    };
  });
  async function toggleFullscreen() {
    warning = "";
    if (expanded) {
      expanded = false;
      return;
    }
    if (document.fullscreenElement === stage) {
      try {
        await document.exitFullscreen();
      } catch {
        warning = "Press Esc to leave fullscreen.";
      }
      return;
    }
    try {
      await stage.requestFullscreen();
    } catch {
      expanded = true;
      stage.focus({ preventScroll: true });
      warning = "Fullscreen unavailable. Using the browser window instead.";
    }
    reveal();
  }
  function keys(event: KeyboardEvent) {
    if (
      event.ctrlKey ||
      event.altKey ||
      event.metaKey ||
      event.defaultPrevented
    )
      return;
    if (expanded && event.key === "Escape") {
      warning = "";
      expanded = false;
      return;
    }
    if (
      event.target instanceof HTMLElement &&
      event.target.closest("input,select,textarea,[contenteditable]")
    )
      return;
    switch (event.code) {
      case "KeyF":
        if (!event.repeat) toggleFullscreen();
        break;
      case "KeyC":
        if (!event.repeat && cues.length) enabled = !enabled;
        break;
      case "KeyH":
        if (!event.repeat && enabled && hasWords) toggleHighlight();
        break;
      case "KeyP":
      case "KeyN":
        reveal();
        return;
      case "BracketLeft":
        if (enabled && cues.length) adjust(offset - 100);
        break;
      case "BracketRight":
        if (enabled && cues.length) adjust(offset + 100);
        break;
      default:
        return;
    }
    event.preventDefault();
    reveal();
  }
</script>

<svelte:window onkeydown={keys} />
<div
  class={{ stage: true, large, expanded, idle }}
  bind:this={stage}
  tabindex="-1"
  onpointermove={reveal}
  onpointerdown={reveal}
  onfocusin={reveal}
  role="region"
  aria-label="Video with synchronized subtitles"
>
  <div class="picture">
    {@render children()}
    {#if enabled && active.caption && !failed}
      <div class="subtitles" dir="auto">
        <span class="line">
          {#each active.caption.items as item, i (item)}{i &&
            !active.caption.compact
              ? " "
              : ""}<span
              class={{ speaking: highlight && item === active.word }}
            >
              {item.text}
            </span>{:else}{active.caption.text}{/each}
        </span>
      </div>
    {/if}
  </div>
  {#if large && playbackNotice}
    <div class="playback-notice" role="status">{playbackNotice}</div>
  {/if}
  <div class="subtitle-tools">
    {#if large}{@render navigation()}{/if}
    <div class="bar">
      <button
        class="toggle"
        aria-pressed={enabled && !!cues.length}
        disabled={!cues.length}
        title="Toggle subtitles (C)"
        onclick={() => (enabled = !enabled)}
      >
        Subtitles {enabled && cues.length ? "on" : "off"}
      </button>
      {#if enabled && hasWords}
        <button
          class="toggle"
          aria-pressed={highlight}
          aria-label="Highlight spoken word"
          title="Highlight spoken word (H)"
          onclick={toggleHighlight}
        >
          Highlight {highlight ? "on" : "off"}
        </button>
      {/if}
      <button
        class="screen"
        aria-label={large ? "Exit fullscreen" : "Fullscreen"}
        title="Toggle fullscreen (F)"
        onclick={toggleFullscreen}
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          aria-hidden="true"
        >
          <path
            d={large
              ? "M1 5H5V1 M11 1V5H15 M15 11H11V15 M5 15V11H1"
              : "M1 6V1H6 M10 1H15V6 M15 10V15H10 M6 15H1V10"}
          />
        </svg>
        {large ? "Exit fullscreen" : "Fullscreen"}
      </button>
    </div>
    {#if !cues.length}
      <small>No timed subtitles available for this recording.</small>
    {:else if enabled}
      <div class="sync" role="group" aria-label="Subtitle timing">
        <button
          title="Show subtitles 0.1 s earlier ([)"
          onclick={() => adjust(offset - 100)}
          disabled={offset <= -600000}
        >
          − Earlier
        </button>
        <label
          title="Subtitle offset in seconds. Positive values show subtitles later."
        >
          <input
            aria-label="Subtitle offset in seconds"
            type="number"
            min="-600"
            max="600"
            step="0.01"
            value={offset / 1000}
            onchange={(e) => {
              adjust(e.currentTarget.valueAsNumber * 1000);
              e.currentTarget.value = String(offset / 1000);
            }}
            onkeydown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
            }}
          /> s
        </label>
        <button
          title="Show subtitles 0.1 s later (])"
          onclick={() => adjust(offset + 100)}
          disabled={offset >= 600000}
        >
          Later +
        </button>
        <button disabled={!offset} onclick={() => adjust(0)}>Reset</button>
      </div>
    {/if}
    {#if warning}<small>{warning}</small>{/if}
    {#if large && failed}<small>
        Video unavailable. Exit fullscreen and try creating a playback proxy.
      </small>{/if}
  </div>
</div>

<style>
  .playback-notice {
    position: absolute;
    inset: 40% auto auto 50%;
    transform: translateX(-50%);
    max-width: 90%;
    border-radius: 10px;
    padding: 12px 18px;
    background: #101b25eb;
    color: white;
    pointer-events: none;
  }
  .stage {
    position: relative;
    min-width: 0;
  }
  .stage:focus {
    outline: none;
  }
  .picture :global(video::-webkit-media-controls-fullscreen-button) {
    display: none;
  }
  .picture {
    position: relative;
    container-type: inline-size;
    display: grid;
    place-items: center;
    background: black;
    border-radius: 10px;
    overflow: hidden;
  }
  .picture :global(video) {
    display: block;
    width: 100%;
    max-height: 42vh;
    object-fit: contain;
  }
  .subtitles {
    position: absolute;
    bottom: min(40%, 68px);
    width: 94%;
    text-align: center;
    pointer-events: none;
    color: white;
    font-size: clamp(14px, 3.85cqw, 24px);
    font-weight: 600;
    line-height: 1.5;
    overflow-wrap: anywhere;
    text-wrap: balance;
    text-shadow: 0 1px 2px black;
  }
  .line {
    box-decoration-break: clone;
    -webkit-box-decoration-break: clone;
    background: #000d;
    padding: 0.12em 0.36em;
    border-radius: 0.24em;
  }
  /* Paint beyond the glyphs without adding padding that would reflow the line. */
  .line .speaking {
    color: #11150c;
    background-color: #ffdf38;
    box-shadow: 0 0 0 0.08em #ffdf38;
    border-radius: 0.1em;
    text-shadow: none;
    box-decoration-break: clone;
    -webkit-box-decoration-break: clone;
  }
  @media (forced-colors: active) {
    .line .speaking {
      background-color: Highlight;
      color: HighlightText;
      outline: 2px solid Highlight;
      text-decoration: underline;
    }
  }
  .bar,
  .sync,
  .screen,
  .sync label {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .subtitle-tools {
    display: grid;
    gap: 8px;
    margin-top: 10px;
  }
  .bar,
  .sync {
    flex-wrap: wrap;
  }
  .screen {
    margin-left: auto;
  }
  .subtitle-tools button,
  .subtitle-tools input {
    padding: 7px 10px;
    font-size: 13px;
  }
  .toggle[aria-pressed="true"] {
    color: var(--accent);
    border-color: var(--accent);
  }
  .sync label {
    margin: 0;
    font-size: 13px;
  }
  .sync input {
    width: 85px;
    margin: 0;
    font-variant-numeric: tabular-nums;
  }
  .large {
    width: 100%;
    height: 100%;
    background: black;
    color-scheme: dark;
    color: white;
    --accent: #78e1ca;
    --panel: #17232e;
    --muted: #cedfe8;
  }
  .expanded {
    position: fixed;
    inset: 0;
    z-index: 1000;
  }
  :global(body:has(.expanded)) {
    overflow: hidden;
  }
  .large .picture {
    width: 100%;
    height: 100%;
    border-radius: 0;
  }
  .large .picture :global(video) {
    position: absolute;
    inset: 0;
    height: 100%;
    max-height: none;
  }
  .large .subtitles {
    bottom: max(11%, 70px);
    width: 86%;
    font-size: clamp(18px, min(3.1vw, 5.5vh), 72px);
  }
  .large .subtitle-tools {
    position: absolute;
    top: 14px;
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    width: max-content;
    max-width: 96%;
    background: #0c1722ed;
    padding: 10px;
    margin: 0;
    border-radius: 13px;
    transition: opacity 0.18s;
  }
  .large.idle
    .subtitle-tools:not(:hover):not(:has(:focus-visible)):not(
      :has(input:focus)
    ) {
    opacity: 0;
    pointer-events: none;
  }
  @media (max-width: 900px) {
    .picture :global(video) {
      max-height: 30vh;
    }
  }
  @media (max-width: 480px) {
    .subtitle-tools button,
    .subtitle-tools input {
      padding: 7px 5px;
      font-size: 12px;
    }
    .sync input {
      width: 67px;
    }
  }
</style>
