(() => {
  'use strict';

  // C4 and Interlude use the same nine starting character models. Each
  // transferred class adds its documented profession crest to the portrait.
  const lineages = [
    [0, 'Human Fighter', [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 88, 89, 90, 91, 92, 93]],
    [10, 'Human Mystic', [10, 11, 12, 13, 14, 15, 16, 17, 94, 95, 96, 97, 98]],
    [18, 'Elven Fighter', [18, 19, 20, 21, 22, 23, 24, 99, 100, 101, 102]],
    [25, 'Elven Mystic', [25, 26, 27, 28, 29, 30, 103, 104, 105]],
    [31, 'Dark Fighter', [31, 32, 33, 34, 35, 36, 37, 106, 107, 108, 109]],
    [38, 'Dark Mystic', [38, 39, 40, 41, 42, 43, 110, 111, 112]],
    [44, 'Orc Fighter', [44, 45, 46, 47, 48, 113, 114]],
    [49, 'Orc Mystic', [49, 50, 51, 52, 115, 116]],
    [53, 'Dwarven Fighter', [53, 54, 55, 56, 57, 117, 118]]
  ];
  const byClass = new Map();
  for (const [startingId, model, members] of lineages) {
    for (const id of members) byClass.set(id, {startingId, model});
  }

  function get(record) {
    if (!record || record.kind !== 'class' || !['c4', 'interlude'].includes(record.version)) return null;
    if (record.id == null || !/^\d+$/.test(String(record.id))) return null;
    const id = Number(record.id);
    const lineage = byClass.get(id);
    if (!lineage) return null;
    const {startingId, model} = lineage;
    const caption = id === startingId
      ? model + ' character portrait'
      : model + ' character portrait with the ' + record.name + ' class crest';
    return {src: 'assets/class-portraits/' + id + '.webp', alt: caption, caption};
  }

  window.AdenClassPortrait = Object.freeze({get});
})();
