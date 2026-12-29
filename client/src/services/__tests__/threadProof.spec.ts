// @vitest-environment jsdom
import {it,expect} from 'vitest';
import {threadProof} from '../threadProof';

it('审阅稿只有选定引文，独立试读稿连旧文和伏笔标签也不携带',()=>{
  const rows=[{position:1,role:'setup',quote:'旧稿私密',draft:'新稿 <script>alert(1)</script>',note:'秘密批注'},
    {position:4,role:'payoff',quote:'港口的灯'}];
  const words={setup:'伏笔',payoff:'兑现',excerpt:'摘录',clean:'试读',proof:'对读稿',both:'双栏',original:'原稿',revised:'试改'};
  const render=(clean:boolean)=>new DOMParser().parseFromString(threadProof(rows,clean,words,'zh-CN','#445599'),'text/html');
  const proof=render(false);
  expect(proof.querySelector('.original p')?.textContent).toBe('旧稿私密');
  expect(proof.querySelector('.revised p')?.textContent).toBe(rows[0].draft);
  expect(proof.querySelectorAll('input[type=radio]')).toHaveLength(3);
  expect(proof.documentElement.outerHTML).not.toContain('秘密批注');
  const clean=render(true);
  expect(clean.documentElement.outerHTML).not.toMatch(/旧稿私密|秘密批注|伏笔|兑现/);
  expect(clean.querySelectorAll('main p')).toHaveLength(2);
  for(const page of [clean,proof]){
    expect(page.querySelector('script,iframe,img,[href],[src]')).toBeNull();
    expect(page.body.textContent).toContain('港口的灯');
    expect(page.documentElement.lang).toBe('zh-CN');
  }
});
