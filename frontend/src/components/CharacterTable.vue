<script setup>
import ModCheckbox from './ModCheckbox.vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import EmptyState from './EmptyState.vue'
import { MAX_SPEED_BAR, SLOTS, groupSets } from '../constants'
import { useTracker } from '../composables/useTracker'

const { rows, rowsLoading, filters, pending, statusOf, setModded, clearFilters } = useTracker()

const slotHeader = (slot) => ({
  key: slot, title: slot, width: slot === 'triangle' ? 118 : 110,
  value: (c) => c.primaries?.[slot] ?? '',
})
const headers = [
  { key: 'modded', title: '', sortable: false, width: 48 },
  { key: 'name', title: 'Character', width: 236 },
  { key: 'sets', title: 'Sets', sortable: false, width: 236 },
  ...SLOTS.map(slotHeader),
  { key: 'avgSpeed', title: 'Avg speed', width: 124 },
  { key: 'factions', title: 'Factions', sortable: false },
]

const rowProps = ({ item }) => ({ class: `row-${item.hasBuild ? statusOf(item.slug) : 'nodata'}` })
const checkboxState = (c) => (c.hasBuild ? statusOf(c.slug) : 'disabled')
const toggle = (c) => setModded(c.slug, c.name, statusOf(c.slug) === 'unchecked')
const isFilteredPrimary = (slot, c) => filters.slot === slot && filters.primary && c.primaries?.[slot] === filters.primary
const speedPct = (s) => `${Math.min(100, Math.round(((s ?? 0) / MAX_SPEED_BAR) * 100))}%`
</script>

<template>
  <v-data-table
    class="char-table panel"
    :headers="headers"
    :items="rows"
    item-value="slug"
    :loading="rowsLoading"
    loading-text="Searching…"
    :items-per-page="25"
    :items-per-page-options="[25, 50, 100, { value: -1, title: 'All' }]"
    :row-props="rowProps"
    :sort-by="[{ key: 'name', order: 'asc' }]"
    hover
  >
    <template v-for="slot in SLOTS" :key="slot" #[`header.${slot}`]="{ column }">
      <span class="th-slot"><SlotIcon :kind="slot" class="text-primary" />{{ column.title }}</span>
    </template>

    <template #[`item.modded`]="{ item }">
      <ModCheckbox :state="checkboxState(item)" :name="item.name" :busy="pending.has(item.slug)" @toggle="toggle(item)" />
    </template>

    <template #[`item.name`]="{ item }">
      <div class="who">
        <div class="name-row">
          <span class="name" :class="{ 'text-2': !item.hasBuild }">{{ item.name }}</span>
          <span v-if="statusOf(item.slug) === 'outdated'" class="updated-tag">Updated</span>
        </div>
        <div class="t-small text-muted">{{ item.tags.join(' · ') }}</div>
      </div>
    </template>

    <template #[`item.sets`]="{ item }">
      <div v-if="item.hasBuild" class="chips"><SetChip v-for="s in groupSets(item.sets)" :key="s.name" :name="s.name" :count="s.count" /></div>
      <span v-else class="no-build">No build on swgoh.gg yet</span>
    </template>

    <template v-for="slot in SLOTS" :key="slot" #[`item.${slot}`]="{ item }">
      <span :class="{ hit: isFilteredPrimary(slot, item) }">{{ item.primaries?.[slot] ?? '—' }}</span>
    </template>

    <template #[`item.avgSpeed`]="{ item }">
      <div v-if="item.avgSpeed" class="speed">
        <span>{{ item.avgSpeed }}</span>
        <span class="bar"><span :style="{ width: speedPct(item.avgSpeed) }" /></span>
      </div>
      <span v-else class="text-muted">—</span>
    </template>

    <template #[`item.factions`]="{ item }">
      <div class="factions">
        <span v-for="f in item.factions.slice(0, 2)" :key="f" class="tag-chip">{{ f }}</span>
        <v-tooltip v-if="item.factions.length > 2" :text="item.factions.slice(2).join(', ')">
          <template #activator="{ props }">
            <span v-bind="props" class="more" tabindex="0">+{{ item.factions.length - 2 }}</span>
          </template>
        </v-tooltip>
      </div>
    </template>

    <template #no-data>
      <EmptyState title="No characters match" text="Try removing a filter or checking the spelling." action="Clear filters" @action="clearFilters" />
    </template>
  </v-data-table>
</template>

<style scoped>
.char-table { overflow: hidden; background: rgba(13, 21, 36, 0.85) !important; }
.char-table :deep(table) { min-width: 1180px; }
.char-table :deep(thead th) {
  background: rgba(19, 32, 54, 0.6) !important;
  font-family: var(--font-label); font-weight: 600; font-size: 12px !important; letter-spacing: 0.1em; text-transform: uppercase;
  color: var(--c-muted) !important; border-bottom: 1px solid var(--c-border) !important; height: 44px !important;
}
.char-table :deep(tbody td) { border-bottom: 1px solid rgba(31, 45, 71, 0.7) !important; height: 64px !important; font-size: 14px; }
.char-table :deep(tbody tr) { transition: background 0.15s; }
.char-table :deep(tbody tr:hover) { background: rgba(19, 32, 54, 0.55) !important; }
.char-table :deep(tbody tr.row-checked) { background: rgba(34, 211, 238, 0.045); box-shadow: inset 3px 0 0 var(--c-primary); }
.char-table :deep(tbody tr.row-outdated) { background: rgba(245, 184, 65, 0.06); box-shadow: inset 3px 0 0 var(--c-updated); }
.char-table :deep(.v-data-table-footer) { border-top: 1px solid var(--c-border); color: var(--c-text-2); font-size: 12px; }
.char-table :deep(.v-data-table__th--sorted), .char-table :deep(.v-data-table-header__sort-icon) { color: var(--c-primary) !important; }

.th-slot { display: inline-flex; align-items: center; gap: 8px; }
.who { display: flex; flex-direction: column; gap: 2px; padding: 4px 0; }
.name-row { display: flex; align-items: center; gap: 8px; }
.name { font-weight: 600; }
.updated-tag {
  font-family: var(--font-label); font-weight: 500; font-size: 11px; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--c-updated); background: rgba(245, 184, 65, 0.16); border: 1px solid rgba(245, 184, 65, 0.55); border-radius: 5px; padding: 0 6px;
}
.chips { display: flex; gap: 6px; }
.factions { display: flex; gap: 6px; flex-wrap: wrap; }
.no-build { color: var(--c-muted); font-style: italic; white-space: nowrap; }
.hit { color: var(--c-primary-strong); font-weight: 600; text-shadow: 0 0 12px rgba(34, 211, 238, 0.5); }
.speed { display: flex; align-items: center; gap: 10px; font-weight: 500; }
.bar { width: 56px; height: 4px; border-radius: 2px; background: var(--c-raised); overflow: hidden; }
.bar > span { display: block; height: 100%; background: var(--c-primary); border-radius: 2px; }
.tag-chip { font-size: 12px; line-height: 16px; padding: 2px 8px; border-radius: 6px; background: var(--c-raised); border: 1px solid var(--c-border); color: var(--c-text-2); white-space: nowrap; }
.more { font-size: 12px; color: var(--c-muted); align-self: center; cursor: default; }
</style>
