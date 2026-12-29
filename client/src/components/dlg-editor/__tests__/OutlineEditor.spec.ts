import {mount,flushPromises} from '@vue/test-utils';
import {createPinia} from 'pinia';
import {expect,it,vi} from 'vitest';
import {useProjectStore} from '../../stores/projectStore';
import OutlineEditor from '../OutlineEditor.vue';
import OutlineNode from '../OutlineNode.vue';

vi.mock('vue-i18n',async()=>({...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'),
  useI18n:()=>({t:(key:string)=>key})}));

function open(groups:number) {
  const nodes=Array.from({length:groups},(_,i)=>({
    id:'g'+i,type:'chapter',title:'卷'+i,description:'',
    children:[{id:'s'+i,type:'scene',title:'场'+i,description:i===20?'旧月台':'',
      characters:i===19?['月台管理员']:[]}],
  }));
  return mount(OutlineEditor,{props:{outline:{nodes},flushOutline:async()=>true},global:{plugins:[createPinia()]}});
}

const sendTrial=vi.hoisted(()=>vi.fn());
vi.mock('@/services/changes',()=>({proposeSettingDraft:sendTrial}));

it('场景试改可逐行还原，保留未送审稿并使用当前分组和场景位置',async()=>{
  const pinia=createPinia();
  useProjectStore(pinia)._currentProject='海';
  const children=['甲','乙'].map(id=>({id,title:'渡口',type:'scene',description:'船靠岸。\n阿青等了很久。'}));
  const outline={nodes:[{id:'g',title:'夜渡',type:'chapter',children}],sourceRevision:'a'.repeat(64)};
  const view=mount(OutlineEditor,{props:{outline,flushOutline:async()=>true},global:{plugins:[pinia]}});
  try {
    const dialog=view.get('dialog[aria-label="worldTrial.open"]').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    const scene=view.findAllComponents(OutlineNode).find(node=>node.props('node').id==='乙')!;
    scene.vm.$emit('trial','乙');
    await flushPromises();
    const field=view.get('dialog textarea');
    await field.setValue('船离岸。\n阿青等了一夜。');
    const compare=view.get('dialog .edits');
    (compare.element as HTMLDetailsElement).open=true;
    await compare.trigger('toggle');
    expect(compare.findAll('article')).toHaveLength(2);
    await compare.get('button').trigger('click');
    expect(view.emitted('update:outline')).toBeUndefined();
    sendTrial.mockRejectedValueOnce(new Error('409'));
    await view.findAll('dialog footer button').at(-1)!.trigger('click');
    await flushPromises();
    expect(sendTrial).toHaveBeenCalledWith('海',expect.objectContaining({
      group:1,unit:2,base:outline.sourceRevision,original:children[1].description,content:'船靠岸。\n阿青等了一夜。',
    }));
    expect(view.get('dialog [role=alert]').text()).toBe('worldTrial.stale');
  } finally {view.unmount();}
});

it('长篇只打开命中的分组，按人物和描述定位，搜索不提交改动',async()=>{
  const view=open(80);
  try {
    expect(view.findAllComponents(OutlineNode)).toHaveLength(80);
    const input=view.get('input[type=search]');
    await input.setValue('月台');
    await flushPromises();
    expect(view.text()).toContain('场19');
    expect(view.text()).not.toContain('场20');
    await input.trigger('keydown',{key:'Enter'});
    await flushPromises();
    expect(view.text()).toContain('场20');
    expect(view.emitted('update:outline')).toBeUndefined();
  } finally {view.unmount();}
});

it('折叠保留编辑中的子项，保存分组不会还原刚改好的子项',async()=>{
  const view=open(1);
  try {
    const [parent,child]=view.findAllComponents(OutlineNode);
    for (const node of [parent,child]) await node.get('[aria-label="common.edit"]').trigger('click');
    await child.get('textarea').setValue('留下这句');
    const toggle=parent.get('[aria-expanded]');
    await toggle.trigger('click');
    await toggle.trigger('click');
    await child.get('[aria-label="common.confirm"]').trigger('click');
    await parent.get('[aria-label="common.confirm"]').trigger('click');
    expect(view.emitted('update:outline')?.at(-1)?.[0]).toMatchObject({
      nodes:[{children:[{description:'留下这句'}]}],
    });
  } finally {view.unmount();}
});

it('调整分卷顺序跟随子树，编号随之更新，展开故事推进后编辑目标',async()=>{
  const view=open(2);
  try {
    const parent=view.findComponent(OutlineNode);
    parent.vm.$emit('move','g0',1);
    await flushPromises();
    const child=view.findAllComponents(OutlineNode).find(node=>node.props('node').id==='s0')!;
    await child.get('[aria-label="common.edit"]').trigger('click');
    await child.get('details label input').setValue('把船开回来');
    await child.get('[aria-label="common.confirm"]').trigger('click');
    expect(view.emitted('update:outline')?.at(-1)?.[0]).toMatchObject({
      nodes:[{chapter:1,id:'g1'},{chapter:2,id:'g0',children:[{id:'s0',objective:'把船开回来'}]}],
    });
  } finally {view.unmount();}
});

it('跟读只收录明确出场的人物，按原顺序返回大纲，不改稿',async()=>{
  const view=open(4);
  try {
    const groups=view.findAllComponents(OutlineNode).filter(node=>node.props('node').type==='chapter');
    for (const [i,node] of groups.entries()) {
      const scene=node.props('node').children![0];
      node.vm.$emit('update',{...scene,characters:[i===0||i===3?'小满':'小满妈妈']});
    }
    await flushPromises();
    const dialog=view.get('dialog').element;
    dialog.showModal=vi.fn();
    dialog.close=vi.fn();
    await view.get('button[aria-label="components.outlineNode.follow"]').trigger('click');
    expect(view.findAll('dialog article')).toHaveLength(2);
    expect(view.get('dialog').text()).toContain('components.outlineNode.between');
    await view.findAll('dialog article button')[1].trigger('click');
    expect(dialog.close).toHaveBeenCalled();
    expect(view.emitted('update:outline')).toHaveLength(4);
  } finally {view.unmount();}
});
