<script setup lang="ts">
import { useId } from 'vue';
import { useI18n } from 'vue-i18n';
import PaperMotif from './PaperMotif.vue';
import MistHills from './MistHills.vue';

const mode = defineModel<'script' | 'novel'>({ required: true });
const { t } = useI18n();
const group = useId();
const formats = [
  { value: 'script', art: 'structure', title: 'modeScript' },
  { value: 'novel', art: 'production', title: 'modeNovel' },
] as const;
</script>

<template>
  <fieldset>
    <legend>{{ t('components.projectCreateModal.modeLabel') }}</legend>
    <div class="formats">
      <label v-for="option in formats" :key="option.value">
        <input type="radio" :name="group" v-model="mode" :value="option.value" />
        <PaperMotif :name="option.art" />
        {{ t('components.projectCreateModal.' + option.title) }}
      </label>
    </div>
    <figure aria-live="polite" aria-atomic="true">
      <MistHills class="hills" />
      <figcaption>{{ t('components.projectCreateModal.sample') }}</figcaption>
      <p :key="mode">{{ t(mode === 'script' ? 'components.projectCreateModal.scriptSample' : 'components.projectCreateModal.novelSample') }}</p>
    </figure>
    <details>
      <summary>{{ t('components.projectCreateModal.fixed') }}</summary>
      <p>{{ t(mode === 'script' ? 'components.projectCreateModal.scriptDescription' : 'components.projectCreateModal.novelDescription') }}</p>
      <p>{{ t('components.projectCreateModal.immutableNotice') }}</p>
    </details>
  </fieldset>
</template>

<style scoped>
fieldset { min-width:0; border:0; padding:0; margin:0; color:var(--spark-text); }
legend,figcaption { font-size:14px; color:var(--spark-revision-mark); }
.formats { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); margin-block:6px; }
label {
  display:flex; align-items:center; justify-content:center; gap:6px;
  min-height:46px; padding:4px; cursor:pointer; border-block-end:2px solid transparent;
}
input { margin:0; accent-color:var(--spark-revision-mark); }
.formats .motif { width:29px; height:29px; flex:none; }
label:has(:checked) {
  background:linear-gradient(100deg,transparent,var(--spark-revision-wash),transparent);
  color:var(--spark-revision-mark); border-color:currentColor; font-weight:600;
}
label:has(:focus-visible) { outline:2px solid var(--spark-revision-mark); }
figure { position:relative; isolation:isolate; overflow:hidden; padding:14px; margin:0; min-height:8em; }
.hills { position:absolute; z-index:-1; inset:auto 0 -10% auto; width:74%; height:110%; opacity:.36; color:var(--spark-revision-mark); }
p { margin:.45em 0 0; line-height:1.7; overflow-wrap:anywhere; }
figure p { white-space:pre-line; font-size:16px; }
details { border-top:1px dashed var(--spark-revision-rule); padding-top:10px; font-size:14px; }
summary { cursor:pointer; color:var(--spark-revision-mark); }
@media (prefers-reduced-motion:no-preference) {
  figure p { animation:ink-in .32s ease-out; }
  @keyframes ink-in { from { opacity:.15; transform:translateY(3px); } }
}
</style>
