import {computed,ref,shallowReactive} from 'vue';
import {fetchWithAuth, getUserId} from '@/services/apiClient';
import {AUTO_SAVE_DEBOUNCE_TIME} from '@/config';

const fileName = '世界观.txt';
type Draft = { project:string; owner:ReturnType<typeof getUserId>; content:string };

export function useWorldDocument(current:()=>string|null|undefined, cache:()=>void) {
  const worldview = ref('');
  const worldviewSaveStatus = ref<'idle'|'dirty'|'saving'|'saved'|'error'>('idle');
  const unsaved = new Map<string,Draft>();
  type Version = {owner:Draft['owner'];revision:string};
  const saved = shallowReactive(new Map<string,Version>());
  const worldBase=computed(()=>{
    const version=saved.get(current() ?? '');
    return version && version.owner===getUserId() && worldviewSaveStatus.value==='saved' ? version.revision : '';
  });
  const conflicts = shallowReactive(new Map<string,Version & {content:string}>());
  const conflict = computed(()=>{
    const row=conflicts.get(current() ?? '');
    return row && row.owner===getUserId() ? row : undefined;
  });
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
      const blocked=conflicts.get(draft.project);
      if (blocked && blocked.owner===draft.owner) return;
      const base=saved.get(draft.project);
      if (active(draft)) worldviewSaveStatus.value='saving';
      try {
        const response = await fetchWithAuth('/api/lorebooks', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({projectName:draft.project,fileName,content:draft.content,
            revision:base && base.owner===draft.owner ? base.revision : ''}),
        });
        if (response.status===409) {
          const {current:remote}=await response.json();
          if (typeof remote?.content==='string' && typeof remote.revision==='string') {
            conflicts.set(draft.project,{...remote,owner:draft.owner});
            if (active(draft)) worldviewSaveStatus.value='error';
            return;
          }
        }
        if (!response.ok) throw new Error(String(response.status));
        const result=await response.json();
        if (typeof result.revision==='string') saved.set(draft.project,{owner:draft.owner,revision:result.revision});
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
    if (conflict.value) worldviewSaveStatus.value='error';
    else timer=setTimeout(flush,AUTO_SAVE_DEBOUNCE_TIME);
  }

  function resolveConflict(useLocal:boolean) {
    const project=current();
    const remote=conflict.value;
    if (!project || !remote) return;
    conflicts.delete(project);
    saved.set(project,{owner:remote.owner,revision:remote.revision});
    if (useLocal) {
      onWorldviewInput();
      flush();
    } else {
      if (scheduled?.project===project) scheduled=undefined;
      unsaved.delete(project);
      worldview.value=remote.content;
      cache();
      void loadWorldview();
    }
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
      const {content:text,revision:base} = response.ok ? await response.json() : {content:'',revision:''};
      if (!valid()) return;
      if (typeof text!=='string') throw new Error('world_content');
      saved.set(project,{owner,revision:base ?? ''});
      conflicts.delete(project);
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

  return {worldBase,conflict,resolveConflict,appendStream,worldview,worldviewSaveStatus,loadWorldview,onWorldviewInput,leave,startStream};
}
