<script setup>
import BuildPanel from './BuildPanel.vue'
import ModCheckbox from './ModCheckbox.vue'
import EmptyState from './EmptyState.vue'
import { useTracker } from '../composables/useTracker'

const { outdated, pending, setModded } = useTracker()
const emit = defineEmits(['browse'])

const when = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : 'recently')
</script>

<template>
  <section aria-label="Updated recommendations">
    <template v-if="outdated.length">
      <p class="text-2 mb-4">
        swgoh.gg's recommendation changed for {{ outdated.length }} {{ outdated.length === 1 ? 'character' : 'characters' }} you modded.
        Re-mod them in game, then mark them done, or dismiss to uncheck.
      </p>
      <TransitionGroup name="rec" tag="div" class="list">
        <article v-for="o in outdated" :key="o.slug" class="rec panel">
          <div class="who">
            <div class="name-row">
              <ModCheckbox state="outdated" :name="o.name" :busy="pending.has(o.slug)" @toggle="setModded(o.slug, o.name, false)" />
              <span class="name">{{ o.name }}</span>
            </div>
            <div class="t-small text-muted">Changed {{ when(o.changedAt) }} · v{{ o.moddedVersion }} → v{{ o.currentVersion }}</div>
          </div>
          <BuildPanel :title="`You modded · v${o.moddedVersion}`" :build="o.old" />
          <v-icon icon="mdi-arrow-right" class="arrow" />
          <BuildPanel :title="`Now recommended · v${o.currentVersion}`" :build="o.new" :compare="o.old" highlight />
          <div class="actions">
            <v-btn color="primary" variant="flat" :loading="pending.has(o.slug)" @click="setModded(o.slug, o.name, true)">Re-modded</v-btn>
            <v-btn variant="text" class="text-2" :disabled="pending.has(o.slug)" @click="setModded(o.slug, o.name, false)">Dismiss</v-btn>
          </div>
        </article>
      </TransitionGroup>
    </template>
    <EmptyState
      v-else
      class="panel"
      icon="mdi-check-decagram-outline"
      title="You're all caught up"
      text="When swgoh.gg changes the build for a character you've modded, it shows up here."
      action="Browse characters"
      @action="emit('browse')"
    />
  </section>
</template>

<style scoped>
.list { display: flex; flex-direction: column; gap: 16px; }
.rec { display: flex; align-items: center; gap: 20px; padding: 20px 24px; box-shadow: inset 3px 0 0 var(--c-updated), var(--shadow-panel); }
.who { width: 220px; flex: none; display: flex; flex-direction: column; gap: 4px; }
.name-row { display: flex; align-items: center; gap: 10px; }
.name { font-weight: 600; }
.arrow { color: var(--c-updated); flex: none; }
.actions { display: flex; flex-direction: column; gap: 8px; align-items: stretch; flex: none; }
.rec-leave-active { transition: opacity 0.25s, transform 0.25s; }
.rec-leave-to { opacity: 0; transform: translateX(24px); }

@media (max-width: 959px) {
  .rec { flex-direction: column; align-items: stretch; gap: 12px; padding: 16px; }
  .who { width: auto; }
  .arrow { transform: rotate(90deg); align-self: center; }
  .actions { flex-direction: row; }
  .actions .v-btn { flex: 1; }
}
</style>
