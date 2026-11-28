<script setup>
// Mod slot glyphs. Color comes from CSS `color` (fill="currentColor").
// (Prop is `kind`, not `slot`: `slot` is a reserved attribute name in Vue templates.)
defineProps({
  kind: { type: String, required: true }, // arrow | triangle | circle | cross
  size: { type: Number, default: 16 },
})
</script>

<template>
  <svg class="slot-icon" :class="`slot-${kind}`" :width="size" :height="size" viewBox="0 0 16 16" aria-hidden="true">
    <path v-if="kind === 'arrow'" d="M2 5.5h6.5V2L14.5 8l-6 6v-3.5H2z" fill="currentColor" />
    <path v-else-if="kind === 'triangle'" d="M8 2l6.5 11.5h-13z" fill="currentColor" />
    <circle v-else-if="kind === 'circle'" cx="8" cy="8" r="6" fill="currentColor" />
    <rect v-else-if="kind === 'square'" x="2.5" y="2.5" width="11" height="11" rx="1.5" fill="currentColor" />
    <path v-else-if="kind === 'diamond'" d="M8 1.5L14.5 8 8 14.5 1.5 8z" fill="currentColor" />
    <path v-else d="M5.5 1.5h5v4h4v5h-4v4h-5v-4h-4v-5h4z" fill="currentColor" />
  </svg>
</template>

<style scoped>
.slot-icon { flex: none; overflow: visible; }
/* The arrow slot points northeast: rotate the east-pointing arrow 45° counter-clockwise. */
.slot-arrow { transform: rotate(-45deg) scale(0.85); }
</style>
