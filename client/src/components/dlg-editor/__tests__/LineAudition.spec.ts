import {mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {lineBrief} from '@/services/roleRehearsal';
import LineAudition from '../LineAudition.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('同一委托下混排原句与不同来源，揭晓不自动改写，变更后清空',async()=>{
  const lines=[{speaker:'甲',text:'你要走吗？'},{speaker:'乙',text:'再等一会儿。'},{speaker:'甲',text:'我也等。'}];
  const request=lineBrief(lines,1,'urgent');
  const view=mount(LineAudition,{props:{lines,index:1,request}});
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;};
  const button=(key:string)=>view.findAll('button').find(item=>item.text()===key)!;
  await view.get('textarea').setValue(JSON.stringify({status:'completed',request:JSON.parse(request),candidate:'等一下。'}));
  await button('rolePlay.collect').trigger('click');
  await view.get('input[type=checkbox]').setValue(true);
  await view.get('textarea').setValue('等一下。');
  expect(button('rolePlay.collect').attributes('disabled')).toBeDefined();
  await view.get('textarea').setValue('等！');
  await button('rolePlay.collect').trigger('click');
  await button('blindRead.open').trigger('click');
  const options=view.findAll('button[aria-pressed]');
  expect(options).toHaveLength(3);
  expect(dialog.textContent).not.toContain('rolePlay.fromFile');
  expect(dialog.textContent).toContain('我也等。');
  await options.find(item=>item.text().includes('等一下。'))!.trigger('click');
  await button('blindRead.reveal').trigger('click');
  expect(dialog.textContent).toContain('rolePlay.fromText');
  expect(view.emitted('adopt')).toBeUndefined();
  await button('rolePlay.adopt').trigger('click');
  expect(view.emitted('adopt')).toEqual([['等一下。']]);
  await view.setProps({request:lineBrief(lines,1,'wry')});
  expect(button('blindRead.open')).toBeUndefined();
  view.unmount();
});
