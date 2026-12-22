<script lang="ts">
  import { onMount } from "svelte";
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
  };
  type Word = { text: string; start: number; end: number };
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
  type Review = {
    doc: {
      transcription: {
        words: Word[];
        segments: Word[];
        text: string;
        alignment_issues: unknown[];
      };
    };
    edited: string | null;
    formats: string[];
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
    sort = $state<keyof Job>("rel"),
    dir = $state(1),
    notice = $state(""),
    busy = $state(""),
    hardware = $state<Record<string, string>>({}),
    settings = $state<Settings>(),
    folders = $state<string[]>([]),
    folder = $state(""),
    browser = $state<HTMLDialogElement>()!,
    viewer = $state<HTMLDialogElement>()!,
    player = $state<HTMLVideoElement>()!,
    review = $state<Review>(),
    current = $state(0),
    position = $state(0),
    draft = $state(""),
    find = $state(""),
    media = $state(""),
    online = $state(false);
  let all = $derived(
    Object.values(jobs).filter((j) =>
      page === "History" ? j.updated > 0 : j.root === root && j.present,
    ),
  );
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
          (typeof a[sort] === "number"
            ? Number(a[sort]) - Number(b[sort])
            : sort === "rel"
              ? name(a.rel).localeCompare(name(b.rel), undefined, {
                  numeric: true,
                })
              : sort === "root"
                ? (a.root + a.rel.slice(0, -name(a.rel).length)).localeCompare(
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
    ["rel", "Video"],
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
    const res = await fetch("/api/" + action, {
      method: "POST",
      headers: { "content-type": "application/json", "x-local": "1" },
      body: JSON.stringify(data),
    });
    const result = await res.json();
    if (!res.ok) {
      notice = result.detail;
      throw Error(notice);
    }
    return result;
  }
  onMount(() => {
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
    busy = "Scanning videos…";
    try {
      root = path = await api("scan", { path });
      selected = [];
      filter = search = "";
    } finally {
      busy = "";
    }
  }
  async function browse(p: string) {
    folders = await api("browse", { path: p });
    folder = p;
    browser.showModal();
  }
  async function queue(ids: number[], force = false) {
    await api("queue", { ids, force });
    selected = [];
  }
  async function open(j: Job) {
    review = await api("review", { id: j.id });
    current = j.id;
    draft = review?.edited ?? review?.doc.transcription.text ?? "";
    find = "";
    position = 0;
    media = "/file/" + j.id + "/video";
    viewer.showModal();
  }
  function shortcuts(e: KeyboardEvent) {
    if (
      !viewer?.open ||
      !player ||
      ["TEXTAREA", "INPUT", "VIDEO"].includes(
        (e.target as HTMLElement)?.tagName,
      )
    )
      return;
    if (e.code === "Space") {
      e.preventDefault();
      if (player.paused) player.play();
      else player.pause();
    }
    if (e.code === "ArrowLeft") player.currentTime -= 5;
    if (e.code === "ArrowRight") player.currentTime += 5;
  }
  let tr = $derived(review?.doc.transcription);
  let timed = $derived.by(() => {
    if (!tr) return [];
    let i = 0;
    const { words, segments } = tr;
    return segments.map((s) => {
      const start = i;
      while (i < words.length && words[i].start < s.end) i++;
      return { ...s, items: words.slice(start, i) };
    });
  });
</script>

<svelte:head><title>Transcriber · Local studio</title></svelte:head>
<svelte:window onkeydown={shortcuts} />
<header>
  <div class="brand"><span>▮╽▮</span> Transcriber</div>
  <nav>
    {#each ["Transcriptions", "History", "Settings"] as item (item)}<button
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
  <small class="right">{online ? "●  Local session" : "Connecting…"}</small>
</header>
<main>
  {#if notice}<p class="alert">{notice}</p>{/if}
  {#if page === "Settings" && settings}
    <h1>Settings</h1>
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
          <input type="checkbox" bind:checked={settings.skip} /> Skip completed videos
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
          videos
        </label>
        <label>
          Output directory<input
            disabled={settings.alongside}
            placeholder="Transcripts inside selected folder"
            bind:value={settings.output}
          />
        </label>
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
          placeholder="Enter a video folder or browse local drives"
          bind:value={path}
          onkeydown={(e) => e.key === "Enter" && scan()}
        /><datalist id="recent">
          {#each recent as r (r)}<option value={r}></option>{/each}
        </datalist>
        <button onclick={() => browse("")}>Browse</button><button
          disabled={!path || !!busy}
          onclick={scan}
        >
          {busy || (path === root ? "Refresh" : "Scan folder")}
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
          {#each [["Videos", all.length], ["Completed", count("completed")], ["Pending", count("pending")], ["Failed", count("failed")], ["Duration", duration(all.reduce((a, j) => a + j.duration, 0))], ["Elapsed", duration(elapsed)], ["Remaining", duration((total - done) / speed)], ["Speed", speed.toFixed(1) + "×"]] as stat (stat[0])}<div>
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
        <input
          type="search"
          placeholder="Search videos"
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
          </button>{/if}<small class="right">{list.length} videos</small>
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
                      onclick={() => open(j)}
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
                      ? "No matching videos"
                      : "Choose a video folder to begin"}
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
  </div>
</dialog>
<dialog
  class="viewer"
  bind:this={viewer}
  onclose={() => {
    player?.pause();
    review = undefined;
  }}
>
  {#if review && tr}
    <div class="row">
      <h2>{name(jobs[current].rel)}</h2>
      <button class="right" onclick={() => viewer.close()}>Close</button>
    </div>
    {#if notice}<p>{notice}</p>{/if}
    <div class="review">
      <div>
        <!-- svelte-ignore a11y_media_has_caption -->
        <video
          controls
          bind:this={player}
          src={media}
          bind:currentTime={position}
        ></video>
        <div class="row">
          <button
            onclick={async () => {
              notice = "Creating proxy…";
              await api("proxy", { id: current });
              media = "/file/" + current + "/proxy";
              notice = "Proxy ready";
            }}
          >
            Create playback proxy
          </button>
          {#each review.formats as ext (ext)}<a
              href={"/file/" + current + "/" + ext}
            >
              {ext.toUpperCase()}
            </a>{/each}
        </div>
        <h2>Edited copy</h2>
        <textarea aria-label="Edited transcript" bind:value={draft}></textarea>
        <p>
          {draft !== tr.text
            ? "Edited text is unaligned. Timing follows the original."
            : "Original timing available."}
        </p>
        <button onclick={() => navigator.clipboard.writeText(draft)}>
          Copy
        </button>
        <button
          class="primary"
          onclick={async () => {
            await api("edit", { id: current, text: draft });
            notice = "Edit saved locally";
          }}
        >
          Save edit
        </button>
      </div>
      <div>
        <h2>Original transcript</h2>
        <input
          type="search"
          placeholder="Find in transcript"
          bind:value={find}
        />
        {#if tr.alignment_issues.length}<p class="alert">
            Some words could not be aligned.
          </p>{/if}
        <details><summary>Full text</summary>{tr.text}</details>
        <div class="segments">
          {#each timed.filter((s) => s.text
              .toLowerCase()
              .includes(find.toLowerCase())) as s (s)}
            <div class={{ playing: position >= s.start && position < s.end }}>
              <button
                class="link"
                onclick={() => (player.currentTime = s.start)}
              >
                {duration(s.start)}
              </button>
              {#if tr.words.length}{#each s.items as w (w)}<button
                    onclick={() => (player.currentTime = w.start)}
                  >
                    {w.text}
                  </button>{/each}{:else}{s.text}{/if}
            </div>
          {/each}
        </div>
      </div>
    </div>
  {/if}
</dialog>
