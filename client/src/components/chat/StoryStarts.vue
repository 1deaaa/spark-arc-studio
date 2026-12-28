<template>
  <details ref="panel" class="starts">
    <summary><BookOpen :size="16" aria-hidden="true" />{{ t('starts.title') }}<ChevronDown :size="14" /></summary>
    <small>{{ t('starts.hint') }}</small>
    <div v-for="row in options" :key="row.id" class="entry">
      <button type="button" class="launch" :disabled="disabled" @click="select(row.value)">
        <svg viewBox="0 0 72 72" aria-hidden="true">
          <path class="wash" d="M9 27Q6 6 28 13T60 9Q69 19 63 36T65 58Q50 65 27 59T9 27Z"/>
          <path class="wash" d="M7 45Q19 18 35 30T65 17L62 46Q39 59 24 51T7 45Z"/>
          <g v-if="row.id==='umbrella'">
            <path d="M12 40Q15 16 36 16T60 40Q54 33 48 40Q36 33 24 40Q18 33 12 40ZM36 11V52Q36 63 28 58L26 54M24 39Q24 21 36 16Q48 21 48 39"/>
            <path class="trace" d="M12 17L8 27M24 7L21 14M57 12L54 19M58 47L54 57"/>
          </g>
          <g v-else-if="row.id==='signal'">
            <circle cx="37" cy="37" r="21"/>
            <ellipse cx="37" cy="37" rx="33" ry="7" transform="rotate(-26 37 37)"/>
            <path class="trace" d="M11 14H23M17 8V20M56 56H62M59 53V59"/>
          </g>
          <g v-else>
            <path d="M11 14Q33 22 61 14V21H11ZM13 21V57Q28 44 29 21M59 21V57Q44 44 43 21M13 41L21 44M59 41L51 44M11 58H61"/>
            <path class="trace" d="M36 30Q36 39 28 39Q36 39 36 49Q36 39 44 39Q36 39 36 30Z"/>
          </g>
        </svg>
        <span><strong>{{ row.value.scene }}</strong><small>{{ t('starts.'+row.id) }}</small>
          <span>{{ row.value.seed }}</span></span>
        <ArrowUpRight :size="17" aria-hidden="true" />
      </button>
      <div class="peek">
        <button type="button" class="fold" :aria-expanded="preview === row.id"
          @click="preview = preview === row.id ? '' : row.id">
          <ChevronDown :size="14" aria-hidden="true"/>{{ t('starts.peek') }}
        </button>
        <section v-if="preview === row.id" class="leaf">
          <small>{{ t('starts.prose') }}</small>
          <p>{{ row.value.novel }}</p>
          <small>{{ row.value.speaker }}</small>
          <p>{{ row.value.dialogue }}</p>
          <small>{{ t('starts.choose') }}</small>
          <ul>
            <li v-for="branch in row.value.branches" :key="branch.label">
              <CornerDownRight :size="15" aria-hidden="true"/>{{ branch.label }}
            </li>
          </ul>
          <button type="button" class="fold" :disabled="disabled" @click="select(row.value)">
            <Play :size="14" aria-hidden="true"/>{{ t('starts.tryCopy') }}
          </button>
        </section>
      </div>
    </div>
    <small>{{ catalog.source }} · {{ catalog.license }} · {{ catalog.requires }}</small>
  </details>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowUpRight, BookOpen, ChevronDown, CornerDownRight, Play } from '@lucide/vue';
import catalog from '@/examples/story-starts/catalog.json';
import type { IdeaContent } from '@/services/ideaDrafts';

defineProps<{ disabled:boolean }>();
const emit = defineEmits<{ choose:[value:unknown] }>();
const { t, locale } = useI18n();
const panel = ref<HTMLDetailsElement>();
const preview = ref('');
const files = import.meta.glob<IdeaContent>('../../examples/story-starts/*/*.idea.json',
  { eager:true, import:'default' });
const options = computed(() => {
  const language = locale?.value ?? 'zh-CN';
  return catalog.entries.flatMap(({path}) => {
    const [lang, name] = path.split('/');
    const value = files['../../examples/story-starts/'+path];
    return lang === language && value ? [{id:name.split('.')[0],value}] : [];
  });
});
function select(value:unknown) {
  emit('choose',value);
  preview.value='';
  if (panel.value) panel.value.open=false;
}
</script>

<style scoped>
.starts { font:inherit; line-height:1.65; min-width:0; color:var(--spark-revision-ink); }
summary { display:flex; align-items:center; gap:8px; color:var(--spark-revision-mark); cursor:pointer; padding-block:5px; }
summary::-webkit-details-marker { display:none; }
[open] summary svg:last-child { transform:rotate(180deg); }
.entry { border-block-end:1px dashed var(--spark-revision-rule); }
.launch { display:grid; grid-template-columns:clamp(42px,12vw,72px) minmax(0,1fr) 18px; align-items:center;
  gap:12px; width:100%; text-align:start; font:inherit; background:none; border:0; padding:12px 2px;
  overflow-wrap:anywhere; color:inherit; cursor:pointer; }
button:is(:hover,:focus-visible) { background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
.peek { padding-inline-start:calc(clamp(42px,12vw,72px) + 14px); margin:-.55em 0 .5em; overflow-wrap:anywhere; }
.fold { display:inline-flex; align-items:center; gap:.45em; color:var(--spark-revision-mark); font:inherit;
  font-size:.92em; cursor:pointer; padding:.36em .3em; text-align:start; }
.fold[aria-expanded=true] svg { transform:rotate(180deg); }
.leaf { margin:.35em 0 .8em; padding:.8em 1em; border-inline-start:1px solid var(--spark-revision-rule);
  background:linear-gradient(97deg,var(--spark-revision-wash),transparent 90%); }
.leaf p { white-space:pre-line; margin:.25em 0 .85em; }
.leaf ul { list-style:none; padding:0; margin:.35em 0 .7em; }
.leaf li { display:flex; align-items:baseline; gap:.5em; }
.leaf li svg { flex-shrink:0; }
@media(max-width:560px) { .peek { padding-inline-start:0; } }
strong { font-size:1.1rem; font-weight:500; margin-inline-end:10px; }
small { color:var(--spark-text-muted); }
.starts>small,button span span { display:block; font-size:.9rem; margin-top:5px; }
svg { color:var(--spark-revision-mark); fill:none; stroke:currentColor; stroke-width:1.65; stroke-linejoin:round; stroke-linecap:round; }
.wash { fill:currentColor; opacity:.09; stroke:none; }
@media(prefers-reduced-motion:no-preference){
  .entry,.leaf { animation:ink-in .3s ease-out both; }
  .fold svg { transition:transform .18s ease; }
  .entry:nth-of-type(2) {animation-delay:.045s}
  .entry:nth-of-type(3) {animation-delay:.09s}
  .trace { stroke-dasharray:80; }
  button:is(:hover,:focus-visible) .trace { animation:trace .6s ease-out; }
  @keyframes trace {from {stroke-dashoffset:80}}
  @keyframes ink-in {from {opacity:0;transform:translateY(4px)}}
}
</style>
