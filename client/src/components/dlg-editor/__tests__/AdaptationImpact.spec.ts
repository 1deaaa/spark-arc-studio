import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { fetchWithAuth } from '@/services/apiClient';
import AdaptationImpact from '../AdaptationImpact.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: vi.fn() }));

it('展开才发送选段身份，按码点计数，拒绝对照已变更的改编', async () => {
  const hit = { unit_id: 'id', body_digest: 'digest', offset: 2, matched: '🌊银', path: '码头.md',
    display_path: '码头', revision: 'rev', line: 1, column: 3, before: '', after: '' };
  const fetch = vi.mocked(fetchWithAuth);
  fetch.mockResolvedValueOnce(Response.json({ status: 'verified', uses: [{ excerpt: 'a', version: 1,
    lines: [1], locked: [1], rules: [{ branch: 1, field: 'cost', name: '银钥匙' }] }] }))
    .mockResolvedValueOnce(Response.json({ items: [{ id: 'a', version: 2, text: '新版对白' }] }));
  const view = mount(AdaptationImpact, { props: { hit, project: 'demo' } });
  expect(fetch).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({
    unit_id: 'id', body_digest: 'digest', offset: 2, length: 2,
  });
  expect(view.text()).toContain('银钥匙');
  await view.get('section button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('adaptationImpact.stale');
  expect(view.text()).not.toContain('新版对白');
  view.unmount();
});
