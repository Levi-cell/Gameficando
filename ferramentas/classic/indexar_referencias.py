"""Salva as fichas do L2DB Classic citadas por outras fichas fora do menu.

Uso: python indexar_referencias.py [--somente-cache | --limite N]
"""
import argparse
import json
import re
import time
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from urllib.parse import urlencode, urljoin, urlsplit

import requests

import indexar_classic as ix
import indexar_fichas as detail

DEST = ix.OUT / "referencias-adicionais-classic.json"
CACHE = ix.ROOT / "cache-referencias"


def key(record):
    return record["servidor"], record["secao"], record["id"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(server, section, identifier, name, href=None):
    if server not in ix.SERVERS or section not in ix.DETAIL or not identifier:
        return None
    raw = str(identifier)
    if href:
        candidate_url = urlsplit(urljoin(ix.BASE, href))
        if candidate_url.scheme != "https" or candidate_url.netloc != "l2db.club":
            return None
        if candidate_url.path not in ("", "/", "/index.php"):
            return None
        params = ix.params(href)
        if params.get("show") != ix.DETAIL[section]:
            return None
        if "select_server" in params and params["select_server"] != ix.SERVERS[server][1]:
            return None
        param = "uid" if "uid" in params else "id"
        if params.get(param,"").lower() != raw.lower():
            return None
    elif section == "skills" and re.fullmatch(r"[0-9a-fA-F]{12}",raw):
        param = "uid"
    else:
        param = "id"

    if section == "skills" and param == "uid":
        if not re.fullmatch(r"[0-9a-fA-F]{12}",raw):
            return None
        canonical_id = raw.lower()
    elif not re.fullmatch(r"[0-9]{1,10}",raw) or not 0 < int(raw) <= 0xffffffff:
        return None
    elif section == "skills":
        # Formato da origem: id=11272193 = 0x00ac0001; uid=00ac00010000
        # aponta para Create Item nível 1. Ambas as formas ocorrem no catálogo.
        canonical_id = f"{int(raw):08x}0000"
    elif param == "id":
        canonical_id = str(int(raw))
    else:
        return None
    url = ix.BASE+"?"+urlencode({"show":ix.DETAIL[section],param:raw})
    rec = {"servidor":server,"secao":section,"id":canonical_id,
           "nome":str(name or raw),"url":ix.public_url(url,server)}
    return rec


def links(record):
    for edge in record.get("relacoes",[]):
        yield edge["tipo"],edge["id"],edge["nome"],edge.get("url")
    for drop in record.get("loot",[]):
        yield "items",drop["itemId"],drop["nome"],None
    for source in record.get("fontes",[]):
        yield "npcs",source["npcId"],source["nome"],None
    for tree in record.get("arvoresDeReceita",[]):
        for ingredient in tree:
            yield "items",ingredient["itemId"],ingredient["nome"],None


class Catalog:
    def __init__(self,indexed):
        self.indexed = indexed
        self.discovered = {}
        self.records = {}
        self.unavailable = {}
        self.errors = {}
        self.aliases = {}
        self.todo = deque()

    def register(self, server, section, raw, name, href):
        rec = normalize(server,section,raw,name,href)
        if rec is None:
            return
        k = key(rec)
        if str(raw).lower() != rec["id"]:
            self.aliases[(server,section,str(raw))] = {
                "servidor":server,"secao":section,"alias":str(raw),"id":rec["id"],
                "url":rec["url"]}
        if k in self.indexed or k in self.discovered:
            return
        self.discovered[k]=rec
        self.todo.append(k)

    def expand(self,record):
        for section,raw,name,url in links(record):
            self.register(record["servidor"],section,raw,name,url)

    def add_record(self,record):
        k=key(record)
        if k in self.indexed or k in self.records:
            return
        self.discovered.setdefault(k,{field:record[field] for field in ("servidor","secao","id","nome","url")})
        self.records[k]=record
        self.errors.pop(k,None)
        self.unavailable.pop(k,None)
        self.expand(record)

    def docs(self, parents_complete):
        remaining=len(self.discovered)-len(self.records)-len(self.unavailable)
        coverage={"referencias_descobertas":len(self.discovered),"fichas_com_dados":len(self.records),
                  "indisponiveis":len(self.unavailable),"faltam":remaining,
                  "erros":list(self.errors.values()),"indices_concluidos":parents_complete,
                  "completo":parents_complete and remaining==0 and not self.errors}
        return {"fonte":ix.BASE,"versao":"Lineage II Classic","atualizado":ix.now(),
                "cobertura":coverage,"fichas":list(self.records.values()),
                "indisponiveis":list(self.unavailable.values()),"aliases":list(self.aliases.values()),
                "fila":[r for k,r in self.discovered.items() if k not in self.records and k not in self.unavailable]}


def resume(index, original, prev, cached=()):
    catalog=Catalog({key(r) for r in index["registros"]})
    if prev:
        for a in prev["aliases"]:
            catalog.aliases[(a["servidor"],a["secao"],a["alias"])]=a
        catalog.unavailable={key(r):r for r in prev["indisponiveis"] if key(r) not in catalog.indexed}
        for k,r in catalog.unavailable.items():
            catalog.discovered[k]={field:r[field] for field in ("servidor","secao","id","nome","url")}
        for r in prev["fila"]:
            # Um alias usa a URL decimal de origem e um ID local canônico.
            k=key(r)
            if k not in catalog.indexed and k not in catalog.discovered:
                catalog.discovered[k]=r
                catalog.todo.append(k)
        for r in prev["fichas"]:
            catalog.add_record(r)
        catalog.errors={key(r):r for r in prev["cobertura"]["erros"] if key(r) in catalog.discovered and key(r) not in catalog.records}
    for r in original["fichas"]:
        catalog.expand(r)
    for r in cached:
        catalog.add_record(r)
    return catalog


def unavailable(exc):
    if isinstance(exc,detail.UnavailableDetail):
        return str(exc)
    if isinstance(exc,requests.HTTPError) and exc.response is not None and exc.response.status_code in (404,410):
        return f"HTTP {exc.response.status_code}"
    return None


def run(catalog,parents_complete,limit,fetch,save):
    attempted=set()
    last=time.monotonic()
    with ThreadPoolExecutor(max_workers=ix.MAX_WORKERS) as workers:
        pending={}
        while True:
            while catalog.todo and len(pending)<ix.MAX_WORKERS and (limit is None or len(attempted)<limit):
                k=catalog.todo.popleft()
                if k in attempted or k in catalog.records or k in catalog.unavailable:
                    continue
                attempted.add(k)
                pending[workers.submit(fetch,catalog.discovered[k])]=k
            if not pending:
                break
            completed,_=wait(pending,return_when=FIRST_COMPLETED)
            for future in completed:
                k=pending.pop(future)
                rec=catalog.discovered[k]
                try:
                    catalog.add_record(future.result())
                except Exception as exc:
                    missing=unavailable(exc)
                    if missing:
                        catalog.errors.pop(k,None)
                        catalog.unavailable[k]={**rec,"motivo":missing}
                    else:
                        catalog.errors[k]={**rec,"erro":str(exc)}
                        if isinstance(exc,requests.HTTPError) and exc.response is not None and exc.response.status_code in (403,429):
                            for other in pending:other.cancel()
                            save(catalog.docs(parents_complete))
                            raise
            if time.monotonic()-last>=70:
                save(catalog.docs(parents_complete))
                last=time.monotonic()
    doc=catalog.docs(parents_complete)
    save(doc)
    return doc["cobertura"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    limit=parser.add_mutually_exclusive_group()
    limit.add_argument("--limite",type=int,help="máximo de URLs diferentes consultadas neste lote")
    limit.add_argument("--somente-cache",action="store_true",help="identifica os destinos offline e reconcilia os arquivos já salvos")
    args=parser.parse_args()
    if args.limite is not None and args.limite<1:parser.error("--limite deve ser positivo")
    index=read(detail.ORIGINAL_INDEX)
    original=read(detail.DEST)
    previous=read(DEST) if DEST.exists() else {}
    checkpoint_keys={key(r) for r in previous.get("fichas",[])}
    unmerged=(read(p) for p in CACHE.glob("*/*/*.json")
              if (p.parent.parent.name,p.parent.name,p.stem) not in checkpoint_keys)
    catalog=resume(index,original,previous,unmerged)
    parents_complete=bool(index["cobertura"]["completo"] and original["cobertura"]["completo"])
    def save(doc):
        ix.write(DEST,doc)
        c=doc["cobertura"]
        print(f'{c["fichas_com_dados"]}/{c["referencias_descobertas"]} referências extras; {c["indisponiveis"]} indisponíveis; {len(c["erros"])} erros.',flush=True)
    if args.somente_cache:
        save(catalog.docs(parents_complete))
        return
    detail.with_retry(detail.read_robots)
    def fetch(rec):
        return detail.with_retry(detail.fetch_task,rec,CACHE)
    c=run(catalog,parents_complete,args.limite,fetch,save)
    if c["erros"] or (args.limite is None and not c["completo"]):
        raise SystemExit(2)


if __name__=="__main__":
    main()
