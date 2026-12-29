import {flushPromises,mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {fetchWithAuth} from '@/services/api';
import {downloadBlob} from '@/utils/downloadBlob';
vi.mock('@/utils/downloadBlob',()=>({downloadBlob:vi.fn()}));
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

it('署名只含已核实的独立字段，下载前重查，变化时先让作者重新预览',async()=>{
  const item={key:'a',digest:'one',path:'private.png',title:'内部文件名',status:'confirmed',note:'秘密',credit:'海港 · 小林'};
  const report={revision:'one',images:[item,{...item,key:'b'},{...item,key:'c',status:'restricted',credit:'内部'}]};
  const changed={revision:'two',images:[{...item,credit:'海港 · 小林与小树'}]};
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json(report))
    .mockResolvedValueOnce(Response.json(changed)).mockResolvedValueOnce(Response.json(changed));
  const view=mount(VersionImages,{props:{version:'demo'}});
  (view.get('details').element as HTMLDetailsElement).open=true;
  await view.get('details').trigger('toggle');
  await flushPromises();
  expect(view.get('.credits pre').text()).toBe(item.credit);
  await view.get('.credits button').trigger('click');
  await flushPromises();
  expect(downloadBlob).not.toHaveBeenCalled();
  expect(view.text()).toContain('imageCheck.creditChanged');
  await view.get('.credits button').trigger('click');
  await flushPromises();
  const [file,name]=vi.mocked(downloadBlob).mock.calls[0];
  expect(name).toBe('SparkArc.credits.txt');
  expect(file.size).toBe(new TextEncoder().encode(changed.images[0].credit).length);
});

it('公开前明确确认整份文本，撤下时不再发送署名或内部依据',async()=>{
  const report={revision:'one',images:[{key:'a',digest:'one',path:'internal.png',status:'confirmed',note:'合同',credit:'画师'}]};
  const send=vi.mocked(fetchWithAuth).mockClear().mockResolvedValueOnce(Response.json(report))
    .mockResolvedValueOnce(Response.json({...report,revision:'two',published:true}))
    .mockResolvedValueOnce(Response.json({...report,revision:'three',published:false}));
  const confirm=vi.spyOn(window,'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
  const view=mount(VersionImages,{props:{version:'demo'}});
  (view.get('details').element as HTMLDetailsElement).open=true;
  await view.get('details').trigger('toggle');
  await flushPromises();
  const publish=()=>view.findAll('.credits button')[1].trigger('click');
  await publish();
  expect(send).toHaveBeenCalledTimes(1);
  await publish();
  await flushPromises();
  expect(send.mock.calls[1][0]).toBe('/api/versions/demo/images/credits');
  expect(JSON.parse(String(send.mock.calls[1][1]?.body))).toEqual({revision:'one',text:'画师'});
  await publish();
  await flushPromises();
  expect(JSON.parse(String(send.mock.calls[2][1]?.body))).toEqual({revision:'two',text:''});
  expect(confirm).toHaveBeenCalledTimes(2);
  confirm.mockRestore();
});
