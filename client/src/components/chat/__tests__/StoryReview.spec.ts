import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { gameBaseline, gameDigest } from '@/services/gameReport';
import { downloadBlob } from '@/utils/downloadBlob';
import { parseReview, type ReviewNote } from '@/services/storyReview';
import StoryReview from '../StoryReview.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));

it('反馈仅导出已答复项，并锁定原审阅版本，拒绝错配的说明', async () => {
  const draft = { source: '原稿', intent: '原意', routes: [{ id: 'a', choices: [] }] };
  const baseline = await gameBaseline(draft.source, draft.routes, draft.intent);
  const note: ReviewNote = {
    route: 'a', scene: '河岸', step: 0, line: 2, reason: '动机', question: '还留着吗？',
    references: [{ kind: 'novel', line: 1, column: 1, length: 2, digest: 'a'.repeat(64), quote: '私稿' }],
  };
  const notes = [note, { ...note, reason: '即兴', references: [] }];
  const review = parseReview({ id: await gameDigest([baseline, notes]), notes }, draft.routes);
  const props = { draft, review, stale: false, busy: false };
  const view = mount(StoryReview, { props });
  await vi.waitFor(() => expect(view.text()).toContain('私稿'));
  const button = (name: string) => view.findAll('button').find(item => item.text() === 'storyReview.' + name)!;
  await button('jump').trigger('click');
  expect(view.emitted('jump')).toEqual([[note]]);
  await button('revise').trigger('click');
  await view.get('textarea').setValue('保留沉默');
  await view.setProps({ stale: true });
  expect(button('jump').element.disabled).toBe(true);
  await button('download').trigger('click');
  const [blob] = vi.mocked(downloadBlob).mock.lastCall!;
  expect(JSON.parse(await blob.text())).toEqual({ format: 'sparkarc.feedback.v1', baseline, review_id: review.id,
    answers: [{ index: 0, scene: '河岸', route: 'a', line: 2, verdict: 'revise', text: '保留沉默' }] });
  const mismatch = mount(StoryReview, { props: { ...props, draft: { ...draft, source: '新稿' } } });
  await vi.waitFor(() => expect(mismatch.text()).toContain('storyReview.mismatch'));
  expect(mismatch.text()).not.toContain('私稿');
});
