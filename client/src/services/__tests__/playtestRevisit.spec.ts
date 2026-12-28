import { expect, it } from 'vitest';
import { encodeCard } from '../playtestCard';
import { checkRevisit, exportRevisit } from '../playtestRevisit';

const previous = { owner:true, snapshot:'earlier' };
const next = { owner:true, snapshot:'current' };
const stories = (line: string, choice = '留下') => [{ scene_name:'码头', dlg: [
  { txt:'风很大。', opt:[{ optn:'离开',dia:[{ txt:'未选中的结局' }] },{ optn:choice }] },
  { txt:line, speaker:'旅客', thought:'私有构思' },
] }];
const start = { sceneIndex:0, dialogueIndex:0, branch:[] };
const card = encodeCard('earlier', { ...start, dialogueIndex:1 }, 'logic', '私人留言', '雨停了。',
  { start, steps:[1] });

it('在旧版核对反馈后只导出沿途信息，新版逐句比较，路径错位时不套用', async () => {
  const old = stories('雨停了。');
  const blob = exportRevisit(previous, old, card);
  const raw = await new Promise<string>((resolve,reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsText(blob);
  });
  expect(raw).not.toMatch(/私人留言|私有构思|未选中的结局|离开/);
  expect(checkRevisit(next, stories('雪停了。'), raw).changes).toEqual([
    { index:1, before:'雨停了。', after:'雪停了。' },
  ]);
  expect(checkRevisit(next, old, raw).changes).toEqual([]);
  expect(() => exportRevisit({ ...previous, owner:false }, old, card)).toThrow();
  expect(() => exportRevisit(next, old, card)).toThrow();
  expect(() => checkRevisit(previous, old, raw)).toThrow('same');
  expect(() => checkRevisit({ ...next, owner:false }, old, raw)).toThrow();
  expect(() => checkRevisit(next, stories('雪停了。', '出发'), raw)).toThrow('route');
});
