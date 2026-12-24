import { describe, expect, it } from 'vitest';
import { contrast, palette } from '../palette';

describe('纸面主题的可读性', () => {
  it.each(['#ffffff', '#000000', '#808080', '#ffff00', '#00ff00', '#004aff', '#ff0055', '#a567f2'])(
    '自选色 %s 在亮暗两套主题上均可阅读',
    (seed) => {
      for (const dark of [true, false]) {
        for (const tint of [0, 50, 100]) {
          const colors = palette(seed, dark, tint);
          expect(contrast(colors.on, colors.main)).toBeGreaterThanOrEqual(4.5);
          expect(contrast(colors.boundary, colors.paper)).toBeGreaterThanOrEqual(3);
          for (const surface of [colors.paper, colors.side, colors.wash]) {
            expect(contrast(colors.ink, surface)).toBeGreaterThanOrEqual(4.5);
            expect(contrast(colors.text, surface)).toBeGreaterThanOrEqual(4.5);
          }
        }
      }
    },
  );
});
