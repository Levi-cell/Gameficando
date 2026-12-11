"""Build race and profession rules for C6 from the Interlude server scripts.

Usage: python ferramentas/quest_eligibility_interlude.py <acis382.zip>
Archive: https://github.com/Neco-spain/acis_382-Public/archive/452cd109c3bce48416f74bba4daa8c3cf5dfc0a0.zip
The 13 quests found only in the bundled game client's questname file were
cross-checked in this separate Interlude server, including CategoryData.xml:
https://github.com/dOmi666/L2J_Mobius_CT_0_Interlude/tree/935e7e550969bee146be63e9bc598797e2d8d57a/dist/game/data
Only the game facts derived from those scripts are shipped in the catalog.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RACES = ("human", "elf", "dark-elf", "orc", "dwarf")
RACE_EXCLUSION_QUESTS = {162, 163, 164}
SUBCLASS_QUESTS = {241, 242, 246, 247}
# Audited on the pinned Mobius CT0 scripts, including clan leader and siege
# conditions: these do not restrict character race or profession. Q635 is
# automatically granted to the party inside DimensionalRift.java.
CLIENT_UNRESTRICTED = {25, 120, 334, 335, 336, 386, 501, 503, 504, 505, 635, 655}
# Q00343 checks WIZARD_GROUP at Magic Trader Cema. Exact IDs from CategoryData.xml.
WIZARD_GROUP = (10, 11, 12, 13, 14, 25, 26, 27, 28, 38, 39, 40, 41,
                49, 50, 51, 52, 94, 95, 96, 103, 104, 110, 111, 115, 116)
RACE_GATED = {
    2, 3, 4, 6, 7, 8, 9, 10, 45, 46, 47, 48, 49, 101, 102, 103, 104, 105, 106, 107,
    108, 116, 159, 160, 161, 162, 163, 164, 165, 166, 168, 169, 170, 260, 263, 265,
    266, 267, 271, 272, 273, 274, 275, 276, 292, 293, 294, 316, 320,
}


def ints(java):
    return {name: int(value) for name, value in re.findall(r"\bint\s+(\w+)\s*=\s*(\d+);", java)}


def mark_targets(java, classes, required_marks):
    constants = ints(java)
    marks = defaultdict(set)
    for raw in re.findall(r'Classes\.put\("\w+",\s*new int\[\]\s*\{([^}]+)\}', java):
        values = [v.strip() for v in raw.split(",")]
        dest, source = map(int, values[:2])
        assert classes[dest]["parentClassId"] == source, (source, dest)
        for mark in values[7 : 7 + required_marks]:
            marks[constants[mark]].add(dest)
    assert len(marks) == (18 if required_marks == 1 else 23)
    return marks


def transfer_rules(destinations, classes):
    sources = {classes[dest]["parentClassId"] for dest in destinations}
    return {"classes": [str(i) for i in sorted(sources)],
            "targets": [str(i) for i in sorted(destinations)]}


def starting_classes(qid, java, symbols, classes):
    if qid >= 401:
        name = re.search(r"if \(player.getClassId\(\) != ClassId\.(\w+)", java)[1]
        return {symbols[name]}
    created = java.split("case STATE_CREATED:", 1)[1].split("break;", 1)[0]
    if 217 <= qid <= 221:
        assert "player.getClassId().level() != 1" in created
        race = re.search(r"player.getRace\(\) != ClassRace\.(\w+)", created)[1].replace("_", " ").lower()
        return {i for i, c in classes.items() if c["professionLevel"] == 1 and
                c["race"].replace("_", " ").lower() == race}
    if qid == 222:
        return {int(i, 16) for i in re.findall(r"classId != (0x[0-9a-fA-F]+)", created)}
    # Only the eligibility condition counts. Later dialogue variants may mention
    # just one of the professions that passed the gate.
    gate = next(line for line in created.splitlines() if "if (" in line and "ClassId." in line)
    return {symbols[k] for k in re.findall(r"ClassId\.(\w+)", gate)}


def rules(quest, java, classes, transfers, symbols, subclasses):
    qid = quest["id"]
    if 70 <= qid <= 100:
        assert "extends SagasSuperClass" in java
        current, target = [int(re.search(r"\b" + var + r"\s*=\s*(0x[\da-fA-F]+|\d+);", java)[1], 0)
                           for var in ("prevclass", "classid")]
        assert current == classes[target]["parentClassId"]
        return transfer_rules([target], classes)

    assert "extends Quest" in java, qid
    if 401 <= qid <= 418 or 211 <= qid <= 233:
        # The Village Master checks each mark when granting a specific class.
        # Reading the rewarded mark avoids mistaking an already-promoted player's
        # rejection dialogue for a valid starting class.
        marks = transfers[0] if qid >= 401 else transfers[1]
        constants = ints(java)
        rewards = re.findall(r"(?:giveItems|rewardItems)\(\s*(\w+)", java)
        rewarded = {constants.get(name) for name in rewards} & marks.keys()
        assert len(rewarded) == 1, (qid, rewarded)
        rule = transfer_rules(marks[rewarded.pop()], classes)
        starts = starting_classes(qid, java, symbols, classes)
        assert starts == set(map(int, rule["classes"])), (qid, starts, rule)
        return rule

    found = {name.lower().replace("_", "-") for name in
             re.findall(r"player\.getRace\(\)\s*(?:!=|==)\s*ClassRace\.(\w+)", java)}
    if qid in RACE_GATED:
        assert found and found <= set(RACES), (qid, found)
        if qid in RACE_EXCLUSION_QUESTS:
            assert found == {"dark-elf"}
            found = set(RACES) - found
        return {"races": [race for race in RACES if race in found]}
    if qid in SUBCLASS_QUESTS:
        assert "isSubClassActive()" in java
        return {"subclassOnly": True, "classes": subclasses}
    assert not found and "getClassId()" not in java and "isSubClassActive()" not in java, qid
    # In these scripts mage class affects rewards and race selects quest dialogue.
    assert "isMageClass()" not in java or qid in (257, 333), qid
    assert "getRace()" not in java or qid == 419, qid
    return {"open": True}


def build(source_zip):
    with ZipFile(ROOT / "acervo/interlude-dados-complementares.zip") as catalog:
        quests = json.loads(catalog.read("quests.json"))
        client_ids = {int(i) for i in json.loads(catalog.read("questname.json"))}
        classes = {c["id"]: c for c in json.loads(catalog.read("classes.json"))}
    with ZipFile(source_zip) as server:
        scripts = {PurePosixPath(n).name: n for n in server.namelist()
                   if "/gameserver/scripting/" in n and n.endswith(".java")}
        def read(name):
            return server.read(scripts[name]).decode("utf-8")

        class_entry = next(n for n in server.namelist() if n.endswith("/gameserver/enums/actors/ClassId.java"))
        enum = server.read(class_entry).decode("utf-8")
        entries = re.findall(r"^\s*([A-Z][A-Z_0-9]*)\((?:ClassRace\.|null,)", enum, re.MULTILINE)
        symbols = {name: i for i, name in enumerate(entries) if not name.startswith("DUMMY_")}
        assert len(classes) == 89 and set(symbols.values()) == set(classes)
        assert "classId._level != 2" in enum and "classId == OVERLORD || classId == WARSMITH" in enum
        # A subclass can advance to third profession. Base-character restrictions
        # (similar professions, opposing Elf races) constrain the choice of main.
        prohibited = {symbols["OVERLORD"], symbols["WARSMITH"]}
        allowed = {i for i, c in classes.items() if c["professionLevel"] == 2} - prohibited
        subclasses = [str(i) for i, c in sorted(classes.items()) if i in allowed or
                      (c["professionLevel"] == 3 and c["parentClassId"] in allowed)]
        assert len(subclasses) == 58
        transfers = (mark_targets(read("FirstClassChange.java"), classes, 1),
                     mark_targets(read("SecondClassChange.java"), classes, 3))
        assert len(quests) == len({q["id"] for q in quests}) == 329
        data = {}
        for q in sorted(quests, key=lambda item: item["id"]):
            rule = rules(q, read(q["scriptFile"]), classes, transfers, symbols, subclasses)
            if rule:
                data[str(q["id"])] = rule
    assert data["241"]["subclassOnly"] and "51" not in data["241"]["classes"]
    assert data["401"] == {"classes": ["0"], "targets": ["1"]}
    assert data["70"] == {"classes": ["5"], "targets": ["90"]}
    assert data["162"]["races"] == ["human", "elf", "orc", "dwarf"]
    assert data["225"]["classes"] == ["7", "22", "35", "54"]
    assert data["2"]["races"] == ["human", "elf"]
    assert data["1"] == {"open": True}
    client_only = client_ids - {q["id"] for q in quests}
    assert client_only == CLIENT_UNRESTRICTED | {343}
    assert set(WIZARD_GROUP) <= classes.keys()
    data.update({str(i): {"open": True} for i in CLIENT_UNRESTRICTED})
    data["343"] = {"classes": [str(i) for i in WIZARD_GROUP]}
    assert len(data) == 342
    return dict(sorted(data.items(), key=lambda row: int(row[0])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_zip", type=Path)
    args = parser.parse_args()
    data = build(args.source_zip)
    output = ROOT / "data/quest-eligibility-interlude.js"
    # One record per line makes changes to game data reviewable.
    rows = [f"    {json.dumps(key)}: {json.dumps(rule, separators=(',', ':'))}" for key, rule in data.items()]
    output.write_text(
        "// Interlude · aCis 382 and L2J Mobius CT0. Generated by ferramentas/quest_eligibility_interlude.py\n"
        "window.AdenQuestEligibility = window.AdenQuestEligibility || {};\n"
        "window.AdenQuestEligibility.interlude = {quests: {\n" + ",\n".join(rows) + "\n}};\n",
        encoding="utf-8")
    print(f"{len(data)} documented quests, {sum('targets' in r for r in data.values())} class transfer quests.")
