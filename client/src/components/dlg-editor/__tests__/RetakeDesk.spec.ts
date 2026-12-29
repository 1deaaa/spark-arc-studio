import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { fetchWithAuth } from '@/services/apiClient';
import { returnedTranslations, translationForm, retakePlan, takeFields } from '@/services/recordingSheet';
import { downloadBlob } from '@/utils/downloadBlob';
import BookRetakes from '../BookRetakes.vue';
import RetakeDesk from '../RetakeDesk.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: vi.fn() }));
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));

const script = { speaker:'澄', text:'别走', fork:true, branches:[
  { label:'回家', outcome:'好' }, { label:'留在这里', outcome:'好' },
] };
const take = { ...takeFields(), actor:'私人姓名', pronunciation:'私人读音', translation:'OK', speaker:'', source:'好' };
const item: SavedExcerpt = { ...script, id:'demo', version:2, hit:{ path:'海岸', display_path:'海岸', revision:'r',
  offset:0, before:'', after:'', line:1, column:1, matched:'海岸' }, cues:[
  { key:'a', line:0, takes:{ en:{ ...take, source:'别走', speaker:'澄' }, ja:{ ...take, source:'留下' } } },
  { key:'b', line:0, track:'choice:回家', takes:{ en:take } },
  { key:'c', line:null, track:'choice:旧路', takes:{ en:take } },
] };

it('同一句不同译版分别判断，暂停分支不误判为重录，保留待重连资料', () => {
  const result = retakePlan({ ...item, fork:false });
  expect(result.kept).toBe(1);
  expect(result.inactive).toBe(1);
  expect(result.rows.map(row => [row.language,row.index])).toEqual([['en',null],['ja',0]]);
  expect(JSON.stringify(result)).not.toMatch(/私人姓名|私人读音/);
});

it('展开才核对改稿，筛选导出并在再次编辑后撤销旧结论', async () => {
  const fetch = vi.mocked(fetchWithAuth);
  fetch.mockResolvedValueOnce(Response.json({ a:null,b:0,c:null }));
  const view = mount(RetakeDesk, { props:{ item, script:{ ...script, text:'离开' }, preview:true,
    project:'demo', disabled:false } });
  expect(fetch).not.toHaveBeenCalled();
  const desk = view.get('details');
  (desk.element as HTMLDetailsElement).open = true;
  await desk.trigger('toggle');
  await flushPromises();
  expect(view.findAll('article')).toHaveLength(3);
  await view.get('select').setValue('ja');
  expect(view.findAll('article')).toHaveLength(1);
  await view.get('button').trigger('click');
  expect(downloadBlob).toHaveBeenCalledOnce();
  await view.setProps({ script:{ ...script, text:'下一版' } });
  expect(view.findAll('article')).toHaveLength(0);
  expect(fetch).toHaveBeenCalledOnce();
  view.unmount();
});

it('全书同名位置仍按改编身份定位，筛选后已清空不会扩大导出范围', async () => {
  const other = { ...item, id:'other' };
  const filter = { open:true, language:'ja', excerpt:other.id };
  const view = mount(BookRetakes, { props:{ items:[item,other], disabled:false, filter } });
  const rows = view.findAll('section button');
  expect(rows).toHaveLength(1);
  await rows[0].trigger('click');
  expect(view.emitted('locate')?.[0]).toEqual([other,expect.objectContaining({ language:'ja',key:'a' })]);
  await view.setProps({ items:[item] });
  expect(view.findAll('section button')).toHaveLength(0);
  expect(view.get('button').attributes('disabled')).toBeDefined();
  await view.setProps({ filter:{ ...filter, excerpt:'' } });
  expect(view.findAll('section button')).toHaveLength(1);
  view.unmount();
});

it('译文模板只交换已定位的台词，拒绝越界、重复和旧版本', () => {
  const { rows } = retakePlan(item);
  const form = translationForm(item,rows);
  expect(form.lines).toHaveLength(1);
  expect(JSON.stringify(form)).not.toMatch(/私人姓名|私人读音/);
  const row = { ...form.lines[0], translation:'行かないで' };
  const raw = (lines:unknown[]) => JSON.stringify({ ...form, lines });
  expect(returnedTranslations(raw([row]),item,rows)[0].edit).toEqual(row);
  for (const lines of [[row,row],[{...row,actor:'A'}],[{...row,source:'别'}],[{...row,key:'c'}]]) {
    expect(() => returnedTranslations(raw(lines),item,rows)).toThrow();
  }
  expect(() => returnedTranslations(raw([row]),{...item,version:3},rows)).toThrow();
  expect(() => returnedTranslations(raw([row]),item,[])).toThrow();
});
