<script setup>
// Mobile version of the table: one card per character, 25 at a time.
import { computed, ref, watch } from 'vue'
import ModCheckbox from './ModCheckbox.vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import EmptyState from './EmptyState.vue'
import { SLOTS, groupSets } from '../constants'
import { useTracker } from '../composables/useTracker'

const PAGE = 25
const { rows, rowsLoading, pending, statusOf, setModded, clearFilters } = useTracker()
const shown = ref(PAGE)
watch(rows, () => { shown.value = PAGE }) // new search -> back to the top of the list
const visible = computed(() => [...rows.value].sort((a, b) => a.name.localeCompare(b.name)).slice(0, shown.value))

const state = (c) => (c.hasBuild ? statusOf(c.slug) : 'disabled')
const toggle = (c) => setModded(c.slug, c.name, statusOf(c.slug) === 'unchecked')
</script>

<template>
  <div class="cards">
    <v-progress-linear v-if="rowsLoading" indeterminate color="primary" rounded />
    <EmptyState v-if="!rows.length && !rowsLoading" class="panel" title="No characters match" text="Try removing a filter or checking the spelling." action="Clear filters" @action="clearFilters" />
    <article v-for="c in visible" :key="c.slug" class="card panel" :class="`card-${state(c)}`">
      <div class="top">
        <ModCheckbox :state="state(c)" :name="c.name" :busy="pending.has(c.slug)" @toggle="toggle(c)" />
        <div class="who">
          <div class="name-row">
            <span class="name">{{ c.name }}</span>
            <span v-if="state(c) === 'outdated'" class="updated-tag">Updated</span>
          </div>
          <div class="t-small text-muted">{{ c.tags.join(' · ') }}</div>
        </div>
        <div v-if="c.avgSpeed" class="speed"><div>{{ c.avgSpeed }}</div><div class="t-small text-muted">speed</div></div>
      </div>
      <template v-if="c.hasBuild">
        <div class="chips"><SetChip v-for="s in groupSets(c.sets)" :key="s.name" :name="s.name" :count="s.count" /></div>
        <div class="prims">
          <div v-for="slot in SLOTS" :key="slot" class="prim">
            <SlotIcon :kind="slot" class="text-primary" />
            <span>{{ c.primaries[slot] }}</span>
          </div>
        </div>
      </template>
      <div v-else class="no-build">No recommended build on swgoh.gg yet</div>
    </article>
    <v-btn v-if="shown < rows.length" variant="tonal" color="primary" block @click="shown += PAGE">
      Show more ({{ rows.length - shown }} left)
    </v-btn>
  </div>
</template>

<style scoped>
.cards { display: flex; flex-direction: column; gap: 12px; }
.card { padding: 14px 16px; border-radius: 14px; display: flex; flex-direction: column; gap: 12px; box-shadow: none; }
.card-checked { box-shadow: inset 3px 0 0 var(--c-primary); }
.card-outdated { box-shadow: inset 3px 0 0 var(--c-updated); }
.top { display: flex; align-items: center; gap: 12px; }
.who { flex: 1; min-width: 0; }
.name-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.name { font-weight: 600; }
.updated-tag { font-family: var(--font-label); font-size: 11px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--c-updated); background: rgba(245, 184, 65, 0.16); border: 1px solid rgba(245, 184, 65, 0.55); border-radius: 5px; padding: 0 6px; }
.speed { text-align: right; font-weight: 500; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.prims { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.prim { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 8px; background: rgba(7, 11, 20, 0.7); font-size: 13px; font-weight: 500; }
.no-build { color: var(--c-muted); font-style: italic; font-size: 13px; }
</style>
