import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { fetchWithAuth } from '@/services/apiClient';
import { linkedExcerpt } from '../linkedExcerpt';
import { adaptationBrief } from '@/services/excerptDrafts';
import SearchImpacts from '../SearchImpacts.vue';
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

it('从对照返回时重新核实已存版本，失效的对照不留在原处', async () => {
  const hit = { unit_id: 'id', body_digest: 'digest', offset: 0, matched: '银', path: '码头.md',
    display_path: '码头', revision: 'rev', line: 1, column: 1, before: '', after: '' };
  const use = { excerpt: 'a', version: 1, lines: [2], locked: [], rules: [] };
  const edit = vi.fn().mockResolvedValue('returned');
  vi.mocked(fetchWithAuth)
    .mockResolvedValueOnce(Response.json({ status: 'verified', uses: [use] }))
    .mockResolvedValueOnce(Response.json({ items: [{ id: 'a', version: 1, text: '旧对白' }] }))
    .mockResolvedValueOnce(Response.json({ status: 'verified', uses: [] }));
  const view = mount(AdaptationImpact, { props: { hit, project: 'demo' },
    global: { provide: { [linkedExcerpt]: edit } } });
  for (const selector of ['button', 'section button', '.script button']) {
    await view.get(selector).trigger('click');
    await flushPromises();
  }
  expect(edit).toHaveBeenCalledWith('demo', use, expect.any(HTMLElement), expect.any(AbortSignal));
  expect(view.text()).toContain('adaptationImpact.empty');
  expect(view.text()).not.toContain('旧对白');
  view.unmount();
});

it('批量检查按页发送位置，排除无身份项并保留无法核实的缺口', async () => {
  const hit = { unit_id: 'id', body_digest: 'digest', offset: 2, matched: '银', path: '码头.md',
    display_path: '码头', revision: 'rev', line: 1, column: 3, before: '', after: '' };
  const items = [hit, { ...hit, unit_id: null }, { ...hit, offset: 5 }];
  const row = { status: 'verified', unchecked: 1, uses: [{ excerpt: 'a', lines: [], locked: [],
    rules: [{ branch: 1, field: 'cost', name: '银钥匙' }] }] };
  const fetch = vi.mocked(fetchWithAuth).mockClear();
  fetch.mockResolvedValueOnce(Response.json({ items: [row, row] }));
  const view = mount(SearchImpacts, { props: { project: 'demo', disabled: false, partial: true,
    page: { items, scanned: 1, skipped: [], next_cursor: '1:0' } } });
  expect(fetch).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body)).input.map((ref: { offset: number }) => ref.offset)).toEqual([2, 5]);
  expect(view.text().match(/adaptationImpact.unchecked/g)).toHaveLength(1);
  expect(view.text()).toContain('adaptationImpact.unverified');
  expect(view.text()).toContain('adaptationImpact.partial');
  await view.get('.impact button').trigger('click');
  expect(view.text()).toContain('银钥匙');
  expect(fetch).toHaveBeenCalledTimes(1);
  view.unmount();
});

it('只传所选位置和已存版本，不暴露路径、原文或规则名', () => {
  const hit = { unit_id: 'id', body_digest: 'digest', offset: 2, matched: '银', path: '秘密.md',
    display_path: '秘密', revision: 'rev', line: 1, column: 3, before: '原文', after: '后文' };
  const report = { status: 'verified' as const, unchecked: 2, revision: 'rev', uses: [{
    excerpt: 'a', version: 3, source_line: 1, whole: true, lines: [], locked: [],
    rules: [{ branch: 1, field: 'cost' as const, name: '银钥匙' }],
  }] };
  const data = adaptationBrief('demo', [hit, { ...hit, offset: 8 }, hit],
    [report, report, 'invalid'], [1, 2], true);
  expect(data).toEqual({
    project_name: 'demo', passages: [{ unit_id: 'id', body_digest: 'digest', offset: 8, length: 1 }],
    baseline: [[{ excerpt: 'a', version: 3 }]],
    scope: { partial: true, page_hits: 3, unresolved: 1, unchecked: 2 },
  });
});
