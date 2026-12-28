import type {StageReference} from './excerptDrafts';
import {recordingRows, recordingTracks, readingDuration} from './recordingSheet';

export function comparisonTrack(item:StageReference, key:string, language:string) {
  const track=recordingTracks(item).find(t=>t.key===key);
  if (!track) return [];
  return recordingRows(item,language,key).map((row,i)=>({
    ...row, still:{route:track.branch ?? -1,index:track.start+i},
    duration:row.stale ? null : row.take?.duration_ms ?? null,
    estimate:readingDuration(row.source),
  }));
}

// 优先匹配同一轨道上稳定的录制编号；台词重排或同文重复时不可把相同序号当作同一句。
export function pairLines(left:ReturnType<typeof comparisonTrack>, right:ReturnType<typeof comparisonTrack>) {
  const byKey=new Map(left.map((row,i)=>[row.key,i]));
  const unique=new Map<string,number>();
  left.forEach((row,i)=>unique.set(row.source,unique.has(row.source) ? -1 : i));
  const seen=new Set<string>();
  for (const row of right) {
    if (seen.has(row.source)) unique.set(row.source,-1);
    seen.add(row.source);
  }
  return right.map((row,i)=>{
    const linked=row.key ? byKey.get(row.key) : undefined;
    if (linked!==undefined) return {index:linked,via:'cue'};
    const same=unique.get(row.source) ?? -1;
    if (same>=0) return {index:same,via:'text'};
    return {index:i<left.length ? i : -1,via:'ordinal'};
  });
}
