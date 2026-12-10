/* Execute com node ferramentas/verificar_icones.cjs após gerar os atlas. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {fileURLToPath, pathToFileURL} = require('node:url');

const arquivo = path.resolve(__dirname, '../data/icones.js');
const contexto = {window: {}, document: {currentScript: {src: pathToFileURL(arquivo).href}}, URL};
vm.runInNewContext(fs.readFileSync(arquivo, 'utf8'), contexto, {filename: arquivo});
const icones = contexto.window.AdenIcons;
function textura(edicao, tipo, id, nivel) {
  const quadro = {style: {}, classList: {add() {}}, dataset: {}, setAttribute() {}};
  assert.ok(icones.apply(quadro, edicao, tipo, String(id), nivel), [edicao, tipo, id, nivel].join('/'));
  const {backgroundImage, backgroundPosition, backgroundSize} = quadro.style;
  const url = /^url\(["']?(.+?)["']?\)$/.exec(backgroundImage)?.[1];
  assert.ok(url && fs.statSync(fileURLToPath(url)).size > 0, 'Arquivo do ícone ausente');
  return [url, backgroundPosition, backgroundSize].join(' ');
}

for (const edicao of ['c4', 'interlude']) {
  assert.equal(textura(edicao, 'npc', 20388), textura(edicao, 'skill', 4416, 6), 'Balor Orc · Humanoid');
  assert.equal(textura(edicao, 'npc', 29001), textura(edicao, 'skill', 4416, 12), 'Queen Ant · Bug');
  assert.notEqual(textura(edicao, 'npc', 29001), textura(edicao, 'npc', 20388));
  assert.notEqual(textura(edicao, 'item', 1), textura(edicao, 'item', 17), 'Short Sword e Wooden Arrow');
}
// Os dois registros usam o mesmo ID de NPC, mas têm passivas raciais diferentes.
assert.equal(textura('c4', 'npc', 13014), textura('c4', 'skill', 4416, 9));
assert.equal(textura('interlude', 'npc', 13014), textura('interlude', 'skill', 4416, 2));
assert.notEqual(textura('c4', 'npc', 13014), textura('interlude', 'npc', 13014));
console.log('Imagens, variantes raciais e associações por crônica verificadas.');
