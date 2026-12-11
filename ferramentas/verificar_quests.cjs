// Run with node ferramentas/verificar_quests.cjs from any directory.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const context = vm.createContext({window:{}});
function load(name) {
  vm.runInContext(fs.readFileSync(path.join(root, name), 'utf8'), context, {filename:name});
}
load('data/taxonomia.js');
load('assets/quest-filters.js');
for (const edition of ['c4','interlude']) {
  load('data/quest-eligibility-' + edition + '.js');
  let records;
  context.window.registerPreludeEdition = (_, part) => { records = part.records; };
  load('data/' + edition + '.js');
  const {AdenQuestFilters: filters, AdenQuestEligibility: data, ADEN_TAXONOMY: taxonomy} = context.window;
  const ids = new Set(records.filter(r => r.kind === 'quest').map(r => r.id));
  const jobIds = new Set(records.filter(r => r.kind === 'class').map(r => r.id));
  assert.equal(jobIds.size, 89);
  assert.equal(Object.keys(data[edition].quests).length, ids.size);
  filters.prepare(edition, records, taxonomy.editions[edition]);
  const matches = (id, query) => Number.isFinite(filters.rank(edition, id, filters.selection(edition, new URLSearchParams(query))));
  for (const [id, row] of Object.entries(data[edition].quests)) {
    assert.ok(ids.has(id), 'Unknown quest ' + id);
    for (const job of [...(row.classes || []), ...(row.targets || [])]) assert.ok(jobIds.has(job), 'Unknown class ' + job);
    if (row.open) assert.ok(!row.classes?.length && !row.races?.length, 'Conflicting rule for quest ' + id);
  }
  // Zero is a real class ID. A future Warrior can start quest 401 as a Human Fighter.
  assert.ok(matches('401','class=0'));
  assert.ok(!matches('401','class=1'));
  assert.ok(matches('401','class=1&questMatch=transfer'));
  assert.ok(!matches('401','class=0&questMatch=transfer'));
  assert.ok(matches('166','race=dark-elf'));
  assert.ok(!matches('166','race=human'));
  assert.ok(!matches('missing','race=orc'));
  assert.ok(matches('1','race=orc'));
  assert.ok(!matches('1','race=orc&shared=off'));
  assert.ok(data[edition].quests['241'].subclassOnly);
  assert.ok(!matches('241','class=0'));
  assert.ok(matches('241','class=5'));
  assert.ok(!matches('241','class=5&questMatch=transfer'));
  console.log(edition + ': quest IDs, class roster, starting conditions and transfer destinations verified.');
}
