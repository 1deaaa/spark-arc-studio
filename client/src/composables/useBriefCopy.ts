import {ref,watch,type Ref} from 'vue';

// 复制只在点击时发生。切换委托后不沿用上一次异步写入的提示。
export function useBriefCopy(brief:Readonly<Ref<string>>) {
  const expanded=ref(false);
  const copied=ref(false);
  const manual=ref(false);
  let revision=0;
  watch(brief,()=>{
    revision++;
    copied.value=manual.value=false;
  },{flush:'sync'});
  function selectText(event:Event) { (event.target as HTMLTextAreaElement).select(); }
  async function copy() {
    if (!brief.value) return;
    const at=++revision;
    copied.value=manual.value=false;
    try {
      await navigator.clipboard.writeText(brief.value);
      if (revision===at) copied.value=true;
    } catch {
      if (revision===at) manual.value=expanded.value=true;
    }
  }
  return {expanded,copied,manual,selectText,copy};
}
