import { expect, it } from 'vitest';
import { encodeCard, readCard } from '../playtestCard';
import { relocatedLines, compareInDraft, encodeLocator, locateInDraft, parseLocator } from '../playtestLocator';

const text = '雪'.repeat(185) + '停了';
const line = { id: 1, txt: text, chr: '南星' };
const option = { optn: '拆信', __oid: 'a', dia: [line] };
const fork = { ...line, txt: '怎么办', opt: [{ ...option, optn: '离开' }, option] };
const scene = { scene: '码头', guide: '', intro: '', thought: '', dia: [fork] };
const stories = [{ scene_name: scene.scene, dlg: scene.dia }];
const point = { sceneIndex: 0, dialogueIndex: 0, branch: [{ via: 1, index: 0 }] };

function reference() {
  const raw = encodeCard('snapshot', point, 'logic', '信从哪来', text.slice(0, 180));
  const card = readCard(raw, 'snapshot', stories);
  if (!card || card === 'mismatch') throw Error('card');
  return encodeLocator(stories, card);
}

it('按分支和完整台词找回重排后的原句，不误选同前缀或另一分支', () => {
  const locator = parseLocator(reference())!;
  const parent = { ...option, dia: [{ ...line, txt: text + '吗' }, line] };
  const changed = { ...scene, dia: [line, { ...fork, opt: [parent, fork.opt[0]] }] };
  const hits = locateInDraft([{ ...scene, scene: '旧码头' }, changed], locator);
  expect(hits).toHaveLength(1);
  expect(hits[0].parent).toBe(parent);
  expect(hits[0].path).toEqual([2, 2, 1, 2]);
  expect(locator.note).toBe('信从哪来');
});

it('异地原句只放宽路径，保留同句异支和异幕证据，不混入改句或其他角色',()=>{
  const locator=parseLocator(reference())!;
  const other={...scene,scene:'夜船',dia:[line,{...line,chr:'北辰'},{...line,txt:text+'。'},fork]};
  const hits=relocatedLines([scene,other],locator);
  expect(hits.map(hit=>[hit.scene.scene,hit.choices])).toEqual([
    ['码头',['离开']],['夜船',[]],['夜船',['离开']],['夜船',['拆信']],
  ]);
  expect(relocatedLines([other],{...locator,options:['走']})).toEqual([]);
  expect(relocatedLines([other],{...locator,speaker:''})).toEqual([]);
});

it('改句对照排除同名场景中的其他选项和其他说话人',()=>{
  const locator=parseLocator(reference())!;
  const revised={...line,txt:'天亮了。'};
  const changed={...fork,opt:[{...option,optn:'留信',dia:[revised]},
    {...option,dia:[{...revised,chr:'北辰'},revised]}]};
  const scenes=[{...scene,dia:[changed]}];
  expect(compareInDraft(scenes,locator).map(hit=>hit.path)).toEqual([[1,1,2,2]]);
  expect(compareInDraft(scenes,{...locator,speaker:''})).toEqual([]);
  expect(compareInDraft(scenes,{...locator,options:['上船']})).toEqual([]);
});

it('重复句保留全部候选及上下文，改名后不退回旧坐标', () => {
  const locator = parseLocator(reference())!;
  const repeat = { ...option, dia: [line, fork, line] };
  const hits = locateInDraft([{ ...scene, dia: [{ ...fork, opt: [repeat] }] }], locator);
  expect(hits.map(h => [h.before, h.after])).toEqual([[undefined, '怎么办'], ['怎么办', undefined]]);
  expect(locateInDraft([scene], { ...locator, choices: ['扔掉'] })).toEqual([]);
  expect(parseLocator(JSON.stringify({ ...JSON.parse(reference()), choices: [{}] }))).toBeNull();
  expect(parseLocator('not json')).toBeNull();
});
