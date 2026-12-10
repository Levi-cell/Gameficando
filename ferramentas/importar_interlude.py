"""Gera o catálogo estático Interlude com dados públicos de uma revisão fixa.
Uso: python importar_interlude.py --saida CAMINHO [--cache PASTA]
O arquivo de dados complementares guarda os detalhes numéricos de todos os níveis e spawns.
"""
import argparse
import json
import shutil
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZIP_DEFLATED

REV = "323a809618ff864ba604e082ba80c7a3615a9441"
BASE = "https://github.com/cuteshaun/lineage2-api"
DATA = "data/generated/interlude"
FILES = "items npcs skills classes quests questname drops spawns huntingzones regions recipes armor-sets buylists hennas multisells spellbooks".split()
TABLE = {"item":"items","npc":"npcs","skill":"skills","class":"classes","quest":"quests"}
SOURCE_NAME = "Lineage 2 API · Interlude (aCis)"
# Base por milhão de aCis. A API aplica a conversão diretamente a cada entrada.
RATE_DENOMINATOR = Decimal("10000")
GEN = {
    "weapon":"Arma","armor":"Armadura","etcitem":"Item",
    "Monster":"Monstro","RaidBoss":"Raid boss","GrandBoss":"Grande chefe","Merchant":"Mercador",
    "Folk":"NPC","Trainer":"Instrutor","Guard":"Guarda","Pet":"Mascote","Servitor":"Invocação",
    "Fighter":"Combatente","Mystic":"Místico","Priest":"Sacerdote",
    "Human":"Humano","Elf":"Elfo","DarkElf":"Elfo Negro","Dark Elf":"Elfo Negro","Orc":"Orc","Dwarf":"Anão",
}
SKILL_USE = {"OP_ACTIVE":"Ativa","OP_PASSIVE":"Passiva","OP_TOGGLE":"Ativação contínua"}
SKILL_TARGET = {
    "ONE":"Um alvo","SELF":"O próprio personagem","AURA":"Alvos ao redor","AREA":"Área",
    "PARTY":"Grupo","CLAN":"Clã","PET":"Mascote","UNDEAD":"Morto-vivo","NONE":"Sem alvo",
    "OWNER_PET":"Dono do mascote","FRONT_AREA":"Área à frente","CORPSE_MOB":"Corpo de monstro",
    "ALLY":"Aliança","AURA_UNDEAD":"Mortos-vivos ao redor","AREA_CORPSE_MOB":"Área em torno de um corpo de monstro",
    "UNLOCKABLE":"Objeto que pode ser destrancado","CORPSE_PLAYER":"Corpo de jogador",
    "ENEMY_SUMMON":"Invocação inimiga","AREA_SUMMON":"Área da invocação",
    "PARTY_MEMBER":"Membro do grupo","CORPSE":"Corpo","GROUND":"Ponto no chão",
    "CORPSE_ALLY":"Corpo de aliado","FRONT_AURA":"Alvos à frente","BEHIND_AURA":"Alvos atrás",
    "PARTY_OTHER":"Outros membros do grupo","HOLY":"Alvo sagrado","CORPSE_PET":"Corpo do mascote",
}
SKILL_TYPE = {
    "BUFF":"Bônus (buff)","PDAM":"Dano físico","MDAM":"Dano mágico","DEBUFF":"Penalidade (debuff)",
    "HEAL":"Cura","DRAIN":"Drenagem de vida","SUMMON":"Invocação","CHARGEDAM":"Ataque com cargas",
    "BLOW":"Golpe de adaga","PASSIVE":"Passiva","EXTRACTABLE_FISH":"Extração de peixe","ROOT":"Imobilização",
    "POISON":"Veneno","PARALYZE":"Paralisia","SLEEP":"Sono","BLEED":"Sangramento","STUN":"Atordoamento",
    "FEAR":"Medo","CANCEL":"Cancelamento","WEAKNESS":"Fraqueza","MANARECHARGE":"Recarga de MP",
    "MANADAM":"Dano a MP","HOT":"Cura ao longo do tempo","EXTRACTABLE":"Extração","MUTE":"Silêncio",
    "AGGREDUCE":"Redução de agressividade","AGGREMOVE":"Remoção de agressividade","CONFUSION":"Confusão",
    "DOT":"Dano ao longo do tempo","HEAL_PERCENT":"Cura percentual","COMBATPOINTHEAL":"Recuperação de CP",
    "CREATE_ITEM":"Criação de item","TELEPORT":"Teleporte","RESURRECT":"Ressurreição",
    "CHANGE_APPEARANCE":"Mudança de aparência","PUMPING":"Pesca (Pumping)","REELING":"Pesca (Reeling)",
    "REFLECT":"Reflexão","UNLOCK":"Abrir fechadura","SPOIL":"Spoil","RECALL":"Retorno",
    "HEAL_STATIC":"Cura fixa","MANAHEAL":"Recuperação de MP","ENCHANT_WEAPON":"Encantamento de arma",
    "ENCHANT_ARMOR":"Encantamento de armadura","MPHOT":"Recuperação gradual de MP","FEED_PET":"Alimentar mascote",
    "GIVE_SP":"Conceder SP","NOTDONE":"Sem implementação descrita","DUMMY":"Efeito auxiliar",
}
LABELS_ITEM = {
    "type":"Categoria", "grade":"Grau", "weight":"Peso", "price":"Preço-base em Adena", "material":"Material",
    "bodypart":"Slot", "weaponType":"Tipo de arma", "armorType":"Tipo de armadura", "etcItemType":"Subtipo",
    "isStackable":"Empilhável", "isTradable":"Negociável", "isDropable":"Pode ser largado", "isSellable":"Pode ser vendido",
    "pAtk":"Ataque físico", "mAtk":"Ataque mágico", "pDef":"Defesa física", "mDef":"Defesa mágica",
    "soulshots":"Soulshots", "spiritshots":"Spiritshots", "crystalCount":"Cristais",
}
LABELS_NPC = {
    "npcType":"Tipo", "title":"Título", "exp":"EXP", "sp":"SP", "hp":"HP", "mp":"MP",
    "pAtk":"Ataque físico", "mAtk":"Ataque mágico", "pDef":"Defesa física", "mDef":"Defesa mágica",
    "aiAggro":"Alcance de agressão", "aiClan":"Grupo social", "walkSpd":"Velocidade de caminhada", "runSpd":"Velocidade de corrida",
}
LABELS_SKILL = {
    "operateType":"Uso", "skillType":"Tipo", "target":"Alvo", "magicLevel":"Nível mágico",
    "mpConsume":"Custo de MP", "castRange":"Alcance", "hitTime":"Conjuração (ms)", "reuseDelay":"Recarga (ms)", "power":"Poder",
}
def load_files(cache):
    cache.mkdir(parents=True, exist_ok=True)
    paths={n+".json":DATA+"/"+n+".json" for n in FILES}
    paths["LICENSE"]="LICENSE"
    rows, checksums = {}, {}
    for name,path in paths.items():
        target=cache/name
        if not target.is_file():
            req=Request("https://raw.githubusercontent.com/cuteshaun/lineage2-api/"+REV+"/"+path,
                        headers={"User-Agent":"BibliotecaDeAden/1.0"})
            with urlopen(req,timeout=60) as res: raw=res.read()
            if name.endswith(".json"): json.loads(raw)
            part=target.with_suffix(".part")
            part.write_bytes(raw);part.replace(target)
        raw=target.read_bytes()
        checksums[name]=sha256(raw).hexdigest()
        if name.endswith(".json"): rows[name[:-5]]=json.loads(raw)
    return rows, checksums

def display(value):
    if isinstance(value,bool):return "Sim" if value else "Não"
    if isinstance(value,str):return GEN.get(value,value)
    return value

def facts(row,labels):
    return {label:display(row[key]) for key,label in labels.items() if row.get(key) is not None and row[key]!=""}

def compact_json(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def catalog(data,out,cache,checksums):
    records,loot,unresolved=[],[],Counter()
    names={kind:{v["id"]:v.get("name") or "#"+str(v["id"]) for v in data[t]} for kind,t in TABLE.items()}
    def canonical_ref(kind,ident,prefix=None):
        if ident is None:return None
        if ident not in names[kind]:
            unresolved[kind]+=1
            return None
        name=names[kind][ident]
        return {"kind":kind,"id":str(ident),"label":(prefix+" · " if prefix else "")+name}
    def rec(kind,ident,name,detail,*,level=None,region=None,summary="",links=(),source_table=None,coords=None):
        unique=[];seen=set()
        for ln in links:
            if ln and (ln["kind"],ln["id"],ln["label"]) not in seen:
                unique.append(ln);seen.add((ln["kind"],ln["id"],ln["label"]))
        table=source_table or TABLE[kind]
        records.append({"id":str(ident),"version":"interlude","kind":kind,"name":str(name or "#"+str(ident)),
                        "level":level,"region":region,"summary":summary,
                        "source":BASE+"/blob/"+REV+"/"+DATA+"/"+table+".json","facts":detail,"links":unique})
        if coords is not None:
            records[-1]["coords"]=coords

    # Centros de zonas não são polígonos. O ponto divulgado é sempre um spawn que existe na fonte.
    zones=sorted(data["huntingzones"],key=lambda zone:zone["id"])
    zone_name={z["id"]:" ".join(z["name"].split()) for z in zones}
    by_npc=defaultdict(list); locations=defaultdict(Counter)
    for s in data["spawns"]:
        by_npc[s["npcId"]].append(s)
        distances=(((s["x"]-z["x"])**2+(s["y"]-z["y"])**2,z["id"]) for z in zones)
        nearest_distance, zid=min(distances)
        if nearest_distance<=10000**2:locations[s["npcId"]][zid]+=1
    def place(nid):
        if nid==29001 and by_npc[nid] and 34 in zone_name:return zone_name[34]
        if locations.get(nid):
            zid=min(locations[nid],key=lambda z:(-locations[nid][z],z))
            return zone_name[zid]
        return None

    recipes=defaultdict(list)
    for recipe in data["recipes"]:recipes[recipe["productItemId"]].append(recipe)
    books=defaultdict(list)
    for r in data["spellbooks"]:books[r["itemId"]].append(r["skillId"])
    for i in data["items"]:
        f=facts(i,LABELS_ITEM)
        links=[canonical_ref("skill",sid,"Habilidade") for sid in books[i["id"]]]
        for recipe in recipes[i["id"]]:
            links.append(canonical_ref("item",recipe["recipeItemId"],"Receita"))
            for mat in recipe["ingredients"]:
                links.append(canonical_ref("item",mat["itemId"],"Ingrediente ×"+str(mat["count"])))
        rec("item",i["id"],i["name"],f,links=links)

    for n in data["npcs"]:
        nid=n["id"];spawns=by_npc.get(nid,[])
        f=facts(n,LABELS_NPC)
        if spawns:
            s=spawns[0]
            f["Pontos de aparecimento"]=len(spawns)
            f["Exemplo de coordenadas (X, Y, Z)"]=", ".join(str(s[k]) for k in ("x","y","z"))
        location=place(nid)
        if location:
            f["Localização por proximidade"]=location
        links=[canonical_ref("skill",s["id"],"Habilidade") for s in n.get("skills",[])]
        points=list(dict.fromkeys((s["x"],s["y"],s["z"]) for s in spawns))
        rec("npc",nid,n["name"],f,level=n.get("level"),region=location,links=links,coords=points)
    ranks=defaultdict(list)
    for s in data["skills"]:ranks[s["id"]].append(s)
    learn=defaultdict(list)
    for c in data["classes"]:
        skill_ids=defaultdict(list)
        for trained in c["skills"]:skill_ids[trained["skillId"]].append(trained["minPlayerLevel"])
        for sid,levels in skill_ids.items():learn[sid].append((c["id"],min(levels)))
    for sid,levels in ranks.items():
        levels.sort(key=lambda s:s["level"])
        base=levels[0];f={"Níveis catalogados":len(levels),"Nível da ficha":base["level"]}
        f.update(facts(base,LABELS_SKILL))
        if base.get("operateType") in SKILL_USE:f["Uso"]=SKILL_USE[base["operateType"]]
        if base.get("target"):
            key=base["target"].removeprefix("TARGET_")
            f["Alvo"]=SKILL_TARGET.get(key,key.replace("_"," ").capitalize())
        if base.get("skillType"):
            key=base["skillType"]
            f["Tipo"]=SKILL_TYPE.get(key,key.replace("_"," ").capitalize())
        if len(levels)>1:
            f["Maior nível catalogado"]=levels[-1]["level"]
        links=[canonical_ref("class",cid,"Aprende no nível "+str(lev)) for cid,lev in learn[sid]]
        rec("skill",sid,base["name"],f,links=links)
    for c in data["classes"]:
        f=facts(c,{"race":"Raça","type":"Perfil","professionLevel":"Etapa da profissão"})
        by_skill=defaultdict(list)
        for sk in c["skills"]:by_skill[sk["skillId"]].append(sk["minPlayerLevel"])
        f["Habilidades distintas"]=len(by_skill)
        links=[canonical_ref("class",c.get("parentClassId"),"Classe anterior")]
        links.extend(canonical_ref("class",other["id"],"Evolui para") for other in data["classes"] if other["parentClassId"]==c["id"])
        links.extend(canonical_ref("skill",sid,"Nível "+str(min(levels))) for sid,levels in sorted(by_skill.items(),key=lambda e:(min(e[1]),e[0])))
        rec("class",c["id"],c["name"],f,links=links)

    for q in data["quests"]:
        f=facts(q,{"levelMin":"Nível mínimo","repeatable":"Repetível"})
        if q.get("raceRestrictions"):f["Raças"]=", ".join(map(str,q["raceRestrictions"]))
        for key,label in (("adena","Adena"),("exp","EXP"),("sp","SP")):
            if q.get("rewards",{}).get(key) is not None:f["Recompensa · "+label]=str(q["rewards"][key])
        links=[]
        for key,label in (("startNpcIds","Início"),("talkNpcIds","Conversar"),("killNpcIds","Caçar")):
            links.extend(canonical_ref("npc",nid,label) for nid in q[key])
        links.extend(canonical_ref("item",iid,"Item de missão") for iid in q["questItemIds"])
        links.extend(canonical_ref("class",cid,"Classe") for cid in q["classRestrictions"])
        for reward in q["rewards"]["items"]:
            links.append(canonical_ref("item",reward["itemId"],"Recompensa ×"+str(reward["count"])))
        if str(q["id"]) in data["questname"]:f["Etapas catalogadas"]=len(data["questname"][str(q["id"])]["steps"])
        loc=next((pl for nid in q["startNpcIds"] if (pl:=place(nid))),None)
        rec("quest",q["id"],q["name"],f,level=q["levelMin"],region=loc,links=links)
    for key,q in data["questname"].items():
        if int(key) not in names["quest"]:
            rec("quest",key,"Missão #"+key,{"Etapas catalogadas":len(q.get("steps",[]))},
                summary="Registro parcial do cliente. Título e requisitos não constam na tabela de missões do servidor.",source_table="questname")
    unusual=0
    for group in data["drops"]:
        nid=group["npcId"]
        if nid not in names["npc"]:raise ValueError(("NPC sem ficha",nid))
        for cat in group["categories"]:
            for d in cat["drops"]:
                iid=d["itemId"]
                if iid not in names["item"]:raise ValueError(("Item sem ficha",iid))
                lo,hi=d["min"],d["max"]
                qty=str(lo) if lo==hi else str(lo)+"–"+str(hi)
                raw=d["chance"]
                valid=raw is not None and 0<=raw<=1000000
                if not valid:unusual+=1
                percent=format((Decimal(raw)/RATE_DENOMINATOR).normalize(),"f").replace(".",",")+"%" if valid else "Não informada"
                loot.append({"version":"interlude","npc":str(nid),"item":str(iid),"method":"spoil" if cat["categoryId"]==-1 else "drop","chance":percent,"quantity":qty})

    source={"name":SOURCE_NAME,"url":BASE+"/tree/"+REV,
            "note":"Base comunitária aCis Interlude. Coordenadas vêm dos spawns; nomes de zonas são aproximações por proximidade. Chances por entrada na referência x1."}
    result={"records":records,"loot":loot,"sources":[source]}
    expected={(kind,str(ident)) for kind,entries in names.items() for ident in entries}
    found={(row["kind"],row["id"]) for row in records}
    assert expected.issubset(found) and len(found)==len(records)
    assert all((r["kind"],r["id"]) in found for row in records for r in row["links"])
    assert any(d["item"]=="1880" and d["npc"]=="20499" and d["method"]=="spoil" and d["chance"]=="6,8521%" for d in loot)
    (out/"interlude.json").write_text(compact_json(result),encoding="utf-8")
    counts={"registros":dict(Counter(v["kind"] for v in records)), "niveis_habilidades":len(data["skills"]),
            "missoes_servidor":len(data["quests"]), "missoes_parciais_cliente":sum(int(k) not in names["quest"] for k in data["questname"]),
            "npc_com_lista_de_drop":len(data["drops"]),"relacoes":dict(Counter(r["method"] for r in loot)),"spawns":len(data["spawns"]),
            "zonas":len(zones),"taxas_fora_da_escala_na_fonte":unusual,"referencias_externas_sem_ficha_omitidas_da_navegacao":dict(unresolved)}
    manifest={"fonte":source,"revisao":REV,"sha256_dos_arquivos_de_origem":checksums,"contagem":counts,
              "taxas":"Cada entrada da fonte já está na escala de um milhão. Percentual = valor bruto / 10.000. Categoria -1 é spoil. Não se multiplica por chance de grupo. Entradas acima da escala foram preservadas no arquivo de dados, sem apresentar probabilidade impossível na interface.",
              "zonas":"Zona mais frequente entre as âncoras a até 10.000 unidades de um spawn; empate pelo menor ID. O caso Queen Ant segue o ajuste documentado da fonte. Coordenadas completas no arquivo.",
              "conteudo":"Arquivo ZIP contém as tabelas factuais locais, inclusive atributos, missões, níveis de habilidades, spawns e progressão de classes. Descrições narrativas do cliente foram omitidas. A licença e o aviso de origem acompanham os dados."}
    (out/"cobertura-interlude.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    shutil.copyfile(cache/"LICENSE",out/"LICENCA-lineage2-api.txt")
    # Preserve source structure and the complete factual records for offline lookups.
    with ZipFile(out/"interlude-dados-complementares.zip","w",compression=ZIP_DEFLATED,compresslevel=6) as archive:
        archive.write(out/"LICENCA-lineage2-api.txt","LICENSE.txt")
        archive.write(out/"cobertura-interlude.json","manifesto.json")
        for key,obj in data.items():
            if key=="skills":
                obj=[{k:v for k,v in s.items() if k!="description"} for s in obj]
            elif key=="questname":
                obj={k:{"id":v["id"],"steps":[{a:b for a,b in s.items() if a!="description"} for s in v["steps"]]} for k,v in obj.items()}
            archive.writestr(key+".json",compact_json(obj))
    print(json.dumps(counts,ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--cache",type=Path,default=Path(tempfile.gettempdir())/("prelude-interlude-"+REV[:12]))
    args=parser.parse_args()
    args.saida.mkdir(parents=True,exist_ok=True)
    data,checksums=load_files(args.cache)
    catalog(data,args.saida,args.cache,checksums)
if __name__=="__main__": main()

