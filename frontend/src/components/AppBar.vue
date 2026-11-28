<script setup>
import { computed, ref } from 'vue'
import { useDisplay } from 'vuetify'
import AppLogo from './AppLogo.vue'
import { useTracker } from '../composables/useTracker'

const { profileId, copyProfileCode, loadProfileCode } = useTracker()
const { smAndDown } = useDisplay()

const menu = ref(false)
const code = ref('')
const loading = ref(false)
const shortId = computed(() => (profileId.value ? `${profileId.value.slice(0, 8)}…${profileId.value.slice(-4)}` : '…'))
const codeLooksValid = computed(() => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(code.value.trim()))

async function submitCode() {
  loading.value = true
  const ok = await loadProfileCode(code.value) // never rejects; shows its own message
  loading.value = false
  if (ok) { code.value = ''; menu.value = false }
}
</script>

<template>
  <v-app-bar flat height="72" class="app-bar">
    <div class="bar-inner">
      <div class="brand">
        <AppLogo :size="smAndDown ? 32 : 40" />
        <div>
          <div class="t-brand">Mod Tracker</div>
          <div v-if="!smAndDown" class="t-small text-muted">Galaxy of Heroes · recommended mods</div>
        </div>
      </div>

      <v-menu v-model="menu" :close-on-content-click="false" location="bottom end" offset="8">
        <template #activator="{ props }">
          <button v-bind="props" type="button" class="profile-chip" aria-label="Profile code and sync">
            <v-icon v-if="smAndDown" icon="mdi-account-sync-outline" size="20" />
            <template v-else>
              <span class="t-label text-muted">Profile</span>
              <span class="mono text-2">{{ shortId }}</span>
              <v-icon icon="mdi-chevron-down" size="18" class="text-2" />
            </template>
          </button>
        </template>

        <div class="profile-menu panel">
          <div class="t-label text-2 mb-1">Your profile code</div>
          <p class="t-small text-muted mb-3">Your checklist is saved to this code. No account needed. Copy it to open the same checklist on another device.</p>
          <div class="code-row">
            <code class="mono">{{ profileId }}</code>
            <v-btn icon="mdi-content-copy" size="small" variant="tonal" color="primary" aria-label="Copy profile code" @click="copyProfileCode" />
          </div>
          <v-divider class="my-4" />
          <div class="t-label text-2 mb-2">Load a code from another device</div>
          <v-text-field v-model="code" placeholder="xxxxxxxx-xxxx-…" aria-label="Profile code from another device" density="compact" class="mb-3" @keyup.enter="codeLooksValid && submitCode()" />
          <v-btn block color="primary" variant="flat" :disabled="!codeLooksValid" :loading="loading" @click="submitCode">Load checklist</v-btn>
        </div>
      </v-menu>
    </div>
  </v-app-bar>
</template>

<style scoped>
.app-bar { background: rgba(7, 11, 20, 0.7) !important; backdrop-filter: blur(10px); border-bottom: 1px solid var(--c-border); }
.bar-inner { width: 100%; max-width: 1440px; margin: 0 auto; padding: 0 40px; display: flex; align-items: center; justify-content: space-between; }
.brand { display: flex; align-items: center; gap: 12px; }
.profile-chip {
  display: inline-flex; align-items: center; gap: 10px; padding: 8px 12px;
  border-radius: 10px; background: var(--c-surface); border: 1px solid var(--c-border); color: var(--c-text-2);
  cursor: pointer; transition: border-color 0.15s;
}
.profile-chip:hover { border-color: var(--c-primary); }
.mono { font-family: ui-monospace, 'SF Mono', Menlo, monospace; font-size: 13px; }
.profile-menu { width: min(380px, calc(100vw - 24px)); padding: 20px; background: var(--c-surface) !important; }
.code-row { display: flex; align-items: center; gap: 8px; padding: 8px 8px 8px 12px; border-radius: 10px; background: var(--c-bg); border: 1px solid var(--c-border); }
.code-row code { flex: 1; word-break: break-all; color: var(--c-text); }
.brand .t-brand { white-space: nowrap; }
@media (max-width: 959px) { .bar-inner { padding: 0 16px; } }
@media (max-width: 400px) { .brand { gap: 10px; } .brand .t-brand { font-size: 16px; letter-spacing: 0.06em; } }
</style>
