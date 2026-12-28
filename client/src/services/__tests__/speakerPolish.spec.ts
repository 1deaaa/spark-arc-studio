import {it,expect} from 'vitest';
import {polishSuggestions,readingPassages} from '../speakerPolish';

it('只接收本批次的有效改句，分支位置只能来自原稿',()=>{
  const line={scene:'岛',scene_index:1,ordinal:2,choices:['左'],search:'走吧',replacement:''};
  const draft={id:'one',base:'version',speaker:'她',lines:[line,{...line,ordinal:3,choices:['右']}]};
  const edit={n:2,text:'走了'};
  for (const edits of [[edit,edit],[{...edit,n:0}],[{...edit,n:3}],[{...edit,choices:[]}],
    ...['<choice>','[他]','走吧','走了\n','# 主场景','…'].map(text=>[{n:2,text}])]) {
    expect(()=>polishSuggestions(draft,JSON.stringify({id:'one',edits}))).toThrow();
  }
  expect(()=>polishSuggestions(draft,JSON.stringify({id:'two',edits:[edit]}))).toThrow();
  expect(polishSuggestions(draft,JSON.stringify({id:'one',edits:[edit]}))[0].line.choices).toEqual(['右']);
});

it('同一段只读一次，分支和跳转前后分段，未选分支不串进来',()=>{
  const lines=['甲','乙','丙','丁','戊','己','庚'].map((search,ordinal)=>({
    startsPassage:[0,3,5].includes(ordinal),speaker:'他',
    line:{scene:'家',scene_index:0,ordinal,choices:[],search}
  }));
  const result=readingPassages(lines,[0,1,5].map(i=>({...lines[i].line,replacement:''})));
  expect(result.map(rows=>rows.map(row=>row.text).join(''))).toEqual(['甲乙丙','己庚']);
});
