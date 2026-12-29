import {flushPromises,mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {fetchWithAuth} from '@/services/apiClient';
vi.mock('@/services/apiClient',()=>({fetchWithAuth:vi.fn()}));
import ThreadLetter from '../ThreadLetter.vue';
import type {RevisionPlan} from '@/services/revealStudy';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/components/controls',()=>({UiButton:{template:'<button><slot/></button>'}}));

it('回稿仅更新选定试句，保留手写稿可撤回，修改后旧委托不能再次回填',async()=>{
  const hit={matched:'天凉了。',path:'私有稿',display_path:'上卷',revision:'a',offset:0,line:1,column:1,before:'隐私',after:''};
  const marks=[{key:'first',hit,chapter:0},{key:'last',hit:{...hit,matched:'雪来了。',offset:10},chapter:0}];
  const choices:RevisionPlan={last:{replacement:'天暗了。'}};
  const view=mount(ThreadLetter,{props:{marks,choices,selected:['first','last'],anchor:'first',disabled:false}});
  const text=view.get('pre').text();
  expect(text).not.toContain('隐私');
  expect(text).not.toContain('私有稿');
  const request=text.match(/"request": "([a-f0-9]+)"/)![1];
  const reply=JSON.stringify({request,changes:[{position:1,replacement:'天黑了。',reason:'晚了'},
    {position:2,replacement:'雪停了。',reason:'天晴了'}]});
  await view.get('textarea').setValue(reply);
  await view.findAll('input')[1].setValue(true);
  await view.get('details:last-of-type button').trigger('click');
  const plan=view.emitted('draft')![0][0] as RevisionPlan;
  expect(plan).toEqual({last:{replacement:'雪停了。'}});
  await view.setProps({choices:plan});
  await view.get('[role=status] button').trigger('click');
  expect(view.emitted('draft')![1][0]).toEqual({last:{replacement:'天暗了。'}});
  await view.setProps({choices});
  await view.get('textarea').setValue(reply);
  expect(view.find('input').exists()).toBe(false);
  expect(view.get('[role=alert]').text()).toContain('threads.invalid');
});

it('内置审稿只发选中文字，手改后停止接收迟到回稿，新结果需勾选',async()=>{
  const hit={matched:'他拿着钥匙。',path:'secret',display_path:'隐私',revision:'v',offset:0,line:1,column:1,before:'前文',after:''};
  const marks=[{key:'seed',chapter:0,hit},{key:'last',chapter:1,hit:{...hit,matched:'银钥匙'}}];
  const view=mount(ThreadLetter,{props:{marks,choices:{},selected:['last'],anchor:'seed',disabled:false}});
  let finish!:(response:Response)=>void;
  const send=vi.mocked(fetchWithAuth).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  const run=()=>view.get('.native button').trigger('click');
  expect(send).not.toHaveBeenCalled();
  await run();
  const init=send.mock.calls[0][1]!;
  const body=JSON.parse(String(init.body));
  expect(body.passages).toEqual([{position:2,role:'payoff',quote:'银钥匙'}]);
  const response=(request:string)=>Response.json({request,changes:[{position:2,replacement:'铜钥匙',reason:'材质'}]});
  await view.setProps({choices:{last:{replacement:'铁钥匙'}}});
  expect(init.signal?.aborted).toBe(true);
  finish(response(body.request));
  await flushPromises();
  expect(view.find('ins + small').exists()).toBe(false);
  send.mockImplementationOnce(async(_,options)=>response(JSON.parse(String(options?.body)).request));
  await run();
  await flushPromises();
  expect(view.get('label ins').text()).toBe('铜钥匙');
  expect(view.get('label del').text()).toBe('铁钥匙');
  expect(view.emitted('draft')).toBeUndefined();
});
