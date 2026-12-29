import type { PresentationReferenceDescriptor } from '@/services/presentationService';
import { useI18n } from 'vue-i18n';

export const artKinds = ['background','character_sprite','scene_illustration','style_reference','scene_reference'] as const;
export type ArtKind = typeof artKinds[number];

export function useArtBrief() {
  const { t } = useI18n();
  return (project: string, kind: ArtKind, prompt: string, ids: readonly string[] = [], referenceAssets: PresentationReferenceDescriptor[] = []) => {
    const characterIds = [...new Set(ids.map(String))];
    const request = { assetType: kind, prompt: prompt.trim(), ...(characterIds.length ? { characterIds } : {}),
      ...(referenceAssets.length ? { referenceAssets } : {}) };
    const valid = request.prompt && Array.from(request.prompt).length <= 4000 &&
      characterIds.length <= 8 && characterIds.every(id => /^[0-9]{1,20}$/.test(id)) &&
      (kind !== 'character_sprite' || characterIds.length === 1);
    return [
      t('handoffDesk.artTask', { project: JSON.stringify(project), kind, label: t('handoffDesk.kinds.' + kind) }),
      t(kind === 'character_sprite' ? 'handoffDesk.spriteFile' : 'handoffDesk.landscapeFile'),
      t('handoffDesk.request'),
      valid ? JSON.stringify(request, null, 2) : request.prompt,
    ].join('\n\n');
  };
}
