<script setup>
import { computed } from 'vue'
import { SET_COLORS } from '../constants'

const props = defineProps({
  name: { type: String, required: true },
  count: { type: Number, default: 1 }, // "Double Crit Chance" -> one chip with ×2
})
// Unknown set names (if swgoh.gg adds one) fall back to a neutral color instead of breaking.
const color = computed(() => SET_COLORS[props.name] ?? '#93A6C4')
</script>

<template>
  <span class="set-chip" :style="{ '--set': color }">
    <span class="dot" />{{ name }}<span v-if="count > 1" class="count">×{{ count }}</span>
  </span>
</template>

<style scoped>
.set-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px 2px 8px;
  border-radius: 999px;
  white-space: nowrap;
  font-family: var(--font-label);
  font-weight: 500;
  font-size: 12px;
  line-height: 16px;
  letter-spacing: 0.02em;
  color: var(--set);
  /* color-mix makes the 14% fill / 45% border from one variable */
  background: color-mix(in srgb, var(--set) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--set) 45%, transparent);
}
.dot { width: 6px; height: 6px; border-radius: 50%; background: var(--set); }
.count { margin-left: -2px; font-weight: 600; opacity: 0.85; }
</style>
