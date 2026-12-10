# Ícones de C4 e Interlude

O acervo contém 2.776 texturas de inventário e de habilidades. Os onze atlas WebP preservam os pixels das imagens de 32 × 32 e permitem consultar várias fichas com uma única transferência. O catálogo carrega cada atlas conforme os ícones que aparecem na tela.

| Crônica | Itens com textura | Habilidades com textura |
| --- | ---: | ---: |
| C4 · Scions of Destiny | 7.840 de 7.849 | 652 de 1.959 |
| C6 · Interlude | 9.180 de 9.206 | 816 de 2.651 |

Em C4, a chave de cada item é o campo `icon` da própria crônica. Os nove punhos raciais de IDs 244 a 252 não indicam textura no XML. As habilidades usam a arte compartilhada apenas quando o ID e o nome da habilidade coincidem com o registro identificado de Interlude. [Tabelas de itens de C4](https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C4_ScionsOfDestiny/dist/game/data/stats/items)

Em Interlude, cada ID aponta para o arquivo identificado no campo `iconFile` do catálogo de Andrii Tsapko. Para Shilen Knife, Giant Cannon, The Lord’s Crown, Wings of Destiny Circlet, Salvation Bow, Redemption Bow e Quick Healing Potion (Event), a relação vem do campo `icon` nos arquivos de itens de C6 do projeto L2J Mobius. Os IDs e as chaves complementares estão em `ferramentas/icones-interlude-complemento.json`. Há 26 itens sem textura identificada nessas fontes. [Dados e ícones de Interlude](https://github.com/cuteshaun/lineage2-api/tree/323a809618ff864ba604e082ba80c7a3615a9441) · [Tabelas complementares de C6](https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C6_Interlude/dist/game/data/stats/items)

As ilustrações originais de Lineage II pertencem aos seus respectivos titulares. A licença do projeto que fornece o conjunto de dados e a atribuição das tabelas acompanham esta distribuição. [Licença de lineage2-api](LICENCA-lineage2-api.txt) · [Atribuição das tabelas](ATRIBUICAO-C4.md)

## Reprodução

Com Python e Pillow, execute `python ferramentas/gerar_icones.py CAMINHO_DO_CHECKOUT` a partir da raiz da wiki. O argumento aponta para um checkout de `cuteshaun/lineage2-api` na revisão `323a809618ff864ba604e082ba80c7a3615a9441` que inclua `public/icons`. O gerador usa os dois arquivos ZIP do acervo para associar os IDs às texturas e cria `data/icones.js` e `assets/icones/atlas-*.webp`.
