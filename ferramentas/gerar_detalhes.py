"""Gera atributos de combate, comércio e receitas a partir das tabelas de cada crônica."""
import json
import re
from pathlib import Path
from zipfile import ZipFile

SITE = Path(__file__).resolve().parents[1]
C4 = SITE / "acervo/tabelas-c4.zip"
C6 = SITE / "acervo/interlude-dados-complementares.zip"
COMERCIO_C4 = SITE / "ferramentas/comercio-c4.zip"


def ler(pacote, nome):
    with pacote.open(nome + ".json") as arquivo:
        return json.load(arquivo)


def atributos(registros, campos):
    combinacoes, indices, por_id = [], {}, {}
    for registro in registros:
        valores = tuple(registro.get(chave) for chave in campos)
        if all(v is None for v in valores):
            continue
        if valores not in indices:
            indices[valores] = len(combinacoes)
            combinacoes.append(valores)
        por_id[registro["id"]] = indices[valores]
    return {"campos": list(campos.values()), "valores": combinacoes, "porId": por_id}


def comercio_c4():
    with ZipFile(COMERCIO_C4) as pacote:
        lojas_sql = pacote.read("merchant_shopids.sql").decode("latin1")
        itens_sql = pacote.read("merchant_buylists.sql").decode("latin1")
    lojas = dict(re.findall(r"VALUES\s*\(\s*(\d+)\s*,\s*'(\d+)'\s*\)", lojas_sql, re.I))
    # Entradas de administração usam 'gm' no lugar de um NPC.
    linhas = re.findall(r"^\s*\(\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,", itens_sql, re.M)
    return sorted({(int(lojas[loja]), int(item), int(preco)) for item, preco, loja in linhas if loja in lojas})


def c4():
    with ZipFile(C4) as pacote:
        itens = []
        for r in ler(pacote, "item"):
            campos = {d["name"]: d["val"] for t, d in r["children"] if t == "set" and "name" in d and "val" in d}
            itens.append({"id": r["id"], **campos})
        npcs = ler(pacote, "npc")
        receitas = []
        for r in ler(pacote, "receitas"):
            dados = dict(r["children"])
            receita, produto = dados["recipe"], dados["production"]
            insumos = [[int(d["id"]), int(d["count"])] for t, d in r["children"] if t == "ingredient"]
            receitas.append([int(receita["id"]), int(produto["id"]), int(produto["count"]), int(receita["level"]),
                            int(dados["successRate"]["value"]), int(dados["mpCost"]["value"]), insumos])
    return {
        "atributos": {
            "item": atributos(itens, {"p_dam": "Ataque físico", "m_dam": "Ataque mágico", "atk_speed": "Velocidade de ataque",
                                     "p_def": "Defesa física", "m_def": "Defesa mágica", "critical": "Crítico",
                                     "soulshots": "Soulshots", "spiritshots": "Spiritshots", "shield_def": "Defesa com escudo",
                                     "mp_consume": "Consumo de MP", "crystal_count": "Cristais"}),
            "npc": atributos(npcs, {**{k: k.upper() for k in ("str", "int", "dex", "wit", "con", "men")},
                                    "hpreg": "Regeneração de HP", "mpreg": "Regeneração de MP",
                                    "attackrange": "Alcance de ataque", "atkspd": "Velocidade de ataque",
                                    "walkspd": "Velocidade de caminhada", "runspd": "Velocidade de corrida"}),
        },
        "comercio": comercio_c4(), "receitas": receitas,
    }


def interlude():
    with ZipFile(C6) as pacote:
        comercio = sorted({(r["npcId"], p["itemId"], p.get("price") or 0)
                           for r in ler(pacote, "buylists") for p in r["products"]})
        receitas = [[r["recipeItemId"], r["productItemId"], r["productCount"], r["level"], r["successRate"],
                     r["mpConsume"], [[i["itemId"], i["count"]] for i in r["ingredients"]]]
                    for r in ler(pacote, "recipes")]
        return {
            "atributos": {
                "item": atributos(ler(pacote, "items"), {"rCrit": "Crítico", "pAtkSpd": "Velocidade de ataque",
                                     "sDef": "Defesa com escudo", "crystalCount": "Cristais"}),
                "npc": atributos(ler(pacote, "npcs"), {**{k: k.upper() for k in ("str", "int", "dex", "wit", "con", "men")},
                                     "hpRegen": "Regeneração de HP", "mpRegen": "Regeneração de MP",
                                     "crit": "Crítico", "atkSpd": "Velocidade de ataque"}),
            },
            "comercio": comercio, "receitas": receitas,
        }


if __name__ == "__main__":
    for edicao, gerar in (("c4", c4), ("interlude", interlude)):
        dados = gerar()
        destino = SITE / "data" / f"detalhes-{edicao}.js"
        conteudo = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
        destino.write_text(f'window.AdenDetalhes.receber("{edicao}",{conteudo});\n', encoding="utf-8")
        print(edicao, len(dados["comercio"]), "ofertas,", len(dados["receitas"]), "receitas")
