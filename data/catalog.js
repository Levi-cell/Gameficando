
(function(){
  'use strict';
  const choices = [{"id":"c4","name":"C4 · Scions of Destiny","file":"c4.js","counts":{"item":7849,"skill":1959,"npc":6583,"class":89,"quest":294},"loot":26204},{"id":"interlude","name":"C6 · Interlude","file":"interlude.js","counts":{"item":9206,"npc":6472,"skill":2651,"class":89,"quest":342},"loot":29531},{"id":"classic","name":"Classic · Talking Island","file":"classic.js","counts":{"item":7080,"npc":1797,"quest":176,"skill":6652,"class":89},"loot":17358},{"id":"classic-dion","name":"Classic · Dion","file":"classic-dion.js","counts":{"item":7186,"npc":1821,"quest":175,"skill":6571,"class":89},"loot":16560}];
  const pending = new Map();
  const versionFile = new Map(choices.map(v => [v.id, v.file]));
  window.registerPreludeEdition = (version, data) => {
    const request = pending.get(version);
    if (request) request.resolve(data);
  };
  function loadVersion(version) {
    if (!versionFile.has(version)) return Promise.reject(new Error('Edição desconhecida.'));
    const current = pending.get(version);
    if (current) return current.promise;
    const tag = document.createElement('script');
    const request = {};
    request.promise = new Promise((resolve,reject) => {
      request.resolve = data => { request.received=true; resolve(data) };
      tag.onload = () => {
        pending.delete(version); tag.remove();
        if (!request.received) reject(new Error('Arquivo de dados incompleto.'));
      };
      tag.onerror = () => { pending.delete(version); tag.remove(); reject(new Error('Não foi possível ler a edição.')); };
    });
    pending.set(version,request);
    tag.src = 'data/' + versionFile.get(version);
    document.head.append(tag);
    return request.promise;
  }
  window.PRELUDE_DATA = {versions:choices, records:[], loot:[], sources:[], navigation:[], loadVersion};
})();
