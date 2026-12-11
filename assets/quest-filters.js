// Race and class filters use the rules and class roster for the selected chronicle.
(() => {
  'use strict';

  const races = new Map([
    ['human', 'Human'], ['elf', 'Elf'], ['dark-elf', 'Dark Elf'],
    ['orc', 'Orc'], ['dwarf', 'Dwarf']
  ]);
  const racePaths = {humanos:'human', elfos:'elf', 'elfos-negros':'dark-elf', orcs:'orc', anoes:'dwarf'};
  const rosters = new Map();

  function prepare(version, records, taxonomy) {
    if (!window.AdenQuestEligibility?.[version]) return;
    const roster = new Map();
    for (const record of records) {
      if (record.kind !== 'class') continue;
      const path = taxonomy.class?.[record.id]?.find(value => value.startsWith('racas/'));
      const race = path && racePaths[path.slice(6)];
      if (race) roster.set(String(record.id), {id:String(record.id), name:record.name, race});
    }
    rosters.set(version, roster);
  }

  function selection(version, params) {
    const roster = rosters.get(version);
    let race = params.get('race');
    if (!races.has(race)) race = '';
    const candidate = roster?.get(params.get('class'));
    const job = candidate && (!race || candidate.race === race) ? candidate : null;
    return {
      race: race || job?.race || '', job,
      transfer: Boolean(job && params.get('questMatch') === 'transfer'),
      restricted: params.get('shared') === 'off' && Boolean(race || job)
    };
  }

  function route(state) {
    return {race:state.race, class:state.job?.id, questMatch:state.transfer ? 'transfer' : '', shared:state.restricted && !state.transfer ? 'off' : ''};
  }

  function rules(version, id) {
    return window.AdenQuestEligibility?.[version]?.quests?.[id];
  }

  // Lower scores bring directly relevant quests above shared quests in the default ordering.
  function rank(version, id, state) {
    if (!state.race && !state.job) return 0;
    const entry = rules(version, id);
    if (!entry) return Infinity;
    if (state.transfer) return entry.targets?.includes(state.job.id) ? 0 : Infinity;
    if (entry.races?.length && !entry.races.includes(state.race)) return Infinity;
    if (entry.classes?.length) {
      const roster = rosters.get(version);
      const match = state.job ? entry.classes.includes(state.job.id) : entry.classes.some(id => roster.get(id)?.race === state.race);
      return match ? 0 : Infinity;
    }
    if (entry.races?.length) return 1;
    return entry.open && !state.restricted ? 2 : Infinity;
  }

  function resultLabel(version, id, state) {
    if (!state?.race) return '';
    if (state.transfer) return 'Transfer to ' + state.job.name;
    const rule = rules(version, id);
    if (rule?.subclassOnly) return state.job ? 'Active subclass: ' + state.job.name : 'Active subclass required';
    if (rule?.classes?.length) return state.job ? 'Starting class: ' + state.job.name : 'Class-specific quest';
    if (rule?.races?.length) return 'Starting race: ' + rule.races.map(race => races.get(race)).join(', ');
    return rule?.open ? 'Shared quest' : '';
  }

  function element(tag, text, className) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (className) el.className = className;
    return el;
  }

  function render(host, version, state, href, navigate, link) {
    host.replaceChildren();
    const roster = rosters.get(version);
    host.hidden = !state || !roster;
    if (host.hidden) return;
    const current = route(state);
    const target = changes => href({...current, p:'', ...changes});
    const title = element('h3', 'Race and class');
    title.id = 'quest-filter-title';
    host.setAttribute('aria-labelledby', title.id);
    const titleRow = element('div', null, 'facet-title');
    titleRow.append(title);
    const nav = element('nav', null, 'family-links quest-races');
    nav.setAttribute('aria-label', 'Quest race');
    for (const [id, name] of races) {
      const active = state.race === id;
      const row = link(name, target({race:active?'':id, class:'', questMatch:'', shared:active?'':current.shared}), 'family');
      if (active) row.setAttribute('aria-current','true');
      nav.append(row);
    }
    const fields = element('div', null, 'quest-filter-fields');
    const label = element('label', 'Class', 'quest-filter-class');
    label.htmlFor = 'quest-class';
    const select = element('select');
    select.id = 'quest-class';
    const placeholder = new Option('Choose a class', '');
    placeholder.hidden = true;
    placeholder.disabled = true;
    select.append(placeholder);
    for (const [id, name] of races) {
      if (state.race && state.race !== id) continue;
      const group = element('optgroup');
      group.label = name;
      const jobs = [...roster.values()].filter(job => job.race === id).sort((a,b)=>a.name.localeCompare(b.name,'en'));
      for (const job of jobs) group.append(new Option(job.name, job.id));
      select.append(group);
    }
    select.value = state.job?.id || '';
    select.addEventListener('change', () => {
      const job = roster.get(select.value);
      if (job) navigate(target({race:job.race,class:job.id}));
    });
    label.append(select);
    fields.append(label);
    if (state.job) {
      fields.append(link('Clear class', target({class:'', questMatch:''}), 'subtle'));
      const modes = element('nav', null, 'family-links quest-modes');
      modes.setAttribute('aria-label', 'Class quest relationship');
      for (const [value, name] of [['','Starting class'],['transfer','Transfer to this class']]) {
        const a = link(name, target({questMatch:value, shared:value?'':current.shared}), 'family');
        if (state.transfer === Boolean(value)) a.setAttribute('aria-current','true');
        modes.append(a);
      }
      fields.append(modes);
    }
    if (state.race && !state.transfer) {
      const label = element('label', null, 'quest-shared');
      const check = element('input');
      check.type = 'checkbox';
      check.checked = !state.restricted;
      check.addEventListener('change', () => navigate(target({shared:check.checked?'':'off'})));
      label.append(check, document.createTextNode('Include quests without race or class restrictions'));
      fields.append(label);
    }
    host.append(titleRow, nav, fields);
  }

  function details(version, id, classLink) {
    if (!rosters.has(version)) return null;
    const rule = rules(version, id);
    const section = element('section', null, 'detail-section');
    section.append(element('h3', 'Race and class requirements'));
    const dl = element('dl', null, 'facts');
    const line = (label, value) => dl.append(element('dt', label), element('dd', value));
    function classList(label, ids) {
      const cell = element('dd');
      let links = cell;
      if (ids.length > 12) {
        const list = element('details');
        list.append(element('summary', ids.length + ' eligible classes'));
        links = element('div');
        list.append(links);
        cell.append(list);
      }
      for (const id of ids) {
        if (links.hasChildNodes()) links.append(', ');
        links.append(rosters.get(version).has(id) ? classLink(id) : 'Class ' + id);
      }
      dl.append(element('dt', label), cell);
    }
    if (rule?.races?.length) line('Starting race', rule.races.map(r=>races.get(r)).join(', '));
    if (rule?.classes?.length) classList(rule.subclassOnly ? 'Eligible active subclass' : 'Starting class', rule.classes);
    if (rule?.subclassOnly) line('Subclass requirement', 'An active subclass is required.');
    if (!dl.children.length) section.append(element('p', rule?.open
      ? 'Characters of any race and class can take this quest if they meet its other requirements.'
      : 'Starting race and class requirements are unconfirmed for this quest.'));
    if (rule?.targets?.length) classList('Class transfer destination', rule.targets);
    if (dl.children.length) section.append(dl);
    return section;
  }

  window.AdenQuestFilters = Object.freeze({prepare, selection, route, rank, resultLabel, render, details});
})();
