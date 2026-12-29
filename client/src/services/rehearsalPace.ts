import {excerptFrames, type ExcerptShot} from './excerptScene';
import {readingDuration,validClipTime,type TakeFields,type recordingRows} from './recordingSheet';

export type PacePoint={index:number;ms:number};
export type PaceReason='cut'|'silence'|'question'|'subtitle'|'arrival';

// 只估算当前录制轨道。不把另一路的换景、台词或停顿带入本次阅读。
export function pacePlan(rows:ReturnType<typeof recordingRows>, changes:Record<string,TakeFields>,
                         shots:ExcerptShot[], phase:'main'|'choice'|'after') {
  const frames=phase==='main' ? excerptFrames(rows.map(r=>({id:r.line,text:r.source})),shots) : [];
  const bindings=new Map(shots.map(shot=>[shot.line,shot.caption]));
  let fixed=0;
  let duration=0;
  const points=rows.flatMap((row,index)=>{
    const take=row.key && changes[row.key] || (row.stale?undefined:row.take);
    const base=take?.duration_ms ?? readingDuration(row.source);
    duration+=base;
    if (!row.key || row.stale || take?.duration_ms!=null) {
      fixed++;
      return [];
    }
    const frame=frames[index], prior=frames[index-1];
    const translated=take?.translation ? readingDuration(take.translation) : 0;
    const reasons:PaceReason[]=[];
    let hold=0;
    const visible=frame?.illustration || frame?.bg;
    if (frame && prior && visible!==(prior.illustration || prior.bg) &&
        bindings.get(row.line)?.trim()===row.source) {
      reasons.push('cut');
      hold=650;
    } else if (phase!=='main' && index===0) {
      reasons.push('arrival');
      hold=450;
    }
    if (/(…|\.{3}|——|—)[”’」』"')）]*$/u.test(row.source)) {
      reasons.push('silence');
      hold+=800;
    } else if (/[?？][”’」』"')）]*$/u.test(row.source)) {
      reasons.push('question');
      hold+=400;
    }
    if (translated>base) reasons.push('subtitle');
    const ms=Math.ceil((Math.max(base,translated)+hold)/100)*100;
    if (!reasons.length || !validClipTime(ms)) return [];
    return [{index,base,ms,reasons,text:row.source}];
  });
  return {points,fixed,duration};
}
export type PacePlan=ReturnType<typeof pacePlan>;
