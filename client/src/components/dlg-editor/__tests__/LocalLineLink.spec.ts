// @vitest-environment jsdom
import {mount,flushPromises} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {webcrypto,createHmac} from 'node:crypto';
import {lineBrief} from '@/services/roleRehearsal';
import LocalLineLink from '../LocalLineLink.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it.each(['line','thread'])('%s 双方核对后才允许手动试写，切换句子取消并丢弃迟到结果',async purpose=>{
  const thread=purpose==='thread';
  const request=thread ? JSON.stringify({request:'a'.repeat(32),passages:[{position:2,role:'payoff',quote:'等我。'}]}) : lineBrief([{speaker:'甲',text:'等我。'}],0,'urgent');
  const frames:string[]=[];
  let deliver:(raw:string)=>void=()=>{};
  class Socket {
    readyState=1;
    onmessage?:(event:{data:string})=>void;
    constructor(url:string){expect(url).toBe('ws://127.0.0.1:38901/'+purpose);deliver=raw=>this.onmessage?.({data:raw});}
    send(raw:string){frames.push(raw);}
    close(){this.readyState=3;}
  }
  vi.stubGlobal('crypto',webcrypto);
  vi.stubGlobal('WebSocket',Socket);
  const view=mount(LocalLineLink,{props:{request,disabled:false,purpose:thread?'thread':undefined}});
  try {
    const click=(name:string)=>view.findAll('button').find(b=>b.text()==='lineLink.'+name)!.trigger('click');
    const secret='11'.repeat(16);
    await view.get('input').setValue('38901-'+secret);
    await click('pair');
    const challenge='ab'.repeat(16);
    deliver(challenge);
    await vi.waitFor(()=>expect(frames.length).toBe(1));
    const sign=(role:string)=>createHmac('sha256',Buffer.from(secret,'hex'))
      .update(role+':'+challenge+frames[0].slice(0,32)).digest('hex');
    expect(frames[0].slice(32)).toBe(sign('client'));
    deliver(sign('server'));
    deliver('5');
    const action=thread?'threadRun':'run';
    await vi.waitFor(()=>expect(view.text()).toContain('lineLink.'+action));
    expect(frames).toHaveLength(1);
    await click(action);
    expect(frames[1]).toBe(request);
    if(thread){
      const candidate=JSON.stringify({request:'a'.repeat(32),changes:[]});
      deliver(JSON.stringify({request:JSON.parse(request),status:'completed',candidate}));
      await flushPromises();
      expect(view.emitted('candidate')).toEqual([[candidate]]);
      await click(action);
    }
    await view.setProps({request:lineBrief([{speaker:'乙',text:'别等。'}],0,'urgent')});
    expect(frames.at(-1)).toBe('cancel');
    deliver(JSON.stringify({request:JSON.parse(request),status:'completed',candidate:'再等等。'}));
    await flushPromises();
    expect(view.emitted('candidate')?.length??0).toBe(thread?1:0);
    expect(view.text()).toContain('lineLink.uncertain');
  } finally {
    view.unmount();
    vi.unstubAllGlobals();
  }
});
