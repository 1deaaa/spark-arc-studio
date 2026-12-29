// 独立终端直接使用工作台的编译器。只接受标准输入中的数据，不加载工程提供的代码。
import { readFileSync } from 'node:fs';
import { readBranchChanges } from '../src/services/gameProposal.ts';
import { parseIdeaFile } from '../src/services/ideaFile.ts';

import { compileSequence, parseSequence, sequenceFormat } from '../src/services/ideaSequence.ts';
import { importYarn } from '../src/services/yarnBridge.ts';

function handoff(arc, routes, intent) {
  return {format:'sparkarc.handoff.v1',intent,files:{'story.arc':arc,'routes.json':routes}};
}

try {
  const raw=readFileSync(0,'utf8');
  if (process.argv[2]==='yarn') {
    const {blocked,notes,source,routes}=importYarn(raw);
    process.stdout.write(JSON.stringify({
      notes:notes.map(({line,reason})=>({line,reason})),
      brief:!blocked && routes.length ? handoff(source,routes,'') : null,
    }));
  } else {
    const value=JSON.parse(raw);
    if (process.argv[2]==='series') {
      const {parseSeriesWorld, seriesReport}=await import('../src/services/seriesWorld.ts');
      const read=data=>parseSeriesWorld(JSON.stringify(data));
      process.stdout.write(JSON.stringify(seriesReport(read(value.previous),read(value.book),read(value.incoming))));
    } else if (process.argv[2]==='proposal') {
      const changes=readBranchChanges(value.proposal,value.choices);
      process.stdout.write(JSON.stringify({changes:changes.length,
        full_consequences:changes.filter(({consequence:c})=>c===null || (c && 'event' in c)).length}));
    } else if (value?.format===sequenceFormat) {
      const file=parseSequence(value);
      const {arc,routes,deliverable}=compileSequence(file);
      if (!deliverable) process.exitCode=3;
      else process.stdout.write(JSON.stringify(handoff(arc,routes,file.intent.trim())));
    } else {
      const {content,compiled}=parseIdeaFile(value);
      process.stdout.write(JSON.stringify(handoff(compiled.arc,compiled.handoffRoutes,content.intent.trim())));
    }
  }
} catch (error) {
  process.exitCode = process.argv[2]==='proposal' && error.message==='unknown_choice' ? 4 : 2;
}
