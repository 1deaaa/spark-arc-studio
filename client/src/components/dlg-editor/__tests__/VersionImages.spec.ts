import {flushPromises,mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {fetchWithAuth} from '@/services/api';
import VersionImages from '../VersionImages.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/api',()=>({fetchWithAuth:vi.fn()}));

it('按需列出版本图片，勾选后只保存这些文件，不沿用过期记录',async()=>{
  const day={key:'day',title:'码头',path:'assets/presentation/backgrounds/白 日.png',kind:'background',
    digest:'digest1',status:'unreviewed',source:'upload',note:''};
  const night={...day,key:'night',title:'夜',digest:'digest2'};
  const send=vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json({revision:'initial',images:[day,night]}))
    .mockResolvedValueOnce(Response.json({revision:'saved',images:[{...day,status:'confirmed',note:'我的原画'}]}))
    .mockResolvedValueOnce(new Response(null,{status:409}));
  const view=mount(VersionImages,{props:{version:'demo'}});
  expect(send).not.toHaveBeenCalled();
  const drawer=view.get('details');
  (drawer.element as HTMLDetailsElement).open=true;
  await drawer.trigger('toggle');
  await flushPromises();
  expect(send.mock.calls[0][0]).toBe('/api/versions/demo/images');
  const save=()=>view.get('fieldset button');
  await view.findAll('.images input')[0].setValue(true);
  await view.get('select').setValue('confirmed');
  expect(save().attributes('disabled')).toBeDefined();
  await view.get('textarea').setValue('我的原画');
  await save().trigger('click');
  await flushPromises();
  expect(JSON.parse(String(send.mock.calls[1][1]?.body))).toEqual({
    revision:'initial',images:{day:'digest1'},state:'confirmed',note:'我的原画',
  });
  expect(view.text()).toContain('imageCheck.saved');
  expect(view.text()).toContain('我的原画');
  await view.get('.filter input').setValue(true);
  expect(view.text()).not.toContain('码头');
  await view.get('.images input').setValue(true);
  await view.get('select').setValue('restricted');
  await view.get('textarea').setValue('内部使用');
  await save().trigger('click');
  await flushPromises();
  expect(view.text()).toContain('imageCheck.conflict');
  expect(save().attributes('disabled')).toBeDefined();
  expect(view.get('textarea').element.value).toBe('内部使用');
  view.unmount();
});
