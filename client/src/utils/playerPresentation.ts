import { namesToIds } from '@/services/characterIdentity';
import type { FrameFocus, PresentationAsset } from '@/services/presentationService';

export function frameFocus(point?: FrameFocus): FrameFocus {
  return point && [point.x, point.y].every(n => Number.isFinite(n) && n >= 0 && n <= 1)
    ? point : { x: 0.5, y: 0.5 };
}

export function normalizeSpritePosition(asset: PresentationAsset | undefined): string {
  const position = String(asset?.position || '').trim().toLowerCase();
  return ['left', 'right'].includes(position) ? position : 'center';
}

export function framePosition(point?: FrameFocus) {
  const { x, y } = frameFocus(point);
  return (100 * x) + '% ' + (100 * y) + '%';
}

export function presentationAssetUrl(asset: PresentationAsset | undefined, base?: string) {
  if (!asset) return '';
  if (asset.url) return asset.url;
  if (!asset.path || !base) return '';
  const path = asset.path.replace(/\\/g, '/').split('/').filter(Boolean).map(encodeURIComponent).join('/');
  return base.replace(/\/+$/, '') + '/' + path;
}

/** 清单键和旧版 ID 都可定位。存在多条匹配时保留冲突，避免按排列顺序选错素材。 */
export function indexPresentationAssets(assets: Record<string, PresentationAsset>) {
  const index = new Map<string, PresentationAsset | null>();
  for (const [key, asset] of Object.entries(assets)) {
    if (!asset || typeof asset !== 'object') continue;
    for (const id of new Set([key, normalizeText(asset.id)])) {
      if (id) index.set(id, index.has(id) ? null : asset);
    }
  }
  return (id: string, type: 'background' | 'character_sprite' | 'scene_illustration') => {
    const asset = index.get(id);
    return asset?.type === type ? asset : undefined;
  };
}

export type PlayerDialogueSpeaker = {
  chr?: number | string | null;
  speaker?: string | null;
};

export type ResolvedCharacterSprite = {
  id: string;
  asset: PresentationAsset;
  characterId: string;
};

function normalizeText(value: unknown): string {
  return String(value ?? '').trim();
}

function normalizeCharacterKey(value: unknown): string {
  const text = normalizeText(value);
  if (/^-?\d+$/.test(text)) return String(Number(text));
  return text;
}

function isNarrator(value: unknown): boolean {
  const text = normalizeCharacterKey(value);
  return !text || text === '-1' || text === '旁白';
}

function normalizedCharacterMap(charMap: Record<string | number, string>): Map<string, string> {
  const result = new Map<string, string>();
  for (const [rawId, rawName] of Object.entries(charMap || {})) {
    const id = normalizeCharacterKey(rawId);
    const name = normalizeText(rawName);
    if (id && name) result.set(id, name);
  }
  return result;
}

/** 将 ARC 节点的数字 ID或角色名统一解析为 manifest 使用的角色 ID。 */
export function resolveDialogueCharacterId(
  dialogue: PlayerDialogueSpeaker | null | undefined,
  charMap: Record<string | number, string> = {},
): string {
  if (!dialogue) return '';

  const rawChr = normalizeText(dialogue.chr);
  const speaker = normalizeText(dialogue.speaker);
  if ((!rawChr && !speaker) || (rawChr && isNarrator(rawChr)) || (speaker && isNarrator(speaker))) {
    return '';
  }

  const idToName = normalizedCharacterMap(charMap);
  const nameToId = namesToIds(idToName);
  const rawCandidates = [rawChr, speaker].filter(Boolean);
  for (const rawCandidate of rawCandidates) {
    const candidate = normalizeCharacterKey(rawCandidate);
    if (idToName.has(candidate)) return candidate;
    const mappedId = nameToId.get(rawCandidate);
    if (mappedId === null) return '';
    if (mappedId) return mappedId;
  }

  // 允许没有角色表的旧项目继续使用名称型 characterId。
  const fallback = rawCandidates.find(candidate => !isNarrator(candidate));
  return fallback ? normalizeCharacterKey(fallback) : '';
}

function isDefaultSprite(asset: PresentationAsset): boolean {
  const expression = normalizeText(asset.expression).toLowerCase();
  return !expression || expression === 'default' || expression === 'base';
}

function compareNewest(
  left: { key: string; asset: PresentationAsset },
  right: { key: string; asset: PresentationAsset },
): number {
  const createdAtOrder = normalizeText(right.asset.createdAt).localeCompare(
    normalizeText(left.asset.createdAt),
  );
  if (createdAtOrder !== 0) return createdAtOrder;
  return right.key.localeCompare(left.key);
}

/** 人物页同时列出旧库按姓名绑定的素材。网页默认立绘仍只按解析出的角色编号选择。 */
export function characterSpriteVersions(assets: Record<string, PresentationAsset>, character: {id: number|string; name: string}, allowName = true) {
  const keys = new Set([normalizeCharacterKey(character.id)].filter(Boolean));
  const name = normalizeText(character.name);
  // 数字姓名与另一位角色的编号冲突时，优先按编号归属。
  if (allowName && name && !/^-?\d+$/.test(name)) keys.add(name);
  return Object.entries(assets)
    .filter(([, asset]) => asset?.type === 'character_sprite' && keys.has(normalizeCharacterKey(asset.characterId)))
    .map(([key, asset]) => ({ key, asset }))
    .sort(compareNewest);
}

/** 选择指定角色最新的基础立绘；存在 default 时不让表情变体抢占默认位。 */
export function selectDefaultCharacterSprite(
  assets: Record<string, PresentationAsset> = {},
  characterId: string,
): ResolvedCharacterSprite | null {
  const normalizedId = normalizeCharacterKey(characterId);
  if (!normalizedId) return null;

  const matches = Object.entries(assets || {})
    .filter(([, asset]) => (
      asset?.type === 'character_sprite'
      && normalizeCharacterKey(asset.characterId) === normalizedId
    ))
    .map(([key, asset]) => ({ key, asset }));
  if (matches.length === 0) return null;

  const defaults = matches.filter(({ asset }) => isDefaultSprite(asset));
  const selected = (defaults.length > 0 ? defaults : matches).sort(compareNewest)[0];
  const id = normalizeText(selected.asset.id) || selected.key;
  if (!id) return null;

  return { id, asset: selected.asset, characterId: normalizedId };
}

export function resolveDefaultCharacterSprite(
  dialogue: PlayerDialogueSpeaker | null | undefined,
  charMap: Record<string | number, string> = {},
  assets: Record<string, PresentationAsset> = {},
): ResolvedCharacterSprite | null {
  const characterId = resolveDialogueCharacterId(dialogue, charMap);
  return selectDefaultCharacterSprite(assets, characterId);
}

export function isCssColorValue(value: string): boolean {
  const text = String(value || '').trim();
  if (!text) return false;
  if (typeof CSS !== 'undefined' && typeof CSS.supports === 'function') {
    return CSS.supports('color', text);
  }
  return /^(#|rgb\(|rgba\(|hsl\(|hsla\()/i.test(text);
}
