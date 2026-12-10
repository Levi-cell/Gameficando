"""Gera um índice de referências às listas públicas do L2DB Classic.

Uso: python indexar_classic.py (requests e lxml). O cache guarda os fatos de
cada página, permitindo retomar a operação e verificar revisões da fonte.
"""
import hashlib
import json
import os
import re
import threading
import time
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from lxml import html

BASE = "https://l2db.club/"
UA = "BibliotecaDeAdenReferenceIndex/1.0 (public navigation hyperlinks)"
ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache-indice"
OUT = ROOT / "dados"
SERVERS = {"talking-island": ("Talking Island", "0"), "dion": ("Dion", "1")}
SECTIONS = {"items": "Items", "npcs": "NPC and Monsters", "skills": "Skills", "quests": "Quests"}
INDEX_SECTIONS = {"items":"items","recipes":"items","sets":"items","npcs":"npcs","bosses":"npcs","skills":"skills","quests":"quests"}
DETAIL = {"items":"item_info","npcs":"npc_info","skills":"skill_info","quests":"quest_info"}
MAX_WORKERS = 4
LOCAL = threading.local()
PACE = threading.Lock()
next_request = 0
robots = RobotFileParser()

def compact(x):
    return " ".join(x.split())

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    for attempt in range(6):
        try:
            os.replace(draft,path)
            return
        except PermissionError:
            if attempt==5:raise
            time.sleep(0.05*2**attempt)

def params(url):
    return dict(parse_qsl(urlsplit(url).query))

def canonical(url):
    dest = urlsplit(urljoin(BASE,url))
    if dest.netloc != "l2db.club" or dest.scheme!="https" or dest.path not in ("", "/", "/index.php"):
        return None
    q=params(url)
    q.pop("select_server",None)
    if q.get("page")=="0": q.pop("page")
    return BASE + "?" + urlencode(sorted(q.items()))

def public_url(url,server):
    q=params(url)
    return BASE+"?"+urlencode({**q,"select_server":SERVERS[server][1]})

def document(payload):
    return html.fromstring(payload, parser=html.HTMLParser(encoding="utf-8",remove_comments=True))

def text(node):
    return compact(" ".join(node.itertext()))

def menu(doc):
    groups={}
    for a in doc.xpath("//nav//a[@href]"):
        href=a.get("href")
        if "select_server" in params(href): continue
        sec=INDEX_SECTIONS.get(params(href).get("show"))
        if sec:
            ancestors=[a0 for a0 in a.xpath("ancestor::li/a[1]") if a0 is not a]
            path=[text(a0) for a0 in ancestors if a0.get("href")=="#" and text(a0) and text(a0)!=SECTIONS[sec]]
            label=" / ".join(dict.fromkeys(path+[text(a)]))
            groups[canonical(href)]={"secao":sec,"nome":label}
    return groups

def parse_page(doc,url,sec,group):
    idx=params(url)
    records=[]
    outgoing={}
    sets=[]
    if idx.get("show")=="sets":
        armor_types=doc.xpath("//ul[contains(@data-uk-tab,'#types')]/li/a")
        for pos,tab in enumerate(doc.xpath('//ul[@id="types"]/li')):
            armor=text(armor_types[pos]) if pos<len(armor_types) else ""
            for row in tab.xpath('./table/tbody/tr|./table/tr'):
                parts=[];slot="principal"
                for elem in row.xpath('./td[2]/b|./td[2]/a[@href]'):
                    if elem.tag=="b":
                        slot="adicional" if "Additional" in text(elem) else "principal"
                        continue
                    href=canonical(elem.get("href"))
                    item_id=params(href).get("id") if href else None
                    if item_id:
                        parts.append({"id":item_id,"nome":text(elem),"tipo":slot})
                        records.append({"id":item_id,"nome":text(elem),"url":href,"dados":{}})
                if parts:
                    bonuses=[]
                    category=""
                    for cell in row.xpath("./td[3]"):
                        line=[]
                        def finish_line():
                            value=compact(" ".join(line))
                            if value and category:
                                bonuses.append({"condicao":category,"efeito":value})
                            line.clear()
                        for el in cell:
                            if el.tag=="br":
                                finish_line()
                            elif el.tag=="b" and "uk-text-primary" in el.get("class",""):
                                finish_line()
                                category=text(el).rstrip(":")
                            else:
                                line.append(text(el))
                            if el.tail:line.append(el.tail)
                        finish_line()
                    sets.append({"grade":idx["grade"],"tipo_armadura":armor,"componentes":parts,"bonus":bonuses})
    if idx.get("show")=="bosses":
        for a in doc.xpath('//a[not(ancestor::nav) and contains(@href,"show=npc_info")][div[@title]]'):
            tip=html.fragment_fromstring(a.xpath("./div/@title")[0],create_parent=True)
            nome=compact(tip.xpath("string(.//b)"))
            esc=text(tip)
            coord=re.search(r"Coordinates:\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)",esc)
            respawn=re.search(r"Respawn Time:\s*(.*)",esc)
            facts={}
            if coord: facts["Coordenadas do chefe"]=", ".join(coord.groups())
            if respawn: facts["Tempo de reaparição"]=respawn[1]
            href=canonical(a.get("href"))
            if nome and href: records.append({"id":params(href)["id"],"nome":nome,"url":href,"dados":facts})
    for a in doc.xpath('//ul[contains(concat(" ",normalize-space(@class)," ")," uk-pagination ")]//a[@href]'):
        href=canonical(a.get("href"))
        if href and params(href).get("show")==idx.get("show"):
            outgoing[href]=group
    if sec=="skills" and "class" not in idx:
        for a in doc.xpath('//a[not(ancestor::nav) and contains(@href,"class=")]'):
            href=canonical(a.get("href"))
            if href and params(href).get("show")=="skills" and "class" in params(href):
                outgoing[href]=group+" / "+text(a)
    for table in doc.xpath('//table[not(ancestor::nav) and contains(concat(" ",normalize-space(@class)," ")," uk-table ")]'):
        heads=[text(th) for th in table.xpath("./thead/tr/th|./tr/th|./tbody/tr[1]/th")]
        if not heads: continue
        for row in table.xpath("./tbody/tr[td]|./tr[td]"):
            cells=row.xpath("./td")
            anchors=[a for a in row.xpath(".//a[@href]") if text(a) and params(a.get("href")).get("show")==DETAIL[sec]]
            if not anchors: continue
            main=anchors[0]; q=params(main.get("href")); key=q.get("id") or q.get("uid")
            if not key: continue
            facts={}
            for head,cell in zip(heads,cells):
                if not head or head in ("Name","Skill name"): continue
                value=text(cell)
                if value and len(value)<=120: facts[head]=value
            if sec=="npcs":
                indicators=[im.get("title","") for im in row.xpath("./td[last()]//img[@title]")]
                for label,mark in (("drop","Can Drop"),("spoil","Can Spoil")):
                    if any(label in title.lower() for title in indicators):
                        facts[label]=mark in indicators
            records.append({"id":key,"nome":text(main),"url":canonical(main.get("href")),"dados":facts})
    page_count = [int(params(link).get("page","0"))+1 for link in outgoing if "page" in params(link)]
    return {"url":url,"secao":sec,"grupo":group,"paginas_indicadas":max(page_count,default=1),"seguinte":outgoing,"registros":records,"conjuntos":sets,"formato":2}

def limited_get(session,url):
    global next_request
    if not robots.can_fetch(UA,url): raise ValueError("Bloqueado por robots.txt")
    with PACE:
        delay=next_request-time.monotonic()
        if delay>0: time.sleep(delay)
        next_request=time.monotonic()+0.32
    response=session.get(url,timeout=(6,20),allow_redirects=False)
    if response.status_code in (301,302,303,307,308):
        dest=urljoin(url,response.headers["Location"])
        if canonical(dest) is None: raise ValueError("Redirecionamento externo")
        response=session.get(dest,timeout=(6,20),allow_redirects=False)
    response.raise_for_status()
    return document(response.content)

def get_page(server,url,sec,group):
    cache=CACHE/server/(hashlib.sha256(url.encode()).hexdigest()+".json")
    if cache.exists():
        stored=json.loads(cache.read_text("utf-8"))
        if params(url).get("show")!="sets" or stored.get("formato",0)>=2:
            return stored
    sessions=getattr(LOCAL,"sessions",{})
    if server not in sessions:
        sess=requests.Session()
        sess.headers.update({"User-Agent":UA})
        doc=limited_get(sess,public_url(url,server))
        sessions[server]=sess
        LOCAL.sessions=sessions
    else:
        doc=limited_get(sessions[server],url)
    label=doc.xpath('string(//a[contains(@class,"uk-navbar-nav-subtitle")]/div)')
    if label!=SERVERS[server][0]:
        sessions.pop(server).close()
        raise ValueError(f"Rótulo de servidor inesperado: {label!r}")
    result=parse_page(doc,url,sec,group)
    result["coletado"]=now()
    write(cache,result)
    return result

def main():
    session=requests.Session();session.headers.update({"User-Agent":UA})
    response=session.get(BASE+"robots.txt",timeout=15);response.raise_for_status()
    robots.parse(response.text.splitlines())
    if not robots.can_fetch(UA,BASE): raise RuntimeError("Consulta vedada pela fonte")
    seed=limited_get(session,BASE)
    groups=menu(seed)
    if set(x["secao"] for x in groups.values()) != set(SECTIONS): raise ValueError("Menu inesperado")
    seen=set()
    queue=deque()
    def add(server,url,sec,group):
        if (server,url) not in seen:
            seen.add((server,url));queue.append((server,url,sec,group))
    # Roda as quatro seções e ambos os servidores desde o início.
    queues=[deque((u,g) for u,g in groups.items() if g["secao"]==sec) for sec in SECTIONS]
    while any(queues):
        for section_queue in queues:
            if not section_queue: continue
            u,g=section_queue.popleft()
            for server in SERVERS: add(server,u,g["secao"],g["nome"])
    done=Counter();errors=[]; records={};indices={};sets=[]
    play_urls=seed.xpath('//nav//a[normalize-space(.)="Play Free"]/@href')
    def save():
        count=Counter((v["servidor"],v["secao"]) for v in records.values())
        each={k:{s:{"paginas_lidas":done[k,s],"registros":count[k,s]} for s in SECTIONS} for k in SERVERS}
        result={"fonte":BASE,"versao":"Lineage II Classic","atualizado":now(),"servidores":[{"id":k,"nome":v[0]} for k,v in SERVERS.items()],"secoes":SECTIONS,
                "menu":[{"url":u,**g} for u,g in groups.items()],"play_free":play_urls,"conjuntos":sets,"registros":sorted(records.values(),key=lambda x:(x["servidor"],x["secao"],x["nome"].casefold(),x["id"])),
                "cobertura":{"por_servidor":each,"paginas_descobertas":len(seen),"paginas_lidas":sum(done.values()),"erros":errors,
                "indices":list(indices.values()),"completo":len(seen)==sum(done.values()) and not errors,
                "escopo":"Índice das listagens públicas navegáveis. Dados detalhados de drop, spoil, coordenadas, receitas, etapas de missões e textos de habilidades estão nas fichas externas. Gráficos e descrições integrais não são espelhados."}}
        write(OUT/"referencias-classic.json",result)
        print(f"{sum(done.values())}/{len(seen)} páginas, {len(records)} referências, {len(errors)} erros",flush=True)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        running={}
        while running or queue:
            while len(running)<MAX_WORKERS and queue:
                task=queue.popleft();running[pool.submit(get_page,*task)]=task
            finished,_=wait(running,return_when=FIRST_COMPLETED)
            for job in finished:
                server,url,sec,group=running.pop(job)
                try:
                    page=job.result()
                except Exception as exc:
                    errors.append({"servidor":server,"url":url,"erro":str(exc)})
                    if isinstance(exc,requests.HTTPError) and exc.response.status_code in (403,429):
                        save();raise RuntimeError("Pausa solicitada pela fonte. Reexecute depois.") from exc
                    continue
                done[server,sec]+=1
                base_q=params(url);base_q.pop("page",None);ix=BASE+"?"+urlencode(sorted(base_q.items()))
                ind=indices.setdefault((server,ix),{"servidor":server,"secao":sec,"grupo":group,"url":public_url(ix,server),"paginas_indicadas":1,"paginas_lidas":0})
                ind["paginas_indicadas"]=max(ind["paginas_indicadas"],page["paginas_indicadas"]);ind["paginas_lidas"]+=1
                for rec in page["registros"]:
                    key=(server,sec,rec["id"])
                    if key not in records:
                        records[key]={"servidor":server,"secao":sec,**rec,"dados":dict(rec["dados"]),"url":public_url(rec["url"],server),"grupos":[]}
                    else:
                        for field,value in rec["dados"].items():
                            original=records[key]["dados"].setdefault(field,value)
                            if original!=value:
                                variants=records[key].setdefault("variantes",[])
                                note={"grupo":group,"campo":field,"valor":value}
                                if note not in variants: variants.append(note)
                    if group not in records[key]["grupos"]: records[key]["grupos"].append(group)
                for entry in page.get("conjuntos",[]):
                    sets.append({"servidor":server,"url":public_url(url,server),**entry})
                for href,nxt in page["seguinte"].items(): add(server,href,sec,nxt)
            if sum(done.values())//45 > getattr(main,"snapshot",-1):
                main.snapshot=sum(done.values())//45
                save()
    save()
if __name__=="__main__":
    main()
