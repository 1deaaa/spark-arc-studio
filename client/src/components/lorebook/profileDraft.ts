import { shallowRef } from 'vue';
import { createAutoSaveScheduler } from '@/utils/autoSaveScheduler';
import { ProfileChanged, saveCharacter, type ProfileBase } from '@/services/storyService';
import { AUTO_SAVE_DEBOUNCE_TIME } from '@/config';

export function createProfileDraft(project: string, id: number | string, initial: ProfileBase,
  saved: (value: ProfileBase, previous: ProfileBase) => void, failed: () => void) {
  let base = { name: initial.name, content: initial.content || '' };
  const conflict = shallowRef<ProfileBase>();
  let dirty = false;
  let generation = 0;
  const queue = createAutoSaveScheduler<{ value: ProfileBase; seq: number }>(async ({ value, seq }) => {
    if (conflict.value) return;
    const previous = base;
    const name = value.name.trim() || base.name;
    try {
      await saveCharacter(project, id, value.content, base, name !== base.name ? name : undefined);
    } catch (error) {
      if (!(error instanceof ProfileChanged)) throw error;
      // 后续排队输入仍基于旧稿，未经作者确认不能重新套用。
      conflict.value = error.current;
      return;
    }
    base = { name, content: value.content };
    dirty = seq !== generation;
    saved(base, previous);
  }, { delay: AUTO_SAVE_DEBOUNCE_TIME, onError: failed });

  function edit(value: ProfileBase) {
    dirty = true;
    if (!conflict.value) queue.schedule({ value: { name: value.name, content: value.content }, seq: ++generation });
  }

  function resolve(draft?: ProfileBase) {
    if (!conflict.value) return;
    queue.cancel();
    base = conflict.value;
    conflict.value = undefined;
    if (draft) {
      edit(draft);
      void queue.flush();
    } else dirty = false;
  }

  return { conflict, edit, resolve, flush: queue.flush, dirty: () => dirty };
}
