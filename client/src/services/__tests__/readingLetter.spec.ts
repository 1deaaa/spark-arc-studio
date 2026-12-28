import { expect, it } from 'vitest';
import { compileExcerpt } from '../excerptScene';
import { letterEditions, letterEdition, readerCopy, parseReply, printLetter, replyFormat, letterVersion } from '../readingLetter';

it('从已编译试演稿提取选择及后果，不带作者手记与动作', async () => {
  const draft = compileExcerpt('未公开篇名', '阿棠', '灯灭了。', [
    { label:'划船', outcome:'撑篙。', lightMain:true, consequence:{ text:'她到了岸边。', cost:'船票', reward:'贝壳', event:'开发事件' } },
    { label:'等', outcome:'涨潮。' },
  ])!;
  const copy = readerCopy(draft.scenes, 1);
  expect(copy.branches[0]).toEqual({ label:'划船', lines:['撑篙。','她到了岸边。'],
    changes:[{item:'船票',delta:-1},{item:'贝壳',delta:1}] });
  expect(JSON.stringify(copy)).not.toMatch(/未公开篇名|开发事件|light/);
  const version = await letterVersion(copy);
  const raw = JSON.stringify({format:replyFormat, id:'a'.repeat(32), version, question:'会怎样？', line:0, branch:1, before:'留下', after:'惊讶'});
  expect(parseReply(raw,version,copy).branch).toBe(1);
  expect(() => parseReply(raw.replace('"branch":1','"branch":2'),version,copy)).toThrow('invalid');
  copy.branches.reverse();
  const changed = await letterVersion(copy);
  expect(() => parseReply(raw,changed,copy)).toThrow('different');
});

it('未揭晓的段落不能成为读者判断依据，停笔位置参与版本核对', async () => {
  const scenes = compileExcerpt('夜', '', '白昼。\n夜晚。', [])!.scenes;
  const copy = readerCopy(scenes,1);
  const version = await letterVersion(copy);
  expect(await letterVersion(readerCopy(scenes,2))).not.toBe(version);
  const note = {format:replyFormat, id:'b'.repeat(32), version, question:'', line:1, branch:null, before:'', after:''};
  expect(() => parseReply(JSON.stringify(note), version,copy)).toThrow('invalid');
  expect(parseReply(JSON.stringify({...note,line:0}), version,copy).line).toBe(0);
  const title = '</script><script>throw 1</script>$&';
  const html = printLetter(copy,version,{title, question:'',locale:'zh-CN',color:'#334455',words:{} as never});
  expect(html).not.toContain('<script>throw 1');
  expect(JSON.parse(html.match(/type="application\/json">(.+?)<\/script>/)![1]).title).toBe(title);
});

it('定向信只含选中路线的结果，隐藏路线改稿和调序不改变稿号，选项失效时停止生成',async()=>{
  const draft=compileExcerpt('未公开','青','雨来了。',[
    {label:'坐船',outcome:'暗号在船尾。',consequence:{cost:'船票',reward:'旧钥匙',event:'靠岸',text:'门开了。'}},
    {label:'留在岸上',outcome:'我等到雨停。'},
  ])!;
  const full=readerCopy(draft.scenes,1);
  const second=letterEdition(full,'only:留在岸上')!;
  expect(second.indices).toEqual([1]);
  const version=await letterVersion(second.copy);
  const html=printLetter(second.copy,version,{title:'雨',question:'',locale:'zh-CN',color:'#334455',words:{} as never});
  expect(html).toContain('我等到雨停。');
  expect(html).not.toMatch(/坐船|暗号在船尾|船票|旧钥匙|门开了/);
  expect(letterEdition(full,'opening')!.copy.branches).toEqual([]);
  expect(JSON.stringify(letterEdition(full,'opening')!.copy)).not.toContain('我等到雨停。');
  expect(letterEdition(full,'only:已删除')).toBeNull();
  full.branches[0].lines[0]='改写隐藏路线。';
  full.branches.reverse();
  const reordered=letterEdition(full,'only:留在岸上')!;
  expect(reordered.indices).toEqual([0]);
  expect(await letterVersion(reordered.copy)).toBe(version);
  expect(await letterVersion(full)).not.toBe(version);
});

it('同稿不同试读范围分别接收，不能借另一条路线的长度越界批注',async()=>{
  const full=readerCopy(compileExcerpt('开场','','风。',[
    {label:'近处',outcome:'海。'},{label:'远处',outcome:'山。\n还有星。'},
  ])!.scenes,1);
  const editions=await letterEditions(full);
  const note={format:replyFormat,id:'e'.repeat(32),question:'',branch:0,line:null,before:'',after:'好',
    margins:[{at:2,comment:'这里',suggestion:''}]};
  const read=(version:string)=>parseReply(JSON.stringify({...note,version}),editions[0].version,full,editions);
  const near=editions.find(e=>e.scope==='only:近处')!;
  const far=editions.find(e=>e.scope==='only:远处')!;
  expect(read(far.version).version).toBe(far.version);
  expect(()=>read(near.version)).toThrow('invalid');
  expect(()=>read('旧稿')).toThrow('different');
});

it('截稿不嵌入后文或路线，隐藏内容改写也不影响回信',async()=>{
  const full=readerCopy(compileExcerpt('开场','','收到车票。\n明天见。\n车站已经废弃。',[
    {label:'登车',outcome:'驶向终点。'},{label:'退票',outcome:'售票员消失。'},
  ])!.scenes,1);
  for(const n of [undefined,0,-1,1.5,3,999])expect(letterEdition(full,'prefix',1,n)).toBeNull();
  const sent=letterEdition(full,'prefix',1,2)!;
  expect(sent.indices).toEqual([]);
  expect(sent.copy.pause).toBe(2);
  const version=await letterVersion(sent.copy);
  const html=printLetter(sent.copy,version,{title:'票',question:'',locale:'zh-CN',color:'#334455',words:{} as never});
  expect(html).toContain('明天见。');
  expect(html).not.toMatch(/废弃|登车|退票|终点|售票员/);
  full.lines[2]='已拆除。';
  const editions=await letterEditions(full,1,2);
  const read=(at:number)=>parseReply(JSON.stringify({format:replyFormat,id:'f'.repeat(32),version,
    pause:2,branch:null,line:1,question:'',before:'',after:'',margins:[{at,comment:'好',suggestion:''}]}),
    editions[0].version,full,editions);
  expect(read(1).line).toBe(1);
  expect(()=>read(2)).toThrow('invalid');
});
