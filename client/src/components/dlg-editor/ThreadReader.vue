<template>
  <small>{{ t('threads.readerHint') }}</small>
  <ReadingLetter :active="active" :passage="copy" @line="locate" @locate="locate">
    <template #origin="{line,quote}">
      <small v-if="copy.lines[line]===quote && target(line)">
        {{ target(line)?.hit.display_path }} · {{ t('reviewDesk.location',target(line)!.hit) }}
      </small>
    </template>
  </ReadingLetter>
</template>

<script setup lang="ts">
import {computed} from 'vue';
import {useI18n} from 'vue-i18n';
import ReadingLetter from './ReadingLetter.vue';
import {readingPassage} from '@/services/readingLetter';
import type {ReadingMark,ThreadQuote} from '@/services/revealStudy';

const props=defineProps<{active:boolean;quotes:ThreadQuote[];marks:ReadingMark[]}>();
const emit=defineEmits<{locate:[key:string]}>();
const {t}=useI18n();
// 让版本区分原句相同但摘录序号不同的来信。文件里没有原稿路径、段落坐标或伏笔身份。
const copy=computed(()=>readingPassage(props.quotes.map(row=>row.position+' · '+(row.draft??row.quote))));
function target(line:number) {
  const row=props.quotes[line];
  if(!row) return;
  const mark=props.marks[row.position-1];
  if(mark?.hit.matched===row.quote) return mark;
}
function locate(line:number){
  const mark=target(line);
  if(mark) emit('locate',mark.key);
}
</script>
