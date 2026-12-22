<script lang="ts">
  import { onMount, untrack } from "svelte";
  import {
    editor,
    counts,
    labelFor,
    promptFor,
    type Grid,
    type Recording,
    type Preview,
  } from "./editor";
  import EditorSetup from "./EditorSetup.svelte";
  import NewVersion from "./NewVersion.svelte";
  import { request } from "./api";
  let { library, initial }: { library: Recording[]; initial: string } =
    $props();
  let completed = $derived(library.filter((j) => j.status === "completed")),
    roots = $derived([...new Set(completed.map((j) => j.root))]),
    choice = $state(""),
    root = $derived(
      choice || (roots.includes(initial) ? initial : roots[0] || ""),
    );
  let grid = $state<Grid>(),
    selected = $state<number[]>([]),
    active = $state(""),
    query = $state(""),
    filter = $state(""),
    message = $state(""),
    error = $state(""),
    live = $state(false);
  let rows = $derived(completed.filter((j) => j.root === root)),
    picked = $derived(rows.filter((j) => selected.includes(j.id))),
    batch = $derived(
      grid?.batches.find((b) => b.token === active) ?? grid?.batches.at(-1),
    ),
    totals = $derived(batch ? counts(batch) : undefined);
  let visible = $derived(
    rows.filter(
      (j) =>
        j.rel.toLowerCase().includes(query.toLowerCase()) &&
        (!filter || batch?.cells[j.id]?.state === filter),
    ),
  );
  let dialog: HTMLDialogElement,
    preview = $state<Preview>(),
    issue = $state(""),
    version = $state(""),
    id = $state(0),
    title = $state(""),
    sequence = 0;
  async function refresh() {
    const n = ++sequence;
    try {
      const result = await editor("grid", { root });
      if (n === sequence) {
        grid = result;
        error = "";
      }
    } catch (e) {
      if (n === sequence) error = String(e);
    }
  }
  $effect(() => {
    const folder = root;
    untrack(() => {
      choice = folder;
      grid = undefined;
      selected = [];
      active = query = filter = message = "";
      refresh();
    });
  });
  onMount(() => {
    const stream = new EventSource("/editor/events");
    stream.onmessage = () => {
      live = true;
      refresh();
    };
    stream.onerror = () => (live = false);
    const timer = setInterval(refresh, 30000);
    return () => {
      stream.close();
      clearInterval(timer);
    };
  });
  function sourceName(source: string) {
    const parent = grid?.batches.find((b) => b.token === source);
    return parent ? "V" + parent.version + " · " + parent.label : source;
  }
  function activate(token: string) {
    active = token;
    filter = message = "";
  }
  async function action(operation: string, job?: number, target?: string) {
    if (!batch) return;
    const token = target ?? batch.token;
    if (
      ["cancel", "reclaim", "extend"].includes(operation) &&
      !confirm(
        (
          {
            cancel: "Cancel all unfinished rows? Saved files will remain.",
            reclaim:
              "Release all current claims? Unfinished drafts will be discarded.",
            extend: "Authorize all remaining trial rows for Codex?",
          } as Record<string, string>
        )[operation],
      )
    )
      return;
    const label =
      operation === "rename" ? prompt("Version name", batch.label) : undefined;
    if (label === null) return;
    try {
      await editor(
        ["folder", "rename"].includes(operation) ? operation : "control",
        { batch: token, operation, label, job },
      );
      activate(token);
      await refresh();
    } catch (e) {
      error = String(e);
    }
  }
  async function view(j: Recording, token = "", source = "original") {
    try {
      const result = token
        ? await editor("preview", { batch: token, id: j.id })
        : await editor("source", { root, id: j.id, source });
      preview = result;
      version = token;
      id = j.id;
      title = j.rel;
      issue = "";
      dialog.showModal();
    } catch (e) {
      error = String(e);
    }
  }
  async function file(operation: string) {
    try {
      if (version) await editor(operation, { batch: version, id });
      else await request("open-txt", { id });
      if (operation === "restore") {
        issue = "Restored";
        await refresh();
      }
    } catch (e) {
      issue = String(e);
    }
  }
  function download(p: Preview) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([p.text], { type: "text/plain;charset=utf-8" }),
    );
    a.download = p.filename || title + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  async function copy(value: string, inside = false) {
    let result = "";
    try {
      await navigator.clipboard.writeText(value);
      result = inside
        ? "Copied"
        : "Copied. Paste in a new Codex chat and approve the editor tools.";
    } catch {
      result = "Clipboard unavailable. Select and copy the text manually.";
    }
    if (inside) issue = result;
    else message = result;
  }
</script>

<div class="row">
  <h1>Transcribe AI Editor</h1>
  <small class="right">
    {live ? "● Live updates" : "Reconnecting…"}
  </small><EditorSetup />
</div>
<p>
  Choose completed transcripts and give Codex one task for the whole selection.
  Each version adds a column and saves separate files.
</p>
{#if error}<p class="alert" role="alert">{error}</p>{/if}
<div class="row path">
  <select
    aria-label="Recording folder"
    value={root}
    onchange={(e) => (choice = e.currentTarget.value)}
  >
    {#each roots as folder (folder)}<option value={folder}>
        {folder}
      </option>{/each}
  </select>
  <button onclick={refresh}>Refresh</button>
  {#if grid}{#key root}<NewVersion
        {grid}
        {root}
        rows={picked}
        done={(token) => {
          activate(token);
          refresh();
        }}
      />{/key}{/if}
</div>
{#if batch && totals}
  <section>
    <div class="row">
      <select
        aria-label="Active version"
        value={batch.token}
        onchange={(e) => activate(e.currentTarget.value)}
      >
        {#each grid?.batches ?? [] as v (v.token)}<option value={v.token}>
            V{v.version} · {v.label}
          </option>{/each}
      </select><small>
        {batch.mode === "active" &&
        !totals.waiting &&
        !totals.processing &&
        !totals.publishing
          ? "Finished"
          : batch.mode} · {totals.saved} of {Object.keys(batch.cells).length} saved
        · {totals.waiting} waiting · {totals.processing} processing · {totals.failed}
        failed · {totals.held} held · {totals.cancelled} cancelled · {totals.missing}
        missing
      </small>
      <small>
        Last activity · {new Date(
          Object.values(batch.cells).reduce(
            (t, c) => Math.max(t, c.updated),
            batch.created,
          ) * 1000,
        ).toLocaleString()}
        {Object.values(batch.cells)
          .filter((c) => c.state === "processing")
          .map((c) => c.rel)
          .join(", ")}
      </small>
      {#if batch.mode !== "cancelled"}
        {#if batch.mode === "paused"}<button onclick={() => action("resume")}>
            Resume
          </button>
        {:else if totals.waiting || totals.processing}<button
            class="primary right"
            onclick={() => copy(promptFor(batch!))}
          >
            {Object.values(batch.cells).some((c) => c.attempts)
              ? "Copy resume instructions"
              : "Copy instructions for Codex"}
          </button><button onclick={() => action("pause")}>Pause</button>{/if}
        {#if totals.held && totals.saved}<button
            onclick={() => action("extend")}
          >
            Process remaining
          </button>{/if}
        {#if totals.failed}<button onclick={() => action("retry")}>
            Retry failed
          </button>{/if}
        {#if totals.processing}<button onclick={() => action("reclaim")}>
            Release stalled claims
          </button>{/if}
        {#if totals.waiting + totals.processing + totals.failed + totals.held}<button
            onclick={() => action("cancel")}
          >
            Cancel batch
          </button>{/if}
      {/if}
    </div>
    {#if message}<p role="status">
        {message}
      </p>{:else if totals.waiting && batch.mode !== "paused"}<p>
        Paste the instructions into Codex to start or continue. Keep this page
        open to see results arrive.
      </p>{/if}
    <details>
      <summary>
        Instructions and files · {batch.format.toUpperCase()} · {new Date(
          batch.created * 1000,
        ).toLocaleString()}
      </summary>
      <p>
        Source · {sourceName(batch.source)}
      </p>
      <textarea
        readonly
        aria-label="Codex prompt"
        rows="8"
        value={promptFor(batch)}></textarea>
      <p>{batch.folder}</p>
      <div class="row">
        <button onclick={() => action("rename")}>Rename column</button><button
          onclick={() => action("folder")}
        >
          Open folder
        </button>
      </div>
    </details>
  </section>
{/if}
<section class="library">
  <div class="row tools">
    <input
      type="search"
      placeholder="Find a recording"
      aria-label="Find a recording"
      bind:value={query}
    />
    {#if totals}<select aria-label="Version status" bind:value={filter}>
        <option value="">
          All statuses
        </option>{#each Object.keys(totals) as state (state)}<option
            value={state}
          >
            {state === "saved" ? "Saved" : labelFor(state)} ({totals[state]})
          </option>{/each}
      </select>{/if}
    <small>
      {picked.length} selected · {picked.filter((j) => !visible.includes(j))
        .length} hidden
    </small>
    <button
      class="right"
      onclick={() =>
        (selected = [...new Set([...selected, ...visible.map((j) => j.id)])])}
    >
      Select visible
    </button>
    <button onclick={() => (selected = rows.map((j) => j.id))}>
      Select all
    </button><button onclick={() => (selected = [])}>Clear</button>
  </div>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>Recording · {visible.length}</th><th>
            Original
          </th>{#each grid?.batches ?? [] as b (b.token)}<th
              class={{ current: batch?.token === b.token }}
            >
              <button onclick={() => activate(b.token)}>
                V{b.version} · {b.label} ({counts(b).saved}/{Object.keys(
                  b.cells,
                ).length})<br /><small>From {sourceName(b.source)}</small>
              </button>
            </th>{/each}
        </tr>
      </thead>
      <tbody>
        {#each visible as j (j.id)}
          <tr>
            <td>
              <label>
                <input
                  type="checkbox"
                  value={j.id}
                  bind:group={selected}
                />{j.rel}
              </label>
            </td>
            <td>
              <button onclick={() => view(j)}>Preview</button>
              <button class="link" onclick={() => view(j, "", "manual")}>
                Manual edit
              </button>
            </td>
            {#each grid?.batches ?? [] as b (b.token)}
              {#each [b.cells[j.id]] as cell (cell?.job)}
                <td class={{ current: batch?.token === b.token }}>
                  {#if cell}<button
                      class={{ success: cell.state === "saved" }}
                      title={cell.target}
                      onclick={() => {
                        activate(b.token);
                        if (["saved", "missing"].includes(cell.state))
                          view(j, b.token);
                      }}
                    >
                      {labelFor(cell.state)}
                    </button>{#if cell.state === "failed"}<button
                        onclick={() => action("retry", j.id, b.token)}
                      >
                        Retry row
                      </button>{/if}{#if cell.error}<p class="alert">
                        {cell.error}
                      </p>{/if}
                  {:else}—{/if}
                </td>{/each}
            {/each}
          </tr>
        {:else}<tr>
            <td colspan="2" class="empty">
              {rows.length
                ? "No matching recordings"
                : "Complete a transcription to start editing."}
            </td>
          </tr>{/each}
      </tbody>
    </table>
  </div>
</section>
<dialog bind:this={dialog}>
  {#if preview}
    <div class="row">
      <h2>{preview.filename || title}</h2>
      <button class="right" onclick={() => dialog.close()}>Close</button>
    </div>
    <div class="compare">
      {#if preview.original}<div>
          <strong>Input · {preview.revision}</strong>
          <pre>{preview.original}</pre>
        </div>{/if}
      <div>
        <strong>{version ? "Edited result" : preview.revision}</strong>
        <pre>{preview.text}</pre>
      </div>
    </div>
    <div class="row">
      <button onclick={() => copy(preview!.text, true)}>
        Copy text
      </button><button onclick={() => download(preview!)}>Download</button>
      {#if grid?.batches.find((b) => b.token === version)?.cells[id]?.state === "missing"}<button
          onclick={() => file("restore")}
        >
          Restore missing file
        </button>
      {:else if version || (preview.revision.startsWith("Original") && rows.find((j) => j.id === id)?.has_txt)}<button
          onclick={() => file("open")}
        >
          Open file
        </button>{/if}{issue}
    </div>
  {/if}
</dialog>

<style>
  section {
    margin-bottom: 18px;
    overflow-wrap: anywhere;
  }
  .path select {
    flex: 1;
  }
  select {
    max-width: 100%;
  }
  @media (max-width: 720px) {
    th:first-child,
    td:first-child {
      position: static !important;
    }
    th:not(:first-child):not(:nth-child(2)):not(.current),
    td:not(:first-child):not(:nth-child(2)):not(.current) {
      display: none;
    }
  }
  .current {
    background: var(--inset);
    color: var(--accent);
  }
  @media (min-width: 900px) {
    th:first-child,
    td:first-child {
      width: 265px;
      min-width: 265px !important;
      max-width: 265px !important;
    }
    th:nth-child(2),
    td:nth-child(2) {
      position: sticky;
      left: 265px;
      background: var(--panel);
      z-index: 1;
    }
  }
  thead {
    z-index: 2;
  }
  th:first-child,
  td:first-child {
    position: sticky;
    left: 0;
    background: var(--panel);
    min-width: 210px;
    max-width: 340px;
    z-index: 1;
  }
  td {
    min-width: 184px;
    white-space: normal;
  }
  label {
    display: flex;
    gap: 10px;
    margin: 0;
    align-items: center;
    cursor: pointer;
  }
  dialog {
    width: min(95vw, 1120px);
  }
  .compare {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(330px, 100%), 1fr));
    gap: 16px;
  }
  pre {
    max-height: 56vh;
    overflow: auto;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font: inherit;
    line-height: 1.7;
    background: var(--inset);
    padding: 16px;
    border-radius: 8px;
  }
</style>
