<template>
  <section v-if="reply.margins?.length" class="margins">
    <article v-for="(note,i) in reply.margins" :key="i" v-show="!pendingOnly || !done(i)">
      <header>
        <small>{{ t('letter.pickQuote') }} · {{ note.at+1 }}</small>
        <small v-if="readonly && done(i)">✓ {{ t('letter.resolved') }}</small>
        <button v-else-if="!readonly" :aria-pressed="done(i)" @click="emit('toggle',i)">
          {{ t(done(i) ? 'letter.reopen' : 'letter.resolve') }}
        </button>
      </header>
      <button v-if="!readonly && note.at >= lead" class="source" @click="jump(note.at)">
        <span>{{ path[note.at] }}</span><ArrowUpRight :size="15"/>
      </button>
      <blockquote v-else>{{ path[note.at] }}</blockquote>
      <slot v-if="!readonly && note.at >= lead && note.at < lead + copy.lines.length" name="origin"
        :line="note.at-lead" :quote="path[note.at]" />
      <p v-if="note.comment">{{ note.comment }}</p>
      <template v-if="note.suggestion">
        <p class="suggestion">{{ t('letter.proposal') }}　{{ note.suggestion }}</p>
        <details @toggle="toggleContext(i,$event)">
          <summary>{{ t('letter.inContext') }}</summary>
          <p v-if="note.at">{{ path[note.at-1] }}</p>
          <slot v-if="expanded.has(i) && !readonly && note.at>=lead && $slots.stage" name="stage"
            v-bind="position(note.at)" :quote="path[note.at]" :text="trying===i ? path[note.at] : note.suggestion" />
          <p v-else class="test" :key="String(trying===i)">{{ trying===i ? path[note.at] : note.suggestion }}</p>
          <p v-if="note.at+1<path.length">{{ path[note.at+1] }}</p>
          <button @click="trying=trying===i ? null : i">{{ t(trying===i ? 'letter.trySuggestion' : 'letter.tryOriginal') }}</button>
          <slot v-if="expanded.has(i) && trying!==i && !readonly && note.at>=lead && note.at<lead+copy.lines.length"
            name="revise" :line="note.at-lead" :quote="path[note.at]" :suggestion="note.suggestion" />
        </details>
      </template>
    </article>
  </section>
</template>
<script setup lang="ts">
import { computed,ref } from 'vue';
import { ArrowUpRight } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import type { ReviewedReply } from '@/services/readingBatch';
import { readingPath,type ReaderCopy } from '@/services/readingLetter';

const props = defineProps<{copy:ReaderCopy; reply:ReviewedReply; readonly?:boolean; pendingOnly?:boolean}>();
const emit = defineEmits<{toggle:[index:number]; locate:[line:number,branch:number|null]}>();
const { t } = useI18n();
const lead = computed(()=>props.copy.lead?.length ?? 0);
const path = computed(()=>readingPath(props.copy,props.reply.branch));
const trying = ref<number|null>(null);
const done = (i:number)=>props.reply.resolved?.includes(i) ?? false;
const expanded = ref(new Set<number>());
function toggleContext(index:number,event:Event) {
  if ((event.target as HTMLDetailsElement).open) expanded.value.add(index);
  else expanded.value.delete(index);
}
function position(at:number) {
  const line = at - lead.value;
  return line < props.copy.lines.length
    ? {line,branch:null} : {line:line-props.copy.lines.length,branch:props.reply.branch};
}
function jump(at:number) {
  const {line,branch} = position(at);
  emit('locate',line,branch);
}
</script>
<style scoped>
article { margin-top:10px; padding:10px 12px; border-inline-start:2px solid var(--spark-revision-rule);
  background:linear-gradient(108deg,var(--spark-revision-wash),transparent 85%); overflow-wrap:anywhere; }
header,.source { display:flex; justify-content:space-between; align-items:center; gap:8px; }
header { flex-wrap:wrap; color:var(--spark-text-muted); }
button,summary { cursor:pointer; padding:6px 0; font:inherit; text-align:start; color:var(--spark-revision-mark); border:0; background:none; }
button:hover { text-decoration:underline; text-underline-offset:.28em; }
.source { width:100%; white-space:pre-wrap; }
.source svg { flex:none; }
header button,summary,details button { font-size:14px; }
blockquote,p { margin:5px 0; white-space:pre-wrap; }
details { color:var(--spark-text-muted); }
.suggestion,.test { color:var(--spark-revision-mark); }
.test { font-size:1.06em; }
@media(prefers-reduced-motion:no-preference) {
  .test { animation:read .26s ease-out; }
  @keyframes read { from {opacity:.2; transform:translateX(-3px)} }
}
</style>
