"""Índice de fatos das fichas Classic. Retomável: requer indexar_classic.py."""
import argparse
import json
import re
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

import requests
from lxml import html

import indexar_classic as ix

SECTION_FROM_SHOW={v:k for k,v in ix.DETAIL.items()}
CACHE=ix.ROOT/"cache-fichas"
ORIGINAL_INDEX=ix.OUT/"referencias-classic.json"
DEST=ix.OUT/"fichas-classic.json"

class UnavailableDetail(ValueError):
    """A fonte declarou explicitamente que a entidade não existe."""

def temporary_failure(exc):
    if isinstance(exc,requests.HTTPError):
        return exc.response is not None and exc.response.status_code in (408,425,500,502,503,504)
    return isinstance(exc,(requests.Timeout,requests.ConnectionError,requests.exceptions.ChunkedEncodingError))

def with_retry(action,*args):
    for attempt in range(3):
        try:
            return action(*args)
        except Exception as exc:
            if not temporary_failure(exc) or attempt==2:raise
            time.sleep(2**(attempt+1))

def read_robots():
    response=requests.get(ix.BASE+"robots.txt",headers={"User-Agent":ix.UA},timeout=15)
    response.raise_for_status()
    ix.robots.parse(response.text.splitlines())

def shorttext(node,limit=130):
    value=ix.text(node)
    return value if len(value)<=limit else ""

def skill_key(uid):
    if re.fullmatch(r"[a-fA-F0-9]{12}",uid) and uid.endswith("0000"):
        return uid[:4]
    return uid

def chance_percent(value):
    percent=re.fullmatch(r"\s*([\d.,]+)\s*%\s*",value)
    if percent:
        number=percent[1]
        return float(number.replace(",",".")) if number.count(",")+number.count(".")<=1 else None
    fraction=re.fullmatch(r"(\d+)\s*/\s*([\d,]+)",value)
    if fraction and int(fraction[2].replace(",","")):
        return 100*int(fraction[1])/int(fraction[2].replace(",",""))
    return None

def recipe_trees(doc):
    trees=[]
    for script in doc.xpath('//script[contains(text(),"treeNodes")]'):
        tree=[]
        for entry in re.finditer(r'\{\s*id\s*:\s*(\d+)\s*,\s*pId\s*:\s*(\d+)\s*,\s*name\s*:\s*"((?:\\.|[^"\\])*)"',script.text or ""):
            fragment=html.fragment_fromstring(entry[3].replace(r'\"','"'),create_parent=True)
            for a in fragment.xpath('.//a[@href]'):
                item_id=ix.params(a.get("href")).get("id")
                display=ix.text(a)
                match=re.fullmatch(r"([\d,]+)\s+(.+?)(?:\s*\(Total:\s*([\d,]+)\))?",display)
                if item_id and match:
                    row={"no":int(entry[1]),"pai":int(entry[2]),"itemId":item_id,"nome":match[2],"quantidade":int(match[1].replace(",",""))}
                    if match[3]:row["total"]=int(match[3].replace(",",""))
                    tree.append(row)
        if tree:trees.append(tree)
    return trees

def parser(doc,rec):
    section=rec["secao"]
    sec_names=SECTION_FROM_SHOW
    out={k:rec[k] for k in ("servidor","secao","id","nome","url")}
    out.update(atributos={},relacoes=[],loot=[],pontos=[])
    tables=doc.xpath('//table[not(ancestor::nav) and contains(concat(" ",normalize-space(@class)," ")," uk-table ")]')
    container=doc.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," uk-container ")]')
    breadcrumb=ix.compact(doc.xpath('string((//ul[contains(@class,"uk-breadcrumb")]/li[last()])[1])'))
    missing_pattern=r"(?:(?:this|the)\s+)?(?:(?:item|npc|quest|skill)\s+)?(?:not found|does not exist|no data)(?:[.!])?"
    messages=[breadcrumb]+[ix.text(el) for el in doc.xpath('//div[contains(@class,"uk-alert-danger")]|//h1|//h2')]
    for message in messages:
        if re.fullmatch(missing_pattern,message,re.I):raise UnavailableDetail(message)
    if not container or not tables and not doc.xpath('//ul[contains(@class,"uk-switcher")]'):
        raise ValueError("Formato de ficha inesperado")
    section_heading=ix.compact(doc.xpath('string((//ul[contains(@class,"uk-breadcrumb")]/li[1])[1])')).lower()
    required={"items":"item info","skills":"skill info","quests":"quest info","npcs":"npc info"}
    if not breadcrumb or section_heading!=required[section] or breadcrumb.lower()==section_heading:
        raise ValueError("A página não apresenta a identificação da ficha solicitada")
    def tagged(a):
        q=ix.params(a.get("href",""));sec=sec_names.get(q.get("show"));item_id=q.get("id") or q.get("uid")
        if not sec or not item_id:return None
        label=shorttext(a,120)
        if not label:return None
        href=ix.canonical(a.get("href",""))
        return {"tipo":sec,"id":item_id,"nome":label,"url":ix.public_url(href,rec["servidor"])} if href else None
    for a in container[0].xpath('.//a[@href]'):
        data=tagged(a)
        if data and (data["tipo"],data["id"])!=(section,rec["id"]) and data not in out["relacoes"]: out["relacoes"].append(data)
    for span in container[0].xpath('.//*[@title and contains(@title,"Coordinates:")]'):
        txt=ix.text(html.fragment_fromstring(span.get("title"),create_parent=True))
        coord=re.search(r"Coordinates:\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)",txt)
        if not coord:continue
        p=dict(zip(("x","y","z"),map(int,coord.groups())))
        amt=re.search(r"Amount:\s*(\d+)",txt)
        if amt:p["quantidade"]=int(amt[1])
        delay=re.search(r"Respawn Time:\s*(.{1,70})",txt)
        if delay:p["reaparecimento"]=delay[1]
        if p not in out["pontos"]:out["pontos"].append(p)
    for table in tables:
        headings=[ix.text(th) for th in table.xpath("./thead/tr/th|./tr/th|./tbody/tr[1]/th")]
        title=table.xpath('preceding-sibling::*[self::span or self::h3 or self::b][1]')
        caption=shorttext(title[0],90) if title else ""
        is_recipe=section=="items" and bool(table.xpath('.//td[normalize-space(.)="Recipe breakdown"]'))
        for row in table.xpath("./tbody/tr[td]|./tr[td]"):
            cells=row.xpath("./td")
            if is_recipe and len(cells)==2:
                label=shorttext(cells[0],130)
                data=shorttext(cells[1],60)
                if label and data:out["atributos"][label]=data
            if len(cells)==1:
                value_el=cells[0].xpath('./div[contains(@class,"pull-right")]')
                if value_el:
                    field=ix.compact(" ".join(cells[0].xpath('./text()|./b/text()|./abbr/text()')))
                    value=shorttext(value_el[0])
                    if field and value and len(field)<85 and "description" not in field.lower(): out["atributos"][field]=value
                elif section=="quests" and cells[0].xpath('./img[@title]'):
                    label=shorttext(cells[0],110)
                    item_id=cells[0].xpath('./img[1]/@title')[0]
                    if label and item_id.isdecimal():out.setdefault("recompensas",[]).append({"idFonte":item_id,"nome":label})
                continue
            vals={h:shorttext(cell) for h,cell in zip(headings,cells) if h and h not in ("Description","Step description","Step name")}
            links=[r for a in row.xpath(".//a[@href]") if (r:=tagged(a))]
            if section=="quests" and 'Step name' in headings and len(cells)>=2:
                stage={"numero":shorttext(cells[0],8),"nome":shorttext(cells[1],100)}
                if links:stage["referencias"]=links
                out.setdefault("etapas",[]).append(stage)
            if caption.lower().startswith(("drop","spoil")) and 'Chance' in vals and links:
                chance=vals["Chance"]
                chance_pct=chance_percent(chance)
                if section=="npcs":
                    ent=next((i for i in links if i["tipo"]=="items"),None)
                    if ent:
                        item={"metodo":"spoil" if caption.lower().startswith("spoil") else "drop","itemId":ent["id"],"nome":ent["nome"],"quantidade":vals.get("Amount",""),"chanceTexto":chance,"chancePct":chance_pct,"regra":caption}
                        if item not in out["loot"]:out["loot"].append(item)
                elif section=="items":
                    ent=next((i for i in links if i["tipo"]=="npcs"),None)
                    if ent:
                        item={"metodo":"spoil" if caption.lower().startswith("spoil") else "drop","npcId":ent["id"],"nome":ent["nome"],"quantidade":vals.get("Amount",""),"chanceTexto":chance,"chancePct":chance_pct,"regra":caption}
                        if item not in out.setdefault("fontes",[]):out["fontes"].append(item)
            elif section=="skills":
                ident=row.xpath('./td[1]//img[@title]/@title')
                code=re.search(r"^(\d+)\s*/\s*(\d+)\s*$",ident[0]) if ident else None
                if code:
                    out.setdefault("niveis",[]).append({"skillId":int(code[1]),"nivel":int(code[2]),"campos":{k:v for k,v in vals.items() if v}})
            elif links and any(h in vals for h in ('Amount','Extra Charge','Price','Chance','Quantity','Grade','MP','Craft rate')):
                out.setdefault("tabelas",[]).append({"grupo":caption,"campos":{k:v for k,v in vals.items() if v},"referencias":links})
    if section=="items":
        trees=recipe_trees(doc)
        if trees:out["arvoresDeReceita"]=trees
    out["capturado"]=ix.now()
    return out

def cached_path(rec):
    return CACHE/rec["servidor"]/rec["secao"]/(rec["id"]+".json")

def fetch_task(rec,storage=None):
    path=cached_path(rec) if storage is None else storage/rec["servidor"]/rec["secao"]/(rec["id"]+".json")
    if path.exists(): return json.loads(path.read_text("utf-8"))
    sess_map=getattr(ix.LOCAL,"sessions",{})
    server=rec["servidor"]
    first=server not in sess_map
    if first:
        sess=requests.Session();sess.headers["User-Agent"]=ix.UA
        sess_map[server]=sess;ix.LOCAL.sessions=sess_map
    url=rec["url"] if first else ix.canonical(rec["url"])
    doc=ix.limited_get(sess_map[server],url)
    label=doc.xpath('string(//a[contains(@class,"uk-navbar-nav-subtitle")]/div)')
    if label!=ix.SERVERS[server][0]:
        sess_map.pop(server).close()
        raise RuntimeError("Servidor inesperado na resposta")
    data=parser(doc,rec)
    ix.write(path,data)
    return data

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--limite",type=int,help="limita o número de fichas/agrupamentos efetivamente processados nesta execução")
    arg.add_argument("--secoes",nargs="+",choices=list(ix.SECTIONS),default=list(ix.SECTIONS))
    arg.add_argument("--somente-cache",action="store_true",help="reconstrói o snapshot usando apenas as fichas já salvas")
    opt=arg.parse_args()
    doc=json.loads(ORIGINAL_INDEX.read_text("utf-8")); src=doc["registros"]
    if not doc['cobertura']['completo']:raise SystemExit("Aguarde a conclusão do índice antes de iniciar as fichas.")
    if not opt.somente_cache:
        with_retry(read_robots)
    def priority(r):
        if r["secao"]=="npcs":
            active=r["dados"].get("drop") or r["dados"].get("spoil")
            lvl=r["dados"].get("Lvl.",0)
            return (0 if active else 1,int(lvl) if str(lvl).isdigit() else 100,str(r["id"]),r["servidor"])
        return ({"quests":2,"items":3,"skills":4}[r["secao"]],0,str(r['id']),r['servidor'])
    records={};errors=[];lookup={(r["servidor"],r["secao"],r["id"]):r for r in src}
    source_counts=Counter((r["servidor"],r["secao"]) for r in src)
    derived=set()
    def add(data):
        k=tuple(data[n] for n in ('servidor','secao','id'))
        records[k]=data
        if k[1]!="skills":return
        for lvl in data.get("niveis",[]):
            uid=f'{lvl["skillId"]:04x}{lvl["nivel"]:04x}0000'
            derived_key=(k[0],k[1],uid)
            if derived_key!=k and derived_key in lookup and derived_key not in records:
                item=lookup[derived_key]
                records[derived_key]={key:item[key] for key in ('servidor','secao','id','nome','url')}
                records[derived_key].update(atributos=lvl['campos'],relacoes=[],loot=[],pontos=[],fichaConsultada=data['url'],capturado=data["capturado"])
                derived.add(derived_key)
    if DEST.exists():
        previous=json.loads(DEST.read_text("utf-8"))
        for record in previous["fichas"]:
            k=tuple(record[i] for i in ("servidor","secao","id"))
            if k in lookup:
                records[k]=record
                if "fichaConsultada" in record:derived.add(k)
    for path in CACHE.glob("*/*/*.json"):
        k=(path.parent.parent.name,path.parent.name,path.stem)
        if k in lookup and k not in records:add(json.loads(path.read_text("utf-8")))
    todo=deque();skills_seen=set()
    for rec in sorted(src,key=priority):
        k=(rec['servidor'],rec['secao'],rec['id'])
        if k in records or k[1] not in opt.secoes:continue
        if k[1]=="skills":
            sig=(k[0],skill_key(k[2]))
            if sig in skills_seen:continue
            skills_seen.add(sig)
        todo.append(rec)
    def save():
        counts=Counter(k[:2] for k in records)
        progress={k:{sec:{"indexados":source_counts[k,sec],"fichas_com_dados":counts[k,sec]} for sec in ix.SECTIONS} for k in ix.SERVERS}
        cov={"indexados":len(src),"fichas_com_dados":len(records),"completos_por_consulta":len(records)-len(derived),"niveis_identificados_na_mesma_ficha":len(derived),"por_servidor":progress,"faltam":len(src)-len(records),"erros":errors,
            "completo":len(src)==len(records) and not errors,"linhas_loot":sum(len(d["loot"]) for d in records.values()),"pontos":sum(len(d["pontos"]) for d in records.values())}
        cov["linhas_fontes_de_itens"]=sum(len(d.get("fontes",[])) for d in records.values())
        cov["arvores_de_receita"]=sum(len(d.get("arvoresDeReceita",[])) for d in records.values())
        cov["etapas_de_quest"]=sum(len(d.get("etapas",[])) for d in records.values())
        ix.write(DEST,{"fonte":ix.BASE,"versao":"Lineage II Classic","atualizado":ix.now(),"cobertura":cov,"fichas":list(records.values())})
        print(f"{len(records)}/{len(src)} fichas com dados; loot {cov['linhas_loot']}; pontos {cov['pontos']}; erros {len(errors)}",flush=True)
    count=0;last=0;attempted=set()
    if opt.somente_cache:
        for record in records.values():
            altered=False
            for drop in record.get("loot",[])+record.get("fontes",[]):
                updated=chance_percent(drop["chanceTexto"])
                if drop.get("chancePct")!=updated:drop["chancePct"]=updated;altered=True
            if altered and cached_path(record).exists():ix.write(cached_path(record),record)
        save()
        return
    with ThreadPoolExecutor(max_workers=ix.MAX_WORKERS) as workers:
        pending={}
        while True:
            while todo and len(pending)<ix.MAX_WORKERS and (opt.limite is None or count<opt.limite):
                rec=todo.popleft();k=tuple(rec[i] for i in ('servidor','secao','id'))
                if k in attempted or k in records:continue
                attempted.add(k);pending[workers.submit(with_retry,fetch_task,rec)]=rec;count+=1
            if not pending:
                # Se uma ficha de habilidade não exibiu todos os níveis, leia as restantes.
                if not todo and opt.limite is None:
                    for k,r in lookup.items():
                        if k[1] in opt.secoes and k not in records and k not in attempted:todo.append(r)
                    if todo:continue
                break
            completed,_=wait(pending,return_when=FIRST_COMPLETED)
            for fut in completed:
                rec=pending.pop(fut)
                try:add(fut.result())
                except Exception as exc:
                    errors.append({"servidor":rec["servidor"],"secao":rec["secao"],"id":rec["id"],"url":rec["url"],"erro":str(exc)})
                    if isinstance(exc,requests.HTTPError) and exc.response.status_code in (403,429):
                        save();raise RuntimeError("A origem solicitou uma pausa. O cache permite retomar.") from exc
            if last==0 or time.monotonic()-last>=70:
                save();last=time.monotonic()
    save()
    if errors or (opt.limite is None and any(k[1] in opt.secoes and k not in records for k in lookup)):
        raise SystemExit(2)

if __name__=="__main__":
    main()
