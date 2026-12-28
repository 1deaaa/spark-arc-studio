import { expect, it } from 'vitest';
import { parseArc } from '@/services/arcParser';
import { mapScenes, targetIndex, sceneLinks, matchingPath } from '../storyFlow';

it('选项有独立跳转或回到后续对白，稿件顺序不产生额外跳转', () => {
  const scenes = parseArc(`# 码头
[旁白]
去哪？
<choice>
<opt text="上船">
[旁白]
登船。
@next 江心
</opt>
<opt text="等人">
[旁白]
留下。
</opt>
</choice>
[旁白]
下雨了。
# 江心
[旁白]
船停了。`);
  const flow = mapScenes(scenes);
  expect(flow[0].steps).toEqual([{labels:['上船'],target:'江心'},{labels:['等人'],excerpt:'留下。',rejoins:true}]);
  expect(flow[1].steps).toEqual([]);
  expect(targetIndex(flow).get('江心')).toBe(1);
  expect(targetIndex([...flow,flow[1]]).get('江心')).toBe(-1);
  expect(sceneLinks(flow).incoming.get(1)).toEqual([{from:0,name:'码头',labels:['上船']}]);
  expect(sceneLinks([...flow,flow[1]]).incoming.size).toBe(0);
  expect(matchingPath(flow[0],'上船')).toBe('上船 › 江心');
  expect(matchingPath(flow[0],'江心')).toBe('上船 › 江心');
  expect(matchingPath(flow[0],'下雨')).toBeNull();
});
