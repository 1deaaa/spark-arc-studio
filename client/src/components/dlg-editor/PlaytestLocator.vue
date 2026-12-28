<template>
  <details class="locator">
    <summary>{{ t('playtest.locate') }}</summary>
    <label>{{ t('playtest.pasteLocator') }}
      <textarea v-model="raw" rows="2" :maxlength="locatorLimit" spellcheck="false" />
    </label>
    <template v-if="locator">
      <small>{{ [locator.scene, ...locator.choices].join(' → ') }}</small>
      <p v-if="locator.note">{{ locator.note }}</p>
      <p v-if="!hits.length" role="status">{{ t('playtest.noHit') }}</p>
      <template v-else>
        <small role="status">{{ t('playtest.confirmHit', { count: hits.length }) }}</small>
        <button v-for="hit in hits" :key="hit.path.join('.')" type="button" @click="select(hit)">
          <small>{{ hit.path.join(' › ') }} · {{ hit.node.speaker || hit.node.chr }}</small>
          <small v-if="hit.before">… {{ hit.before }}</small>
          <strong>{{ hit.node.txt }}</strong>
          <strong v-if="hit.option">↳ {{ hit.option.optn || '#' + ((locator.via ?? 0) + 1) }}</strong>
          <small v-if="hit.after">{{ hit.after }} …</small>
          <span>{{ t(hit.option ? 'playtest.openOption' : 'playtest.openLine') }} →</span>
        </button>
      </template>
    </template>
    <p v-else-if="raw" role="alert">{{ t('playtest.invalidLocator') }}</p>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '@/components/stores/sceneStore';
import { parseLocator, locateInDraft, locatorLimit } from '@/services/playtestLocator';

const { t } = useI18n();
const emit = defineEmits<{ located: [] }>();
const store = useSceneStore();
const raw = ref('');
watch(() => store.currentFilePath, () => { raw.value = ''; });
const locator = computed(() => parseLocator(raw.value));
const hits = computed(() => locator.value && Array.isArray(store.scriptData)
  ? locateInDraft(store.scriptData, locator.value) : []);
function select(hit: typeof hits.value[number]) {
  if (!hits.value.includes(hit)) return;
  store.selectScene(hit.scene);
  if (hit.option) store.selectOption(hit.option, hit.node);
  else store.selectDialogue(hit.node, hit.parent);
  emit('located');
}
</script>

<style scoped>
.locator { overflow-wrap:anywhere; line-height:1.6; }
summary { cursor:pointer; color:var(--accent-color); }
label, button { display:grid; gap:.3rem; margin-top:.75rem; }
textarea, button { box-sizing:border-box; width:100%; padding:.65rem; font:inherit; color:inherit;
  background:color-mix(in srgb,var(--accent-color) 4%, transparent);
  border:1px solid color-mix(in srgb,var(--accent-color) 25%, transparent); border-radius:10px; }
button { text-align:start; cursor:pointer; white-space:normal; }
button:hover, button:focus-visible { border-color:var(--accent-color); }
small { opacity:.8; }
span { color:var(--accent-color); }
</style>
