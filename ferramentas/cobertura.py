"""Escreve a página offline com as quantidades calculadas na mesma montagem do acervo."""
from html import escape

def numero(n):
    return f'{int(n):,}'.replace(',', '.')

def escrever_cobertura(pasta, cobertura):
    edicoes = cobertura['edicoes']
    indice = cobertura['classic_indices']
    fichas = cobertura['classic_fichas']
    linhas = []
    for ed in edicoes:
        celulas = ''.join(f'<td>{numero(ed["counts"].get(k, 0))}</td>' for k in ('item','npc','skill','quest','class'))
        linhas.append(f'<tr><th scope="row">{escape(ed["name"])}</th>{celulas}<td>{numero(ed["loot"])}</td></tr>')
    status = []
    for servidor, nome in [('talking-island','Talking Island'),('dion','Dion')]:
        recorte = fichas.get('por_servidor', {}).get(servidor, {})
        for categoria, titulo in [('items','Itens'),('npcs','NPCs'),('skills','Habilidades por nível'),('quests','Missões')]:
            cont = recorte.get(categoria,{})
            status.append(f'<tr><th scope="row">{nome}</th><td>{titulo}</td><td>{numero(cont.get("indexados",0))}</td><td>{numero(cont.get("fichas_com_dados",0))}</td></tr>')
    pct = (100*fichas.get('fichas_com_dados',0)/fichas['indexados']) if fichas.get('indexados') else 0
    n_fichas = numero(fichas.get('fichas_com_dados',0))
    n_registros = numero(fichas.get('indexados',0))
    n_paginas = numero(indice['paginas_lidas'])
    total_paginas = numero(indice['paginas_descobertas'])
    atualizacao = escape(str(cobertura.get('data_das_fichas_classic') or cobertura['data_do_indice_classic']))
    completo = 'Concluída' if fichas.get('completo') else 'Parcial'
    adicionais = cobertura.get('classic_referencias_adicionais') or {}
    if adicionais:
        fora = (f"Das {numero(adicionais.get('referencias_descobertas',0))} referências adicionais "
                f"descobertas dentro das fichas, {numero(adicionais.get('fichas_com_dados',0))} têm dados locais. "
                "Se uma página estiver indisponível, o motivo consta no relatório JSON.")
    else:
        fora = ("Alguns itens, NPCs e habilidades aparecem apenas como links dentro de outras fichas. "
                "A leitura dessas referências é uma etapa adicional, contabilizada à parte.")
    html = f'''<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cobertura do acervo · Biblioteca de Aden</title>
<style>*{{box-sizing:border-box}}html{{color-scheme:dark}}body{{background:#101713;color:#e9eee6;font:1rem/1.6 system-ui,sans-serif;margin:0}}main{{max-width:66rem;margin:auto;padding:36px clamp(16px,4vw,50px) 80px}}h1,h2{{font-family:Georgia,serif;line-height:1.15}}h1{{font-size:clamp(2.5rem,6vw,4.25rem);margin:1.1em 0 .4em}}h2{{margin:2em 0 .5em}}p{{max-width:75ch}}a{{color:#e8ce8f}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}th,td{{padding:10px 12px;text-align:left;border-bottom:1px solid #39443b}}thead{{background:#27342b}}.tabela{{overflow-x:auto;margin:1em 0}}.nota{{background:#1b261f;border-left:3px solid #d0b376;padding:14px 18px}}li{{margin:.5em 0}}small{{color:#b5c0b6}}</style></head><body><main>
<a href="../index.html">← Voltar à biblioteca</a>
<h1>Cobertura do acervo</h1><p>Escolha a edição em que joga. Um mesmo monstro pode ter atributos, posição e recompensas diferentes em cada servidor.</p>
<p><a href="catalogos-por-edicao.zip" download>Baixar os catálogos em JSON (ZIP)</a> · <a href="cobertura.json">Abrir o relatório em JSON</a></p>
<h2>Conteúdo pesquisável</h2><div class="tabela"><table><thead><tr><th>Edição</th><th>Itens</th><th>NPCs</th><th>Habilidades</th><th>Missões</th><th>Classes</th><th>Relações de drop e spoil</th></tr></thead><tbody>{''.join(linhas)}</tbody></table></div>
<p><small>No Classic, cada nível de habilidade tem um identificador próprio. No C4 e no Interlude os níveis ficam agrupados por habilidade. A tabela inclui os itens identificados nas relações de saque, mesmo quando o item veio de fora da listagem principal.</small></p>
<h2>Leitura do L2DB Classic</h2><div class="nota">Índices lidos: {n_paginas} de {total_paginas}. Extração detalhada: {completo.lower()}, com {n_fichas} de {n_registros} registros ({pct:.1f}%).</div>
<p>Um registro detalhado pode vir da ficha individual ou da linha correspondente ao nível da habilidade. Listagens já pesquisáveis podem ter apenas nome, atributos básicos e link para a fonte. Linhas de saque só aparecem quando a fonte consultada fornece a relação.</p>
<div class="tabela"><table><thead><tr><th>Servidor</th><th>Seção</th><th>Indexados</th><th>Com detalhes extraídos</th></tr></thead><tbody>{''.join(status)}</tbody></table></div>
<p>{fora}</p><p>Instantâneo das fichas: <time>{atualizacao}</time>. O menu <i>Play Free</i> abre a página pública do servidor. Ilustrações e descrições narrativas do L2DB podem ser vistas nos links das fichas originais.</p>
<h2>Origem e interpretação</h2><ul>
<li><b>C4 · Scions of Destiny.</b> Referência comunitária L2J Mobius. O acervo inclui as coordenadas disponíveis nas tabelas de spawn. Quando presente, a área de retorno indica uma região ampla. <a href="https://github.com/VIRRILIS/l2j_mobius/tree/512f97c0de2b15b285cd9eca88ddbb2473f865d5/L2J_Mobius_C4_ScionsOfDestiny">Consultar a revisão C4</a>.</li>
<li><b>C6 · Interlude.</b> Dados comunitários baseados em aCis. As zonas de caça nomeadas por proximidade são aproximações. <a href="https://github.com/cuteshaun/lineage2-api/tree/323a809618ff864ba604e082ba80c7a3615a9441">Consultar a revisão Interlude</a>.</li>
<li><b>Classic · Talking Island e Dion.</b> Dados organizados por servidor e ID, preservando as chances publicadas para aquele servidor. <a href="https://l2db.club/">Consultar L2DB.club</a>.</li></ul>
<p>O servidor YOKAI pode ter ajustes próprios de taxa, quests ou spawns. A confirmação depende das tabelas do servidor ou de informação fornecida pela administração.</p>
</main></body></html>'''
    (pasta / 'cobertura.html').write_text(html, encoding='utf-8')
