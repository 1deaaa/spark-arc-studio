import { mount, flushPromises } from '@vue/test-utils';
import { createI18n } from 'vue-i18n';
import zhCN from '@/i18n/locales/zh-CN';
import RevisitCase from '@/views/Player/RevisitCase.vue';
import { expect, it } from 'vitest';
import { encodeLineLocator, parseLocator } from '../playtestLocator';
import { encodeCard } from '../playtestCard';
import { checkRevisit, exportRevisit, revisitBatch, revisitLimit, caseLimit, type RevisitRow } from '../playtestRevisit';

const previous = { owner:true, snapshot:'earlier' };
const next = { owner:true, snapshot:'current' };
const stories = (line: string, choice = '留下') => [{ scene_name:'码头', dlg: [
  { txt:'风很大。', opt:[{ optn:'离开',dia:[{ txt:'未选中的结局' }] },{ optn:choice }] },
  { txt:line, speaker:'旅客', thought:'私有构思' },
] }];
it('只比较实际选中的自动立绘，立绘切换与同编号文件变化分别定位',async()=>{
  const draft=stories('雨停了。');
  const cast=(id:string,file:string)=>({characters:{1:'旅客'},assets:{
    [id]:{id,type:'character_sprite',characterId:'1',path:'hidden.png',fileDigest:file.repeat(64)},
    art:{id:'art',type:'scene_illustration',path:'hidden.webp'},
  }});
  const save=async()=>readBlob(await exportRevisit({...previous,...cast('old-id','a')},draft,card));
  const current={...next,...cast('new-id','b')};
  const raw=await save();
  expect(raw).not.toMatch(/old-id|hidden.png/);
  expect(await checkRevisit(current,draft,raw)).toMatchObject({automatic:[1],replacements:[],visuals:[]});
  expect(await checkRevisit({...next,...cast('old-id','b')},draft,raw)).toMatchObject({
    automatic:[],replacements:[{index:1,tracks:['sprite']}],
  });
  const ambiguous={...current,characters:{1:'旅客',2:'旅客'}};
  expect(await checkRevisit(ambiguous,draft,raw)).toMatchObject({automatic:[1],compared:0});
  Object.assign(draft[0].dlg[0],{show:{illustration:'art'}});
  expect(await checkRevisit(current,draft,await save())).toMatchObject({automatic:[],compared:0});
  Object.assign(draft[0].dlg[1],{show:{illustration:'clear',sprite:'hide'}});
  expect(await checkRevisit(current,draft,await save())).toMatchObject({automatic:[],compared:0});
  Object.assign(draft[0].dlg[1],{show:{illustration:'clear'}});
  expect(await checkRevisit(current,draft,await save())).toMatchObject({automatic:[1]});
});

it('同一编号的换图定位到原句，旧快照未取证时不判相同',async()=>{
  const draft=stories('雨停了。');
  Object.assign(draft[0].dlg[1],{show:{bg:'dock'}});
  const assets=(value:string)=>({dock:{id:'dock',type:'background',path:'private.png',fileDigest:value.repeat(64)}});
  const raw=await readBlob(await exportRevisit({...previous,assets:assets('a')},draft,card));
  expect(raw).not.toMatch(/private.png|dock/);
  expect(await checkRevisit({...next,assets:assets('b')},draft,raw)).toMatchObject({
    compared:1,visuals:[],replacements:[{index:1,tracks:['bg']}],
  });
  expect(await checkRevisit(next,draft,raw)).toMatchObject({compared:0,replacements:[]});
  const invalid=JSON.parse(raw);
  invalid.files[1][0]='url';
  await expect(checkRevisit(next,draft,JSON.stringify(invalid))).rejects.toThrow('invalid');
});

const start = { sceneIndex:0, dialogueIndex:0, branch:[] };
const card = encodeCard('earlier', { ...start, dialogueIndex:1 }, 'logic', '私人留言', '雨停了。',
  { start, steps:[1] });

function readBlob(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsText(blob);
  });
}

it('只有明确勾选才保留排版，复测仍须核对路线', async () => {
  const old = stories('雨停了。');
  const layout = { format: 'portrait', scale: 130 };
  const raw = JSON.stringify({ ...JSON.parse(card), layout });
  const read = async (include?: boolean) => {
    const blob = await exportRevisit(previous, old, raw, include);
    return readBlob(blob);
  };
  expect(JSON.parse(await read())).not.toHaveProperty('layout');
  const file = await read(true);
  expect((await checkRevisit(next, stories('雪停了。'), file)).layout).toEqual(layout);
  await expect(checkRevisit(next, stories('雪停了。','出发'), file)).rejects.toThrow('route');
  for (const invalid of [{ ...layout, device:'未知' }, { ...layout, scale:777 }]) {
    await expect(checkRevisit(next, old, JSON.stringify({ ...JSON.parse(file), layout:invalid }))).rejects.toThrow();
  }
});

it('文字未变也可定位画面变化，不泄露地址与构思，旧格式仍支持文字复测',async()=>{
  const old=stories('雨停了。');
  Object.assign(old[0].dlg[1],{show:{bg:'private.png',sprite:'hide',img:'秘密提示'}});
  const blob=await exportRevisit(previous,old,card);
  const raw = await readBlob(blob);
  expect(raw).not.toMatch(/private.png|秘密提示|私人留言/);
  const revised=stories('雨停了。');
  Object.assign(revised[0].dlg[1],{presentation:{bg:'sun',sprite:'clear',illustration:'sea'}});
  const report=await checkRevisit(next,revised,raw);
  const locator = encodeLineLocator(revised, report.history[1].point);
  expect(parseLocator(locator)).toMatchObject({ text: '雨停了。', note: '' });
  expect(locator).not.toMatch(/私人留言|私有构思|未选中的结局|private.png|秘密提示/);
  expect(report.changes).toEqual([]);
  expect(report.visuals).toEqual([{index:1,tracks:['bg','illustration']}]);
  const {visual,...legacy}=JSON.parse(raw);
  await expect(checkRevisit(next,revised,JSON.stringify({...legacy,visual:[visual[0]]}))).rejects.toThrow('invalid');
  expect((await checkRevisit(next,revised,JSON.stringify({...legacy,format:'sparkarc.revisit.v1'}))).visuals).toBeUndefined();
});

it('在旧版核对反馈后只导出沿途信息，新版逐句比较，路径错位时不套用', async () => {
  const old = stories('雨停了。');
  const blob = await exportRevisit(previous, old, card);
  const raw = await readBlob(blob);
  expect(raw).not.toMatch(/私人留言|私有构思|未选中的结局|离开/);
  expect((await checkRevisit(next, stories('雪停了。'), raw)).changes).toEqual([
    { index:1, before:'雨停了。', after:'雪停了。' },
  ]);
  expect((await checkRevisit(next, old, raw)).changes).toEqual([]);
  await expect(exportRevisit({ ...previous, owner:false }, old, card)).rejects.toThrow();
  await expect(exportRevisit(next, old, card)).rejects.toThrow();
  await expect(checkRevisit(previous, old, raw)).rejects.toThrow('same');
  await expect(checkRevisit({ ...next, owner:false }, old, raw)).rejects.toThrow();
  await expect(checkRevisit(next, stories('雪停了。', '出发'), raw)).rejects.toThrow('route');
});

it('批量复测隔离坏稿、同版与断路，跨画面和文字按步去重',async()=>{
  const old=stories('雨停了。');
  const revised=stories('天亮了。');
  Object.assign(revised[0].dlg[1],{show:{bg:'bridge'}});
  const raw=await readBlob(await exportRevisit(previous,old,card));
  const file=(text:string)=>({name:'同名.json',size:text.length,text:async()=>text});
  const rows:RevisitRow[]=[];
  for await (const row of revisitBatch(next,revised,[
    file('{'),file(JSON.stringify({...JSON.parse(raw),snapshot:next.snapshot})),
    file(JSON.stringify({...JSON.parse(raw),rows:[{anchor:'changed',text:''},JSON.parse(raw).rows[1]]})),file(raw),
  ])) rows.push(row);
  expect(rows).toMatchObject([{error:'invalid'},{error:'same'},{error:'route'},
    {changedSteps:1,result:{changes:[{index:1}],visuals:[{index:1}]}}]);
});

it('未授权、超量、过大或停止后不读文件',async()=>{
  let reads=0;
  const file={name:'a.json',size:1,text:async()=>{reads++;return '{}';}};
  const draft=stories('');
  await expect(revisitBatch({...next,owner:false},draft,[file]).next()).rejects.toThrow();
  await expect(revisitBatch(next,draft,Array(revisitLimit+1).fill(file)).next()).rejects.toThrow();
  for await (const row of revisitBatch(next,draft,[{...file,size:caseLimit+1},file])) {
    expect(row).toMatchObject({error:'invalid'});
    break;
  }
  expect(reads).toBe(0);
});

it('选择复测结果只切换核对内容，收起后清空批次',async()=>{
  const raw=await readBlob(await exportRevisit(previous,stories('雨停了。'),card));
  const view=mount(RevisitCase,{
    props:{snapshot:next,stories:stories('新台词')},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]},
  });
  const input=view.get('input[type=file]');
  const files=['{',raw].map(text=>({name:'旧稿.json',size:text.length,text:async()=>text}));
  Object.defineProperty(input.element,'files',{value:files});
  await input.trigger('change');
  await flushPromises();
  const buttons=view.findAll('button[aria-pressed]');
  expect(buttons).toHaveLength(2);
  expect(view.find('[role=alert]').exists()).toBe(true);
  await buttons[1].trigger('click');
  expect(view.find('[role=alert]').exists()).toBe(false);
  expect(view.text()).toContain('新台词');
  expect(view.emitted('jump')).toBeUndefined();
  await view.get('details').trigger('toggle');
  expect(view.text()).not.toContain('旧稿.json');
  view.unmount();
});
