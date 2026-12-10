(() => {
  'use strict';
  const base = new URL('.', document.currentScript.src);
  const pacotes = new Map();
  const carregamentos = new Map();
  const prontos = new WeakSet();
  const numero = new Intl.NumberFormat('pt-BR');

  function carregar(edicao) {
    if (!carregamentos.has(edicao)) {
      const script = document.createElement('script');
      script.src = new URL('detalhes-' + edicao + '.js', base).href;
      const carregamento = new Promise((resolve, reject) => {
        script.onload = () => pacotes.has(edicao) ? resolve(pacotes.get(edicao)) : reject(new Error('Edição de detalhes inválida'));
        script.onerror = () => reject(new Error('Falha ao carregar os detalhes de ' + edicao));
      });
      carregamentos.set(edicao, carregamento);
      document.head.append(script);
      carregamento.catch(() => { carregamentos.delete(edicao); script.remove(); });
    }
    return carregamentos.get(edicao);
  }

  function vincular(origem, destino, section, label) {
    if (!origem || !destino) return;
    (origem.links ??= []).push({kind: destino.kind, id: destino.id, label, section});
  }

  async function integrar(edicao, dados) {
    if (!['c4', 'interlude'].includes(edicao) || prontos.has(dados)) return;
    const pacote = await carregar(edicao);
    if (prontos.has(dados)) return;
    const itens = new Map(), npcs = new Map();
    for (const registro of dados.records) {
      const tabela = pacote.atributos[registro.kind];
      if (tabela) {
        const indice = tabela.porId[registro.id];
        if (indice !== undefined) {
          const valores = tabela.valores[indice];
          const fatos = registro.facts ??= {};
          tabela.campos.forEach((campo, i) => {
            if (valores[i] != null && fatos[campo] == null) fatos[campo] = valores[i];
          });
        }
      }
      if (registro.kind === 'item') itens.set(Number(registro.id), registro);
      if (registro.kind === 'npc') npcs.set(Number(registro.id), registro);
    }
    for (const [npcId, itemId, preco] of pacote.comercio) {
      const npc = npcs.get(npcId), item = itens.get(itemId);
      if (!npc || !item) continue;
      const valor = preco > 0 ? ' · ' + numero.format(preco) + ' adena' : ' · preço sob consulta';
      vincular(npc, item, 'trade', item.name + valor);
      vincular(item, npc, 'trade', npc.name + valor);
    }
    for (const [id, produtoId, quantidade, nivel, chance, mp, ingredientes] of pacote.receitas) {
      const receita = itens.get(id), produto = itens.get(produtoId);
      if (!receita || !produto) continue;
      const limparDuplicados = (registro, ids) => {
        registro.links = (registro.links || []).filter(link => link.section || link.kind !== 'item' || !ids.has(Number(link.id)));
      };
      const materiais = ingredientes.map(([materialId]) => materialId);
      limparDuplicados(receita, new Set([produtoId, ...materiais]));
      limparDuplicados(produto, new Set([id, ...materiais]));
      Object.assign(receita.facts ??= {}, {'Nível da receita': nivel, 'Chance da receita': chance + '%', 'MP da receita': mp});
      vincular(receita, produto, 'craft', 'Produz ' + numero.format(quantidade) + ' × ' + produto.name);
      vincular(produto, receita, 'craft', receita.name + ' · ' + chance + '%');
      for (const [materialId, unidades] of ingredientes) {
        const material = itens.get(materialId);
        if (!material) continue;
        vincular(receita, material, 'craft', numero.format(unidades) + ' × ' + material.name);
        vincular(material, receita, 'craft', 'Usado em ' + receita.name + ' · ' + numero.format(unidades) + ' un.');
      }
    }
    prontos.add(dados);
  }
  window.AdenDetalhes = {integrar, receber(edicao, dados) { pacotes.set(edicao, dados); }};
})();
