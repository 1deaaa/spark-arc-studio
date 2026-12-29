import type {ThreadQuote} from './revealStudy';
import css from './threadProof.css?raw';

export const proofKeys=['proof','setup','payoff','original','revised','both','excerpt','clean'] as const;
type Words=Record<typeof proofKeys[number],string>;

// 生成不运行脚本的离线审阅页。干净稿在组装时就排除旧句，不靠隐藏样式遮盖。
export function threadProof(rows:ThreadQuote[],clean:boolean,words:Words,locale:string,color:string) {
  const doc=document.implementation.createHTMLDocument(clean?words.clean:words.proof);
  doc.documentElement.lang=locale;
  const meta=doc.createElement('meta');
  meta.setAttribute('charset','utf-8');
  doc.head.prepend(meta);
  for(const [name,content] of [
    ['viewport','width=device-width, initial-scale=1'],
    ['Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"],
  ]) {
    const tag=doc.createElement('meta');
    tag.setAttribute(name==='viewport'?'name':'http-equiv',name);
    tag.content=content;
    doc.head.append(tag);
  }
  const style=doc.createElement('style');
  style.textContent=css;
  doc.head.append(style);
  const body=doc.body;
  if(/^#[0-9a-f]{6}$/i.test(color)) body.style.setProperty('--ink',color);
  function add(tag:string,parent:HTMLElement,text='',className='') {
    const el=doc.createElement(tag);
    el.textContent=text;
    if(className) el.className=className;
    parent.append(el);
    return el;
  }
  const header=add('header',body);
  add('small',header,'SparkArc');
  add('h1',header,doc.title);
  add('p',header,words.excerpt);
  if(!clean) {
    for(const key of ['both','original','revised'] as const) {
      const radio=doc.createElement('input');
      radio.type='radio';
      radio.name='edition';
      radio.id=key;
      radio.defaultChecked=key==='both';
      body.append(radio);
      add('label',body,words[key]).setAttribute('for',key);
    }
  }
  const main=add('main',body);
  for(const row of rows) {
    const article=add('article',main);
    add('h2',article,String(row.position).padStart(2,'0')+(clean?'':' · '+words[row.role==='setup'?'setup':'payoff']));
    if(clean || !row.draft) {
      add('p',article,row.draft??row.quote,'single');
    } else {
      for(const key of ['original','revised'] as const) {
        const column=add('section',article,'',key);
        add('small',column,words[key]);
        add('p',column,key==='original'?row.quote:row.draft);
      }
    }
  }
  return '<!doctype html>\n'+doc.documentElement.outerHTML;
}
