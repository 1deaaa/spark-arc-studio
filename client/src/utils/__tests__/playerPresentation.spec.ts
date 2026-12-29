import { parseArc } from '@/services/arcParser';
import { characterIdentity, speakerOptions } from '@/services/characterIdentity';
import { describe, expect, it } from 'vitest';
import {
  characterSpriteVersions,
  indexPresentationAssets,
  resolveDialogueCharacterId,
  resolveDefaultCharacterSprite,
  selectDefaultCharacterSprite,
} from '../playerPresentation';

describe('播放器角色立绘解析', () => {
  it('同名保留称呼但不自动配图，编号零仍能选中对应立绘', () => {
    const names = { 0:'阿澄', 1:'阿澄', 2:'林' };
    const roles = Object.entries(names).map(([id,name]) => ({id,name}));
    const labels = characterIdentity(roles);
    expect(roles.map(role => labels.label(role.id))).toEqual(['阿澄 · #0','阿澄 · #1','林']);
    expect(speakerOptions(roles).map(row => row.value)).toEqual(['阿澄','林']);
    const line = parseArc('# 序\n[阿澄]\n等我。', names)[0].dia[0];
    expect(line).toMatchObject({chr:'阿澄',speaker:'阿澄'});
    const assets = {
      old:{id:'old', type:'character_sprite',characterId:'阿澄'},
      first:{id:'first', type:'character_sprite',characterId:'0'},
      second:{id:'second', type:'character_sprite',characterId:'1'},
    };
    expect(resolveDefaultCharacterSprite(line,names,assets)).toBeNull();
    expect(resolveDefaultCharacterSprite({chr:0,speaker:'阿澄'},names,assets)?.id).toBe('first');
    expect(characterSpriteVersions(assets,roles[1],false).map(row=>row.key)).toEqual(['second']);
  });

  it('人物草稿可查看旧姓名立绘，数字姓名不抢占其他角色的图片', () => {
    const sprite = { id: 'old', type: 'character_sprite', characterId: '01', createdAt: '2026-07-01' };
    const assets = {
      byId: sprite,
      portrait: { ...sprite, id: 'new', characterId: '程遥', createdAt: '2026-07-02' },
      other: { ...sprite, id: 'other', characterId: '2' },
      scene: { ...sprite, type: 'background' },
    };
    expect(characterSpriteVersions(assets, { id: 1, name: '程遥' }).map(item => item.key)).toEqual(['portrait', 'byId']);
    expect(characterSpriteVersions(assets, { id: 1, name: '2' }).map(item => item.key)).toEqual(['byId']);
    expect(selectDefaultCharacterSprite(assets, '1')?.asset).toBe(sprite);
  });

  it('只接受唯一且类型相符的资源，标题相同不构成匹配', () => {
    const night = { id: 'night', type: 'background', title: '夜' };
    const sunset = { ...night, id: 'sunset' };
    const resolve = indexPresentationAssets({ old: night, sunset });
    expect(resolve('night', 'background')).toBe(night);
    expect(resolve('old', 'background')).toBe(night);
    expect(resolve('夜', 'background')).toBeUndefined();
    expect(resolve('night', 'character_sprite')).toBeUndefined();
    expect(indexPresentationAssets({ old: night, night: sunset })('night', 'background')).toBeUndefined();
  });
  it('支持使用数字角色 ID 或角色名解析对白角色', () => {
    const charMap = { 0: '程遥', 1: '鹿野' };

    expect(resolveDialogueCharacterId({ chr: 1 }, charMap)).toBe('1');
    expect(resolveDialogueCharacterId({ chr: '鹿野', speaker: '鹿野' }, charMap)).toBe('1');
    expect(resolveDialogueCharacterId({ chr: '旁白', speaker: '旁白' }, charMap)).toBe('');
  });

  it('优先选择最新 default 立绘，不让表情变体抢占默认位', () => {
    const assets = {
      oldDefault: {
        id: 'oldDefault', type: 'character_sprite', characterId: '1', expression: 'default',
        createdAt: '2026-08-01T00:00:00Z', path: 'old.png',
      },
      newerExpression: {
        id: 'newerExpression', type: 'character_sprite', characterId: '1', expression: 'smile',
        createdAt: '2026-09-01T00:00:00Z', path: 'smile.png',
      },
      newDefault: {
        id: 'newDefault', type: 'character_sprite', characterId: '1', expression: 'default',
        createdAt: '2026-08-31T00:00:00Z', path: 'new.png',
      },
    };

    expect(selectDefaultCharacterSprite(assets, '1')?.id).toBe('newDefault');
    expect(resolveDefaultCharacterSprite({ chr: 1 }, {}, assets)?.id).toBe('newDefault');
  });

  it('角色未知或没有对应资源时返回空结果', () => {
    const assets = {
      sprite: {
        id: 'sprite', type: 'character_sprite', characterId: '1', expression: 'default',
        createdAt: '2026-09-01T00:00:00Z', path: 'sprite.png',
      },
    };

    expect(resolveDefaultCharacterSprite({ chr: '旁白' }, { 1: '鹿野' }, assets)).toBeNull();
    expect(resolveDefaultCharacterSprite({ chr: '未知角色' }, { 1: '鹿野' }, assets)).toBeNull();
  });
});
