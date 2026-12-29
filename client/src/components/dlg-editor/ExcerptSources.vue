<template>
  <section class="audit">
    <button :disabled="busy || pending" :aria-expanded="open" @click="toggle">
      {{ t(pending ? 'excerpt.loading' : 'sourceAudit.title') }} {{ open ? '−' : '+' }}
    </button>
    <div v-if="open" aria-live="polite">
      <p v-if="error">{{ t(error) }}</p>
      <template v-else-if="groups.length">
        <p>{{ t('sourceAudit.summary', { count: attention, total: groups.length }) }}</p>
        <SourceAssets v-if="attention || item.shots?.some(s=>s.line===null) || item.cues?.some(c=>c.line===null)"
          :item="item" :payload="payload" :lines="uncertainLines" :busy="busy"
          @visit="(index, language) => emit('visit',index,language)" @detached="emit('detached',$event)" />
        <ExcerptReviewBrief :item="item" :checks="sources" :busy="busy"
          @draft="emit('draft',$event)" @compare="(hit,line)=>emit('compare',hit,line)" />
        <ExcerptEvidence :project="project" :source="source" :dialogue="dialogue" :busy="busy" @source="emit('source',$event)" />
        <div class="list">
          <article v-for="group in groups" :key="group.line ?? 'base'" :class="{ ok: group.confirmed }">
            <strong>{{ t(`sourceAudit.${group.status}`) }}</strong>
            <small>{{ group.hit.display_path }} · {{ group.hit.line }}
              <b v-if="group.current && (group.hit.line !== group.current.line || group.hit.display_path !== group.current.display_path)">
                → {{ group.current.display_path }} · {{ group.current.line }}
              </b>
              <b v-else-if="group.display_path && group.hit.display_path !== group.display_path"> → {{ group.display_path }}</b>
            </small>
            <blockquote v-if="group.current && group.status === 'candidate'">
              <del>{{ group.hit.matched }}</del>
              <ins>{{ group.current.matched }}</ins>
            </blockquote>
            <blockquote v-else>{{ group.hit.matched }}</blockquote>
            <button v-if="group.current && group.status === 'candidate'" :disabled="busy"
              @click="emit('compare', group.current, group.line)">{{ t('sourceAudit.preview') }}</button>
            <button v-if="group.current || group.confirmed" :disabled="busy" @click="emit('source', group.current ?? group.hit)">
              {{ t(group.current ? 'sourceAudit.locate' : 'excerpt.returnToSource') }}
            </button>
            <SourceMatches v-if="group.hit.unit_id && group.hit.body_digest && !['missing','unavailable','legacy'].includes(group.status)"
              :project="project" :item="item" :line="group.line" :hit="group.hit" :busy="busy"
              @source="emit('source',$event)" @relink="emit('relink',$event)" />
            <button v-for="row in group.rows" :key="row.id" class="cue" :aria-pressed="current === row.index"
              :disabled="busy" @click="emit('seek', row.index)">
              <span>▶ {{ row.id + 1 }} · {{ row.text }}</span>
              <small v-if="row.art">{{ row.art }}</small>
            </button>
          </article>
        </div>
        <p v-if="attention">{{ t('sourceAudit.hint') }}</p>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import ExcerptReviewBrief from './ExcerptReviewBrief.vue';
import SourceAssets from './SourceAssets.vue';
import ExcerptEvidence from './ExcerptEvidence.vue';
import { useExcerptAudit } from '@/composables/useExcerptAudit';
import SourceMatches from './SourceMatches.vue';
import type { RelinkSource, SavedExcerpt } from '@/services/excerptDrafts';
import { describeShot, type LineSuggestion } from '@/services/excerptScene';
import { indexPresentationAssets } from '@/utils/playerPresentation';
import type { PresentationPayload } from '@/services/presentationService';
import type { NovelHit } from '@/services/novelSearch';

const props = defineProps<{ project: string; item: SavedExcerpt; current: number; busy: boolean; payload?: PresentationPayload }>();
const emit = defineEmits<{ draft:[suggestions:LineSuggestion[]]; relink:[request:RelinkSource]; visit:[index:number,language?:string]; detached:[index:number]; seek: [index: number]; source: [hit: NovelHit]; compare: [hit: NovelHit, line: number | null] }>();
const { t } = useI18n();
const { open,pending,error,sources,toggle } = useExcerptAudit(props);
const attention = computed(() => groups.value.filter(c => !c.confirmed).length);
const groups = computed(() => {
  const { shots = [] } = props.item;
  const resolve = indexPresentationAssets(props.payload?.manifest?.assets ?? {});
  const art = new Map(shots.map(s => [s.line, describeShot(s, resolve)]));
  return sources.value.map(check => ({
    ...check,
    rows: check.rows.map(row => ({...row, art:art.get(row.id)})),
  })).sort((a, b) => Number(a.confirmed) - Number(b.confirmed));
});
const uncertainLines = computed(() => new Set(groups.value.flatMap(group =>
  group.confirmed ? [] : group.rows.map(row => row.id))));
const currentGroup = computed(() => groups.value.find(entry => entry.rows.some(row => row.index === props.current)));
const dialogue = computed(() => currentGroup.value?.rows.find(row => row.index === props.current)?.text ?? '');
const source = computed(() => currentGroup.value?.confirmed
  ? currentGroup.value.current ?? currentGroup.value.hit : undefined);
</script>

<style scoped>
.audit { display: grid; gap: 4px; font-size: .86rem; color: var(--spark-revision-ink); }
.list { display: grid; gap: 10px; max-height: 48vh; overflow-y: auto; }
article { border-left: 3px solid var(--spark-stage-lilac); padding: 12px; background: color-mix(in srgb, var(--spark-stage-lilac) 11%, var(--spark-revision-paper)); border-radius: 3px 12px 12px 3px; }
article.ok { border-color: var(--spark-revision-rule); background: var(--spark-revision-paper); }
small { display: block; margin-top: 4px; }
blockquote { margin: 10px 0; font: 1rem/1.6 var(--spark-font); white-space: pre-line; max-height: 6em; overflow: auto; }
del, ins { display: block; padding: 4px 8px; border-inline-start: 2px solid currentColor; }
del { color: var(--spark-revision-cut); background: color-mix(in srgb, var(--spark-danger) 6%, var(--spark-revision-paper)); }
ins { font-weight: 600; color: var(--spark-revision-mark); background: var(--spark-revision-wash); text-decoration: none; }
article button:not(.cue) + button:not(.cue) { margin-inline-start: 4px; }
article button:not(.cue):first-of-type { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
.audit .cue { display: block; text-align: left; width: 100%; padding: 9px 12px; margin-top: 6px; color: var(--spark-revision-ink);
  border: none; border-radius: 8px; background: var(--spark-revision-paper); cursor: pointer; transition: background .18s, color .18s; }
.audit .cue[aria-pressed=true] { color:var(--spark-revision-mark); background:var(--action-paper);
  box-shadow:inset 2px 0 var(--spark-revision-mark); }
button { padding: 7px; border: 1px solid var(--spark-revision-rule); color: inherit; background: transparent; border-radius: 10px; cursor: pointer; }
@media (prefers-reduced-motion: reduce) { .audit .cue { transition: none; } }
</style>
