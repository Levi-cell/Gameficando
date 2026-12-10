  const inventory = window.AdenIcons;
  const atlas = new URL("../assets/icones/" + data.file, document.currentScript.src);
  const supported = version => Object.hasOwn(data.npcs, version);

  function entry(version, kind, id, level) {
    if (!supported(version)) return null;
    if (kind === 'npc') {
      if (!Object.hasOwn(data.npcs[version], id)) return null;
      return data.badges[data.npcs[version][id]];
    }
    if (kind !== 'skill') return null;
    const number = Number(id);
    // Estas 13 passivas individuais usam a mesma textura da raça equivalente em 4416.
    if (Number.isInteger(number) && number >= 4290 && number <= 4302) {
      const race = data.badges[number - 4289];
      return ['registro', race[1], race[2], race[3]];
    }
    if (!Object.hasOwn(data.variants, id)) return null;
    const levels = data.variants[id];
    const selected = Number(id) === 4494 && level == null ? 1 : level;
    if (!Object.hasOwn(levels, selected)) return null;
    const [name, slot] = levels[selected];
    const label = Number(id) === 4416 ? data.badges[selected][1] : 'Habilidade: ' + name;
    return ['registro', label, name, slot];
  }

  function info(version, kind, id, level) {
    const row = entry(version, kind, id, level);
    if (row) return {type: row[0], label: row[1], name: row[2], hasTexture: row[3] !== null};
    if (kind === 'skill' && Object.hasOwn(data.variants, id)) return null;
    return inventory.has(version, kind, id)
      ? {type: 'registro', label: kind === 'item' ? 'Ícone do item' : 'Ícone da habilidade', hasTexture: true}
      : null;
  }

  function apply(element, version, kind, id, level) {
    const row = entry(version, kind, id, level);
    if (!row) {
      if (kind === 'skill' && Object.hasOwn(data.variants, id)) return false;
      return inventory.apply(element, version, kind, id);
    }
    if (!element || row[3] === null) return false;
    const style = element.style, slot = row[3], side = data.side;
    style.backgroundImage = 'url("' + atlas.href + '")';
    style.backgroundSize = (side * 100) + '% ' + (side * 100) + '%';
    style.backgroundPosition = (slot % side * 100 / (side - 1)) + '% ' +
      (Math.floor(slot / side) * 100 / (side - 1)) + '%';
    style.backgroundRepeat = 'no-repeat';
    element.classList.add('icone-do-jogo');
    return true;
  }

  window.AdenIcons = Object.freeze({apply, info});
})();
