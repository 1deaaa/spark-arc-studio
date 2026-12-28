import {ref} from 'vue';
import {fetchWithAuth, getUserId} from '@/services/apiClient';
import {AUTO_SAVE_DEBOUNCE_TIME} from '@/config';

const fileName = '世界观.txt';
type Draft = { project:string; owner:ReturnType<typeof getUserId>; content:string };

export function useWorldDocument(current:()=>string|null|undefined, cache:()=>void) {
  const worldview = ref('');
  const worldviewSaveStatus = ref<'idle'|'dirty'|'saving'|'saved'|'error'>('idle');
  const unsaved = new Map<string,Draft>();
  let revision = 0;
  let streamRevision = -1;
  let timer:ReturnType<typeof setTimeout>|undefined;
  let scheduled:Draft|undefined;
  let writes = Promise.resolve();
  const active = (draft:Draft) => draft.project===current() && draft.owner===getUserId();

  function flush() {
    clearTimeout(timer);
    const draft = scheduled;
    scheduled = undefined;
    if (!draft) return;
    writes = writes.then(async () => {
      if (draft.owner!==getUserId() || unsaved.get(draft.project)!==draft) return;
      if (active(draft)) worldviewSaveStatus.value='saving';
      try {
        const response = await fetchWithAuth('/api/lorebooks', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({projectName:draft.project,fileName,content:draft.content}),
        });
        if (!response.ok) throw new Error(String(response.status));
        await response.json();
        if (unsaved.get(draft.project)!==draft) return;
        unsaved.delete(draft.project);
        if (active(draft)) worldviewSaveStatus.value='saved';
      } catch {
        if (active(draft) && unsaved.get(draft.project)===draft) worldviewSaveStatus.value='error';
      }
    });
  }

  function onWorldviewInput() {
    const project = current();
    if (!project) return;
    revision++;
    if (scheduled?.project!==project) flush();
    scheduled = {project,owner:getUserId(),content:worldview.value};
    unsaved.set(project,scheduled);
    worldviewSaveStatus.value='dirty';
    cache();
    clearTimeout(timer);
    timer=setTimeout(flush,AUTO_SAVE_DEBOUNCE_TIME);
  }

  function leave() {
    revision++;
    flush();
    worldviewSaveStatus.value='idle';
    worldview.value='';
  }

  async function loadWorldview() {
    const project = current();
    if (!project) return;
    const owner = getUserId();
    const ticket = ++revision;
    const valid = () => ticket===revision && current()===project && owner===getUserId();
    flush();
    await writes;
    if (!valid()) return;
    // 回到同一项目时，保留仍未成功送达的编辑，避免被旧版覆盖。
    const pending = unsaved.get(project);
    if (pending && active(pending)) {
      worldview.value=pending.content;
      worldviewSaveStatus.value='error';
      return;
    }
    try {
      const response = await fetchWithAuth('/api/lorebooks/'+encodeURIComponent(project)+'/'+fileName);
      if (!response.ok && response.status!==404) throw new Error(String(response.status));
      const text = response.ok ? (await response.json()).content : '';
      if (!valid()) return;
      if (typeof text!=='string') throw new Error('world_content');
      worldview.value=text;
      worldviewSaveStatus.value=response.ok ? 'saved' : 'idle';
      cache();
    } catch {
      if (valid()) worldviewSaveStatus.value='error';
    }
  }

  function startStream() {
    revision++;
    const project = current();
    if (!project || unsaved.has(project)) return;
    streamRevision=revision;
    worldviewSaveStatus.value='saving';
    worldview.value='';
  }
  function appendStream(text:string) {
    if (revision===streamRevision) worldview.value+=text;
  }

  return {appendStream,worldview,worldviewSaveStatus,loadWorldview,onWorldviewInput,leave,startStream};
}
