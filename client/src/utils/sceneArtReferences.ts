import type { PresentationAsset, PresentationReferenceDescriptor } from '@/services/presentationService';
import { indexPresentationAssets, presentationAssetUrl, selectDefaultCharacterSprite } from './playerPresentation';

export type ScenePicture = PresentationReferenceDescriptor & { title:string; thumbnail:string };

// 旧稿可以按别名定位，但绘图服务只接收清单键。路径和标题仅供作者在本机辨认。
export function sceneArtReferences(assets:Record<string,PresentationAsset>,
  source:{ background:string; previous:string; sprite:string; cast:string[] }, project:string) {
  const resolve = indexPresentationAssets(assets);
  const selected = new Map<PresentationAsset,ScenePicture['role']>();
  const add = (asset:PresentationAsset|undefined, role:ScenePicture['role']) => {
    if (asset?.path && !selected.has(asset)) selected.set(asset,role);
  };
  add(resolve(source.background,'background'),'scene');
  add(resolve(source.previous,'scene_illustration'),'continuity');
  const sprite = resolve(source.sprite,'character_sprite');
  add(sprite,'character');
  for (const id of new Set(source.cast)) {
    if (sprite?.path && String(sprite.characterId) === id) continue;
    add(selectDefaultCharacterSprite(assets,id)?.asset,'character');
  }
  const keys = new Map(Object.entries(assets).map(([key,item]) => [item,key]));
  const pictures:ScenePicture[] = [];
  for (const [asset,role] of selected) {
    const assetId = keys.get(asset);
    if (!assetId || !project) continue;
    const thumbnail = presentationAssetUrl({...asset,url:undefined}, '/api/presentation/' + encodeURIComponent(project) + '/assets');
    pictures.push({ assetId, role, title:asset.title || assetId, thumbnail });
  }
  return pictures;
}
