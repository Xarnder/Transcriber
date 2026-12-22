<script lang="ts">
  import { onMount } from "svelte";
  let dark = $state(true);
  function toggleTheme() {
    dark = !dark;
    const theme = dark ? "dark" : "light";
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("transcriber.theme", theme);
    } catch {
      // The switch still works when browser storage is disabled.
    }
  }
  onMount(() => {
    dark = document.documentElement.dataset.theme !== "light";
  });
</script>

<button class="theme" role="switch" aria-checked={dark} onclick={toggleTheme}>
  Dark mode <span aria-hidden="true"></span>
</button>
