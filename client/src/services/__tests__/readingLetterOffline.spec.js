import { expect, it } from 'vitest';
import { compileExcerpt } from '../excerptScene';
import { letterCaptions } from '../letterCaptions';
import { letterEdition, readerPosition, readerCopy, parseReply, printLetter, letterVersion } from '../readingLetter';

it('多幕只提供当前前缀下的选项，结局回信与作者回看落到同一路线',async()=>{
  const {JSDOM}=await import('jsdom');
  const branches=[['拿票','敲门','门开了。'],['拿票','回家','天亮了。'],['借伞','回家','雨停了。']].map(([a,b,end])=>({
    label:a+' → '+b,changes:[],lines:['到了。',end],turns:[{label:a,at:0},{label:b,at:1}],
  }));
  const copy={speaker:'',pause:1,lines:['选择。'],branches};
  const version=await letterVersion(copy);
  function render(revisit){
    const html=printLetter(copy,version,{title:'信',question:'接下来呢',locale:'zh-CN',color:'#335d98',words:{},revisit});
    return new JSDOM(html,{runScripts:'dangerously',beforeParse(window){
      window.HTMLElement.prototype.scrollIntoView=()=>{};
    }});
  }
  const page=render();
  try {
    const doc=page.window.document;
    const options=()=>Array.from(doc.querySelectorAll('#actions button'));
    expect(options()).toHaveLength(2);
    expect(doc.querySelector('#actions').textContent).not.toContain('敲门');
    options()[1].click();
    expect(options()).toHaveLength(1);
    expect(options()[0].textContent).toBe('回家');
    expect(doc.querySelector('#trail').textContent).toContain('到了。');
    options()[0].click();
    expect(doc.querySelector('#ending').textContent).toBe('到了。雨停了。');
    const end=doc.querySelector('#ending p:last-child');
    end.click();
    const remark=doc.querySelector('#annotations textarea');
    expect(doc.activeElement).toBe(remark);
    remark.value='想知道雨为什么停';
    remark.dispatchEvent(new page.window.Event('input'));
    end.click();
    expect(doc.querySelectorAll('#annotations article')).toHaveLength(1);
    doc.querySelector('#copy').click();
    const reply=parseReply(doc.querySelector('#raw').value,version,copy);
    expect(reply.branch).toBe(2);
    expect(reply.margins[0].at).toBe(2);
    expect(readerPosition(copy,reply).focus).toBe(2);
    const replay=render(readerPosition(copy,reply));
    try {expect(replay.window.document.querySelector('#ending').textContent).toBe('到了。雨停了。');}
    finally {replay.window.close();}
  } finally {page.window.close();}
});

it('离线读者可以只留批注，移除后不会把旧意见塞进回信', async()=>{
  const { JSDOM } = await import('jsdom');
  const copy = readerCopy(compileExcerpt('信', '', '船来了。\n我留在岸上。',[]).scenes,1);
  const version = await letterVersion(copy);
  const html = printLetter(copy,version,{title:'信',question:'猜一猜',locale:'zh-CN',color:'#335d98',words:{}});
  const page = new JSDOM(html,{runScripts:'dangerously',beforeParse(window){
    window.HTMLElement.prototype.scrollIntoView = ()=>{};
  }});
  try {
    const doc = page.window.document;
    const button = (selector)=>doc.querySelector(selector);
    button('#size').value='26';
    button('#size').dispatchEvent(new page.window.Event('input'));
    button('#ink').click();
    button('#still').click();
    button('#readingSkip').click();
    expect(doc.activeElement).toBe(button('#before'));
    button('#actions button').click();
    button('#readingSkip').click();
    expect(doc.activeElement).toBe(button('#after'));
    button('#addMargin').click();
    const select = doc.querySelector('#annotations select');
    select.selectedIndex = 1;
    select.dispatchEvent(new page.window.Event('change'));
    const comment = doc.querySelector('#annotations textarea');
    comment.value='为什么不上船？';
    comment.dispatchEvent(new page.window.Event('input'));
    expect(button('#save').disabled).toBe(false);
    button('#copy').click();
    const raw = (doc.querySelector('#raw')).value;
    expect(parseReply(raw,version,copy).margins).toEqual([{at:1,comment:comment.value,suggestion:''}]);
    expect(raw).not.toContain('我留在岸上');
    expect(JSON.parse(raw)).not.toHaveProperty('readingSize');
    expect(JSON.parse(raw)).not.toHaveProperty('paper');
    button('#envelope').open=true;
    button('#sharePaper').click();
    const summary=button('#letterPreview').textContent;
    expect(summary).toContain(comment.value);
    expect(summary).toContain('我留在岸上');
    expect(summary).toContain('26 px');
    expect(button('#packet').textContent).not.toContain('我留在岸上');
    const envelope=JSON.parse(button('#packet').textContent);
    expect(envelope.paper).toEqual({size:26,ink:true,still:true});
    expect(()=>parseReply(JSON.stringify({...envelope,paper:{...envelope.paper,device:'unknown'}}),version,copy)).toThrow();
    const reply=parseReply(JSON.stringify(envelope),version,copy);
    const again=printLetter(copy,version,{title:'信',question:'猜一猜',locale:'zh-CN',color:'#335d98',words:{},
      revisit:readerPosition(copy,reply)});
    expect(again).not.toContain(comment.value);
    const preview=new JSDOM(again,{runScripts:'dangerously',beforeParse(window){
      window.HTMLElement.prototype.scrollIntoView=()=>{};
    }});
    try {
      const paper=preview.window.document;
      expect(paper.querySelector('.revisited').textContent).toBe('我留在岸上。');
      expect(paper.documentElement.classList.contains('ink')).toBe(true);
      expect(paper.querySelector('#size').value).toBe('26');
      expect(paper.querySelector('#save').hidden).toBe(true);
    } finally {preview.window.close();}
    button('#sharePaper').click();
    expect(JSON.parse(button('#packet').textContent)).not.toHaveProperty('paper');
    expect(button('#letterPreview').textContent).not.toContain('26 px');
    button('#annotations button').click();
    expect(button('#save').disabled).toBe(true);
  } finally {
    page.window.close();
  }
});

it('双语信按截稿和单条路线裁剪译文，切换不改变回信的原文位置', async()=>{
  const {JSDOM}=await import('jsdom');
  const cue=(track,line,source,translation)=>({key:track+line,track,line,takes:{en:{
    source,speaker:'',translation,actor:'私人姓名',pronunciation:'私人读音',duration_ms:null,
  }}});
  const saved={speaker:'',text:'清晨。\n船来了。\n走吗？',fork:true,
    branches:[{label:'走',outcome:'好。'},{label:'留',outcome:'好。'}],
    cues:[cue('main',0,'清晨。','Morning'),cue('main',1,'旧稿','Outdated'),cue('main',2,'走吗？','Shall we?'),
      cue('choice:走',0,'好。','Excluded'),cue('choice:留',0,'好。','Stay </script><em>here</em>')]};
  const full=readerCopy(compileExcerpt('信','',saved.text,saved.branches).scenes,3);
  const prefix=letterEdition(full,'prefix',1,1).copy;
  expect(letterCaptions(saved,prefix,'en')).toEqual({language:'en',main:['Morning'],branches:[]});
  const copy=letterEdition(full,'only:留').copy;
  const version=await letterVersion(copy);
  const html=printLetter(copy,version,{title:'信',question:'如何？',locale:'zh-CN',color:'#335d98',words:{},
    translations:letterCaptions(saved,copy,'en'),translationLabel:'对照'});
  expect(html).not.toMatch(/Excluded|Outdated|私人姓名|私人读音/);
  const page=new JSDOM(html,{runScripts:'dangerously',beforeParse(window){
    window.HTMLElement.prototype.scrollIntoView=()=>{};
  }});
  try {
    const doc=page.window.document;
    expect(doc.querySelector('#opening .translation').textContent).toBe('Morning');
    doc.querySelector('#bilingual').click();
    expect(doc.documentElement.classList.contains('original')).toBe(true);
    doc.querySelector('#actions button').click();
    doc.querySelector('#bilingual').click();
    expect(doc.querySelector('#ending .translation').textContent).toBe('Stay </script><em>here</em>');
    expect(doc.querySelector('#ending em')).toBeNull();
    doc.querySelector('#ending p').click();
    expect(doc.querySelector('#annotations select').selectedIndex).toBe(3);
  } finally { page.window.close(); }
});
