"""Verificação independente de referências e exemplos das quatro bases instaladas."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

site=Path(sys.argv[1])
cov=json.loads((site/'acervo/cobertura.json').read_text('utf-8'))
assert (site/'assets/aden.webp').read_bytes()[8:12] == b'WEBP'
for arq in ['index.html','biblioteca.css','biblioteca.js','data/taxonomia.js','data/icones.js','data/detalhes.js','data/catalog.js','acervo/cobertura.html']:
    assert (site/arq).stat().st_size>0

with ZipFile(site/'acervo/catalogos-por-edicao.zip') as z:
    assert z.testzip() is None
    def read(entry):
        with z.open(entry) as stream:return json.load(stream)
    indices=read('classic-indice-original.json')
    assert indices['cobertura']['completo'] and not indices['cobertura']['erros']
    assert len({(r['servidor'],r['secao'],r['id']) for r in indices['registros']})==len(indices['registros'])
    balor = {r['servidor']: r['dados']['EXP'].replace(',','') for r in indices['registros'] if r['secao']=='npcs' and r['nome']=='Balor Orc Warrior Lieutenant'}
    assert int(balor['talking-island'])==1458 and int(balor['dion'])==2916
    for ed in cov['edicoes']:
        prefix=ed['id']+'/'
        sets={}
        for kind,total in ed['counts'].items():
            recs=read(prefix+kind+'.json')
            assert len(recs)==total
            ids={str(r['id']) for r in recs}
            assert len(ids)==total
            assert all(r['kind']==kind and r['version']==ed['id'] for r in recs)
            sets[kind]=ids
        rels=read(prefix+'drop-spoil.json')
        assert len(rels)==ed['loot']
        assert all(str(x['npc']) in sets['npc'] and str(x['item']) in sets['item'] for x in rels)
        if ed['id'] in ('c4','interlude'):
            test=[x for x in rels if str(x['npc'])=='20499' and str(x['item'])=='1880']
            assert {r['method'] for r in test}=={'drop','spoil'}
            print(ed['id'],[(r['method'],r['chance']) for r in test])
        else:
            assert set(('Select Server','Items','NPC and Monsters','Skills','Quests','Play Free')).issubset(
                {c['group'] for c in read(prefix+'navegacao.json')})
        assert (site/'data'/ed['file']).is_file()
    actual=read('classic-fichas-extraidas.json')
    assert len(actual['fichas'])==cov['classic_fichas']['fichas_com_dados']
    assert len(actual['fichas'])+cov['classic_fichas']['faltam']==len(indices['registros'])
    print('Classic:',len(actual['fichas']),'/',len(indices['registros']),';',balor)
