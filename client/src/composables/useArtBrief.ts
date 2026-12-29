import type { ArtworkInput, PresentationReferenceDescriptor } from '@/services/presentationService';
import { useI18n } from 'vue-i18n';

// 同一人物的候选放在一批，便于一次收回、并排比较。
export const spriteIntakeLimit = 16;

export const artKinds = ['background','character_sprite','scene_illustration','style_reference','scene_reference'] as const;
export type ArtKind = typeof artKinds[number];

export function artRequest(kind: ArtKind, prompt: string, ids: readonly string[] = [],
  referenceAssets: PresentationReferenceDescriptor[] = [], textOnly = false): ArtworkInput {
  const characterIds = [...new Set(ids.map(String))];
  return { assetType: kind, prompt: prompt.trim(), ...(characterIds.length ? { characterIds } : {}),
    ...(textOnly ? { useReferences: false } : referenceAssets.length ? { referenceAssets } : {}) };
}

export type ArtRequest = ReturnType<typeof artRequest>;

export function useArtBrief() {
  const { t } = useI18n();
  return (project: string | null, request: ArtworkInput) => {
    const kind = request.assetType;
    const format = t(kind === 'character_sprite' ? 'handoffDesk.spriteFile' : 'handoffDesk.landscapeFile');
    const label = t('handoffDesk.kinds.' + kind);
    // 独立试画只取描述，新增项目字段不会随委托泄露。
    if (project === null) return [t('handoffDesk.standaloneTask', { label }), format, request.prompt].join('\n\n');
    const characterIds = request.characterIds ?? [];
    const valid = request.prompt && Array.from(request.prompt).length <= 4000 &&
      characterIds.length <= 8 && characterIds.every(id => /^[0-9]{1,20}$/.test(id)) &&
      (kind !== 'character_sprite' || characterIds.length === 1);
    return [
      t('handoffDesk.artTask', { project: JSON.stringify(project), kind, label }),
      format,
      t('handoffDesk.request'),
      valid ? JSON.stringify(request, null, 2) : request.prompt,
    ].join('\n\n');
  };
}
