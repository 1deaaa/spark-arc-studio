import { expect,it } from 'vitest';
import { backgroundAt, incomingIllustration, updateCues } from '../dialogueCues';
import { advanceFrame } from '../excerptScene';
import { parseArc, serializeToArc, type ArcDialogueNode } from '../arcParser';
import {untimedClips,readClipTime} from '../clipTimes';
import { branchRecordingRisks, lineImpacts, voiceTargets,takeFields,localClips, stageCaptions, recordingRows,recordingSheet,returnedSheet,captionPlan,subtitleFile } from '../recordingSheet';
import type { SavedExcerpt, StageReference } from '../excerptDrafts';

it('分支回到本场才参与上文插图判断，换背景会结束插图',()=>{
  const line=(id:number, illustration?:string):ArcDialogueNode=>({id,txt:'夜',chr:-1,presentation:{illustration}});
  const fork=line(1,'star'), left=line(2,'moon'), right=line(3), end=line(4);
  fork.opt=[{optn:'左',dia:[left],__oid:'a'},{optn:'右',dia:[right],__oid:'b'}];
  const lines=[fork,end];
  expect(incomingIllustration(lines,right)).toEqual({kind:'known',id:'star'});
  expect(incomingIllustration(lines,end)).toEqual({kind:'varies'});
  left.presentation={bg:'forest'};
  expect(backgroundAt(lines,end)).toEqual({kind:'varies'});
  expect(backgroundAt(lines,left)).toEqual({kind:'known',id:'forest'});
  left.next='另一场';
  expect(incomingIllustration(lines,end)).toEqual({kind:'known',id:'star'});
  expect(backgroundAt(lines,end)).toEqual({kind:'known',id:''});
  end.presentation={bg:'night'};
  expect(backgroundAt(lines,end)).toEqual({kind:'known',id:'night'});
  expect(incomingIllustration(lines,end)).toEqual({kind:'known',id:''});
});

it('主动退场与沿用上文经过 ARC 保存重开仍有不同播放结果',()=>{
  const scenes=parseArc('# 门\n[旁白]\n雨\n@show illustration:rain\n[旁白]\n停\n');
  const target=scenes[0].dia[1];
  for (const [value,expected] of [['clear',undefined],[null,'rain']] as const) {
    Object.assign(target,updateCues(target,{illustration:value}));
    const reopened=parseArc(serializeToArc(scenes))[0].dia;
    expect(reopened.reduce<ReturnType<typeof advanceFrame>>((prior,node)=>
      advanceFrame(prior,node.show ?? node.presentation),{}).illustration).toBe(expected);
  }
});

it('逐句改编核对画面继承、空行后的位置、保护与同一轨道各语言的原句',()=>{
  const take={speaker:'青',actor:'',pronunciation:'',translation:'',duration_ms:null};
  const item={text:'风。\n\n雨。\n夜。',speaker:'青',locked_frames:[2],
    shots:[{line:0,bg:'shore',illustration:'moon',caption:'风。'},{line:2,sprite:'blue',caption:'雨。'}],
    cues:[{key:'a',line:2,takes:{en:{...take,source:'雨。'},ja:{...take,source:'雪。'}}},
          {key:'b',line:2,track:'choice:回家',takes:{ko:{...take,source:'回家。'}}}],
  } as unknown as SavedExcerpt;
  const rows=lineImpacts(item,'风。\n\n雪。\n夜。',new Set([2]));
  expect(rows).toEqual([{id:2,index:1,quote:'雪。',review:true,locked:true,assigned:['sprite'],covered:true,inherited:['bg','illustration'],languages:['en']}]);
  expect(recordingRows({...item,text:'风。\n\n雪。'},'en')[1].stale).toBe(true);
});

it('录制单按编号对照，变更的原句跳过，未复核或缺少时长不能出字幕',()=>{
  const item={id:'draft',text:'风。\n\n雨。',speaker:'青',cues:['风。','雨。'].map((source,i)=>({
    key:String(i),line:i*2,takes:{en:{source,speaker:'青',actor:'A',pronunciation:'',duration_ms:i?3200:59900,
      translation:i?'Rain.':'Wind <3'}},
  }))} as unknown as SavedExcerpt;
  const file=JSON.parse(recordingSheet(item,'en'));
  expect(subtitleFile(recordingRows(item,'en'))).toContain('00:00:59.900 --> 00:01:03.100');
  expect(subtitleFile(recordingRows(item,'en'))).toContain('Wind &lt;3');
  file.lines[1].actor='B';
  file.lines.reverse();
  item.text='雪。\n\n雨。';
  const updated=returnedSheet(JSON.stringify(file),item,'en');
  expect(updated.skipped).toBe(1);
  expect(updated.candidates[0]).toMatchObject({index:1,original:{actor:'A'},incoming:{actor:'B'}});
  expect(subtitleFile(recordingRows(item,'en'))).toBeNull();
  file.lines.push(file.lines[0]);
  expect(()=>returnedSheet(JSON.stringify(file),item,'en')).toThrow();
});

it('同一句在开场和不同选项中独立录制，交换分支后仍跟随选择，后续单独计时',()=>{
  const item={id:'draft',text:'再见。',speaker:'青',fork:true,
    branches:[{label:'走',outcome:'再见。',consequence:{text:'再见。'}},{label:'留',outcome:'再见。'}],
    cues:[undefined,'choice:走','after:走','choice:留'].map((track,i)=>({
      track,key:String(i),line:0,takes:{en:{source:'再见。',speaker:i?'':'青',actor:'',pronunciation:'',
        duration_ms:2200,translation:['Bye','Goodbye','Farewell','See you'][i]}},
    }))} as unknown as SavedExcerpt;
  item.branches.reverse();
  const captions=stageCaptions(item,'en',{});
  expect(captions.main[0]?.translation).toBe('Bye');
  expect(captions.branches[0][0]?.translation).toBe('See you');
  expect(captions.branches[1].map(row=>row?.translation)).toEqual(['Goodbye','Farewell']);
  const raw=recordingSheet(item,'en','after:走');
  expect(()=>returnedSheet(raw,item,'en','choice:走')).toThrow();
  expect(()=>returnedSheet(raw,item,'en')).toThrow();
  expect(subtitleFile(recordingRows(item,'en','after:走'))).toContain('00:00:00.000 --> 00:00:02.200');
  const whole=captionPlan(item,'en',{route:'走'},'both')!;
  expect(whole.file).toContain('00:00:04.400 --> 00:00:06.600\n再见。\nFarewell');
  expect(whole.file).not.toContain('See you');
  expect(whole.seconds).toBe(6.6);
  expect(captionPlan(item,'en',{route:'不存在'},'both')).toBeNull();
  item.cues![0].takes.en.translation='';
  expect(captionPlan(item,'en',{route:'走'},'original')?.file).toContain('再见。');
  expect(captionPlan(item,'en',{route:'走'},'translated')?.issues[0].reason).toBe('missingText');
  item.branches[1].consequence!.text='晚安。';
  expect(captionPlan(item,'en',{route:'走'},'original')).toMatchObject({
    file:null,issues:[{part:'after:走',index:0,reason:'review'}],
  });
  expect(stageCaptions(item,'en',{}).branches[1][1]).toBeUndefined();
});

it('按录制编号匹配本地文件，跳过重复、未知和已有的录音，只有单句明确选择才替换',()=>{
  const wav=(name:string)=>new File(['sample'],name);
  const rows=['a','b'].map((key,line)=>({key,line,source:'雨',speaker:'青',take:undefined,stale:false}));
  const batch=localClips(['a.wav','b.mp3','b.ogg','c.wav'].map(wav),rows,'main',new Map());
  expect(batch.added).toBe(1);
  expect(batch.skipped).toBe(3);
  expect(localClips([wav('a.ogg')],rows,'main',batch.clips).added).toBe(0);
  const single=localClips([wav('补录.wav')],rows,'main',batch.clips,'a');
  expect(single.clips.get('a')).toMatchObject({track:'main',speaker:'青',source:'雨',file:{name:'补录.wav'}});
  expect(batch.clips.get('a')?.file.name).toBe('a.wav');
});

it('按当前片段的人物与原词筛选读法，只给未填且已核对的空位提议',()=>{
  const rows=['重楼','重楼前','重楼上','远山','重楼外','重楼里','重楼下'].map((source,i)=>({
    key:String(i),line:i,source,speaker:i===4?'甲':'乙',stale:i===5,
    take:i===2?{source,speaker:'乙',...takeFields(),pronunciation:'人工读法'}:undefined,
  }));
  const changes={'2':takeFields(),'6':{...takeFields(),pronunciation:'尚未保存'}};
  const ref={key:'x',speaker:'乙',field:'pronunciation' as const,value:'chóng lóu',example:'重楼',count:1};
  expect(voiceTargets(rows,changes,ref,'重楼',0).map(row=>row.key)).toEqual(['0','1']);
  expect(voiceTargets(rows,changes,ref,'',1).map(row=>row.key)).toEqual(['1']);
  expect(voiceTargets(rows,changes,{...ref,field:'actor'},'重楼',0).map(row=>row.key)).toEqual(['0','1','2','6']);
});

it('批量计时保护已填、过期、切换分支或手动改过的录音',async()=>{
  const file=new File(['sample'],'录音.wav');
  const rows=['a','b','c','d','e'].map((key,line)=>({key,line,source:'雨',speaker:'青',
    take:line===1?{translation:'Rain',duration_ms:1200,actor:'',pronunciation:'',speaker:'青',source:'雨'}:undefined,
    stale:line===2}));
  const clips=new Map(rows.map(row=>[row.key,{file,track:row.key==='d'?'choice:走':'main',source:'雨',speaker:'青'}]));
  expect(untimedClips(rows,'main',clips,{e:{translation:'',duration_ms:2300,actor:'',pronunciation:''}})
    .map(row=>row.key)).toEqual(['a']);
  const stop=new AbortController();
  stop.abort();
  expect(await readClipTime(file,stop.signal)).toBeNull();
});

it('录制资料按选项名和唯一原句保留，改名、重复和删除后果才提示重连',()=>{
  const take={...takeFields(),source:'信到了。',speaker:''};
  const first={label:'登船',outcome:'停。\n风。',consequence:{event:'靠岸',cost:'',reward:'',text:take.source}};
  const other={label:'留下',outcome:'等。'};
  const item:StageReference={version:1,speaker:'',text:'序',fork:false,branches:[first,other],cues:[
    {track:'choice:登船',line:1,key:'a',takes:{ja:{...take,source:'风。'}}},
    {track:'after:登船',line:0,key:'b',takes:{en:take,ja:take}},
    {track:'choice:登船',line:null,key:'old',takes:{en:take}},
  ]};
  expect(branchRecordingRisks(item,[other,{...first,outcome:'风。\n停。'}])).toEqual([]);
  expect(branchRecordingRisks(item,[{...first,outcome:'风。\n风。'},other]).map(r=>r.key)).toEqual(['a']);
  expect(branchRecordingRisks(item,[{...first,label:'起航'},other]).map(r=>r.key)).toEqual(['a','b']);
  expect(branchRecordingRisks(item,[{...first,consequence:undefined},other])).toEqual([
    {key:'b',label:'登船',source:'信到了。',languages:['en','ja']}]);
});
