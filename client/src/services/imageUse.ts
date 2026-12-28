import type {SavedExcerpt,StageReference} from './excerptDrafts';
import {excerptFrames,excerptRows,shotTracks,type ShotKey} from './excerptScene';
import type {PresentationPayload} from './presentationService';
import {indexPresentationAssets,presentationAssetUrl,resolveDefaultCharacterSprite} from '@/utils/playerPresentation';

export type ImageQuery={id:string;track:ShotKey};
export type ImageUse={
  item:SavedExcerpt; version:StageReference; reference:boolean; track:ShotKey; id:string;
  start:number; end:number; quote:string; locked:boolean; missing:boolean; url:string;
  kind:'visible'|'covered'|'orphan'|'automatic';
  inherited:boolean; branches:string[]; detached?:number;
};

export function imageIssues(rows:ImageUse[],failedFiles:ReadonlySet<string>=new Set()) {
  return rows.filter(row=>row.missing || row.kind==='orphan' || failedFiles.has(row.url));
}

// 保留所有引用区间，按需检查文件后再将加载失败映射回台词。
export function imageUses(items:SavedExcerpt[], payload:PresentationPayload, query?:ImageQuery) {
  const assets=payload.manifest?.assets ?? {};
  const resolve=indexPresentationAssets(assets);
  const requested=query && resolve(query.id,shotTracks[query.track]);
  const tracks=query ? [query.track] : Object.keys(shotTracks) as ShotKey[];
  const results:ImageUse[]=[];
  function scan(item:SavedExcerpt,version:StageReference,reference:boolean) {
    const rows=excerptRows(version.text);
    const shots=version.shots ?? [];
    const frames=excerptFrames(rows,shots);
    const locks=new Set(reference ? [] : item.locked_frames);
    const speaker=version.speaker.trim() || '旁白';
    const automatic=tracks.includes('sprite') ? resolveDefaultCharacterSprite({speaker},{},assets)?.id : undefined;
    const direct=new Map(shots.map(shot=>[shot.line,shot]));
    for (const track of tracks) {
      const cache=new Map<string,{matches:boolean;missing:boolean;url:string}>();
      function lookup(id:string) {
        let result=cache.get(id);
        if (!result) {
          const asset=resolve(id,shotTracks[track]);
          const url=presentationAssetUrl(asset,payload.assetBaseUrl);
          const missing=!url;
          const matches=!query || id===query.id || (!!requested && asset===requested);
          result={matches,missing,url};
          cache.set(id,result);
        }
        return result;
      }
      let last:ImageUse|undefined;
      frames.forEach((frame,index)=>{
        const fallback=track==='sprite' && !frame.sprite;
        const id=fallback ? automatic : frame[track];
        if (!id || id==='clear') return;
        const {matches,missing,url}=lookup(id);
        if (!matches) return;
        const row=rows[index];
        const illustration=frame.illustration;
        const covered=track!=='illustration' && illustration &&
          presentationAssetUrl(resolve(illustration,'scene_illustration'),payload.assetBaseUrl);
        const kind=covered ? 'covered' : fallback ? 'automatic' : 'visible';
        const locked=locks.has(row.id);
        const inherited=track!=='sprite' && !direct.get(row.id)?.[track];
        if (last && last.end===index-1 && last.locked===locked && last.kind===kind && last.id===id) {
          last.end=index;
          last.inherited ||= inherited;
        } else {
          last={item,version,reference,track,id,kind,locked,missing,url,inherited,start:index,end:index,quote:row.text,branches:[]};
          results.push(last);
        }
        if (index===frames.length-1 && track!=='sprite' && version.fork) {
          last.branches=version.branches.map(b=>b.label);
        }
      });
      for (const [detached,shot] of shots.entries()) {
        const id=shot[track];
        if (shot.line!==null || !id || id==='clear') continue;
        const {matches,missing,url}=lookup(id);
        if (!matches) continue;
        results.push({item,version,reference,track,id,kind:'orphan',detached,locked:false,missing,url,
          inherited:false,start:-1,end:-1,quote:shot.caption,branches:[]});
      }
    }
  }
  for (const item of items) {
    scan(item,item,false);
    if (item.reference) scan(item,item.reference,true);
  }
  return results;
}
