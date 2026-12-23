<template>
  <section class="audit">
    <button :disabled="busy || pending" :aria-expanded="open" @click="toggle">
      {{ t(pending ? 'excerpt.loading' : 'sourceAudit.title') }} {{ open ? '−' : '+' }}
    </button>
    <div v-if="open" aria-live="polite">
      <p v-if="error">{{ t(error) }}</p>
      <template v-else-if="groups.length">
        <p>{{ t('sourceAudit.summary', { count: attention, total: groups.length }) }}</p>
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
import { computed, onBeforeUnmount, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { checkExcerptSources, type SourceCheck, type SavedExcerpt } from '@/services/excerptDrafts';
import { describeShot, excerptRows } from '@/services/excerptScene';
import { indexPresentationAssets } from '@/utils/playerPresentation';
import type { PresentationPayload } from '@/services/presentationService';
import type { NovelHit } from '@/services/novelSearch';

const props = defineProps<{ project: string; item: SavedExcerpt; current: number; busy: boolean; payload?: PresentationPayload }>();
const emit = defineEmits<{ seek: [index: number]; source: [hit: NovelHit]; compare: [hit: NovelHit, line: number | null] }>();
const { t } = useI18n();
const open = ref(false);
const pending = ref(false);
const error = ref('');
const checks = ref<SourceCheck[]>([]);
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());

async function toggle() {
  open.value = !open.value;
  if (!open.value) return;
  pending.value = true;
  error.value = '';
  checks.value = [];
  try {
    checks.value = await checkExcerptSources(props.project, props.item, controller.signal);
  } catch (e) {
    error.value = e instanceof Error && e.message === '409' ? 'excerpt.conflict' : 'sourceAudit.failed';
  } finally {
    pending.value = false;
  }
}

const attention = computed(() => groups.value.filter(c => !c.confirmed).length);
const groups = computed(() => {
  const { hit, line_sources: links = {}, text, shots = [] } = props.item;
  const resolve = indexPresentationAssets(props.payload?.manifest?.assets ?? {});
  const art = new Map(shots.map(s => [s.line, describeShot(s, resolve)]));
  const rows = excerptRows(text).map((row, index) => ({ ...row, index, art: art.get(row.id) }));
  return checks.value.map(check => ({
    ...check,
    confirmed: check.status === 'verified' || check.status === 'intact',
    hit: check.line === null ? hit : links[check.line],
    rows: rows.filter(row => check.line === null ? !links[row.id] : row.id === check.line),
  })).sort((a, b) => Number(a.confirmed) - Number(b.confirmed));
});
</script>

<style scoped>
.audit { display: grid; gap: 4px; font-size: .86rem; color: #234948; }
.list { display: grid; gap: 10px; max-height: 48vh; overflow-y: auto; }
article { border-left: 3px solid #c4793b; padding: 12px; background: #fff2df; border-radius: 3px 12px 12px 3px; }
article.ok { border-color: #38837c; background: #eef7f4; }
small { display: block; margin-top: 4px; }
blockquote { margin: 10px 0; font: italic 1rem/1.6 serif; white-space: pre-line; max-height: 6em; overflow: auto; }
del, ins { display: block; padding: 4px 8px; border-inline-start: 2px solid currentColor; }
del { color: #8e3e2d; background: #ffe6df; }
ins { color: #12584e; background: #ddf6ea; text-decoration: none; }
article button:not(.cue) + button:not(.cue) { margin-inline-start: 4px; }
article button:not(.cue):first-of-type { background: #194e4b; color: white; }
.audit .cue { display: block; text-align: left; width: 100%; padding: 9px 12px; margin-top: 6px; color: #24504b;
  border: none; border-radius: 8px; background: #ffffffcc; cursor: pointer; transition: background .18s, color .18s; }
.audit .cue[aria-pressed=true] { color: white; background: #17615e; }
button { padding: 7px; border: 1px solid #528982; color: inherit; background: transparent; border-radius: 10px; cursor: pointer; }
@media (prefers-reduced-motion: reduce) { .audit .cue { transition: none; } }
</style>
