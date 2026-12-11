(() => {
  'use strict';

  const scriptURL = new URL(document.currentScript.src);
  const editions = new Map();
  const exchangeVendors = new Map();
  const confirmedLoot = new Map();
  const loading = new Map();
  const supported = ['c4', 'interlude'];
  const methodsInOrder = ['shop', 'exchange', 'drop', 'spoil', 'craft', 'quest'];
  const numbers = new Intl.NumberFormat('en-US');
  const questRoles = {
    grant: 'Granted during the quest',
    objective: 'Quest drop',
    completion: 'Completion branch',
    reward: 'Listed reward',
    conditional: 'Conditional choice'
  };

  function load(edition) {
    if (!supported.includes(edition) || editions.has(edition)) return Promise.resolve();
    if (loading.has(edition)) return loading.get(edition);
    const script = document.createElement('script');
    const url = new URL('../data/acquisition-' + edition + '.js', scriptURL);
    url.search = scriptURL.search;
    script.src = url.href;
    const promise = new Promise((resolve, reject) => {
      script.onload = () => editions.has(edition) ? resolve() : reject(new Error('Missing acquisition data'));
      script.onerror = () => reject(new Error('Could not load acquisition routes'));
    }).finally(() => {loading.delete(edition); script.remove();});
    loading.set(edition, promise);
    document.head.append(script);
    return promise;
  }

  function routes(record) {
    return editions.get(record.version)?.[record.id] || {};
  }

  function methods(record) {
    const data = record.kind === 'item' ? routes(record) : {};
    return new Set(methodsInOrder.filter(method => data[method]?.length));
  }

  function encounter(edition, npc) {
    const groups = window.ADEN_TAXONOMY?.editions?.[edition]?.npc?.[npc.id] || [];
    if (groups.includes('epicos')) return 'Epic bosses';
    if (groups.includes('raid')) return 'Raid bosses';
    const type = String(npc.facts?.Tipo || '').toLowerCase();
    if (/grandboss|grande chefe/.test(type)) return 'Epic bosses';
    if (/raid.?boss/.test(type)) return 'Raid bosses';
    return 'Monsters and NPCs';
  }

  function render(record, helpers) {
    const {find, displayName, relatedRow, batched, section, tag} = helpers;
    const data = routes(record);
    const box = section('How to obtain');
    box.classList.add('acquisition');
    let groups = 0;

    function disclosure(title, total, build, verified = true) {
      if (!total) return;
      const group = tag('details', 'acq-group');
      const summary = tag('summary', 'acq-summary');
      summary.append(tag('span', '', title), tag('span', 'acq-count', numbers.format(total)));
      group.append(summary);
      let rendered = false;
      function mount() {
        if (rendered) return;
        rendered = true;
        group.append(build());
      }
      group.addEventListener('toggle', () => { if (group.open) mount(); });
      if (verified && !groups++) {group.open = true; mount();}
      box.append(group);
    }

    function npcRow(id, detail, map = true) {
      const npc = find('npc', id);
      const summary = [detail, npc?.region].filter(Boolean).join(' · ');
      const row = relatedRow(record.version, 'npc', id, null, summary);
      if (map && npc?.coords?.length) {
        const href = new URL(row.querySelector('a')?.href || location.href);
        href.searchParams.set('aba', 'spawn-points');
        const link = tag('a', 'acq-map-link', 'Spawn Points');
        link.href = href.href;
        link.dataset.route = '';
        link.setAttribute('aria-label', 'Spawn Points for ' + displayName(npc));
        row.append(link);
      }
      return row;
    }

    function itemName(id) {
      if (id === 65336) return 'Clan Reputation';
      const item = find('item', id);
      return item ? displayName(item) : 'Item #' + id;
    }

    const sortNames = (kind, a, b) => displayName(find(kind, a)).localeCompare(displayName(find(kind, b)), 'en');
    const shops = new Map();
    for (const [npc, price] of data.shop || []) {
      if (!find('npc', npc)) continue;
      if (!shops.has(npc)) shops.set(npc, new Set());
      shops.get(npc).add(price);
    }
    const sellers = [...shops].sort(([a], [b]) => sortNames('npc', a, b));
    disclosure('NPC shops', sellers.length, () => batched(sellers, ([id, prices]) => {
      const listed = [...prices].filter(price => price > 0).sort((a, b) => a - b);
      const description = listed.length ? listed.map(p => numbers.format(p) + ' Adena').join(' / ') : 'Price not listed';
      return npcRow(id, description);
    }));

    const exchanges = data.exchange || [];
    disclosure('Exchanges', exchanges.length, () => batched(exchanges, ([listId, quantity, cost, tax, otherProducts]) => {
      const offer = tag('div', 'acq-offer');
      const vendors = exchangeVendors.get(record.version)[listId] || [];
      const describe = ([id, count]) => numbers.format(count) + ' × ' + itemName(id);
      const costs = cost.filter(row => row[2] !== 'keep').sort(([a], [b]) => Number(b === 57) - Number(a === 57));
      const required = cost.filter(row => row[2] === 'keep');
      offer.append(tag('strong', '', 'Receive ' + numbers.format(quantity) + ' × ' + displayName(record)));
      if (otherProducts?.length) offer.append(tag('p', 'acq-note', 'Also produces ' + otherProducts.map(describe).join(' + ')));
      if (costs.length) offer.append(tag('p', 'acq-note', 'Trade ' + costs.map(describe).join(' + ')));
      if (required.length) offer.append(tag('p', 'acq-note', 'Required and retained: ' + required.map(describe).join(' + ')));
      if (tax != null) offer.append(tag('p', 'acq-note', 'Additional castle tax uses a base of ' + numbers.format(tax) + ' Adena.'));
      if (record.version === 'c4' && vendors.some(id => id === 31113 || id === 31126)) {
        offer.append(tag('p', 'acq-note', 'Access to Mammon can depend on Seven Signs and seal ownership.'));
      }
      offer.append(batched(vendors.filter(id => find('npc', id)), id => npcRow(id, 'Exchange NPC'), 6));
      return offer;
    }));

    function lootRow([id, entries], method) {
      const npc = find('npc', id);
      const info = [];
      if (npc?.level != null) info.push('Lv. ' + npc.level);
      if (method === 'spoil') info.push(encounter(record.version, npc).replace('Epic bosses', 'Epic boss').replace('Raid bosses', 'Raid boss').replace('Monsters and NPCs', 'Spoil'));
      const wrapper = tag('div', 'acq-loot-row');
      const row = npcRow(id, info.join(' · '));
      wrapper.append(row);
      const details = tag('details', 'acq-rolls');
      details.append(tag('summary', '', 'Loot details'));
      const lines = [];
      for (const entry of entries) {
        if (!entry) {lines.push('Sources differ on quantity or loot parameters.'); continue;}
        const [group, min, max, weight] = entry;
        const quantity = max < min ? 'Published quantity range is inconsistent' :
          'Qty. ' + (min === max ? numbers.format(min) : numbers.format(min) + '–' + numbers.format(max)) + ' per roll';
        lines.push(quantity + ' · Group ' + group + ' · Weight ' + numbers.format(weight) + ' / 1,000,000');
      }
      for (const line of new Set(lines)) details.append(tag('p', 'acq-note', line));
      const rule = data.lootRules?.[id];
      if (rule) {
        const effect = rule.engineQuantityIfDropped != null
          ? 'Engine quantity if dropped: ' + rule.engineQuantityIfDropped
          : 'Guaranteed rolls: ' + rule.guaranteedRolls + ' · Extra roll: ' + rule.chanceOfExtraRollPercent + '%';
        details.append(tag('p', 'acq-note', effect + '. Applies to ' + rule.ruleset + '.'));
      } else if (entries.some(Boolean)) {
        details.append(tag('p', 'acq-note', 'The table weight is evaluated with its loot group and server rates.'));
      }
      wrapper.append(details);
      return wrapper;
    }

    const drops = new Map();
    for (const row of data.drop || []) {
      const npc = find('npc', row[0]);
      if (!npc) continue;
      const type = encounter(record.version, npc);
      if (!drops.has(type)) drops.set(type, []);
      drops.get(type).push(row);
    }
    function byLevel([a], [b]) {
      return Number(find('npc', a)?.level || 0) - Number(find('npc', b)?.level || 0)
        || sortNames('npc', a, b);
    }
    for (const label of ['Monsters and NPCs', 'Raid bosses', 'Epic bosses']) {
      const sources = drops.get(label) || [];
      disclosure(label + ' · Drop', sources.length, () => batched(sources.sort(byLevel), row => lootRow(row, 'drop')));
    }
    const spoil = (data.spoil || []).filter(([id]) => find('npc', id));
    disclosure('Spoil', spoil.length, () => batched(spoil.sort(byLevel), row => lootRow(row, 'spoil')));

    const recipes = (data.craft || []).filter(([id]) => find('item', id));
    disclosure('Crafting recipes', recipes.length, () => batched(recipes, ([id, quantity, level, chance]) =>
      relatedRow(record.version, 'item', id, null, 'Craft Lv. ' + level + ' · ' + chance + '% success · Yields ' + quantity,
        {aba: 'crafting'})));

    const quests = new Map();
    for (const [id, role] of data.quest || []) {
      if (!find('quest', id)) continue;
      if (!quests.has(id)) quests.set(id, new Set());
      quests.get(id).add(questRoles[role] || role);
    }
    disclosure('Quests', quests.size, () => batched([...quests].sort(([a], [b]) => sortNames('quest', a, b)),
      ([id, roles]) => relatedRow(record.version, 'quest', id, null, [...roles].join(' · '))));

    if (!groups) box.append(tag('p', 'acq-empty',
      'No confirmed acquisition route is recorded for this item in this chronicle.'));
    else if (!sellers.length) box.append(tag('p', 'acq-note', 'No direct NPC shop sale is recorded for this item.'));
    const uses = (data.questUse || []).filter(id => find('quest', id) && !quests.has(id));
    disclosure('Associated quests', uses.length, () => {
      const wrap = tag('div');
      wrap.append(tag('p', 'acq-note', 'This quest references the item. Its acquisition step is unspecified in the quest index.'));
      wrap.append(batched(uses, id => relatedRow(record.version, 'quest', id, null, 'Quest item')));
      return wrap;
    }, false);
    const pending = (data.unverified || []).filter(([id]) => find('npc', id));
    disclosure('Unconfirmed C4 loot records', pending.length, () => {
      const wrap = tag('div');
      wrap.append(tag('p', 'acq-note', 'These entries appear in the Mobius data. The comparison with Lisvus did not establish the same NPC–item relationship.'));
      wrap.append(batched(pending, ([id, method]) => npcRow(id, method === 'spoil' ? 'Unconfirmed spoil' : 'Unconfirmed drop', false)));
      return wrap;
    }, false);
    return box;
  }

  window.AdenAcquisition = {
    load, methods, render,
    hasLoot(edition, itemId, npcId, method) {
      if (method !== 'drop' && method !== 'spoil') return false;
      return confirmedLoot.get(edition)?.[method]?.has(itemId + '/' + npcId) || false;
    },
    receive(edition, data) {
      if (!supported.includes(edition)) return;
      const verified = {drop: new Set(), spoil: new Set()};
      for (const [itemId, routes] of Object.entries(data.routes)) {
        for (const method of ['drop', 'spoil']) {
          for (const [npcId] of routes[method] || []) verified[method].add(itemId + '/' + npcId);
        }
      }
      confirmedLoot.set(edition, verified);
      exchangeVendors.set(edition, data.vendors);
      editions.set(edition, data.routes);
    }
  };
})();
