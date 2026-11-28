<script setup>
// One build (sets + 4 primaries). With `compare`, highlights what differs from that other build.
import { computed } from 'vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import { SLOTS, groupSets } from '../constants'

const props = defineProps({
  title: { type: String, required: true },
  build: { type: Object, default: null }, // { sets, primaries }
  compare: { type: Object, default: null },
  highlight: { type: Boolean, default: false },
})

const setsChanged = computed(() => {
  if (!props.compare || !props.build) return false
  const norm = (s) => [...(s ?? [])].sort().join('|')
  return norm(props.build.sets) !== norm(props.compare.sets)
})
const changed = (slot) => !!props.compare && props.build?.primaries?.[slot] !== props.compare.primaries?.[slot]
</script>

<template>
  <div class="build" :class="{ highlight }">
    <div class="t-label" :class="highlight ? 'text-updated' : 'text-muted'">{{ title }}</div>
    <template v-if="build">
      <div class="sets">
        <SetChip v-for="s in groupSets(build.sets)" :key="s.name" :name="s.name" :count="s.count" />
        <span v-if="setsChanged" class="changed t-small">changed</span>
      </div>
      <div class="prims">
        <span v-for="slot in SLOTS" :key="slot" class="prim" :class="{ diff: changed(slot) }">
          <SlotIcon :kind="slot" />{{ build.primaries?.[slot] ?? '—' }}
        </span>
      </div>
    </template>
    <div v-else class="t-small text-muted">Previous build not recorded</div>
  </div>
</template>

<style scoped>
.build { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 12px; padding: 14px 16px; border-radius: 12px; background: rgba(7, 11, 20, 0.6); border: 1px solid var(--c-border); }
.build.highlight { background: rgba(245, 184, 65, 0.05); border-color: rgba(245, 184, 65, 0.45); }
.sets { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.changed { color: var(--c-updated); font-family: var(--font-label); }
.prims { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 16px; }
.prim { display: inline-flex; align-items: center; gap: 6px; color: var(--c-text-2); }
.prim :deep(.slot-icon) { color: var(--c-muted); }
.highlight .prim { color: var(--c-text); }
.prim.diff { color: var(--c-updated); font-weight: 600; }
.prim.diff :deep(.slot-icon) { color: var(--c-updated); }
</style>
