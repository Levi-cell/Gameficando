"""Gera arquivos JavaScript estáticos e um acervo JSON a partir dos catálogos locais."""
import argparse
import json
import re
import time
from collections import Counter, defaultdict
from itertools import chain
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit
from zipfile import ZIP_DEFLATED, ZipFile
from cobertura import escrever_cobertura

SECTIONS = {'items':'item','npcs':'npc','skills':'skill','quests':'quest'}
EDITIONS = {'c4':'C4 · Scions of Destiny','interlude':'C6 · Interlude','classic':'Classic · Talking Island','classic-dion':'Classic · Dion'}
SERVERS = {'talking-island':'classic','dion':'classic-dion'}
LABELS = {'items':'Items','npcs':'NPC and Monsters','skills':'Skills','quests':'Quests'}
LABEL_FACT = {'Lvl.':'Nível da fonte','Level':'Faixa de nível','EXP':'EXP','Agr.':'Agressivo','Soc.':'Social','Weight':'Peso','Price':'Preço','Life time':'Duração','Start NPC':'NPC inicial','Skill type':'Tipo de habilidade','Skill range':'Alcance','Cast time':'Tempo de uso','Cool time':'Intervalo','Reuse time':'Recarga','Learning method':'Aprendizado','SP needed':'SP necessário','drop':'Indício de drop no índice','spoil':'Indício de spoil no índice'}
def json_text(obj):
    return json.dumps(obj, ensure_ascii=False,separators=(',',':'), allow_nan=False)

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def atomic(path, content):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(content,encoding='utf8')
    substituir(temp,path)

def substituir(temp,path):
    for tentativa in range(6):
        try:
            temp.replace(path)
            return
        except PermissionError:
            if tentativa==5:raise
            time.sleep(0.3*(tentativa+1))

def url_server(url, code):
    u=urlsplit(url);qs=parse_qs(u.query)
    if code:qs['select_server']=[code]
    return urlunsplit((u.scheme,u.netloc,u.path,urlencode(qs,doseq=True),u.fragment))

def classic_packs(index,details,adicionais):
    items_by_server={v:{} for v in SERVERS.values()}
    groups=defaultdict(lambda:defaultdict(list))
    server_codes={}
    for raw in index['registros']:
        version=SERVERS[raw['servidor']]
        kind=SECTIONS[raw['secao']]
        uid=str(raw['id'])
        server_codes[version]=parse_qs(urlsplit(raw['url']).query).get('select_server',[''])[0]
        values=raw.get('dados',{})
        facts={LABEL_FACT.get(key,key):value for key,value in values.items()}
        categories=raw.get('grupos',[])
        if categories:facts['Categorias da fonte']=categories
        r=dict(version=version,kind=kind,id=uid,name=raw['nome'],source=raw['url'],facts=facts,detailStatus='index')
        lv=re.match(r'^(\d+)',str(values.get('Lvl.',values.get('Level',''))))
        if lv:r['level']=int(lv[1])
        if categories:r['aliases']=categories
        items_by_server[version][(kind,uid)]=r
        if kind=='skill':
            for g in categories:
                if g.startswith('Races / ') and len(g.split(' / '))>=3:
                    groups[version][g].append(r)
    menu=index.get('menu',[])
    per_version_loot=defaultdict(list)
    loot_seen=defaultdict(set)
    skill_aliases={(entry['servidor'],str(entry['alias'])):str(entry['id'])
                   for entry in adicionais.get('aliases',[]) if entry.get('secao')=='skills'}
    def add_loot(v,npc,item,row):
        method=row.get('metodo')
        if method not in ('drop','spoil'):return
        key=(npc,item,method,row.get('chanceTexto'),row.get('quantidade'))
        if key in loot_seen[v]:return
        loot_seen[v].add(key)
        per_version_loot[v].append(dict(version=v,npc=npc,item=item,method=method,
                                       chance=row.get('chanceTexto') or None,quantity=row.get('quantidade')))
    for extra in adicionais.get('fichas',[]):
        v=SERVERS[extra['servidor']]
        k=SECTIONS[extra['secao']]
        uid=str(extra['id'])
        items_by_server[v].setdefault((k,uid),dict(version=v,kind=k,id=uid,name=extra['nome'],source=extra['url'],
                                                   facts={'Origem do registro':'Referência encontrada em outra ficha do servidor'}))
    for detail in chain(details.get('fichas',[]),adicionais.get('fichas',[])):
        v=SERVERS[detail['servidor']];k=SECTIONS[detail['secao']];uid=str(detail['id']);cards=items_by_server[v]
        r=cards.get((k,uid))
        if not r: continue
        r['detailStatus']='level' if detail.get('fichaConsultada') else 'detail'
        facts=detail.get('atributos') or {}
        if facts:r.setdefault('facts',{}).update(facts)
        for fkey,flabel in [('etapas','Etapas'),('parametros','Parâmetros'),('recompensas','Recompensas')]:
            if detail.get(fkey):r['facts'][flabel]=detail[fkey]
        if detail.get('tabelas'):
            r['facts']['Tabelas da ficha']=[dict(grupo=row.get('grupo'),**row.get('campos',{})) for row in detail['tabelas']]
        for pos,tree in enumerate(detail.get('arvoresDeReceita',[]),1):
            components={node['no']:node['nome'] for node in tree}
            lines=[]
            for node in tree:
                component=f"{node['quantidade']} × {node['nome']}"
                if node['pai'] in components:component+=f" (para {components[node['pai']]})"
                lines.append(component)
            if lines:r['facts']['Materiais da receita '+str(pos)]='\n'.join(lines)
        if k=='skill' and detail.get('niveis'):
            matching=next((lv for lv in detail['niveis'] if f"{lv['skillId']:04x}{lv['nivel']:04x}0000"==uid.lower()),None)
            if matching:r['facts'].update(matching.get('campos',{}))
        coords=[]
        for point in detail.get('pontos',[]):
            if isinstance(point,dict):
                val=[point.get(x) for x in ('x','y','z')]
            elif isinstance(point,(tuple,list)):
                val=list(point)[:3]
            else:continue
            if len(val)<2 or any(x is None for x in val[:2]):continue
            try: coords.append([float(n) if isinstance(n,float) else int(n) for n in val if n is not None])
            except (ValueError,TypeError):pass
        if coords:r['coords']=coords
        refs=[]
        for ref in detail.get('relacoes',[]):
            if not isinstance(ref,dict):continue
            target=str(ref.get('id',''))
            typ=ref.get('tipo','')
            tk=SECTIONS.get(typ,typ)
            label=ref.get('nome') or ref.get('label') or target
            raw_target=target
            if tk=='skill' and len(target)!=12 and target.isdecimal() and 0<int(target)<=0xffffffff:
                candidate=skill_aliases.get((detail['servidor'],target),f'{int(target):08x}0000')
                if (tk,candidate) in cards:target=candidate
            if (tk,target) in cards:
                refs.append(dict(kind=tk,id=target,label=label))
            elif ref.get('url'):refs.append(dict(label=label,url=ref['url']))
            elif tk in ('npc','item','skill','quest') and re.fullmatch(r'[0-9A-Fa-f]+',target):
                param='uid' if tk=='skill' and len(raw_target)==12 else 'id'
                dest=url_server('https://l2db.club/?'+urlencode({'show':tk+'_info',param:raw_target}),server_codes[v])
                refs.append(dict(label=label,url=dest))
        if refs:r['links']=refs
        if k=='item':
            for origin in detail.get('fontes',[]):
                npc=str(origin.get('npcId',''))
                if ('npc',npc) in cards:add_loot(v,npc,uid,origin)
        if k!='npc':continue
        for drop in detail.get('loot',[]):
            target=str(drop.get('itemId',''))
            if not target.isdecimal() or drop.get('metodo') not in ('drop','spoil'):continue
            if ('item',target) not in cards:
                cards['item',target]={'version':v,'kind':'item','id':target,'name':drop.get('nome') or ('Item '+target),
                                     'source':url_server('https://l2db.club/?show=item_info&id='+target,server_codes[v]),'facts':{'Origem do registro':'Tabela de saque de NPC'},'detailStatus':'related'}
            add_loot(v,uid,target,drop)
    for eq in index.get('conjuntos',[]):
        v=SERVERS[eq['servidor']]
        cards=items_by_server[v]
        members=eq.get('componentes',[])
        for component in members:
            key=('item',str(component['id']))
            if key not in cards:continue
            r=cards[key]
            collection={'Armadura':eq.get('tipo_armadura',''),'Grade':eq.get('grade',''),'Peças':[m['nome'] for m in members]}
            if eq.get('bonus'):
                collection['Bônus']=[str(b.get('condicao',''))+' '+str(b.get('efeito','')) for b in eq['bonus']]
            r['facts'].setdefault('Conjuntos de equipamento',[]).append(collection)
            for member in members:
                target=str(member['id'])
                ref={'kind':'item','id':target,'label':member['nome']}
                if target!=key[1] and ('item',target) in cards and ref not in r.setdefault('links',[]):r['links'].append(ref)
    for version,cards in items_by_server.items():
        nav=[{'targetVersion':other,'group':'Select Server','label':EDITIONS[other],'url':url_server('https://l2db.club/',code)} for other,code in server_codes.items()]
        for group in menu:
            nav.append({'group':LABELS.get(group['secao'],group['secao']),'label':group['nome'],'url':url_server(group['url'],server_codes[version])})
        for link in index.get('play_free',[]):
            nav.append({'group':'Play Free','label':'Página do servidor','url':link})
        indices={idx['grupo']:idx['url'] for idx in index.get('cobertura',{}).get('indices',[]) if SERVERS.get(idx['servidor'])==version}
        for group,members in groups[version].items():
            classid=group
            cls=group.split(' / ')[-1]
            cards['class',classid]=dict(version=version,kind='class',id=classid,name=cls,source=indices.get(group,members[0]['source']),
                                        facts={'Guia':'Agrupamento de habilidades no menu Classic','Grupo da fonte':group},
                                        links=[{'kind':'skill','id':m['id'],'label':m['name']+(' · nv. '+str(m['level']) if m.get('level') else '')} for m in members])
        yield version,dict(records=list(cards.values()),loot=per_version_loot[version],navigation=nav,sources=[{'name':'L2DB.club · Classic','url':'https://l2db.club/'}])

LOADER = """
(function(){
  'use strict';
  const choices = VERSIONS;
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
"""
def add_edition(version, payload, directory, archive):
    records=payload['records']
    keys={(r['kind'],str(r['id'])) for r in records}
    assert len(keys)==len(records) and all(r['version']==version for r in records)
    for row in payload['loot']:
        assert row['version']==version and ('npc',str(row['npc'])) in keys and ('item',str(row['item'])) in keys
    for kind in ('item','npc','skill','quest','class'):
        archive.writestr(version+'/'+kind+'.json',json_text([r for r in records if r['kind']==kind]))
    archive.writestr(version+'/drop-spoil.json',json_text(payload['loot']))
    archive.writestr(version+'/navegacao.json',json_text(payload.get('navigation',[])))
    # Dicionário de URLs repetidas permite guardar a referência em cada ficha sem repetir o caminho completo a cada linha.
    freq=Counter(r.get('source') for r in records if isinstance(r.get('source'),str))
    src=payload.setdefault('sources',[])
    aliases={}
    for url,n in freq.items():
        if n<3:continue
        alias='src'+str(len(aliases))
        aliases[url]=alias
        src.append({'id':alias,'name':urlsplit(url).netloc,'url':url})
    for row in records:
        if isinstance(row.get('source'),str):row['source']=aliases.get(row['source'],row['source'])
    slug=version+'.js'
    atomic(directory/slug,'window.registerPreludeEdition('+json_text(version)+','+json_text(payload)+');\n')
    return dict(id=version,name=EDITIONS[version],file=slug,
                counts=dict(Counter(r['kind'] for r in records)),loot=len(payload['loot']))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--c4',required=True,type=Path)
    ap.add_argument('--interlude',required=True,type=Path)
    ap.add_argument('--indice-classic',required=True,type=Path)
    ap.add_argument('--fichas-classic',type=Path)
    ap.add_argument('--adicionais-classic',type=Path)
    ap.add_argument('--site',required=True,type=Path)
    args=ap.parse_args();site=args.site
    data=site/'data';acervo=site/'acervo'
    data.mkdir(exist_ok=True,parents=True);acervo.mkdir(exist_ok=True,parents=True)
    index=load(args.indice_classic)
    details=load(args.fichas_classic) if args.fichas_classic else {}
    adicionais=load(args.adicionais_classic) if args.adicionais_classic else {}
    editions=[]
    path=acervo/'catalogos-por-edicao.zip'
    temp=path.with_suffix('.zip.tmp')
    with ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=4) as archive:
        for v,f in [('c4',args.c4),('interlude',args.interlude)]:
            editions.append(add_edition(v,load(f),data,archive))
        for v,part in classic_packs(index,details,adicionais):
            editions.append(add_edition(v,part,data,archive))
        archive.writestr('classic-indice-original.json',json_text(index))
        if details:archive.writestr('classic-fichas-extraidas.json',json_text(details))
        if adicionais:archive.writestr('classic-referencias-adicionais.json',json_text(adicionais))
    substituir(temp,path)
    atomic(data/'catalog.js',LOADER.replace('VERSIONS',json_text(editions)))
    coverage={'edicoes':editions,'classic_indices':index['cobertura'],'classic_fichas':details.get('cobertura',{}),
              'data_do_indice_classic':index.get('atualizado'),'data_das_fichas_classic':details.get('atualizado'),
              'classic_referencias_adicionais':adicionais.get('cobertura',{})}
    atomic(acervo/'cobertura.json',json.dumps(coverage,ensure_ascii=False,indent=2))
    escrever_cobertura(acervo,coverage)
    print(json_text(editions))

if __name__=='__main__':
    main()

