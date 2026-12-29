import { mount, flushPromises } from '@vue/test-utils';
import { afterEach, expect, it, vi } from 'vitest';
import SpriteIntake from '../SpriteIntake.vue';
import { uploadPresentationSprite } from '@/services/presentationService';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/presentationService',()=>({
  uploadPresentationSprite:vi.fn(),getPresentationErrorStatus:vi.fn(),
}));
afterEach(()=>vi.unstubAllGlobals());

it('只并排显示同一人物的候选，换选后仍需确认，上传的是换选的那张',async()=>{
  const release=vi.fn();
  vi.stubGlobal('URL',class extends URL {
    static createObjectURL(file:File) {return 'blob:'+file.name;}
    static revokeObjectURL=release;
  });
  const view=mount(SpriteIntake,{props:{project:'渡口',missing:[{id:'7',name:'灯'},{id:'9',name:'小雨'}]}});
  const files=['7-01','9-01','7-02'].map(n=>new File(['image'],'sprite-'+n+'.png',{type:'image/png'}));
  const input=view.get('input');
  Object.defineProperty(input.element,'files',{value:files});
  await input.trigger('change');
  const click=(key:string)=>view.findAll('button').find(button=>button.text().includes('castArt.'+key))!.trigger('click');
  await click('compare');
  const pair=()=>view.findAll('figure img').map(image=>image.attributes('alt'));
  expect(pair()).toEqual([files[0].name,files[2].name]);
  await click('swap');
  expect(pair()).toEqual([files[2].name,files[0].name]);
  expect(uploadPresentationSprite).not.toHaveBeenCalled();
  const img=view.findAll('figure img')[0];
  Object.defineProperties(img.element,{naturalWidth:{value:640},naturalHeight:{value:960}});
  await img.trigger('load');
  vi.mocked(uploadPresentationSprite).mockImplementationOnce(()=>new Promise(()=>{}));
  await click('use');
  await flushPromises();
  expect(uploadPresentationSprite).toHaveBeenCalledWith('渡口',files[2],{characterId:'7',expectedMissingName:'灯'});
  view.unmount();
  expect(release).toHaveBeenCalledTimes(3);
});

it('仅用本面板的代号建议角色，未知代号留空，不自动上传',async()=>{
  vi.stubGlobal('URL',class extends URL {
    static createObjectURL(file:File) {return 'blob:'+file.name;}
    static revokeObjectURL=vi.fn();
  });
  const view=mount(SpriteIntake,{props:{project:'渡口',missing:[{id:'7',name:'灯'}],
    aliases:new Map([['s123456789abc','7']])}});
  const files=['s123456789abc','s000000000007'].map(n=>new File(['image'],'sprite-'+n+'-01.png',{type:'image/png'}));
  const input=view.get('input');
  Object.defineProperty(input.element,'files',{value:files});
  await input.trigger('change');
  expect(view.get<HTMLSelectElement>('select').element.value).toBe('7');
  await view.findAll('.strip button')[1].trigger('click');
  expect(view.get<HTMLSelectElement>('select').element.value).toBe('');
  expect(view.emitted('accepted')).toBeUndefined();
  view.unmount();
});

it('同一个候选号有两份文件时提示共享标记，保留比较和手动标记',async()=>{
  vi.stubGlobal('URL',class extends URL {
    static createObjectURL(file:File) {return 'blob:'+file.name;}
    static revokeObjectURL=vi.fn();
  });
  const view=mount(SpriteIntake,{props:{project:'渡口',copies:2,missing:[{id:'7',name:'灯'}],
    aliases:new Map([['s123456789abc','7']])}});
  const files=['7','s123456789abc'].map(n=>new File(['image'],'sprite-'+n+'-02.png',{type:'image/png'}));
  const input=view.get('input');
  Object.defineProperty(input.element,'files',{value:files});
  await input.trigger('change');
  await view.get('figure img').trigger('load');
  expect(view.text()).toContain('castArt.duplicateSlot');
  expect(view.text()).toContain('castArt.mark');
  expect(view.emitted('mark')).toBeUndefined();
  expect(view.text()).toContain('castArt.compare');
  view.unmount();
});

it('收图只建议匹配，已载入且作者认可对应角色后才可标记候选号',async()=>{
  vi.stubGlobal('URL',class extends URL {
    static createObjectURL(file:File) {return 'blob:'+file.name;}
    static revokeObjectURL=vi.fn();
  });
  const view=mount(SpriteIntake,{props:{project:'渡口',copies:3,missing:[{id:'7',name:'灯'},{id:'8',name:'雨'}]}});
  const files=[new File(['image'],'sprite-7-02.png',{type:'image/png'})];
  const input=view.get('input');
  Object.defineProperty(input.element,'files',{value:files});
  await input.trigger('change');
  const mark=()=>view.findAll('button').find(button=>button.text()==='castArt.mark');
  expect(mark()).toBeUndefined();
  await view.get('figure img').trigger('load');
  expect(view.emitted('mark')).toBeUndefined();
  await view.get('select').setValue('8');
  expect(mark()).toBeUndefined();
  await view.get('select').setValue('7');
  await mark()!.trigger('click');
  expect(view.emitted('mark')).toEqual([['7',2]]);
  expect(view.emitted('accepted')).toBeUndefined();
  view.unmount();
});
