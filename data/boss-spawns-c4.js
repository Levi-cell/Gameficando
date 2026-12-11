// Scripted encounter positions in the C4 revision used by this catalog.
(() => {
  const scripts = 'https://github.com/VIRRILIS/l2j_mobius/blob/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C4_ScionsOfDestiny/dist/game/data/scripts/ai/bosses/';
  const spawn = (x, y, z, source) => ({ points: [[x, y, z]], source: scripts + source });

  window.AdenBossSpawnsC4 = {
    29001: spawn(-21610, 181594, -5734, 'QueenAnt.java#L151-L155'),
    29006: spawn(17726, 108915, -6480, 'Core.java#L155-L159'),
    29014: spawn(55024, 17368, -5412, 'Orfen.java#L109-L117'),
    29019: spawn(181323, 114850, -7623, 'Antharas.java#L135-L145'),
    // The awakened Baium spawns at the statue (ID 29025).
    29020: spawn(116033, 17447, 10104, 'Baium.java#L272-L281'),
    29022: spawn(55312, 219168, -3223, 'Zaken.java#L576-L582'),
    29025: spawn(116033, 17447, 10104, 'Baium.java#L237-L240'),
    29028: spawn(213004, -114890, -1595, 'Valakas.java#L333-L340'),
    29066: spawn(181323, 114850, -7623, 'Antharas.java#L147-L157'),
    29067: spawn(181323, 114850, -7623, 'Antharas.java#L159-L169'),
    29068: spawn(181323, 114850, -7623, 'Antharas.java#L171-L181'),
  };
})();
