import { expect, it, vi } from 'vitest';
import { createProfileDraft } from '../profileDraft';
import { ProfileChanged, saveCharacter } from '@/services/storyService';

vi.mock('@/services/storyService', () => ({
  saveCharacter: vi.fn(),
  ProfileChanged: class extends Error { constructor(readonly current: object) { super(); } },
}));
vi.mock('@/config', () => ({ AUTO_SAVE_DEBOUNCE_TIME: 500 }));

it('冲突后停止自动回写，主动合并仍要核对刚看到的版本', async () => {
  const base = { name: '灯', content: '旧' };
  const latest = { name: '灯', content: '已采纳' };
  const draft = createProfileDraft('海', 0, base, vi.fn(), vi.fn());
  const save = vi.mocked(saveCharacter).mockReset().mockRejectedValueOnce(new ProfileChanged(latest));
  draft.edit({ ...base, content: '我' });
  await draft.flush();
  draft.edit({ ...base, content: '我的草稿' });
  await draft.flush();
  expect(save).toHaveBeenCalledTimes(1);
  expect(draft.conflict.value).toEqual(latest);
  save.mockResolvedValue({ success: true });
  draft.resolve({ ...base, content: '合并' });
  await draft.flush();
  expect(save).toHaveBeenLastCalledWith('海', 0, '合并', latest, undefined);
  expect(draft.dirty()).toBe(false);
});

it('串行保存以实际成功的上一稿为基准，放弃草稿不产生额外请求', async () => {
  const base = { name: '青', content: '旧' };
  const next = { name: '青', content: '新' };
  const draft = createProfileDraft('山', 3, base, vi.fn(), vi.fn());
  const save = vi.mocked(saveCharacter).mockReset().mockResolvedValueOnce({ success: true })
    .mockRejectedValueOnce(new ProfileChanged({ ...next, content: '他处' }));
  draft.edit(next);
  const first = draft.flush();
  draft.edit({ ...next, content: '再写' });
  await Promise.all([first, draft.flush()]);
  expect(save).toHaveBeenLastCalledWith('山', 3, '再写', next, undefined);
  draft.resolve();
  await draft.flush();
  expect(save).toHaveBeenCalledTimes(2);
  expect(draft.dirty()).toBe(false);
});
