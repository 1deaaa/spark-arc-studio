<template>
  <details class="proof" @toggle="toggle">
    <summary><ScanEye :size="16" />{{ t('artProof.title') }}<small v-if="textOnly"> · {{ t('artProof.plain') }}</small></summary>
    <p>{{ t('artProof.scope') }}</p>
    <label>
      <input type="checkbox" v-model="textOnly" />
      {{ t('artProof.textOnly') }}
    </label>
    <div class="row" v-if="roles && roles.length > 1">
      <select v-model="selected" :aria-label="t('artProof.role')">
        <option v-for="person in roles" :key="person.id" :value="person.id">
          {{ person.name }} · #{{ person.id }}
        </option>
      </select>
    </div>
    <slot v-if="person" :person="person" />
    <div class="row">
      <button type="button" :disabled="pending || !job" @click="check">
        {{ t(pending ? 'excerpt.loading' : 'artProof.check') }}
      </button>
    </div>
    <small v-if="failed" role="alert">{{ t('artProof.failed') }}</small>
    <section v-if="result && job" aria-live="polite">
      <strong>{{ t('handoffDesk.kinds.' + job.assetType) }} · {{ result.size }}</strong>
      <p v-for="person in result.characters" :key="person.id">
        {{ person.name }} · #{{ person.id }} · {{ t(person.hasProfile ? 'artProof.profile' : 'artProof.empty') }}
      </p>
      <p class="style">{{ result.styleText || t('artProof.noStyle') }}</p>
      <p v-if="result.references.length">{{ t('artProof.refs') }}</p>
      <div v-for="ref in result.references" :key="ref.assetId">
        {{ t('artProof.' + ref.role) }} · {{ ref.assetId }}
      </div>
      <p v-if="result.omittedReferences.length">{{ t('artProof.omitted') }} · {{ result.omittedReferences.join(' · ') }}</p>
      <details>
        <summary>{{ t('artProof.full') }}</summary>
        <div class="prompt">{{ result.prompt }}</div>
      </details>
    </section>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ScanEye } from '@lucide/vue';
import { previewArt, type ArtProof } from '@/services/presentationService';
import type { ArtRequest } from '@/composables/useArtBrief';

const props = defineProps<{ project: string; jobs: ArtRequest[]; roles?: {id:string;name:string}[] }>();
const textOnly = defineModel<boolean>('textOnly', { required: true });
const { t } = useI18n();
const selected = ref(props.roles?.[0]?.id);
watch(() => props.roles, roles => {
  if (!roles?.some(row => row.id === selected.value)) selected.value = roles?.[0]?.id;
});
const person = computed(() => props.roles?.find(row => row.id === selected.value));
const job = computed(() => props.roles
  ? props.jobs.find(item => item.characterIds?.[0] === selected.value)
  : props.jobs[0]);
const result = shallowRef<ArtProof>();
const pending = ref(false);
const failed = ref(false);
let request: AbortController | undefined;

function reset() {
  request?.abort();
  request = undefined;
  result.value = undefined;
  failed.value = pending.value = false;
}
function toggle(event: Event) {
  if (!(event.target as HTMLDetailsElement).open) reset();
}
watch([() => props.project, () => JSON.stringify(job.value)], reset, { flush: 'sync' });
onBeforeUnmount(reset);

async function check() {
  if (!job.value || pending.value) return;
  reset();
  const current = request = new AbortController();
  pending.value = true;
  try {
    const proof = await previewArt(props.project, job.value, current.signal);
    if (!current.signal.aborted) result.value = proof;
  } catch {
    if (!current.signal.aborted) failed.value = true;
  } finally {
    if (request === current) pending.value = false;
  }
}
</script>

<style scoped>
.proof { min-width:0; margin:.5rem 0; overflow-wrap:anywhere; line-height:1.65; }
summary, button { cursor:pointer; color:var(--spark-revision-mark); padding:.4rem 0; font:inherit; }
summary svg { display:inline; vertical-align:middle; margin-inline-end:.35rem; }
p { margin:.35rem 0; }
label, .row { display:flex; align-items:center; flex-wrap:wrap; gap:.55rem; }
input { accent-color:var(--spark-revision-mark); }
select { max-width:100%; font:inherit; color:inherit; background:var(--spark-revision-paper); padding:.3rem; }
section { color:var(--spark-text); padding:.6rem .8rem; border-inline-start:2px solid var(--spark-revision-rule);
  background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
button { min-height:38px; }
.row { margin-top:.35rem; }
.style,.prompt { max-height:24dvh; overflow:auto; white-space:pre-wrap; }
.style { max-height:7em; }
button:disabled { cursor:wait; opacity:.6; }
</style>
