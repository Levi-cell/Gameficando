# Referências do L2DB Classic

O catálogo de [L2DB.Club](https://l2db.club/) identifica os servidores **Talking Island** e **Dion** como Lineage II Classic. O seletor altera a base de dados por cookie. O coletor mantém sessões separadas e confere o nome do servidor em cada página. Os links de cada ficha incluem o seletor para abrir o servidor certo.

## Arquivos

- `dados/referencias-classic.json` organiza o menu público, os links para fichas e os fatos mostrados nas listagens. `registros` usa a combinação servidor, seção e ID como chave. Para habilidades, o identificador inclui o nível. `conjuntos` registra equipamento principal e peças adicionais por grade.
- `dados/fichas-classic.json` guarda os atributos factuais, relações, drops, spoils e pontos publicados nas fichas consultadas. `cobertura` registra a quantidade processada e o que falta. Uma entidade listada apenas em `referencias-classic.json` continua tendo um link para consulta na fonte.
- `loot` em uma ficha de NPC usa ID do item, quantidade, método e chance. Uma chance de 5% aparece como `chancePct: 5`. Se a exibição tiver um sinal de aproximação ou desigualdade, o texto original fica em `chanceTexto`. As taxas são as indicadas para aquele servidor.
- `pontos` armazena coordenadas de jogo X, Y e Z fornecidas nos marcadores públicos. As coordenadas são específicas da fonte e precisam de uma projeção conhecida para aparecerem sobre uma imagem de mapa.
- Nas fichas de **itens**, `fontes` contém as linhas de Drop e Spoil que relacionam o item a um NPC. `atributos` inclui os parâmetros escalares exibidos pelo jogo. Nas receitas, `arvoresDeReceita` inclui o produto, seus ingredientes e subingredientes. Cada nó contém o ID e a quantidade; `pai` identifica o ingrediente que utiliza o nó e `total`, quando exibido, registra a quantidade total para o produto. Atributos de fabricação incluem MP, chance de sucesso, nível da habilidade e quantidade produzida, quando a receita traz esses valores.
- Nas **quests**, `etapas` registra número, nome e referências vinculadas à etapa. O quadro de recompensas fornece o rótulo e o identificador de origem, quando presentes. Nas **skills**, `niveis` contém apenas os níveis explicitamente identificados na tabela da fonte. Registros obtidos dentro da ficha de outro nível guardam a URL em `fichaConsultada`.
- `conjuntos[].bonus` no índice guarda os efeitos por peças equipadas, equipamento adicional ou encantamento. O menu externo Play Free é registrado como link. O total de fichas indexadas mede os destinos listados nas seções de itens, NPCs, skills e quests de cada servidor. Referências que só aparecem dentro de uma ficha podem remeter a entidades fora dessas listagens.

## Atualização manual

O Python precisa dos pacotes `requests` e `lxml`. Com o terminal aberto na pasta dos dois scripts, execute:

```console
python indexar_classic.py
python indexar_fichas.py
```

Para buscar somente as fichas de NPCs, use `python indexar_fichas.py --secoes npcs`. Para limitar o lote, use `--limite N`. A retomada reaproveita os índices por URL e as fichas por servidor e ID. Os snapshots são substituídos atomicamente. O estado final e os erros de leitura ficam em `cobertura`.

Para transportar a coleta, pare o processo com Ctrl+C, aguarde sua saída, copie os dois scripts junto com as pastas `dados`, `cache-indice` e `cache-fichas`. No novo diretório, execute `python indexar_fichas.py --somente-cache` para consolidar os registros já obtidos e `python indexar_fichas.py` para buscar os faltantes. Arquivos temporários `.tmp` incompletos são ignorados. Uma execução por diretório evita mensagens duplicadas à origem.

Os coletores consultam [robots.txt](https://l2db.club/robots.txt), regulam a frequência de leitura e guardam dados de referência. Imagens do jogo, textos completos de missões e textos de habilidades permanecem nas fichas originais. O menu **Play Free** é um link para o site do servidor.

## Links que levam a fichas fora das listagens

Após concluir as fichas do menu, execute **python indexar_referencias.py**. O coletor segue exclusivamente os destinos públicos de itens, NPCs, missões e habilidades efetivamente citados nas fichas e nos ingredientes, no respectivo servidor Classic. Os links que chegam a outros destinos descobertos alimentam a mesma fila até seu esgotamento. Referências a uma habilidade com a forma decimal de ID e a forma hexadecimal de UID são consolidadas pelo servidor e pelo ID do nível. Na versão anterior do snapshot, alguns links guardavam apenas o ID. A recuperação usa os formatos observados na origem: item, NPC e quest por id numérico, habilidade por uid hexadecimal de 12 caracteres ou por id decimal empacotado.

O arquivo **dados/referencias-adicionais-classic.json** contém as fichas extras e métricas independentes do índice do menu. Os campos são **fichas**, **fila** (destinos pendentes), **indisponiveis** (404, 410 ou uma declaração explícita em página de erro da fonte), **aliases** e **cobertura**. Cada alias traz servidor, seção, ID alternativo, ID canônico e URL. A contagem descoberta soma fichas com dados, destinos indisponíveis e pendências. A coleta é considerada completa quando os índices iniciais foram concluídos, todas as referências descobertas foram examinadas e a lista de erros está vazia.

**python indexar_referencias.py --somente-cache** descobre os links já presentes e consolida o cache sem acessar a rede. **--limite N** processa um lote até N destinos, mantendo o restante na fila. Para retomar em outro diretório, transporte também **cache-referencias** e o JSON adicional. Timeouts e problemas temporários do servidor têm até três tentativas na mesma execução; erros finais ficam registrados para retomada, com código de saída 2. Uma resposta 403 ou 429 interrompe a consulta à origem. Uma página inesperada é guardada como erro de interpretação, para que uma mudança de formato não produza uma ficha vazia.
