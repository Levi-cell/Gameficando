"""Build per-item acquisition routes from the edition-specific reconciled archives."""
import argparse
import csv
import gzip
import io
import json
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile


def read_json(archive, name):
    with archive.open(name) as file:
        return json.load(file)


def rows(archive, name):
    with archive.open(name) as stream:
        yield from csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig"))


def registry(audit, edition, kind):
    return {int(row["id"]) for row in rows(audit, f"{edition}/cadastros/{kind}.csv")}


def add_loot(audit, edition, items, npcs, routes):
    if edition == "c4":
        sources = ("c4/loot-concordante.csv", "c4/loot-requer-revisao.csv")
    else:
        sources = ("interlude/loot-por-estado.csv",)
    concordant = {
        "concorda_inclusive_grupo", "concorda_parametros_grupo_diferente",
        "relacao_documentada_parametros_ou_multiplicidade_divergem",
    }
    # Each source NPC appears once per method. Keep distinct table entries
    # underneath it, including their group, quantity and raw weight.
    known = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    unverified = defaultdict(set)
    for source in sources:
        for row in rows(audit, source):
            item = int(row["item"])
            npc = int(row.get("npc_mobius", row.get("npc")))
            if item not in items or npc not in npcs:
                continue
            status, method = row["estado"], row["metodo"]
            if edition == "c4" and status not in concordant:
                unverified[item].add((npc, method))
                continue
            entries = known[item][method][npc]
            if status == "relacao_documentada_parametros_ou_multiplicidade_divergem":
                entries.append(None)
            else:
                keys = ("grupo_mobius", "min", "max", "chance_por_milhao") if edition == "c4" else (
                    "grupo", "min_bruto", "max_bruto", "valor_bruto_por_milhao")
                entries.append([int(row[key]) for key in keys])
    for item, methods in known.items():
        for method, sources in methods.items():
            routes[item][method] = [[npc, entries] for npc, entries in sorted(sources.items())]
    for item, candidates in unverified.items():
        distinct = [(npc, method) for npc, method in sorted(candidates) if npc not in known[item][method]]
        if distinct:
            routes[item]["unverified"] = distinct
    if edition == "interlude":
        rules = read_json(audit, "interlude/loot-regras-por-excecao.json")
        for row in rules["anomalies"]:
            if row["itemId"] in items and row["npcId"] in npcs:
                routes[row["itemId"]].setdefault("lootRules", {})[row["npcId"]] = {
                    key: row[key] for key in ("ruleset", "guaranteedRolls", "chanceOfExtraRollPercent",
                                              "engineQuantityIfDropped", "chanceOfOneOrMorePercent")
                    if key in row
                }


def add_quests(audit, edition, items, quest_ids, routes):
    by_item = defaultdict(set)

    def record(quest, item, role):
        if item is not None and int(item) in items and int(quest) in quest_ids:
            by_item[int(item)].add((int(quest), role))

    if edition == "c4":
        quests = read_json(audit, "c4/quests-vinculos-por-script.json")["quests"]
        roles = {"grant_in_script": "grant", "quest_drop_attempt": "objective",
                 "grant_in_quest_exit_branch": "completion", "reward_api_call": "reward"}
        for quest, data in quests.items():
            for op in data["itemOperations"]:
                if op["role"] in roles:
                    record(quest, op.get("itemId"), roles[op["role"]])
                    for item in op.get("possibleItemIds", []):
                        record(quest, item, "conditional")
            for op in data.get("reviewOperations", []):
                if op["operation"] not in ("giveItems", "rewardItems", "dropItems", "dropItemsAlways"):
                    continue
                for item in op.get("validatedCandidateItemIds", []):
                    record(quest, item, "conditional")
    else:
        quests = read_json(audit, "interlude/quests-recompensas-e-evidencias.json")["quests"]
        for quest in quests:
            qid = quest["questId"]
            rewards = quest.get("rewardFieldsAsIndexed", {})
            if qid in quest_ids:
                for item in set(quest.get("questItems", [])) & items:
                    routes[item].setdefault("questUse", []).append(qid)
            if rewards.get("adena"):
                record(qid, 57, "reward")
            for reward in rewards.get("items", []):
                record(qid, reward["itemId"], "reward")
            for call in quest.get("grantCallSites", []):
                if call["operation"] == "giveAdena" and call.get("adena"):
                    record(qid, 57, "grant")
                elif call["operation"] in ("giveItems", "rewardItems"):
                    record(qid, call.get("itemId"), "reward" if call["operation"] == "rewardItems" else "grant")
    for item, claims in by_item.items():
        routes[item]["quest"] = sorted(claims)


def c4_commerce(site):
    with ZipFile(site / "ferramentas/comercio-c4.zip") as trades:
        owners_sql = trades.read("merchant_shopids.sql").decode("latin1")
        sales_sql = trades.read("merchant_buylists.sql").decode("latin1")
    # GM lists have 'gm' in the NPC field and are never player shops.
    owners = dict(re.findall(r"VALUES\s*\(\s*(\d+)\s*,\s*'(\d+)'\s*\)", owners_sql, re.I))
    for item, price, shop in re.findall(r"^\s*\(\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,", sales_sql, re.M):
        if shop in owners:
            yield int(item), int(owners[shop]), int(price)


def apply_shops(sales, items, npcs, routes):
    per_item = defaultdict(set)
    for item, npc, price in sales:
        if item in items and npc in npcs:
            per_item[item].add((npc, price))
    for item, offers in per_item.items():
        routes[item]["shop"] = sorted(offers)


def apply_recipe(routes, items, scroll, product, count, level, chance):
    if scroll in items and product in items:
        routes[product].setdefault("craft", []).append([scroll, count, level, chance])


def add_trade_and_crafting(site, audit, edition, items, npcs, routes):
    if edition == "c4":
        apply_shops(c4_commerce(site), items, npcs, routes)
        with ZipFile(site / "acervo/tabelas-c4.zip") as data:
            for recipe in read_json(data, "receitas.json"):
                fields = dict(recipe["children"])
                apply_recipe(routes, items, int(fields["recipe"]["id"]), int(fields["production"]["id"]),
                             int(fields["production"]["count"]), int(fields["recipe"]["level"]),
                             int(fields["successRate"]["value"]))
        return
    with ZipFile(site / "acervo/interlude-dados-complementares.zip") as data:
        sales = read_json(data, "buylists.json")
        apply_shops(((p["itemId"], shop["npcId"], p.get("price")) for shop in sales
                     for p in shop["products"]), items, npcs, routes)
        for recipe in read_json(data, "recipes.json"):
            apply_recipe(routes, items, recipe["recipeItemId"], recipe["productItemId"],
                         recipe["productCount"], recipe["level"], recipe["successRate"])


def add_exchanges(source, edition, items, npcs, routes):
    vendor_lists = {}
    for list_id, shop in source["lists"].items():
        sellers = sorted(set(shop["npcs"]) & npcs)
        if not sellers:
            continue
        for products, cost, tax_base in shop["offers"]:
            if not products or any(currency[0] not in items and not (
                    edition == "interlude" and currency[0] == 65336) for currency in cost):
                continue
            if any(i not in items for i, _ in products):
                continue
            vendor_lists[list_id] = sellers
            for item, quantity in products:
                co_products = [p for p in products if p[0] != item]
                row = [int(list_id), quantity, cost, tax_base]
                if co_products:
                    row.append(co_products)
                routes[item].setdefault("exchange", []).append(row)
    return vendor_lists


def build(site, destination):
    with gzip.open(Path(__file__).with_name("trocas-npcs.json.gz"), "rt", encoding="utf8") as file:
        trades = json.load(file)
    with ZipFile(site / "acervo/conciliacao-c4-interlude.zip") as audit:
        for edition in ("c4", "interlude"):
            items = registry(audit, edition, "item")
            npcs = registry(audit, edition, "npc")
            quests = registry(audit, edition, "quest")
            routes = defaultdict(dict)
            add_loot(audit, edition, items, npcs, routes)
            add_quests(audit, edition, items, quests, routes)
            add_trade_and_crafting(site, audit, edition, items, npcs, routes)
            vendors = add_exchanges(trades[edition], edition, items, npcs, routes)
            content = json.dumps({"routes": routes, "vendors": vendors}, separators=(",", ":"), sort_keys=True)
            target = destination / f"acquisition-{edition}.js"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f'window.AdenAcquisition.receive("{edition}",{content});\n', encoding="utf-8")
            print(edition, len(routes), "items with evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.site, args.output or args.site / "data")
