# Ícones de C4 e Interlude

Os atlas de inventário e habilidades reúnem 2.776 texturas. Os onze atlas WebP preservam os pixels das imagens de 32 × 32 e permitem consultar várias fichas com uma única transferência. O catálogo carrega cada atlas conforme os ícones que aparecem na tela.

| Crônica | Itens com textura | Habilidades com textura |
| --- | ---: | ---: |
| C4 · Scions of Destiny | 7.840 de 7.849 | 652 de 1.959 |
| C6 · Interlude | 9.180 de 9.206 | 816 de 2.651 |

Em C4, a chave de cada item é o campo `icon` da própria crônica. Os nove punhos raciais de IDs 244 a 252 não indicam textura no XML. As habilidades usam a arte compartilhada apenas quando o ID e o nome da habilidade coincidem com o registro identificado de Interlude. [Tabelas de itens de C4](https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C4_ScionsOfDestiny/dist/game/data/stats/items)

Em Interlude, cada ID aponta para o arquivo identificado no campo `iconFile` do catálogo de Andrii Tsapko. Para Shilen Knife, Giant Cannon, The Lord’s Crown, Wings of Destiny Circlet, Salvation Bow, Redemption Bow e Quick Healing Potion (Event), a relação vem do campo `icon` nos arquivos de itens de C6 do projeto L2J Mobius. Os IDs e as chaves complementares estão em `ferramentas/icones-interlude-complemento.json`. Há 26 itens sem textura identificada nessas fontes. [Dados e ícones de Interlude](https://github.com/cuteshaun/lineage2-api/tree/323a809618ff864ba604e082ba80c7a3615a9441) · [Tabelas complementares de C6](https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C6_Interlude/dist/game/data/stats/items)

As ilustrações originais de Lineage II pertencem aos seus respectivos titulares. A licença do projeto que fornece o conjunto de dados e a atribuição das tabelas acompanham esta distribuição. [Licença de lineage2-api](LICENCA-lineage2-api.txt) · [Atribuição das tabelas](ATRIBUICAO-C4.md)

## Emblemas de NPCs e passivas por nível

A coluna de monstros mostra a raça registrada em cada crônica. O nível da habilidade passiva 4416 identifica a raça. Por exemplo, o nível 6 usa a textura de humanoide (`skill4295.png`) para Balor Orc Lieutenant. Queen Ant usa o nível 12, correspondente a inseto. Um chefe com raça conhecida usa o emblema dessa raça. [Tabela de níveis e imagens](https://lineage2wiki.org/interlude/skill/4416/undead/) · [Ficha de Balor Orc Lieutenant](https://lineage2wiki.org/interlude/monster/20388/balor-orc-lieutenant/)

| Crônica | Emblema racial identificado | Emblema pela função registrada | Demais NPCs |
| --- | ---: | ---: | ---: |
| C4 · Scions of Destiny | 5.933 | 71 | 579 |
| C6 · Interlude | 6.472 | 0 | 0 |

Em C4, a associação usa `habilidades-por-npc.json` e `npc.json` do acervo. As passivas raciais individuais 4290–4302 também identificam a raça quando 4416 está ausente, como nas variações de Antharas. Quando um NPC tem o nível 24 («criatura desconhecida») e uma única raça específica, vale a informação específica. O guarda 35076 tem as marcações dragão e exército defensor. Sua imagem identifica a função documentada de guarda de cerco. Sem raça definida, uma ficha pode usar o emblema de chefe ou de guarda quando a função o justifica. A interface identifica separadamente os símbolos de categoria dos demais registros. [Fontes do C4](ATRIBUICAO-C4.md) · [Habilidade Raid Boss](https://lineage2wiki.org/interlude/skill/4494/raid-boss/)

Em Interlude, a fonte principal é a lista de habilidades de cada NPC no pacote aCis. Para os IDs 21277, 21281, 21285, 21289 e 21293, o complemento do L2J Mobius C6 informa a raça animal (4416, nível 4). Para Donath, ID 31624, duas fichas específicas de Interlude identificam humano (nível 14), em divergência com o SQL complementar. A crônica é sempre parte da chave. Os registros técnicos 13014 e 13015, por exemplo, recebem emblemas de demônio em C4 e de criatura mágica em C6 conforme suas tabelas de habilidades. [SQL complementar C6](https://github.com/VIRRILIS/l2j_mobius/blob/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C6_Interlude/dist/db_installer/sql/game/npcskills.sql) · [Donath no L2Get](https://l2get.com/en/knowledge-base/interlude/npcs/donath) · [Donath no L2Hub](https://l2hub.info/il/npcs/donath/in-quests)

A tabela `ferramentas/icones-habilidades-niveis.json` documenta o nome de 156 variantes de passivas, sua página de origem e a textura disponível por nível. Há textura identificada para 123 variantes. As demais têm nome e podem usar o símbolo de categoria da interface. As páginas agregadas de habilidades com vários tipos de imagem, como 4416, mantêm o símbolo da categoria até que o nível seja conhecido. O atlas suplementar contém 46 texturas e leva um identificador de conteúdo no nome do arquivo.

## Reprodução

Com Python e Pillow, execute `python ferramentas/gerar_icones.py CAMINHO_DO_CHECKOUT` a partir da raiz da wiki. O argumento aponta para um checkout de `cuteshaun/lineage2-api` na revisão `323a809618ff864ba604e082ba80c7a3615a9441` que inclua `public/icons`. O gerador usa os dois arquivos ZIP do acervo para associar os IDs às texturas e cria `data/icones.js` e `assets/icones/atlas-*.webp`. O mesmo comando também gera a folha suplementar `assets/icones/emblemas-*.webp` e seu índice de NPCs e variantes.
