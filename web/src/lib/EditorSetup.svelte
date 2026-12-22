<script lang="ts">
  import { editor, testPrompt, type Grid } from "./editor";
  let dialog: HTMLDialogElement,
    config = $state<Grid>(),
    note = $state("");
  let command = $derived(
    config
      ? 'codex mcp add transcribe_editor -- "' +
          config.command +
          '" "' +
          config.script +
          '"'
      : "",
  );
  let open = $state(false);
  $effect(() => {
    if (!open) return;
    const timer = setInterval(check, 3000);
    return () => clearInterval(timer);
  });
  function show() {
    dialog.showModal();
    open = true;
    note = "";
    check();
  }
  async function check() {
    try {
      config = await editor("grid", { root: "" });
    } catch (e) {
      note = String(e);
    }
  }
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      note = "Copied";
    } catch {
      note = "Select the text above to copy it manually.";
    }
  }
</script>

<button type="button" onclick={show}>Connect to Codex</button>
<dialog bind:this={dialog} onclose={() => (open = false)}>
  <h2>Connect to Codex</h2>
  {#if config}
    <p>
      1. Sign in to Codex. If transcribe_editor is already listed under MCP
      servers, skip to step 3.
    </p>
    {#if !config.installed}<p class="alert">
        Run install.ps1 to install the local MCP server first.
      </p>{/if}
    <p>
      2. Add a local STDIO server named transcribe_editor in Codex settings. Use
      the Python path as Command and the script path as its single Argument.
      Alternatively, run this once in PowerShell with the Codex CLI installed.
    </p>

    <textarea
      readonly
      rows="4"
      aria-label="Registration command"
      value={command}></textarea>
    <div class="row">
      <button onclick={() => copy(command)}>Copy command</button>
      <button onclick={() => copy(config!.command)}>
        Copy Python path
      </button><button onclick={() => copy(config!.script)}>
        Copy script path
      </button>
    </div>
    <p>
      3. Start a new Codex chat. Restart Codex if needed. Paste this test and
      approve the connection check. It reads no transcripts.
    </p>
    <textarea readonly rows="4" aria-label="Connection test" value={testPrompt}
    ></textarea>
    <button onclick={() => copy(testPrompt)}>Copy connection test</button>
    <p>
      {config.tested
        ? "Last connection check received " +
          new Date(config.tested * 1000).toLocaleString()
        : "No test received yet."}
    </p>
  {/if}
  <div class="row">
    {note}<button class="right" onclick={() => dialog.close()}>Close</button>
  </div>
</dialog>

<style>
  textarea {
    width: 100%;
    resize: vertical;
  }
  dialog {
    width: min(94vw, 600px);
  }
</style>
