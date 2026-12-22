<script lang="ts">
  import { tick } from "svelte";
  import { request } from "./api";
  import { name } from "./display";
  import { moveVideo, playbackOrder, type PlaylistEntry } from "./playback";

  let {
    videos,
    onSaved,
  }: { videos: PlaylistEntry[]; onSaved: (ids: number[]) => void } = $props();
  let dialog: HTMLDialogElement;
  let items = $state.raw<PlaylistEntry[]>([]);
  let dragging = $state(-1),
    target = $state(-1),
    saving = $state(false),
    error = $state("");
  function open() {
    items = [...videos].sort(playbackOrder);
    error = "";
    dialog.showModal();
  }
  function clearDrag() {
    dragging = target = -1;
  }
  function move(from: number, to: number) {
    items = moveVideo(items, from, to);
    clearDrag();
  }
  async function nudge(from: number, to: number) {
    move(from, to);
    await tick();
    dialog.querySelectorAll<HTMLButtonElement>(".handle")[to]?.focus();
  }
  async function save() {
    saving = true;
    error = "";
    const ids = items.map((v) => v.id);
    try {
      await request("reorder", { ids });
      onSaved(ids);
      dialog.close();
    } catch (e) {
      error = String(e);
    } finally {
      saving = false;
    }
  }
</script>

<button
  onclick={open}
  disabled={videos.length < 2}
  title="Arrange playback for videos in this folder"
>
  Reorder videos
</button>
<dialog
  bind:this={dialog}
  aria-labelledby="order-title"
  oncancel={(e) => {
    if (saving) e.preventDefault();
  }}
  onclose={clearDrag}
>
  <h2 id="order-title">Reorder videos</h2>
  <p>
    Drag a row or use the arrows to set this folder’s playback order. Playback
    skips unfinished videos. The transcription queue stays unchanged.
  </p>
  <ol>
    {#each items as video, i (video.id)}
      <li
        class={{
          dragging: i === dragging,
          above: i === target && dragging > i,
          below: i === target && dragging < i,
        }}
        draggable={!saving}
        ondragstart={(e) => {
          dragging = i;
          if (e.dataTransfer) {
            e.dataTransfer.effectAllowed = "move";
            e.dataTransfer.setData("text/plain", String(video.id));
          }
        }}
        ondragover={(e) => {
          if (dragging >= 0) {
            e.preventDefault();
            target = i;
            if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
          }
        }}
        ondrop={(e) => {
          e.preventDefault();
          move(dragging, i);
        }}
        ondragend={clearDrag}
      >
        <button
          class="handle"
          title="Drag or press ↑ / ↓ to move"
          aria-label={"Move " + video.rel}
          disabled={saving}
          onkeydown={(e) => {
            if (e.key === "ArrowUp" || e.key === "ArrowDown") {
              e.preventDefault();
              nudge(i, i + (e.key === "ArrowUp" ? -1 : 1));
            }
          }}
        >
          ⠿
        </button>
        <span class="number">{i + 1}</span>
        <div class="file">
          <strong>{name(video.rel)}</strong>
          <small>
            {video.rel.slice(0, -name(video.rel).length)}
            {video.status}
          </small>
        </div>
        <button
          disabled={saving || i === 0}
          aria-label={"Move up " + video.rel}
          onclick={() => nudge(i, i - 1)}
        >
          ↑
        </button>
        <button
          disabled={saving || i === items.length - 1}
          aria-label={"Move down " + video.rel}
          onclick={() => nudge(i, i + 1)}
        >
          ↓
        </button>
      </li>
    {/each}
  </ol>
  {#if error}<p role="alert" class="alert">{error}</p>{/if}
  <div class="row">
    <button
      disabled={saving}
      onclick={() =>
        (items = [...items].sort((a, b) =>
          playbackOrder({ ...a, position: null }, { ...b, position: null }),
        ))}
    >
      Sort by name
    </button>
    <button disabled={saving} class="right" onclick={() => dialog.close()}>
      Cancel
    </button>
    <button disabled={saving} class="primary" onclick={save}>Save order</button>
  </div>
</dialog>

<style>
  dialog {
    width: min(700px, 96vw);
  }
  ol {
    padding: 0;
    margin: 18px 0;
    overflow: auto;
    max-height: 52vh;
    overscroll-behavior: contain;
  }
  li {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 5px;
    border-block: 2px solid transparent;
    cursor: grab;
    user-select: none;
  }
  li:nth-child(odd) {
    background: var(--inset);
  }
  li.dragging {
    opacity: 0.45;
  }
  li.above {
    border-top-color: var(--accent);
  }
  li.below {
    border-bottom-color: var(--accent);
  }
  .file {
    flex: 1;
    overflow-wrap: anywhere;
    min-width: 0;
  }
  small {
    display: block;
  }
  li button {
    padding: 6px 10px;
  }
  .handle {
    cursor: grab;
    background: transparent;
    border: 0;
    color: var(--muted);
    font-size: 20px;
    padding: 4px;
  }
  .number {
    color: var(--accent);
    min-width: 2em;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
</style>
