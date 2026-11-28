<script setup>
// Page layout. State and server calls live in useTracker(); components read what they need from it.
import { computed, onMounted, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import AppBar from './components/AppBar.vue'
import StatCards from './components/StatCards.vue'
import FilterPanel from './components/FilterPanel.vue'
import CharacterTable from './components/CharacterTable.vue'
import CharacterCards from './components/CharacterCards.vue'
import UpdatedRecs from './components/UpdatedRecs.vue'
import SquadsView from './components/SquadsView.vue'
import WakeOverlay from './components/WakeOverlay.vue'
import { useTracker } from './composables/useTracker'

const { phase, meta, notice, stats, squads, start } = useTracker()
const { smAndDown } = useDisplay()
const tab = ref('all')

onMounted(start) // start() catches its own errors and shows them in the overlay

const snackbar = ref(false)
watch(notice, (n) => { snackbar.value = !!n })
function retry() {
  snackbar.value = false
  notice.value?.retry?.()
}

const lastUpdated = computed(() =>
  meta.value?.lastRunAt
    ? new Date(meta.value.lastRunAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
    : 'unknown',
)
</script>

<template>
  <v-app>
    <AppBar />
    <v-main>
      <div v-if="phase === 'ready'" class="page">
        <header class="page-head">
          <h1 class="t-h1">Characters</h1>
          <p class="text-2">swgoh.gg's most-used build for every character. Check off who you've modded; we'll flag it when the recommendation changes.</p>
        </header>

        <StatCards @review="tab = 'updated'" />

        <v-tabs v-model="tab" class="tabs" height="44" slider-color="primary" :grow="smAndDown">
          <v-tab value="all" class="tab">{{ smAndDown ? 'Characters' : 'All characters' }}</v-tab>
          <v-tab value="updated" class="tab tab-updated">
            {{ smAndDown ? 'Updated' : 'Updated recommendations' }}
            <span v-if="stats.outdated" class="badge">{{ stats.outdated }}</span>
          </v-tab>
          <v-tab value="squads" class="tab">
            Squads
            <span v-if="squads.length" class="count">{{ squads.length }}</span>
          </v-tab>
        </v-tabs>

        <template v-if="tab === 'all'">
          <FilterPanel />
          <CharacterCards v-if="smAndDown" />
          <CharacterTable v-else />
        </template>
        <UpdatedRecs v-else-if="tab === 'updated'" @browse="tab = 'all'" />
        <SquadsView v-else />
      </div>

      <footer v-if="phase === 'ready'" class="footer t-small text-muted">
        Data from <a href="https://swgoh.gg" target="_blank" rel="noopener">swgoh.gg</a> · last updated {{ lastUpdated }} ·
        Logo adapted from an icon by Sensible World (<a href="https://icon-icons.com" target="_blank" rel="noopener">Icon-Icons</a>) ·
        Fan project, not affiliated with EA, Capital Games or Lucasfilm
      </footer>
    </v-main>

    <WakeOverlay />

    <v-snackbar v-model="snackbar" :timeout="notice?.type === 'success' ? 3000 : 6000" location="bottom" :class="['notice', `notice-${notice?.type}`]">
      <div class="d-flex align-center ga-3">
        <v-icon :icon="notice?.type === 'success' ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline'" :color="notice?.type === 'success' ? 'success' : 'error'" />
        <span>{{ notice?.text }}</span>
      </div>
      <template #actions>
        <v-btn v-if="notice?.retry" variant="text" color="primary" @click="retry">Retry</v-btn>
        <v-btn v-else icon="mdi-close" variant="text" size="small" aria-label="Dismiss" @click="snackbar = false" />
      </template>
    </v-snackbar>
  </v-app>
</template>

<style scoped>
.page { max-width: 1440px; margin: 0 auto; padding: 36px 40px 24px; display: flex; flex-direction: column; gap: 24px; }
.page-head { display: flex; flex-direction: column; gap: 6px; }
.tabs { border-bottom: 1px solid var(--c-border); }
.tab { font-family: var(--font-label); font-weight: 600; letter-spacing: 0.08em; color: var(--c-text-2); }
.tab-updated.v-tab--selected { color: var(--c-updated) !important; }
.tabs :deep(.v-tab--selected.tab-updated .v-tab__slider) { background: var(--c-updated); }
.badge { margin-left: 8px; padding: 0 7px; border-radius: 999px; background: var(--c-updated); color: #03121a; font-size: 12px; line-height: 18px; box-shadow: 0 0 8px rgba(245, 184, 65, 0.5); }
.count { margin-left: 8px; padding: 0 7px; border-radius: 999px; background: var(--c-raised); border: 1px solid var(--c-border-strong); color: var(--c-text-2); font-size: 12px; line-height: 16px; }
.footer { text-align: center; padding: 20px 16px 32px; }
.footer a { color: var(--c-text-2); }
.notice :deep(.v-snackbar__wrapper) { background: var(--c-raised); border: 1px solid var(--c-border-strong); border-radius: 12px; color: var(--c-text); }
.notice-error :deep(.v-snackbar__wrapper) { border-color: rgba(248, 113, 113, 0.5); box-shadow: inset 3px 0 0 var(--c-error), 0 12px 28px -6px rgba(0, 0, 0, 0.5); }
@media (max-width: 959px) {
  .page { padding: 20px 16px 16px; gap: 16px; }
  .tab { min-width: 0 !important; padding: 0 8px !important; font-size: 12px; }
}
</style>
