<script setup>
// One squad: progress across its members + a tile per member showing the mods they need.
// Member status comes from the same statusOf() as the main table, so build changes show up here too.
import { computed } from 'vue'
import ModCheckbox from './ModCheckbox.vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import { SLOTS, groupSets } from '../constants'
import { useTracker } from '../composables/useTracker'

const props = defineProps({
  squad: { type: Object, required: true },
  rank: { type: Number, required: true }, // 1 = highest priority
  total: { type: Number, required: true }, // how many squads there are
})
const emit = defineEmits(['edit', 'delete'])
const { characterBySlug, statusOf, setModded, pending, moveSquad } = useTracker()

const STATUS = {
  checked: { label: 'Modded', cls: 'st-done' },
  outdated: { label: 'Build changed: re-mod', cls: 'st-updated' },
  unchecked: { label: 'Needs mods', cls: 'st-todo' },
  disabled: { label: 'No build data yet', cls: 'st-none' },
  missing: { label: 'No longer listed', cls: 'st-none' },
}

const members = computed(() =>
  props.squad.members.map((slug) => {
    const c = characterBySlug.value.get(slug)
    const state = !c ? 'missing' : !c.hasBuild ? 'disabled' : statusOf(slug)
    return { slug, c, state, ...STATUS[state] }
  }),
)
const done = computed(() => members.value.filter((m) => m.state === 'checked').length)
const changed = computed(() => members.value.filter((m) => m.state === 'outdated').length)
const size = computed(() => members.value.length)

const toggle = (m) => setModded(m.slug, m.c.name, m.state === 'unchecked')
</script>

<template>
  <article class="squad panel" :class="{ complete: done === size }">
    <header class="head">
      <div class="title">
        <v-tooltip :text="`Priority #${rank}: the mod advisor fills higher-priority squads first`">
          <template #activator="{ props: tip }">
            <span v-bind="tip" class="rank" :class="{ top: rank === 1 }" tabindex="0">#{{ rank }}</span>
          </template>
        </v-tooltip>
        <h3 class="name">{{ squad.name }}</h3>
        <div class="progress" :aria-label="`${done} of ${size} modded`">
          <span v-for="m in members" :key="m.slug" class="seg" :class="m.cls" />
        </div>
        <span class="t-label" :class="done === size ? 'text-primary-strong' : 'text-2'">
          {{ done === size ? 'Fully modded' : `${done} / ${size} modded` }}
        </span>
        <span v-if="changed" class="t-label text-updated">{{ changed }} build{{ changed === 1 ? '' : 's' }} changed</span>
      </div>
      <div class="actions">
        <v-btn icon="mdi-chevron-up" size="small" variant="text" :disabled="rank === 1" :aria-label="`Raise ${squad.name}'s priority`" @click="moveSquad(squad, -1)" />
        <v-btn icon="mdi-chevron-down" size="small" variant="text" :disabled="rank === total" :aria-label="`Lower ${squad.name}'s priority`" @click="moveSquad(squad, 1)" />
        <v-btn icon="mdi-pencil-outline" size="small" variant="text" :aria-label="`Edit ${squad.name}`" @click="emit('edit', squad)" />
        <v-btn icon="mdi-delete-outline" size="small" variant="text" :aria-label="`Delete ${squad.name}`" @click="emit('delete', squad)" />
      </div>
    </header>

    <div class="members">
      <div v-for="m in members" :key="m.slug" class="member" :class="m.cls">
        <div class="m-top">
          <ModCheckbox
            v-if="m.c"
            :state="m.state === 'disabled' ? 'disabled' : m.state"
            :name="m.c.name"
            :busy="pending.has(m.slug)"
            @toggle="toggle(m)"
          />
          <div class="m-who">
            <div class="m-name">{{ m.c?.name ?? m.slug }}</div>
            <div class="m-status t-small">{{ m.label }}</div>
          </div>
        </div>
        <template v-if="m.c?.hasBuild">
          <div class="chips"><SetChip v-for="s in groupSets(m.c.sets)" :key="s.name" :name="s.name" :count="s.count" /></div>
          <div class="prims">
            <span v-for="slot in SLOTS" :key="slot" class="prim"><SlotIcon :kind="slot" />{{ m.c.primaries[slot] }}</span>
          </div>
        </template>
      </div>
    </div>
  </article>
</template>

<style scoped>
.squad { padding: 18px 20px 20px; display: flex; flex-direction: column; gap: 16px; }
.squad.complete { box-shadow: inset 0 2px 0 var(--c-primary), var(--shadow-panel); }
.head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.title { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; }
.rank {
  font-family: var(--font-display); font-weight: 700; font-size: 13px; padding: 2px 8px; border-radius: 6px;
  color: var(--c-text-2); background: var(--c-raised); border: 1px solid var(--c-border-strong);
}
.rank.top { color: #03121a; background: var(--c-updated); border-color: var(--c-updated); box-shadow: var(--glow-updated); }
.name { font-family: var(--font-display); font-weight: 600; font-size: 18px; letter-spacing: 0.02em; }
.progress { display: flex; gap: 3px; }
.seg { width: 18px; height: 6px; border-radius: 3px; background: var(--c-raised); }
.seg.st-done { background: var(--c-primary); box-shadow: 0 0 6px rgba(34, 211, 238, 0.5); }
.seg.st-updated { background: var(--c-updated); }
.actions { display: flex; flex: none; color: var(--c-text-2); }

.members { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }
.member {
  display: flex; flex-direction: column; gap: 10px; padding: 12px 14px; border-radius: 12px;
  background: rgba(7, 11, 20, 0.6); border: 1px solid var(--c-border);
}
.member.st-done { box-shadow: inset 3px 0 0 var(--c-primary); }
.member.st-done .chips, .member.st-done .prims { opacity: 0.55; }
.member.st-updated { box-shadow: inset 3px 0 0 var(--c-updated); border-color: rgba(245, 184, 65, 0.4); }
.member.st-todo { border-color: var(--c-border-strong); }
.m-top { display: flex; align-items: center; gap: 10px; }
.m-who { min-width: 0; }
.m-name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.m-status { color: var(--c-muted); }
.st-done .m-status { color: var(--c-primary-strong); }
.st-updated .m-status { color: var(--c-updated); }
.st-todo .m-status { color: var(--c-text-2); }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.prims { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 10px; font-size: 13px; }
.prim { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.prim :deep(.slot-icon) { color: var(--c-primary); }
</style>
