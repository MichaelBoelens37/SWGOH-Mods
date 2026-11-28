<script setup>
// The app logo (frontend/public/logo.svg). BASE_URL keeps the path right on GitHub Pages,
// where the site lives under /<repo-name>/ instead of the domain root.
defineProps({ size: { type: Number, default: 36 } })
const src = `${import.meta.env.BASE_URL}logo.svg`
</script>

<template>
  <img class="logo" :src="src" alt="" :width="size" :height="size" />
</template>

<style scoped>
.logo { flex: none; display: block; filter: drop-shadow(0 0 8px rgba(34, 211, 238, 0.35)); }
</style>
