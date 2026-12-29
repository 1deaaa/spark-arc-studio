<template>
  <div class="origin">
    <button type="button" :aria-expanded="open" :disabled="busy" @click="toggle">
      <BookOpen :size="14" aria-hidden="true" />{{ t('sourceAudit.trace') }}
    </button>
    <div v-if="open" aria-live="polite" class="paper">
      <small v-if="pending">{{ t('excerpt.loading') }}</small>
      <small v-else-if="error || !group">{{ t(error || 'sourceAudit.unavailable') }}</small>
      <template v-else>
        <small>{{ t(group.line === null ? 'sourceAudit.passage' : 'sourceAudit.linked') }} ·
          {{ t('sourceAudit.' + group.status) }}</small>
        <template v-if="origin">
          <p>{{ group.display_path || origin.display_path }} · {{ t('reviewDesk.location',origin) }}</p>
          <blockquote>{{ origin.before }}<mark>{{ origin.matched }}</mark>{{ origin.after }}</blockquote>
          <button type="button" :disabled="busy" @click="emit('source',origin)">
            {{ t('excerpt.returnToSource') }}<ArrowUpRight :size="14" aria-hidden="true" />
          </button>
        </template>
        <small v-else>{{ t('sourceAudit.hint') }}</small>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowUpRight, BookOpen } from '@lucide/vue';
import { useExcerptAudit } from '@/composables/useExcerptAudit';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import type { NovelHit } from '@/services/novelSearch';

const props = defineProps<{project:string; item:SavedExcerpt; busy:boolean; line:number; quote:string}>();
const emit = defineEmits<{source:[hit:NovelHit]}>();
const { t } = useI18n();
const { open,pending,error,sources,toggle,close } = useExcerptAudit(props);
watch([() => props.line, () => props.quote],close,{flush:'sync'});
const group = computed(() => sources.value.find(source =>
  source.rows.some(row => row.index === props.line && row.text.trim() === props.quote)));
const origin = computed(() => group.value?.confirmed ? group.value.current ?? group.value.hit : undefined);
</script>

<style scoped>
.origin { min-width:0; overflow-wrap:anywhere; }
button { cursor:pointer; display:inline-flex; align-items:center; gap:.4em; color:var(--spark-revision-mark);
  background:transparent; border:none; padding:.45em 0; font:inherit; }
.paper { margin-block:.35em .6em; border-inline-start:2px solid var(--spark-revision-mark); padding:.4em .8em;
  background:linear-gradient(108deg,var(--spark-revision-wash),transparent); }
small { color:var(--spark-text-muted); display:block; }
blockquote { margin:.45em 0; white-space:pre-wrap; max-height:14em; overflow:auto; line-height:1.85; }
mark { color:var(--spark-revision-mark); background:var(--spark-revision-wash); }
</style>
