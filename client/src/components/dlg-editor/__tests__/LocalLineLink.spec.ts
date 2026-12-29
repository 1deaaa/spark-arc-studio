// @vitest-environment jsdom
import {mount,flushPromises} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {webcrypto,createHmac} from 'node:crypto';
import {lineBrief} from '@/services/roleRehearsal';
import LocalLineLink from '../LocalLineLink.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('双方核对后才允许手动试写，切换句子取消并丢弃迟到结果',async()=>{
  const request=lineBrief([{speaker:'甲',text:'等我。'}],0,'urgent');
  const frames:string[]=[];
  let deliver:(raw:string)=>void=()=>{};
  class Socket {
    readyState=1;
    onmessage?:(event:{data:string})=>void;
    constructor(){deliver=raw=>this.onmessage?.({data:raw});}
    send(raw:string){frames.push(raw);}
    close(){this.readyState=3;}
  }
  vi.stubGlobal('crypto',webcrypto);
  vi.stubGlobal('WebSocket',Socket);
  const view=mount(LocalLineLink,{props:{request,disabled:false}});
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
    await vi.waitFor(()=>expect(view.text()).toContain('lineLink.run'));
    expect(frames).toHaveLength(1);
    await click('run');
    expect(frames[1]).toBe(request);
    await view.setProps({request:lineBrief([{speaker:'乙',text:'别等。'}],0,'urgent')});
    expect(frames[2]).toBe('cancel');
    deliver(JSON.stringify({request:JSON.parse(request),status:'completed',candidate:'再等等。'}));
    await flushPromises();
    expect(view.emitted('candidate')).toBeUndefined();
    expect(view.text()).toContain('lineLink.uncertain');
  } finally {
    view.unmount();
    vi.unstubAllGlobals();
  }
});
