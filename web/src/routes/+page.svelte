<script lang="ts">
  import { onMount } from "svelte";
  import Editor from "../lib/Editor.svelte";
  import EditorSetup from "../lib/EditorSetup.svelte";
  import Guide from "../lib/Guide.svelte";
  import ReorderVideos from "../lib/ReorderVideos.svelte";
  import { playbackOrder } from "../lib/playback";
  let files = $state<string[]>([]);
  import Theme from "../lib/Theme.svelte";
  import { goto } from "$app/navigation";
  import { request } from "../lib/api";
  function playback(id: number) {
    goto("/playback/?id=" + id + (page === "History" ? "&from=history" : ""));
  }
  import { duration, name } from "../lib/display";
  type Job = {
    id: number;
    root: string;
    rel: string;
    size: number;
    duration: number;
    elapsed: number;
    status: string;
    error: string;
    progress: number;
    updated: number;
    present: number;
    has_txt: number;
    position: number | null;
  };
  type Settings = {
    language: string;
    mode: string;
    nano: boolean;
    gpu: number;
    batch: number;
    precision: string;
    cache: string;
    temp: string;
    output: string;
    formats: string[];
    skip: boolean;
    words: boolean;
    retry: boolean;
    alongside: boolean;
  };
  let page = $state("Transcriptions"),
    root = $state(""),
    path = $state(""),
    recent = $state<string[]>([]),
    jobs = $state<Record<number, Job>>({}),
    selected = $state<number[]>([]),
    paused = $state(false),
    search = $state(""),
    filter = $state(""),
    sort = $state<keyof Job>("position"),
    dir = $state(1),
    notice = $state(""),
    busy = $state(""),
    hardware = $state<Record<string, string>>({}),
    settings = $state<Settings>(),
    folders = $state<string[]>([]),
    folder = $state(""),
    browser = $state<HTMLDialogElement>()!,
    online = $state(false);
  let all = $derived(
    Object.values(jobs).filter((j) =>
      page === "History"
        ? j.updated > 0
        : j.present &&
          (j.root === root ||
            j.root.replace(/\\$/, "") + "\\" + j.rel === root),
    ),
  );
  const videos = $derived(all.filter((j) => !/\.(mp3|wav)$/i.test(j.rel)));
  function showOrder(ids: number[]) {
    ids.forEach((id, i) => (jobs[id].position = i));
    sort = "position";
    dir = 1;
  }
  let list = $derived(
    all
      .filter(
        (j) =>
          j.rel.toLowerCase().includes(search.toLowerCase()) &&
          (!filter || j.status === filter),
      )
      .sort(
        (a, b) =>
          dir *
          (sort === "position"
            ? playbackOrder(a, b)
            : typeof a[sort] === "number"
              ? Number(a[sort]) - Number(b[sort])
              : sort === "rel"
                ? name(a.rel).localeCompare(name(b.rel), undefined, {
                    numeric: true,
                  })
                : sort === "root"
                  ? (
                      a.root + a.rel.slice(0, -name(a.rel).length)
                    ).localeCompare(
                      b.root + b.rel.slice(0, -name(b.rel).length),
                    )
                  : a.status.localeCompare(b.status)),
      ),
  );
  let active = $derived(
    Object.values(jobs).find((j) =>
      ["transcribing", "extracting", "saving"].includes(j.status),
    ),
  );
  let tracking = $derived(
    all.filter((j) =>
      ["pending", "extracting", "transcribing", "saving", "completed"].includes(
        j.status,
      ),
    ),
  );
  let total = $derived(tracking.reduce((a, j) => a + j.duration, 0)),
    done = $derived(tracking.reduce((a, j) => a + j.duration * j.progress, 0)),
    elapsed = $derived(tracking.reduce((a, j) => a + j.elapsed, 0)),
    speed = $derived(done / elapsed || 0);
  const columns: [keyof Job, string][] = [
    ["rel", "File"],
    ["root", "Directory"],
    ["duration", "Duration"],
    ["size", "Size"],
    ["status", "Status"],
    ["progress", "Progress"],
    ["elapsed", "Time"],
  ];
  const count = (s: string) => all.filter((j) => j.status === s).length;
  async function api(action: string, data: unknown = {}) {
    notice = "";
    try {
      return await request(action, data);
    } catch (error) {
      notice = String(error);
      throw error;
    }
  }
  onMount(() => {
    if (new URLSearchParams(location.search).get("tab") === "history")
      page = "History";
    else if (new URLSearchParams(location.search).get("tab") === "editor")
      page = "Transcribe AI Editor";
    api("settings").then((v) => (settings = v));
    const stream = new EventSource("/events");
    stream.onerror = () => (online = false);
    stream.onmessage = (e) => {
      online = true;
      const v = JSON.parse(e.data);
      for (const j of v.jobs) jobs[j.id] = j;
      paused = v.paused;
      hardware = v.hardware;
      recent = v.recent;
      if (!root && recent.length) root = path = recent[0];
    };
    return () => stream.close();
  });
  async function scan() {
    busy = "Scanning files…";
    try {
      root = path = await api("scan", {
        path: path.trim().replace(/^"|"$/g, ""),
      });
      selected = [];
      filter = search = "";
      sort = "position";
      dir = 1;
    } finally {
      busy = "";
    }
  }
  let picking = $state(false);
  async function chooseFolder(output = false) {
    picking = true;
    try {
      const folder = await api("choose-folder");
      if (!folder) return;
      if (output && settings) settings.output = folder;
      else if (!output) {
        path = folder;
        await scan();
      }
    } catch (error) {
      notice = String(error);
    } finally {
      picking = false;
    }
  }
  async function openTxt(id: number) {
    try {
      await api("open-txt", { id });
    } catch (error) {
      notice = String(error);
    }
  }
  async function browse(p: string) {
    const entries = await api("browse", { path: p });
    folders = p ? entries.folders : entries;
    files = p ? entries.files : [];
    folder = p;
    browser.showModal();
  }
  async function queue(ids: number[], force = false) {
    await api("queue", { ids, force });
    selected = [];
  }
</script>

<svelte:head><title>Transcriber · Local studio</title></svelte:head>

<header>
  <div class="brand"><span>▮╽▮</span> Transcriber</div>
  <nav>
    {#each ["Transcriptions", "Transcribe AI Editor", "History", "Settings", "Help & Guide"] as item (item)}<button
        aria-current={page === item ? "page" : undefined}
        class={{ chosen: page === item }}
        onclick={() => {
          page = item;
          filter = search = "";
          selected = [];
          notice = "";
        }}
      >
        {item}
      </button>{/each}
  </nav>
  <div class="row right">
    <small>{online ? "●  Local session" : "Connecting…"}</small>
    <Theme />
  </div>
</header>
<main>
  {#if notice}<p class="alert">{notice}</p>{/if}
  {#if page === "Transcribe AI Editor"}<Editor
      library={Object.values(jobs)}
      initial={root}
    />{:else if page === "Help & Guide"}
    <Guide />
  {:else if page === "Settings" && settings}
    <div class="row">
      <h1>Settings</h1>
      <EditorSetup />
    </div>
    <form
      onsubmit={async (e) => {
        e.preventDefault();
        await api("settings", settings);
        notice = "Saved for new jobs.";
      }}
    >
      <section>
        <h2>Transcription</h2>
        <label>
          Model<select bind:value={settings.nano}>
            <option value={false}>Cohere Transcribe 2 · 2B</option><option
              value={true}
            >
              Nano · 450M
            </option>
          </select>
        </label>
        <label>
          Language<select bind:value={settings.language}>
            {#each "auto en ar de el es fr it ja ko nl pl pt vi zh".split(" ") as l (l)}<option>
                {l}
              </option>{/each}
          </select>
        </label>
        <label>
          Mode<select bind:value={settings.mode}>
            <option>verbatim</option><option>clean</option>
          </select>
        </label>
        <label>
          Precision<select bind:value={settings.precision}>
            <option>bf16</option><option>fp16</option><option>fp32</option>
          </select>
        </label>
        <label>
          CUDA device<input
            required
            type="number"
            min="0"
            bind:value={settings.gpu}
          />
        </label>
        <label>
          Batch size · 0 for auto<input
            required
            type="number"
            min="0"
            max="128"
            bind:value={settings.batch}
          />
        </label>
        <label>
          <input type="checkbox" bind:checked={settings.retry} /> Retry errors once
        </label>
        <label>
          <input type="checkbox" bind:checked={settings.skip} /> Skip completed files
        </label>
      </section>
      <section>
        <h2>Files</h2>
        <div>
          JSON {#each ["txt", "srt", "vtt"] as ext (ext)}<label class="inline">
              <input
                type="checkbox"
                value={ext}
                bind:group={settings.formats}
              />{ext.toUpperCase()}
            </label>{/each}
        </div>
        <label>
          <input type="checkbox" bind:checked={settings.words} /> Include words in
          JSON
        </label>
        <label>
          <input type="checkbox" bind:checked={settings.alongside} /> Save alongside
          files
        </label>
        <label>
          Output directory<input
            disabled={settings.alongside}
            placeholder="Transcripts inside selected folder"
            bind:value={settings.output}
          />
        </label>
        <button
          type="button"
          disabled={settings.alongside || picking}
          onclick={() => chooseFolder(true)}
        >
          Choose output folder…
        </button>
        <label>Model cache<input required bind:value={settings.cache} /></label>
        <label>
          Temporary audio<input required bind:value={settings.temp} />
        </label>
        <button class="primary">Save settings</button>
      </section>
    </form>
  {:else}
    <div class="row">
      <h1>{page}</h1>
      <button class="right" onclick={() => api("pause", { paused: !paused })}>
        {paused ? "Resume queue" : "Pause queue"}
      </button>
      <button
        class="primary"
        disabled={!all.length}
        onclick={() =>
          queue(
            selected.length ? selected : all.map((j) => j.id),
            !!selected.length,
          )}
      >
        {selected.length
          ? "Transcribe selected (" + selected.length + ")"
          : "Transcribe all"}
      </button>
    </div>
    {#if page === "Transcriptions"}
      <div class="row path">
        <input
          aria-label="Root directory"
          list="recent"
          placeholder="Enter a folder or a video, MP3 or WAV file path"
          bind:value={path}
          onkeydown={(e) => e.key === "Enter" && scan()}
        /><datalist id="recent">
          {#each recent as r (r)}<option value={r}></option>{/each}
        </datalist>
        <button
          disabled={picking || !!busy}
          onclick={() => chooseFolder()}
          title="Open the Windows folder picker with pinned folders"
        >
          {picking && !busy ? "Choosing folder…" : "Choose folder…"}
        </button>
        <button disabled={picking} onclick={() => browse("")}>
          Browse
        </button><button disabled={!path || !!busy} onclick={scan}>
          {busy || (path === root ? "Refresh" : "Scan")}
        </button>
      </div>
    {/if}
    <div class="overview">
      <section>
        <div class="row">
          <h2>
            {active
              ? name(active.rel)
              : paused
                ? "Queue paused"
                : "Queue overview"}
          </h2>
          <strong class="right">
            {Math.round((100 * done) / total || 0)}%
          </strong>
        </div>
        <progress value={done} max={total || 1}></progress>
        <div class="row stats">
          {#each [["Files", all.length], ["Completed", count("completed")], ["Pending", count("pending")], ["Failed", count("failed")], ["Duration", duration(all.reduce((a, j) => a + j.duration, 0))], ["Elapsed", duration(elapsed)], ["Remaining", duration((total - done) / speed)], ["Speed", speed.toFixed(1) + "×"]] as stat (stat[0])}<div>
              <small>{stat[0]}</small><b>{stat[1]}</b>
            </div>{/each}
        </div>
      </section>
      <section>
        <h2>{hardware.name || "GPU unavailable"}</h2>
        <p>
          GPU {hardware.gpu ?? "—"}% · {hardware.vram ?? "—"} GB · {hardware.temp ??
            "—"} °C
        </p>
        <p>CPU {hardware.cpu}% · RAM {hardware.ram}%</p>
        <small>{hardware.model || "Model idle"}</small>
      </section>
    </div>
    <section class="library">
      <div class="row tools">
        {#if page === "Transcriptions"}
          <ReorderVideos {videos} onSaved={showOrder} />
          {#if sort !== "position" && videos.length > 1}
            <button
              onclick={() => {
                sort = "position";
                dir = 1;
              }}
            >
              Show playback order
            </button>
          {/if}
        {/if}
        <input
          type="search"
          placeholder="Search files"
          bind:value={search}
        /><select aria-label="Status" bind:value={filter}>
          <option value="">
            All statuses
          </option>{#each ["ready", "pending", "extracting", "transcribing", "saving", "completed", "cancelled", "failed"] as s (s)}<option>
              {s}
            </option>{/each}
        </select>
        {#if count("failed")}<button
            onclick={() =>
              queue(all.filter((j) => j.status === "failed").map((j) => j.id))}
          >
            Retry failed
          </button>{/if}<small class="right">{list.length} files</small>
      </div>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>
                <input
                  type="checkbox"
                  aria-label="Select all"
                  checked={!!list.length &&
                    list.every((j) => selected.includes(j.id))}
                  onchange={(e) =>
                    (selected = e.currentTarget.checked
                      ? list.map((j) => j.id)
                      : [])}
                />
              </th>
              {#each columns as [key, label] (key)}<th>
                  <button
                    onclick={() => {
                      dir = sort === key ? -dir : 1;
                      sort = key;
                    }}
                  >
                    {label}{sort === key ? (dir === 1 ? " ↑" : " ↓") : ""}
                  </button>
                </th>{/each}<th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {#each list as j (j.id)}
              <tr>
                <td>
                  <input
                    type="checkbox"
                    aria-label={j.rel}
                    value={j.id}
                    bind:group={selected}
                  />
                </td>
                <td>
                  {#if j.status === "completed"}<button
                      class="link"
                      onclick={() => playback(j.id)}
                    >
                      {name(j.rel)}
                    </button>{:else}{name(j.rel)}{/if}{#if j.error}<div
                      class="alert"
                    >
                      {j.error}
                    </div>{/if}
                </td>
                <td>
                  {page === "History" ? j.root + "\\" : ""}{j.rel.slice(
                    0,
                    -name(j.rel).length,
                  ) || "·"}
                </td><td>{duration(j.duration)}</td><td>
                  {(j.size / 1048576).toFixed(1)} MB
                </td><td>
                  <span class={{ success: j.status === "completed" }}>
                    {j.status}
                  </span>
                </td><td>{Math.round(j.progress * 100)}%</td><td>
                  {duration(j.elapsed)}
                </td>
                <td>
                  {#if j.status === "completed"}
                    <button
                      class="playback-button"
                      onclick={() => playback(j.id)}
                    >
                      ▶ Playback
                    </button>
                  {/if}
                  {#if j.has_txt}
                    <button
                      title="Open the original transcript in your Windows text editor"
                      onclick={() => openTxt(j.id)}
                    >
                      Open TXT
                    </button>
                  {/if}
                  {#if ["extracting", "pending", "transcribing"].includes(j.status)}<button
                      onclick={() => api("cancel", { ids: [j.id] })}
                    >
                      Cancel
                    </button>{:else}<button
                      disabled={j.status === "saving"}
                      onclick={() => queue([j.id], true)}
                    >
                      {j.status === "completed"
                        ? "Re-run"
                        : j.status === "failed"
                          ? "Retry"
                          : "Start"}
                    </button>{/if}
                </td>
              </tr>
            {:else}<tr>
                <td colspan="9" class="empty">
                  <h2>
                    {root || page === "History"
                      ? "No matching files"
                      : "Choose a folder or recording to begin"}
                  </h2>
                  {#if !root && page !== "History"}Nested folders are included.
                    Video and audio stay on this computer.{/if}
                </td>
              </tr>{/each}
          </tbody>
        </table>
      </div>
    </section>
  {/if}
</main>
<dialog bind:this={browser}>
  <div class="row">
    <h2>{folder || "Local drives"}</h2>
    <button class="right" onclick={() => browser.close()}>Close</button>
  </div>
  {#if notice}<p>{notice}</p>{/if}
  {#if folder}<button
      onclick={() =>
        browse(
          folder.length <= 3
            ? ""
            : folder.slice(0, Math.max(3, folder.lastIndexOf("\\"))),
        )}
    >
      ↑ Parent
    </button>
    <button
      class="primary"
      onclick={() => {
        path = folder;
        browser.close();
        scan();
      }}
    >
      Scan this folder
    </button>{/if}
  <div class="folders">
    {#each folders as f (f)}<button onclick={() => browse(f)}>
        › {name(f) || f}
      </button>{/each}
    {#each files as f (f)}
      <button
        onclick={() => {
          path = f;
          browser.close();
          scan();
        }}
      >
        Open · {name(f)}
      </button>
    {/each}
  </div>
</dialog>
