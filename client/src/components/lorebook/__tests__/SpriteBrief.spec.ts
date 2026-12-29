import {mount} from '@vue/test-utils';
import {createI18n} from 'vue-i18n';
import {expect,it} from 'vitest';
import zhCN from '@/i18n/locales/zh-CN';
import SpriteBrief from '../SpriteBrief.vue';

it('按筛选挑角色，数量按全部选中项计算，已有立绘的人不会重复交接',async()=>{
  const missing=Array.from({length:8},(_,i)=>({id:String(i),name:'角色'+i}));
  const view=mount(SpriteBrief,{
    props:{project:'夜渡',missing},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  const check=view.findAll('input[type=checkbox]');
  await check[0].setValue(true);
  await view.get('input[type=search]').setValue('角色7');
  await view.get('button').trigger('click');
  await view.get('select').setValue('3');
  await view.get('textarea').setValue('同款校服');
  await view.get('[aria-expanded]').trigger('click');
  const preview=()=> (view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
  const jobs=()=>JSON.parse(preview().split('\n\n').at(-1)!);
  expect(jobs()).toEqual(['0','7'].map(id=>({
    assetType:'character_sprite', characterIds:[id],prompt:expect.stringContaining('同款校服'),
  })));
  expect(preview()).toContain('6');
  const extra = () => view.findAll<HTMLTextAreaElement>('textarea:not([readonly])')[1];
  await extra().setValue('校徽在右侧');
  await view.findAll('select')[1].setValue('7');
  expect(extra().element.value).toBe('');
  await extra().setValue('左手有痣');
  expect(jobs().map((item:{prompt:string})=>item.prompt.split('\n').at(-1))).toEqual(['校徽在右侧','左手有痣']);
  await view.setProps({missing:missing.slice(1)});
  expect(jobs()).toHaveLength(1);
  expect(jobs()[0].characterIds).toEqual(['7']);
  expect(preview()).not.toContain('角色0');
  expect(preview()).not.toContain('校徽在右侧');
  await view.setProps({missing:[{id:'7',name:'新人物'}]});
  expect(preview()).not.toContain('左手有痣');
  expect(preview()).toBe('');
  await view.setProps({project:'别的项目'});
  expect(view.find('textarea[readonly]').exists() && !!preview()).toBe(false);
  view.unmount();
});

it('按候选数拆批，交回前一批后不把后面的角色挪到前面',async()=>{
  const missing=Array.from({length:8},(_,i)=>({id:String(i),name:'角色'+i}));
  const view=mount(SpriteBrief,{
    props:{project:'夜渡',missing},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  await view.get('button').trigger('click');
  await view.get('select').setValue('3');
  await view.get('[aria-expanded]').trigger('click');
  const preview=()=>view.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  const ids=()=>JSON.parse(preview().split('\n\n').at(-1)!).map((job:{characterIds:string[]})=>job.characterIds[0]);
  expect(ids()).toEqual(['0','1','2','3','4']);
  expect(preview()).toContain('15');
  await view.findAll('select')[1].setValue('1');
  expect(ids()).toEqual(['5','6','7']);
  await view.setProps({missing:missing.slice(2)});
  expect(ids()).toEqual(['5','6','7']);
  expect(preview()).toContain('9');
  await view.findAll('select')[1].setValue('-1');
  expect(ids()).toEqual(['2','3','4','5','6','7']);
  view.unmount();
});

it('独立立绘用代号交接，只复制新描述，切换项目清除对应表',async()=>{
  const missing=[{id:'739',name:'旧名'},{id:'811',name:'另一人'}];
  const view=mount(SpriteBrief,{
    props:{project:'夜渡',missing},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  await view.get('button').trigger('click');
  await view.get('select').setValue('2');
  await view.get('textarea').setValue('私密要求');
  await view.get('[aria-expanded]').trigger('click');
  const preview=()=>view.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  const standard=preview();
  await view.get('.line input[type=checkbox]').setValue(true);
  const fields=view.findAll('.studies textarea');
  await fields[0].setValue('黑发');
  expect(preview()).toBe('');
  await fields[1].setValue('白发');
  expect(preview()).not.toMatch(/夜渡|旧名|另一人|私密要求|characterIds/);
  const entries=JSON.parse(preview().split('\n\n').at(-1)!);
  expect(entries.map((e:{description:string})=>e.description)).toEqual(['黑发','白发']);
  expect(entries[0].files[0]).toMatch(/^sprite-s[a-f0-9]{12}-01\.png$/);
  expect(entries[0].files).toHaveLength(2);
  expect(entries[0].files[0]).not.toBe(entries[1].files[0]);
  await view.get('.line input[type=checkbox]').setValue(false);
  expect(preview()).toBe(standard);
  await view.get('.line input[type=checkbox]').setValue(true);
  await view.setProps({missing:missing.slice(1)});
  expect(preview()).toContain(entries[1].files[0]);
  expect(preview()).not.toContain('黑发');
  await view.setProps({project:'新作'});
  await view.get('button').trigger('click');
  expect(preview()).toBe('');
  view.unmount();
});

it('按完整角色折算单价与上限，代号试画共用分批，费用不出现在委托中',async()=>{
  const missing=Array.from({length:5},(_,i)=>({id:String(i),name:'人'+i}));
  const view=mount(SpriteBrief,{
    props:{project:'渡口',missing},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  await view.get('button').trigger('click');
  await view.get('select').setValue('3');
  await view.get('[aria-expanded]').trigger('click');
  const preview=()=>view.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  const jobs=()=>JSON.parse(preview().split('\n\n').at(-1)!);
  const [cap,unit,spend]=view.findAll('.budget input');
  await spend.setValue('0.30');
  expect(preview()).toBe('');
  await unit.setValue('0.1');
  expect(jobs()).toHaveLength(1);
  expect(view.text()).toContain('本批约 0.3');
  expect(view.text()).toContain('全部所选约 1.5');
  expect(view.find('option[value="-1"]').exists()).toBe(false);
  await spend.setValue('1,2');
  expect(jobs()).toHaveLength(4);
  await cap.setValue('5');
  expect(jobs()).toHaveLength(1);
  await view.get('.line input[type=checkbox]').setValue(true);
  await view.get('.studies textarea').setValue('黑发');
  expect(jobs()).toHaveLength(1);
  expect(jobs()[0].files).toHaveLength(3);
  expect(preview()).not.toMatch(/0\.1|1,2/);
  await cap.setValue('2');
  expect(preview()).toBe('');
  await cap.setValue('3');
  expect(jobs()[0].description).toBe('黑发');
  view.unmount();
});

it('已核对的序号在普通和代号补画中都跳过，按剩余张数计费并可撤销',async()=>{
  const missing=[{id:'71',name:'旧友'},{id:'92',name:'旅人'}];
  const view=mount(SpriteBrief,{
    props:{project:'港口',missing},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  await view.get('button').trigger('click');
  await view.get('select').setValue('3');
  await view.get('[aria-expanded]').trigger('click');
  const preview=()=>view.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  const slots=view.findAll('.receipts button');
  for(const i of [0,1,2,3,5]) await slots[i].trigger('click');
  await view.get('.budget input').setValue('1');
  expect(preview()).toContain('sprite-92-02.png');
  expect(preview()).not.toMatch(/旧友|sprite-92-01|sprite-92-03/);
  await view.get('.line input[type=checkbox]').setValue(true);
  await view.get('.studies textarea').setValue('黑发');
  const entries=JSON.parse(preview().split('\n\n').at(-1)!);
  expect(entries[0].files).toEqual([expect.stringMatching(/^sprite-s[a-f0-9]{12}-02\.png$/)]);
  expect(preview()).not.toMatch(/旧友|旅人|港口/);
  await slots[4].trigger('click');
  expect(preview()).toBe('');
  await slots[5].trigger('click');
  expect(preview()).toContain('-03.png');
  await view.setProps({missing:[{id:'92',name:'新人物'}]});
  await view.get('.cast input').setValue(true);
  expect(view.findAll('.receipts [aria-pressed=true]')).toHaveLength(0);
  view.unmount();
});
