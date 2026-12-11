// L2BaseMap uses 11 × 16 world regions, each 32,768 game units wide and tall.
// The raster origin is the northwest corner; game X grows east and Y south.
(() => {
  const bounds = {
    width: 1812, height: 2620,
    minX: -131072, maxX: 229376,
    minY: -262144, maxY: 262144,
  };
  const c4 = { ...bounds, src: 'assets/maps/c4.webp' };
  const interlude = { ...bounds, src: 'assets/maps/interlude.webp' };
  window.AdenWorldMaps = { c4, c6: interlude, interlude };
})();
