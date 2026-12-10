"""Converte tabelas públicas C4 do L2J Mobius. Só lê XML, SQL e declarações de missões.
Uso: python importar_c4.py CAMINHO_DA_CRONICA DIRETORIO_DE_SAIDA
"""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

REV = '512f97c0de2b15b285cd9eca88ddbb2473f865d5'
BASE = f'https://github.com/VIRRILIS/l2j_mobius/blob/{REV}/L2J_Mobius_C4_ScionsOfDestiny/'
INSERT = re.compile(r"^[ \t]*INSERT\s+(?:IGNORE\s+)?INTO\s+(?:\x60[^\x60]+\x60|\w+)\s*(?:\([^)]*\)\s*)?VALUES\b", re.I | re.M)
SPACE = re.compile(r"(?:\s+|--[^\n]*|\#[^\n]*|/\*[\s\S]*?\*/)+")
SQL_VALUE = re.compile(r"""'((?:[^'\\]|\\[\s\S]|'')*)'|"((?:[^"\\]|\\[\s\S]|"")*)"|([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|NULL)""", re.I)
json_text = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def sql_rows(file):
    """Read literal VALUES tuples, including multiple rows per line and quoted punctuation."""
    text = file.read_text(encoding='utf-8-sig')

    def skip_space(index):
        gap = SPACE.match(text, index)
        return gap.end() if gap else index

    def invalid(index):
        line = text.count('\n', 0, index) + 1
        return ValueError(f'Valor SQL inesperado em {file.name}:{line} ({text[index:index+60]!r})')

    for insert in INSERT.finditer(text):
        index = skip_space(insert.end())
        while True:
            if text[index:index+1] != '(':
                raise invalid(index)
            index = skip_space(index + 1)
            row = []
            while True:
                field = SQL_VALUE.match(text, index)
                if not field:
                    raise invalid(index)
                single, double, literal = field.groups()
                if single is not None or double is not None:
                    quoted, quote = (single, "'") if single is not None else (double, '"')
                    literal = re.sub(r'\\([\s\S])|' + quote * 2, lambda match: match[1] or quote, quoted)
                row.append(literal)
                index = skip_space(field.end())
                delimiter = text[index:index+1]
                if delimiter not in (',', ')'):
                    raise invalid(index)
                index = skip_space(index + 1)
                if delimiter == ')':
                    break
            yield row
            if text[index:index+1] == ';':
                break
            if text[index:index+1] != ',':
                raise invalid(index)
            index = skip_space(index + 1)


def xml_data(node):
    obj = dict(node.attrib)
    children = list(node)
    if children:
        obj['children'] = [[child.tag, xml_data(child)] for child in children]
    if node.text and node.text.strip():
        obj['value'] = node.text.strip()
    return obj


def build(root, output):
    data = root/'dist/game/data'
    sql = root/'dist/db_installer/sql/game'
    inventory = defaultdict(dict)
    extras = {}
    missing = Counter()

    def add(kind, id_, name, file, facts=None, **fields):
        key = str(id_)
        if key in inventory[kind]:
            raise ValueError(f'ID duplicado: {kind}:{key}')
        rec = dict(version='c4', kind=kind, id=key, name=name, source=BASE+file.relative_to(root).as_posix())
        if facts:
            rec['facts'] = facts
        rec.update(fields)
        inventory[kind][key] = rec
        return rec

    def ref(origin, category, target, label=None):
        target = str(target)
        dest = inventory[category].get(target)
        if not dest:
            missing['ref_'+category] += 1
            return
        origin.setdefault('links', []).append(dict(kind=category, id=target, label=label or dest['name']))

    for directory, kind in [('items','item'),('skills','skill')]:
        full = []
        for file in sorted((data/'stats'/directory).glob('*.xml')):
            for el in ET.parse(file).getroot().findall(kind):
                attrs = {opt.get('name'): opt.get('val') for opt in el.findall('set')}
                tables = {tab.get('name'): ' '.join((tab.text or '').split()) for tab in el.findall('table')}
                fields = {'Tipo':el.get('type'), 'Categoria':attrs.get('item_type') or attrs.get('weapon_type') or attrs.get('armor_type'), 'Grau':attrs.get('crystal_type'), 'Peso':attrs.get('weight'), 'Valor base':attrs.get('price')} if kind=='item' else {'Níveis de habilidade':el.get('levels','1'), 'Tipo':attrs.get('skillType'),'Alvo':attrs.get('target'), 'Operação':attrs.get('operateType'), 'Alcance de uso':attrs.get('castRange'), 'Custo de MP':attrs.get('mpConsume')}
                facts = {k:tables.get(v,v) for k,v in fields.items() if v is not None}
                if el.attrib['id'] not in inventory[kind]:
                    add(kind,el.attrib['id'],el.attrib['name'],file,facts)
                else:
                    existing=inventory[kind][el.attrib['id']]
                    existing.setdefault('facts',{})['Definições na fonte']=existing.get('facts',{}).get('Definições na fonte',1)+1
                    missing['definicoes_repetidas_'+kind]+=1
                full.append(xml_data(el))
        extras[kind] = full

    file = sql/'npc.sql'
    headers = re.findall(r'^\s*\x60(\w+)\x60\s+[a-z]+', file.read_text(encoding='utf-8-sig'), re.M|re.I)
    keys={'Tipo':'type','Título':'title','EXP':'exp','SP':'sp','HP':'hp','MP':'mp','Ataque físico':'patk','Defesa física':'pdef','Ataque mágico':'matk','Defesa mágica':'mdef','Alcance de agressão':'aggro','Facção':'faction_id'}
    raw=[]
    for row in sql_rows(file):
        if len(headers)!=len(row):
            raise ValueError(f'Colunas NPC {row[0]}: {len(row)} vs {len(headers)}')
        n=dict(zip(headers,row));raw.append(n)
        facts={k:n[v] for k,v in keys.items() if n.get(v) not in (None,'','null','NULL')}
        add('npc',n['id'],n['name'],file,facts,level=int(n['level']))
    extras['npc'] = raw

    regions_file = data/'MapRegions.xml'
    names = dict(re.findall(r'<!--\s*(\d+) = ([^(<]+?)(?:\s*\([^<]+)?\s*-->', regions_file.read_text(encoding='utf-8-sig')))
    maps = {int(x.get('id')):x.attrib for x in ET.parse(regions_file).getroot()}
    positions=defaultdict(dict); regions=defaultdict(Counter); spawns=[]
    for is_boss, filename in [(False,'spawnlist.sql'),(True,'raidboss_spawnlist.sql')]:
        for row in sql_rows(sql/filename):
            npc=row[0] if is_boss else row[3]
            pos=tuple(map(int,row[2:5] if is_boss else row[4:7]))
            spawns.append({'npc':npc,'pos':pos,'spawn':None if is_boss else row[1],
                           'count':int(row[1] if is_boss else row[2]),'table':filename})
            if npc not in inventory['npc']:
                missing['spawn_npc']+=1
                continue
            positions[npc][pos]=None
            area=maps.get((pos[1]>>15)+10,{}).get('region'+str((pos[0]>>15)+5))
            if area in names:
                regions[npc][names[area].strip()]+=1
    extras['pontos-de-aparicao']=spawns
    for npc,points in positions.items():
        n=inventory['npc'][npc]
        n['coords']=list(points)
        if regions[npc]:
            n['region']=' / '.join(r for r,_ in regions[npc].most_common())
        n['facts']['Pontos de aparição']=len(points)

    loot=[]; skipped=[]
    for row in sql_rows(sql/'droplist.sql'):
        npc,item,low,high,category,raw=row
        if npc not in inventory['npc'] or item not in inventory['item']:
            skipped.append(row)
            continue
        pct=(f'{int(raw)/10000:.4f}').rstrip('0').rstrip('.').replace('.',',')+'%'
        loot.append(dict(version='c4',npc=npc,item=item,method='spoil' if category=='-1' else 'drop',chance=pct,
                         quantity=low if low==high else f'{low}–{high}',group=category))
    extras['loot-sem-correspondencia']=skipped

    templates = data/'stats/playerTemplates.xml'
    player={el.get('id'):el.attrib for el in ET.parse(templates).getroot().findall('class')}
    extras['modelos-de-classe']=list(player.values())
    enums=root/'java/org/l2jmobius/gameserver/enums/ClassId.java'
    enum_names={}
    for key,uid,race,parent in re.findall(r'^\s*([A-Z][A-Z_]+)\((\d+),\s*(?:true|false),\s*(?:(?:true|false),\s*)?Race\.(\w+),\s*(\w+)\)',enums.read_text(encoding='utf-8-sig'),re.M):
        enum_names[key]=uid
        t=player.get(uid,{})
        facts={'Raça':race.replace('_',' ').title()}
        if 'baseLevel' in t: facts['Nível inicial do modelo']=t['baseLevel']
        n=add('class',uid,t.get('name') or key.replace('_',' ').title(),enums,facts)
        if parent in enum_names:
            ref(n,'class',enum_names[parent],'Classe anterior · '+inventory['class'][enum_names[parent]]['name'])
            ref(inventory['class'][enum_names[parent]],'class',uid,'Evolução · '+n['name'])

    tree_rows=list(sql_rows(sql/'skill_trees.sql'))
    extras['aprendizado-de-classe']={'colunas':['class_id','skill_id','skill_level','name','sp','min_level'],'linhas':tree_rows}
    first={}
    for cls,skill,rank,name,sp,min_level in tree_rows:
        if (cls,skill) not in first or int(min_level)<first[cls,skill]:
            first[cls,skill]=int(min_level)
    for (cls,skill),lvl in first.items():
        if cls in inventory['class'] and skill in inventory['skill']:
            ref(inventory['class'][cls],'skill',skill,f"Nv. {lvl} · "+inventory['skill'][skill]['name'])
            ref(inventory['skill'][skill],'class',cls,f"{inventory['class'][cls]['name']} · nv. {lvl}")
    npcskills=list(sql_rows(sql/'npcskills.sql'))
    extras['habilidades-por-npc']={'colunas':['npc_id','skill_id','skill_level'],'linhas':npcskills}
    for npc,skill,lvl in npcskills:
        if npc in inventory['npc'] and skill in inventory['skill']:
            ref(inventory['npc'][npc],'skill',skill,inventory['skill'][skill]['name']+' · nv. '+lvl)

    recipes=[]
    for el in ET.parse(data/'Recipes.xml').getroot().findall('item'):
        result=el.find('production');recipe=el.find('recipe')
        if result is None or recipe is None:continue
        recipes.append(xml_data(el))
        card=inventory['item'].get(recipe.get('id'))
        if not card:continue
        card['facts']['Chance da receita']=(el.findtext('successRate') or '?')+'%'
        card['facts']['MP da receita']=el.findtext('mpCost') or '—'
        if result.get('id') in inventory['item']:
            target=inventory['item'][result.get('id')]
            ref(card,'item',target['id'],'Produz · '+target['name']+' × '+result.get('count','1'))
            ref(target,'item',card['id'],card['name'])
        for child in el.findall('ingredient'):
            if child.get('id') in inventory['item']:
                ref(card,'item',child.get('id'),inventory['item'][child.get('id')]['name']+' × '+child.get('count','1'))
    extras['receitas']=recipes
    unresolved=0
    for folder in sorted((data/'scripts/quests').glob('Q*')):
        m=re.match(r'Q0*(\d+)_(.+)',folder.name)
        if not m:continue
        file=folder/(folder.name+'.java')
        if not file.exists():continue
        src=file.read_text(encoding='utf-8-sig')
        title=re.search(r'super\(\s*(?:\d+|\w+)\s*,\s*"([^"]+)"',src)
        name=title[1] if title else re.sub(r'(?<=[a-z])(?=[A-Z])',' ',m[2])
        q=add('quest',int(m[1]),name,file)
        # Sólo extrae literales: ningún script de misión se evalúa.
        declarations=re.sub(r'//[^\n]*|/\*[\s\S]*?\*/',' ',src)
        const=dict(re.findall(r'\bint\s+([A-Za-z_]\w*)\s*=\s*(\d+)\s*;',declarations))
        arrays={}
        for var,values in re.findall(r'(?:\bint\s*\[\]\s+)?(\w+)\s*=\s*(?:new\s+int\s*\[\]\s*)?\{([^{}]*)\}\s*;',declarations):
            terms=[t.strip() for t in values.split(',') if t.strip()]
            terms=[const.get(t,t) for t in terms]
            if terms and all(re.fullmatch(r'(?:\d+|0[xX][a-fA-F0-9]+)',t) for t in terms):
                arrays[var]=[str(int(t,16) if t.lower().startswith('0x') else int(t)) for t in terms]
        origins=[]
        calls=[]
        for label,literal in re.findall(r'add(StartNpc|TalkId|KillId)\(([^();]*)\);',declarations):
            ids=[]
            for term in map(str.strip,literal.split(',')):
                ids.extend(arrays.get(term,[const.get(term,term)]))
            calls.append((label, ids))
        if 'extends SagasSuperClass' in declarations:
            # SagasSuperClass.registerNPCs records the first NPC as starter, all NPCs as
            # talk targets, and all listed monsters as kill targets.
            saga_npcs=arrays.get('_npc',[])
            calls.extend([('StartNpc',saga_npcs[:1]),('TalkId',saga_npcs),('KillId',arrays.get('_mob',[]))])
            for variable,relation in [('_prevClass','Classe anterior'),('_classId','Evolução')]:
                for uid in arrays.get(variable,[]):
                    if uid in inventory['class']:
                        dest=inventory['class'][uid]
                        ref(q,'class',uid,relation+' · '+dest['name'])
                        ref(dest,'quest',q['id'],'Missão de classe · '+name)
        for label, ids in calls:
            for uid in dict.fromkeys(ids):
                if uid in inventory['npc']:
                    tipo={'StartNpc':'Início','TalkId':'Conversa','KillId':'Alvo'}[label]
                    ref(q,'npc',uid,tipo+' · '+inventory['npc'][uid]['name'])
                    if label=='StartNpc':
                        origins.append(inventory['npc'][uid]['name'])
                        ref(inventory['npc'][uid],'quest',q['id'],'Missão · '+name)
                else:unresolved+=1
        if origins:q['facts']={'Começa com':', '.join(dict.fromkeys(origins))}
    records=[record for group in inventory.values() for record in group.values()]
    output.mkdir(exist_ok=True,parents=True)
    counts={kind:len(group) for kind,group in inventory.items()}
    meta=dict(fonte=BASE,revisao=REV,registros=counts,relacoes_drop_spoil=len(loot),spawns=len(spawns),
              npcs_com_coordenadas=len(positions),receitas=len(recipes),loot_sem_ids=len(skipped),
              referencias_nao_resolvidas=dict(missing),variaveis_de_npcs_de_quests_sem_resolver=unresolved,
              observacao_regioes='Região aproximada da grade de teleporte do datapack. As coordenadas XYZ são os pontos de aparição.',
              observacao_missoes='Vínculos extraídos de declarações estáticas dos scripts. O link da fonte permite consultar etapas e condições.',
              licenca='Os cabeçalhos dos scripts da revisão indicam GNU GPL versão 3 ou posterior. Consulte ATRIBUICAO-C4.md.')
    (output/'c4.json').write_text(json_text(dict(records=records,loot=loot,sources=[{'label':'L2J Mobius C4','url':BASE}])),encoding='utf8')
    (output/'inventario-c4.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    with ZipFile(output/'tabelas-c4.zip','w',ZIP_DEFLATED) as z:
        for key,values in extras.items():z.writestr(key+'.json',json_text(values))
        z.writestr('origem.json',json_text(meta))
    print(json.dumps(meta,ensure_ascii=False))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cronica',type=Path);ap.add_argument('saida',type=Path)
    args=ap.parse_args();build(args.cronica,args.saida)

