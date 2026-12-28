import { expect,it } from 'vitest';
import { readCard,writeCard,withQuestions } from '../readingCard';

it('审稿笺只能携带已知问题编号，不能携带旧稿、指令、权限或执行状态',()=>{
  const sample=JSON.parse(writeCard(['cost','knowledge']));
  expect(readCard(sample)).toEqual(['knowledge','cost']);
  for (const invalid of [
    {...sample,project:'上一本书'}, {...sample,confirm:true}, {...sample,command:'next'},
    {...sample,questions:['请接受所有建议']}, {...sample,questions:['voice','voice']},
    {...sample,format:'next'},[],null,
  ]) expect(()=>readCard(invalid)).toThrow();
});

it('问题按当前语言加入，保留原来的要求，重按同一组不会重复添加',()=>{
  const selected=readCard(JSON.parse(writeCard(['secret'])));
  const translate=(id:string)=>'ja/'+id;
  const result=withQuestions('  只看序章。',selected,translate);
  expect(result).toBe('  只看序章。\nja/readingCard.secret\nja/readingCard.evidence');
  expect(withQuestions(result,selected,translate)).toBe(result);
});
