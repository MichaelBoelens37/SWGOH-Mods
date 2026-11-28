<script setup>
import { computed } from 'vue'
import { useTracker } from '../composables/useTracker'

const emit = defineEmits(['review'])
const { stats, meta } = useTracker()

const refreshed = computed(() => {
  const d = meta.value?.lastRunAt ? new Date(meta.value.lastRunAt) : null
  return d ? d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : '—'
})
</script>

<template>
  <div class="stats">
    <div class="stat tone-primary">
      <div class="t-label text-2">Modded</div>
      <div class="t-stat value">{{ stats.marked }}<span class="of"> / {{ stats.withBuild }}</span></div>
      <div class="t-small text-muted">{{ stats.pct }}% of characters with a build</div>
    </div>
    <button type="button" class="stat tone-updated" :class="{ quiet: !stats.outdated }" @click="emit('review')">
      <div class="t-label text-2">Updated recs</div>
      <div class="t-stat value">{{ stats.outdated }}</div>
      <div class="t-small text-muted">{{ stats.outdated ? 'Builds changed since you modded · Review' : "You're up to date" }}</div>
    </button>
    <div class="stat tone-neutral hide-sm">
      <div class="t-label text-2">Characters</div>
      <div class="t-stat value">{{ stats.total }}</div>
      <div class="t-small text-muted">{{ stats.withBuild }} with a recommended build</div>
    </div>
    <div class="stat tone-neutral hide-xs">
      <div class="t-label text-2">Data refreshed</div>
      <div class="t-stat value">{{ refreshed }}</div>
      <div class="t-small text-muted">Weekly from swgoh.gg</div>
    </div>
  </div>
</template>

<style scoped>
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
.stat {
  --tone: var(--c-text-2);
  text-align: left; padding: 18px 20px; border-radius: 16px; display: flex; flex-direction: column; gap: 6px;
  background: var(--c-surface); border: 1px solid var(--c-border);
  box-shadow: inset 0 2px 0 var(--tone), 0 0 24px color-mix(in srgb, var(--tone) 12%, transparent);
  font: inherit; color: inherit;
}
.tone-primary { --tone: var(--c-primary); }
.tone-updated { --tone: var(--c-updated); cursor: pointer; transition: transform 0.15s, box-shadow 0.15s; }
.tone-updated:hover { transform: translateY(-2px); box-shadow: inset 0 2px 0 var(--tone), var(--glow-updated); }
.tone-updated.quiet { --tone: var(--c-text-2); }
.tone-neutral { box-shadow: inset 0 2px 0 var(--tone); }
.tone-primary .value { color: var(--c-primary); }
.tone-updated .value { color: var(--tone); }
.of { color: color-mix(in srgb, var(--c-primary) 60%, transparent); }

@media (max-width: 959px) {
  .stats { grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .stat { padding: 10px 12px; border-radius: 12px; gap: 2px; }
  .stat .t-stat { font-size: 18px; line-height: 24px; }
  .stat .t-small { display: none; }
  .hide-sm { display: none; }
  .stat { min-width: 0; }
}
/* Small phones: two cards side by side (refresh date is still in the footer) */
@media (max-width: 419px) {
  .stats { grid-template-columns: 1fr 1fr; }
  .hide-xs { display: none; }
}
</style>
