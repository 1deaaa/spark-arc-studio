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
