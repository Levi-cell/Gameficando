# Aden Library

Abra **index.html** no Chrome, Edge ou Firefox. A consulta usa os arquivos desta pasta e funciona offline. Para mover o site para outro computador, copie a pasta inteira.

## Usar como jogador

1. Escolha **C4 · Scions of Destiny** ou **C6 · Interlude** no alto da biblioteca. A busca, as fichas e as relações de drop seguem a crônica selecionada.
2. Abra **Items → Weapons → Swords** e selecione **Short Sword**. Na ficha, abra **How to obtain** para consultar mercadores, preços e outras formas de obtenção documentadas para a crônica. Em **Refine results** você também pode filtrar a lista de itens por forma de obtenção. Cada consulta tem um endereço compartilhável.
3. Para planejar uma caça, busque **Steel** e abra **How to obtain**. A lista distingue drops de monstros, raid bosses, epic bosses e spoil. Siga um NPC e selecione **Spawn Points** para ver os locais no mapa. **World map** mostra o mundo inteiro e **Fit spawns** volta à área do NPC.
4. Em **Quests**, escolha uma raça e, se quiser, uma classe. **Starting class** consulta os requisitos de entrada. **Transfer to this class** mostra missões no caminho para a profissão escolhida. Use **Clear filters** para voltar à lista de quests da crônica.
5. Em **Hunting Journal**, crie uma meta, como juntar 20 unidades de Steel. Depois de uma caçada, registre o que conseguiu. O progresso permanece no mesmo navegador e dispositivo. O jogador informa a quantidade manualmente.
6. Em **Classes**, os retratos identificam o personagem-base e os brasões distinguem as profissões. A ficha leva às quests da classe selecionada. O botão **Quick tour**, no menu principal, apresenta os controles da tela atual e permite pular ou repetir o guia.

O diário é a parte gamificada: o jogador transforma uma consulta em uma meta concreta e pode voltar depois para acompanhar seu progresso. A wiki de classes continua disponível para leitura.

## O que há nas pastas

| Arquivo ou pasta | Para que serve |
| --- | --- |
| `index.html`, `biblioteca.js` e `biblioteca.css` | Interface da biblioteca, busca, navegação por endereço e diário. |
| `assets/` | Ilustração de abertura, ícones e mapas de cada crônica. A projeção está documentada em `assets/maps/README.md`. |
| `data/` | Catálogo em arquivos estáticos. O navegador carrega a edição selecionada. |
| `acervo/cobertura.html` | Relatório legível com os totais da versão instalada e o andamento da importação Classic. |
| `acervo/catalogos-por-edicao.zip` | JSON por edição e tipo de registro, relações de drop e spoil, guia de navegação e extratos do L2DB. |
| `acervo/tabelas-c4.zip` e `acervo/interlude-dados-complementares.zip` | Detalhes das bases comunitárias, incluindo registros brutos indicados nos relatórios. |
| `ferramentas/` | Coletores e ferramentas de montagem para atualizar o acervo. São opcionais para o jogador. |

## Fontes

- **C4 · Scions of Destiny** usa o datapack comunitário L2J Mobius. Consulte a revisão fixada e os limites da extração em `acervo/inventario-c4.json`. [L2J Mobius C4](https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C4_ScionsOfDestiny).
- **C6 · Interlude** usa a referência comunitária baseada em aCis. Há distinção entre missões do servidor e registros que contêm apenas metadados do cliente. Os detalhes estão em `acervo/cobertura-interlude.json`. [Lineage 2 API](https://github.com/cuteshaun/lineage2-api/tree/323a809618ff864ba604e082ba80c7a3615a9441).
- **Classic · Talking Island e Dion** reproduz os fatos publicados para cada servidor. As habilidades são indexadas por nível. A seção de equipamentos inclui as peças dos conjuntos. O menu **Play Free** abre o site do servidor. Mapas ilustrados, textos narrativos e demais materiais editoriais podem ser consultados no endereço original de cada ficha. [L2DB.club](https://l2db.club/).

Os nomes do jogo permanecem na língua da fonte para que a busca encontre o mesmo item que aparece no cliente. A pasta local do cliente YOKAI serviu para verificar que tipo de arquivo estava disponível. Os valores de drop específicos do YOKAI dependem da configuração do servidor.

As listas de compra de C4 vêm de `merchant_shopids.sql` e `merchant_buylists.sql` da revisão C4 acima, disponíveis em `ferramentas/comercio-c4.zip`. Os preços exibidos nas fichas são os da lista de cada mercador. Em Interlude, elas vêm de `buylists.json`. As receitas ligam ingredientes, quantidades, resultado e chance de produção na mesma crônica.

A aba **How to obtain** usa índices estáticos de cada edição. O gerador `ferramentas/gerar_obtencao.py` lê o arquivo de auditoria local `acervo/conciliacao-c4-interlude.zip` e as tabelas complementares. Os índices publicados permitem consultar o site offline. A origem das ilustrações e dos brasões está em [Retratos das classes](acervo/ORIGEM-DOS-RETRATOS.md).

## Atualização opcional

Para abrir a wiki basta um navegador. Para reconstruir seus arquivos use Python 3.10 ou superior. Em um terminal na pasta `Projeto`, o comando abaixo reutiliza os dados já baixados.

```powershell
python ferramentas/atualizar.py
```

Para continuar a coleta de fichas Classic pela internet, o coletor usa os pacotes Python `requests` e `lxml`. Ele retoma o que já está salvo, confere qual servidor respondeu e registra faltas e erros no relatório.

```powershell
python -m pip install requests lxml
python ferramentas/atualizar.py --continuar-classic
```

Para uma coleta menor, acrescente `--lote 250` ao segundo comando. Ao concluir o lote, a ferramenta reconstrói a biblioteca. Abra novamente a página de cobertura para ver os totais.

Se atualizar as tabelas de C4 ou Interlude, regenere os filtros e os detalhes a partir dos arquivos locais.

```powershell
python ferramentas/taxonomia.py
python ferramentas/gerar_detalhes.py
```

As correspondências entre itens e imagens e as instruções para reconstruir os atlas estão em [Origem dos ícones](acervo/ORIGEM-DOS-ICONES.md).
