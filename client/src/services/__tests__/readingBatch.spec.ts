import { expect, it } from 'vitest';
import { compileExcerpt } from '../excerptScene';
import { letterVersion, parseReply, readerCopy, readingPath, replyFormat, type ReaderCopy } from '../readingLetter';
import { commonMargins, compareLines, parseBatch, serializeBatch } from '../readingBatch';

it('结局相同，动机改变，旧信只能按旧版读回。重复与移动必须由作者重新对应', async () => {
  const copy = readerCopy(compileExcerpt('渡口','','为了回家。\n他上船了。',[])!.scenes,1);
  const version = await letterVersion(copy);
  const raw = JSON.stringify({id:'b'.repeat(32),format:replyFormat,version,question:'原因？',branch:null,line:0,before:'回家',after:'团圆'});
  const data = {copy,version,title:'渡口',question:'原因？',replies:[parseReply(raw,version,copy)]};
  const archive = await parseBatch(serializeBatch(data));
  copy.lines[0]='为了送信。';
  expect(archive.copy.lines[0]).toBe('为了回家。');
  expect(archive.replies[0].before).toBe('回家');
  expect(compareLines(archive.copy.lines, copy.lines).map(item=>item.same)).toEqual([false,true]);
  await expect(parseBatch(serializeBatch(data))).rejects.toThrow('different');
  expect(compareLines(['甲','乙'],['乙','甲','甲'])[0]).toMatchObject({same:false,candidates:[1,2]});
  expect(compareLines(['甲','甲'],['甲'])[0].same).toBe(false);
});

it('伏笔按阅读顺序收录，读者只能在自己走过的路线确认', async () => {
  const copy:ReaderCopy = readerCopy(compileExcerpt('渡口','','他上船了。',[
    { label:'拆信',outcome:'父亲的字。' }, {label:'扔掉',outcome:'落水。\n漂远了。'},
  ])!.scenes,1);
  copy.lead = ['他从不写信。'];
  const version = await letterVersion(copy);
  const note = {id:'a'.repeat(32),format:replyFormat,version,question:'',branch:0,line:null,before:'',after:'',suspicion:0,confirmation:2};
  const reply = parseReply(JSON.stringify(note),version,copy);
  expect(readingPath(copy,reply.branch)[reply.confirmation!]).toBe('父亲的字。');
  expect(() => parseReply(JSON.stringify({...note, confirmation:3}),version,copy)).toThrow();
  expect(() => parseReply(JSON.stringify({...note, suspicion:1,confirmation:0}),version,copy)).toThrow();
  const raw = serializeBatch({copy,version,title:'',question:'',replies:[reply]});
  expect((await parseBatch(raw)).replies[0].suspicion).toBe(0);
});

it('纸笺内容参与版本，回信区分跳过、透光与直接阅读，旧信不冒认', async () => {
  const plain = readerCopy(compileExcerpt('港口','','风停了。',[])!.scenes,1);
  const copy = { ...plain, imprint:'另一份签名。' };
  const version = await letterVersion(copy);
  expect(version).not.toBe(await letterVersion(plain));
  const note = {id:'c'.repeat(32),format:replyFormat,version,question:'',branch:null,line:0,before:'',after:''};
  for (const inspection of ['light','text','skip']) {
    const reply = parseReply(JSON.stringify({...note,inspection}),version,copy);
    const raw = serializeBatch({copy,version,title:'',question:'',replies:[reply]});
    expect((await parseBatch(raw)).replies[0].inspection).toBe(inspection);
  }
  expect(() => parseReply(JSON.stringify(note),version,copy)).toThrow();
  expect(() => parseReply(JSON.stringify({...note,inspection:'light'}),version,plain)).toThrow();
});

it('页边批注只锚定读到的结局，处理状态只从作者归档恢复', async()=>{
  const copy:ReaderCopy = readerCopy(compileExcerpt('车站','','车来了。',[
    {label:'走',outcome:'人没来。'},{label:'等',outcome:'回头。\n是他。'},
  ])!.scenes,1);
  copy.lead = ['不见不散。'];
  const version = await letterVersion(copy);
  const margins = [{at:3,comment:'怎么认出来的？',suggestion:'看见了红围巾。'}];
  const raw = {format:replyFormat,id:'f'.repeat(32),version,line:null,branch:1,question:'',before:'',after:'',margins,resolved:[0]};
  const reply = parseReply(JSON.stringify(raw),version,copy);
  expect(reply).not.toHaveProperty('resolved');
  expect(readingPath(copy,reply.branch)[reply.margins![0].at]).toBe('是他。');
  expect(()=>parseReply(JSON.stringify({...raw,branch:0}),version,copy)).toThrow();
  expect(()=>parseReply(JSON.stringify({...raw,margins:Array(5).fill(margins[0])}),version,copy)).toThrow();
  const data = {title:'车站',question:'',version,copy,replies:[raw]};
  expect((await parseBatch(serializeBatch(data))).replies[0].resolved).toEqual([0]);
  raw.resolved = [1];
  await expect(parseBatch(serializeBatch(data))).rejects.toThrow();
});

it('多幕批注只归并当时走法相同的段落，保留通往不同结局的回信',()=>{
  const branches=[['取票','进门'],['取票','等候'],['退票','等候']].map(([a,b])=>({
    label:a+' → '+b,changes:[],lines:['钟响了。','雨停了。'],turns:[{label:a,at:0},{label:b,at:1}],
  }));
  const copy={speaker:'',pause:1,lines:['站台。'],branches};
  const replies=branches.map((_,branch)=>({branch,id:String(branch),before:'',after:'',version:'v',format:replyFormat,
    question:'',line:null,margins:[1,2].map(at=>({at,comment:'好',suggestion:''}))}));
  const groups=commonMargins(copy,replies);
  expect(groups).toHaveLength(1);
  expect(groups[0]).toMatchObject({prefix:'取票',quote:'钟响了。'});
  expect([...groups[0].replies.keys()]).toEqual(['0','1']);
});

it('开场意见跨分支汇合，重复留言不重复计票，同文结局各自保留',()=>{
  const copy = readerCopy(compileExcerpt('车站','','开门。',[
    {label:'进',outcome:'天亮了。'},{label:'等',outcome:'天亮了。'},
  ])!.scenes,1);
  const replies = [0,1].map(branch=>({branch,id:String(branch),before:'',after:'',version:'v',format:replyFormat,
    question:'',line:null,margins:[0,0,1].map(at=>({at,comment:'好',suggestion:''}))}));
  const groups = commonMargins(copy,replies);
  expect(groups).toHaveLength(1);
  expect(groups[0].quote).toBe('开门。');
  expect(groups[0].replies.size).toBe(2);
  expect(groups[0].replies.get('0')).toEqual([0,1]);
});
