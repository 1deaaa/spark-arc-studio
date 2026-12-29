import {advanceFrame,type ExcerptShot} from './excerptScene';
import type {ArcDialogueNode} from './arcParser';
import type {PresentationPayload} from './presentationService';
import {normalizeSpritePosition,framePosition,indexPresentationAssets,presentationAssetUrl,
  resolveDefaultCharacterSprite} from '@/utils/playerPresentation';

// 回跳时按原始顺序继承背景和插图，立绘始终由正在说话的这一句决定。
export function mainFrames(lines:ArcDialogueNode[]) {
  let frame:ReturnType<typeof advanceFrame>={};
  return lines.map(node=>frame=advanceFrame(frame,node.show??node.presentation));
}

export function artResolver(payload?:PresentationPayload) {
  const assets=payload?.manifest?.assets??{};
  const resolve=indexPresentationAssets(assets);
  return (frame:ReturnType<typeof advanceFrame>,current:ArcDialogueNode|undefined,broken:ReadonlySet<string>)=>{
    const missing: string[] = [];
    function lookup(value: unknown, type: Parameters<typeof resolve>[1]) {
      if (typeof value !== 'string' || !value || value === 'clear') return '';
      const url = presentationAssetUrl(resolve(value, type), payload?.assetBaseUrl);
      if (url && !broken.has(url)) return url;
      if (payload) missing.push(value);
      return '';
    }
    const {bg,illustration}=frame;
    const sprite = (current?.show ?? current?.presentation)?.sprite ??
      resolveDefaultCharacterSprite(current, {}, assets)?.id;
    const image = lookup(illustration, 'scene_illustration');
    const focus = !image && typeof bg === 'string' ? resolve(bg,'background')?.focus : undefined;
    return {
      focus,
      actorPosition: normalizeSpritePosition(typeof sprite === 'string' ? resolve(sprite,'character_sprite') : undefined),
      background: image || lookup(bg, 'background'),
      position: framePosition(focus),
      sprite: image ? '' : lookup(sprite, 'character_sprite'),
      missing: missing.join(' · '),
    };
  };
}

type FrameArt=ReturnType<ReturnType<typeof artResolver>>;
export type ShotGroup={start:number;end:number;art:FrameArt;review:boolean};

export function storyboard(lines:ArcDialogueNode[],rows:{id:number;text:string}[],shots:ExcerptShot[],
                            payload:PresentationPayload,broken:ReadonlySet<string>) {
  const resolve=artResolver(payload);
  const frames=mainFrames(lines);
  const cues=new Map(shots.map(shot=>[shot.line,shot.caption]));
  const groups:ShotGroup[]=[];
  if (rows.length!==lines.length) return groups;
  lines.forEach((line,i)=>{
    const art=resolve(frames[i],line,broken);
    const prior=groups.at(-1);
    const caption=cues.get(rows[i].id);
    const review=caption!==undefined && caption!==rows[i].text;
    if (prior && !review && !prior.review && prior.art.missing===art.missing &&
        prior.art.background===art.background && prior.art.position===art.position &&
        prior.art.sprite===art.sprite && (!art.sprite || prior.art.actorPosition===art.actorPosition)) {
      prior.end=i;
    } else groups.push({start:i,end:i,art,review});
  });
  return groups;
}
