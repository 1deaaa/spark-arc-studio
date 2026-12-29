<template>
  <details class="locator">
    <summary>{{ t('playtest.locate') }}</summary>
    <label>{{ t('playtest.pasteLocator') }}
      <textarea v-model="raw" rows="2" :maxlength="locatorLimit" spellcheck="false" />
    </label>
    <template v-if="locator">
      <small>{{ [locator.scene, ...locator.choices].join(' → ') }}</small>
      <p v-if="locator.note">{{ locator.note }}</p>
      <template v-if="!hits.length">
        <p role="status">{{ t('playtest.noHit') }}</p>
        <blockquote>{{ locator.speaker }} · {{ locator.text }}</blockquote>
        <details v-if="locator.speaker" :key="raw" @toggle="compare=($event.currentTarget as HTMLDetailsElement).open">
          <summary>{{ t('playtest.compareDraft') }}</summary>
          <template v-if="compare">
            <p>{{ t('playtest.compareScope') }}</p>
            <input v-model="query" type="search" :placeholder="t('playtest.filterDraft')" :aria-label="t('playtest.filterDraft')" />
            <small role="status">{{ t('playtest.otherLines',{count:filtered.length}) }}</small>
            <button v-for="{hit,diff} in visible" :key="hit.path.join('.')" type="button" @click="select(hit)">
              <small>{{ hit.path.join(' › ') }} · {{ hit.node.speaker || hit.node.chr }}</small>
              <small v-if="hit.before">… {{ hit.before }}</small>
              <span class="revision"><small>{{ t('playtest.oldQuote') }}</small>{{ diff.prefix }}<del>{{ diff.removed }}</del>{{ diff.suffix }}</span>
              <span class="revision"><small>{{ t('playtest.newQuote') }}</small>{{ diff.prefix }}<ins>{{ diff.inserted }}</ins>{{ diff.suffix }}</span>
              <strong v-if="hit.option">↳ {{ hit.option.optn || '#' + ((locator.via ?? 0) + 1) }}</strong>
              <small v-if="hit.after">{{ hit.after }} …</small>
              <span>{{ t(hit.option ? 'playtest.openOption' : 'playtest.openLine') }} →</span>
            </button>
            <button v-if="filtered.length>limit" type="button" @click="limit+=pageSize">{{ t('playtest.moreLines') }}</button>
          </template>
        </details>
        <details v-if="locator.speaker && locator.text.trim()" :key="'move:'+raw"
          @toggle="searchMoved=($event.currentTarget as HTMLDetailsElement).open">
          <summary>{{ t('playtest.findMoved') }}</summary>
          <template v-if="searchMoved">
            <small role="status">{{ t('playtest.movedScope',{count:moved.length}) }}</small>
          </template>
        </details>
      </template>
      <small v-else role="status">{{ t('playtest.confirmHit', { count: hits.length }) }}</small>
      <template v-if="hits.length || movedPage.length">
        <button v-for="hit in hits.length ? hits : movedPage" :key="hit.path.join('.')" type="button" @click="select(hit)">
          <strong v-if="!hits.length">{{ [hit.scene.scene,...hit.choices].join(' → ') }}</strong>
          <small>{{ hit.path.join(' › ') }} · {{ hit.node.speaker || hit.node.chr }}</small>
          <small v-if="hit.before">… {{ hit.before }}</small>
          <strong>{{ hit.node.txt }}</strong>
          <strong v-if="hit.option">↳ {{ hit.option.optn || '#' + ((locator.via ?? 0) + 1) }}</strong>
          <small v-if="hit.after">{{ hit.after }} …</small>
          <span>{{ t(hit.option ? 'playtest.openOption' : 'playtest.openLine') }} →</span>
        </button>
        <button v-if="moved.length>moveLimit" type="button" @click="moveLimit+=pageSize">{{ t('playtest.moreLines') }}</button>
      </template>
    </template>
    <p v-else-if="raw" role="alert">{{ t('playtest.invalidLocator') }}</p>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '@/components/stores/sceneStore';
import { compareDialogue } from '@/services/storyComparison';
import { compareInDraft, relocatedLines, parseLocator, locateInDraft, locatorLimit } from '@/services/playtestLocator';

const { t } = useI18n();
const emit = defineEmits<{ located: [] }>();
const store = useSceneStore();
const raw = ref('');
watch(() => store.currentFilePath, () => { raw.value = ''; });
const locator = computed(() => parseLocator(raw.value));
const hits = computed(() => locator.value && Array.isArray(store.scriptData)
  ? locateInDraft(store.scriptData, locator.value) : []);
const pageSize=6;
const limit=ref(pageSize);
const query=ref('');
const compare=ref(false);
const searchMoved=ref(false);
const moveLimit=ref(pageSize);
const moved=computed(()=>searchMoved.value && !hits.value.length && locator.value && Array.isArray(store.scriptData)
  ? relocatedLines(store.scriptData,locator.value) : []);
const movedPage=computed(()=>moved.value.slice(0,moveLimit.value));
watch(raw,()=>{ searchMoved.value=false; moveLimit.value=pageSize; compare.value=false; query.value=''; limit.value=pageSize; });
watch(query,()=>{ limit.value=pageSize; });
const alternatives=computed(()=>compare.value && !hits.value.length && locator.value && Array.isArray(store.scriptData)
  ? compareInDraft(store.scriptData,locator.value) : []);
const filtered=computed(()=>{
  const term=query.value.trim().toLowerCase();
  return alternatives.value.filter(hit=>!term || [hit.before,hit.node.txt,hit.after].some(text=>text?.toLowerCase().includes(term)));
});
const visible=computed(()=>filtered.value.slice(0,limit.value).map(hit=>({
  hit, diff:compareDialogue(locator.value?.text ?? '',hit.node.txt),
})));
function select(hit: typeof hits.value[number]) {
  if (!hits.value.includes(hit) && !movedPage.value.includes(hit) && !visible.value.some(row=>row.hit===hit)) return;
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
input, textarea, button { box-sizing:border-box; width:100%; padding:.65rem; font:inherit; color:inherit;
  background:color-mix(in srgb,var(--accent-color) 4%, transparent);
  border:1px solid color-mix(in srgb,var(--accent-color) 25%, transparent); border-radius:10px; }
button { text-align:start; cursor:pointer; white-space:normal; }
button:hover, button:focus-visible { border-color:var(--accent-color); }
small { opacity:.8; }
blockquote { margin:8px 0; padding:8px 12px; border-inline-start:2px solid var(--spark-revision-mark);
  background:linear-gradient(110deg,var(--spark-revision-wash),transparent); white-space:pre-wrap; }
.revision {color:inherit;white-space:pre-wrap;}
.revision small {display:block; color:var(--spark-text-muted);}
ins,del {background:var(--spark-revision-wash); text-decoration-thickness:1px;}
ins {color:var(--spark-revision-mark); text-underline-offset:4px;}
input {min-width:0;margin-bottom:5px;}
span { color:var(--accent-color); }
</style>
