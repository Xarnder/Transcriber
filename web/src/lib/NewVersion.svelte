<script lang="ts">
  import {
    editor,
    presets,
    type Grid,
    type Plan,
    type Recording,
  } from "./editor";
  import { request } from "./api";
  let {
    grid,
    root,
    rows,
    done,
  }: {
    grid: Grid;
    root: string;
    rows: Recording[];
    done: (token: string) => void;
  } = $props();
  let dialog: HTMLDialogElement,
    label = $state("Summary"),
    instructions = $state(presets.Summary),
    source = $state("original"),
    format = $state("md"),
    folder = $state(""),
    trial = $state(false),
    exclude = $state(false),
    review = $state<Plan>(),
    error = $state(""),
    busy = $state(false);
  async function run(pick = false) {
    busy = true;
    error = "";
    try {
      if (pick) {
        folder = (await request("choose-folder")) || folder;
        return;
      }
      const data = {
        root,
        ids: rows.map((r) => r.id),
        label,
        instructions,
        source,
        format,
        folder,
        trial: trial && rows.length > 1,
      };
      if (!review) {
        exclude = false;
        review = await editor("plan", data);
        return;
      }
      const token = await editor("create", {
        ...data,
        stamp: review.stamp,
        exclude,
      });
      dialog.close();
      done(token);
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }
</script>

<button
  class="primary"
  disabled={!rows.length}
  onclick={() => {
    review = undefined;
    error = "";
    dialog.showModal();
  }}
>
  New version
</button>
<dialog
  bind:this={dialog}
  oncancel={(e) => {
    if (busy) e.preventDefault();
  }}
>
  <h2>{review ? "Review batch" : "New version"} · {rows.length} selected</h2>
  {#if !review}
    <div class="row">
      {#each Object.keys(presets) as name (name)}<button
          onclick={() => {
            label = name;
            instructions = presets[name];
          }}
        >
          {name}
        </button>{/each}
    </div>
    {#if grid.batches.length}<label>
        Reuse instructions<select
          onchange={(e) => {
            const b = grid.batches.find(
              (v) => v.token === e.currentTarget.value,
            );
            if (b) {
              label = b.label;
              instructions = b.instructions;
            }
          }}
        >
          <option value="">
            Choose a version
          </option>{#each grid.batches as b (b.token)}<option value={b.token}>
              V{b.version} · {b.label}
            </option>{/each}
        </select>
      </label>{/if}
    <label>Version name<input maxlength="80" bind:value={label} /></label>
    <div class="row">
      <label>
        Source<select aria-label="Source" bind:value={source}>
          <option value="original">Original transcript</option><option
            value="manual"
          >
            Manual edits
          </option>{#each grid.batches as b (b.token)}<option value={b.token}>
              V{b.version} · {b.label}
            </option>{/each}
        </select>
      </label>
      <label>
        Output<select bind:value={format}>
          <option value="md">Markdown (.md)</option><option value="txt">
            Plain text (.txt)
          </option>
        </select>
      </label>
    </div>
    <label>
      Editing instructions<textarea rows="6" bind:value={instructions}
      ></textarea>
    </label>
    <div class="row">
      <input
        aria-label="Output folder"
        readonly
        value={folder || grid.folder}
      /><button disabled={busy} onclick={() => run(true)}>
        Choose folder
      </button>{#if folder}<button onclick={() => (folder = "")}>
          Reset
        </button>{/if}
    </div>
    {#if rows.length > 1}<label class="row">
        <input type="checkbox" bind:checked={trial} />Try one first and hold the
        rest for review
      </label>{/if}
  {:else}
    <b>
      {label} · {review.count} eligible · {review.characters.toLocaleString()} characters
    </b>
    <p>
      From {grid.batches
        .filter((b) => b.token === source)
        .map((b) => "V" + b.version + " · " + b.label)[0] ?? source} to {review.folder}
      ({format})
    </p>
    <pre>{instructions}</pre>
    <ol>
      {#each rows as r (r.id)}<li>
          {r.rel}
          {review.missing.find((m) => m.id === r.id)?.reason ?? ""}
        </li>{/each}
    </ol>
    {#if review.missing.length}<label class="row">
        <input type="checkbox" bind:checked={exclude} />Exclude {review.missing
          .length} unavailable sources
      </label>{/if}
    <p>
      Creating this version saves input snapshots locally. Anyone with the batch
      reference and access to this MCP server can request eligible text. {trial &&
      review.count > 1
        ? "Only the first eligible recording will be released now."
        : ""} Codex may process text outside this PC under your account. Media stays
      local. Original transcripts and timings stay intact.
    </p>
  {/if}
  {#if error}<p class="alert">{error}</p>{/if}
  <div class="row">
    <button disabled={busy} onclick={() => dialog.close()}>
      Cancel
    </button>{#if review}<button
        disabled={busy}
        onclick={() => (review = undefined)}
      >
        Back
      </button>{/if}
    <button
      class="primary right"
      disabled={busy ||
        !instructions.trim() ||
        !label.trim() ||
        (!!review && (!review.count || (!!review.missing.length && !exclude)))}
      onclick={() => run()}
    >
      {review ? "Create version" : "Review batch"}
    </button>
  </div>
</dialog>

<style>
  dialog {
    width: min(94vw, 680px);
    overflow-wrap: anywhere;
  }
  label:not(.row) {
    display: grid;
    gap: 6px;
    flex: 1;
    margin: 12px 0;
    min-width: 0;
  }
  input[readonly] {
    flex: 1;
  }
  pre,
  ol {
    max-height: 23vh;
    overflow: auto;
    white-space: pre-wrap;
    font: inherit;
    background: var(--inset);
    padding: 14px 32px;
    border-radius: 8px;
  }
</style>
