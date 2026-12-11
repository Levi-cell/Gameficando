"""Build C4 quest filters from the exact Mobius revision used by importar_c4.py.

Run with the checked-out L2J_Mobius_C4_ScionsOfDestiny directory as the argument.
The class at the start of a trial and the profession that needs its mark are distinct.
"""
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys

REVISION = "512f97c0de2b15b285cd9eca88ddbb2473f865d5"
SITE = Path(__file__).resolve().parents[1]
RACES = ("human", "elf", "dark-elf", "orc", "dwarf")
# These guards in the initial dialog accept the listed races. Other race/mage
# checks in the same scripts merely choose later rewards or quest dialog.
RACE_GATES = {
    "human": [2, 6, 45, 101, 104],
    "elf": [2, 7, 46, 102, 105, 159, 160, 161, 260, 266, 267, 316],
    "dark-elf": [3, 8, 47, 103, 106, 165, 166, 168, 169, 170, 263, 265, 320],
    "orc": [4, 9, 48, 107, 271, 272, 273, 274, 275, 276],
    "dwarf": [10, 49, 108, 292, 293, 294],
}
# These three reject Dark Elves explicitly in State.CREATED.
EXCLUDE_DARK_ELF = {162, 163, 164}


def java_array(source, symbol):
    pattern = rf"\b{symbol}\s*=\s*(?:new\s+int\[\]\s*)?\{{([^}}]+)\}}"
    return [str(int(v.strip(), 0)) for v in re.search(pattern, source)[1].split(",") if v.strip()]


def numeric_ids(values):
    return sorted(set(values), key=int)


def initial_classes(uid, source, enums, second_rows, direct_race):
    if 401 <= uid <= 418:
        starter, target = re.search(r"getClassId\(\) != ClassId\.(\w+)", source)[1], re.search(r"getClassId\(\) == ClassId\.(\w+)", source)[1]
        return {"classes": [enums[starter]], "targets": [enums[target]]}
    if "extends SagasSuperClass" in source:
        return {"classes": java_array(source, "_prevClass"), "targets": java_array(source, "_classId")}
    if uid == 343:
        return {"classes": java_array(source, "ALLOWED_CLASSES")}
    if 211 <= uid <= 233:
        # Match the awarded item's *ID*, since names differ across Java files.
        constants = dict(re.findall(r"\bint\s+(\w+)\s*=\s*(\d+)\s*;", source))
        awarded = {constants.get(name, name) for name in re.findall(r"(?:giveItems|rewardItems)\(\s*(\w+)", source)}
        matches = [(starter, target) for starter, target, items in second_rows if items & awarded]
        assert matches, f"Missing awarded mark for Q{uid}"
        target_ids = numeric_ids(target for _, target in matches)
        # Testimonies 217–221 accept the first profession of the listed race.
        # Several second professions share the same mark.
        if 217 <= uid <= 221:
            assert "getClassId().level() != 1" in source
            return {"races": direct_race, "classes": numeric_ids(starter for starter, _ in matches), "targets": target_ids}
        # These reviewed initial gates compare enum constants or (Q222) numeric IDs.
        if uid == 222:
            accepted = [str(int(n, 0)) for n in re.findall(r"classId != (0x[0-9a-fA-F]+)", source)]
        else:
            accepted = [enums[n] for n in re.findall(r"(?:getClassId\(\)|classId) (?:==|!=) ClassId\.(\w+)", source)]
        assert accepted, f"Missing initial profession for Q{uid}"
        assert {starter for starter, _ in matches} <= set(accepted), f"Check class gates in Q{uid}"
        return {"classes": numeric_ids(accepted), "targets": target_ids}
    return None


def pinned_source(root, path):
    path = Path(path)
    if (root / path).is_file():
        source = (root / path).read_text(encoding="utf-8-sig")
    else:
        # Permit sparse checkouts of the pinned source.
        source = subprocess.check_output(["git", "-C", str(root.parent), "show",
                                          f"{REVISION}:{root.name}/{path.as_posix()}"], encoding="utf-8")
    return source


def second_transfer_table(root):
    source = pinned_source(root, "dist/game/data/scripts/village_master/SecondClassChange/SecondClassChange.java")
    constants = dict(re.findall(r"\bint\s+(MARK_OF_\w+)\s*=\s*(\d+)", source))
    rows = []
    for body in re.findall(r'Classes.put\("\w+", new int\[\] \{([^}]+)\}', source):
        row = [v.strip() for v in body.split(",")]
        rows.append((row[1], row[0], {constants[name] for name in row[7:10]}))
    assert len(rows) == 31
    return rows


# For these quests the starting dialog checks the previous quest, directly or via inventory.
# Both quest links and the prerequisite's eligibility are verified below.
PREREQUISITES = {22: 21, 23: 22, 24: 23, 25: 24, 27: 50, 28: 51, 29: 52,
                 30: 53, 33: 37, 34: 37, 35: 37, 36: 37}
# Starting events reviewed individually: item/level checks, clan level/leadership,
# Seven Signs faction/phase, or the Ketra and Varka alliance level checks.
REVIEWED_STARTS = {334: "getLevel() <= 29", 335: "getLevel() < 35", 386: "getLevel() < 58",
                   504: "getLevel() < 4", 505: "SevenSigns", 605: "getLevel() >= 74",
                   611: "getLevel() >= 74", 620: "getLevel() >= 74"}
NOBLESSE = {241, 242, 246, 247}


def eligible_subclasses(root, result, enums, transfers):
    rules = pinned_source(root, "java/org/l2jmobius/gameserver/enums/PlayerClass.java")
    assert "subclasses = getSet(null, THIRD)" in rules
    assert "neverSubclassed = EnumSet.of(Overlord, Warsmith)" in rules
    assert "subclasses.removeAll(neverSubclassed)" in rules
    # Starting subclass professions are second transfers. A completed saga promotes
    # the active class even when it is a subclass; only the base-class update is conditional.
    sagas = pinned_source(root, "dist/game/data/scripts/quests/SagasSuperClass.java")
    assert re.search(r"player\.setClassId\(playerClass\);\s*if \(!player\.isSubClassActive", sagas)
    starters = {target for _, target, _ in transfers} - {enums["OVERLORD"], enums["WARSMITH"]}
    promotions = {target for i in range(70, 101) for target in result[str(i)]["targets"]
                  if set(result[str(i)]["classes"]) <= starters}
    assert len(starters) == len(promotions) == 29
    return numeric_ids(starters | promotions)


def build(root):
    root = root.resolve()
    if (root.parent / ".git").exists():
        head = subprocess.check_output(["git", "-C", str(root.parent), "rev-parse", "HEAD"], text=True).strip()
        if head != REVISION:
            raise ValueError("Use the pinned C4 revision " + REVISION)
    class_file = root / "java/org/l2jmobius/gameserver/enums/ClassId.java"
    enums = dict(re.findall(r"^\s*([A-Z][A-Z_]+)\((\d+),", class_file.read_text(encoding="utf-8-sig"), re.M))
    transfers = second_transfer_table(root)
    by_quest = defaultdict(list)
    for race, ids in RACE_GATES.items():
        for uid in ids:
            by_quest[uid].append(race)
    for uid in EXCLUDE_DARK_ELF:
        by_quest[uid] = [race for race in RACES if race != "dark-elf"]

    result = {}
    scripts = {}
    for file in sorted((root / "dist/game/data/scripts/quests").glob("Q*/*.java")):
        uid = int(file.stem.split("_")[0][1:])
        source = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", file.read_text(encoding="utf-8-sig"))
        scripts[uid] = source
        races = [r.lower().replace("_", "-") for r in dict.fromkeys(re.findall(r"\bRace\.(\w+)", source))]
        entry = initial_classes(uid, source, enums, transfers, races)
        if entry is None and uid in by_quest:
            assert set(races) == ({"dark-elf"} if uid in EXCLUDE_DARK_ELF else set(by_quest[uid])), uid
            entry = {"races": by_quest[uid]}
        if entry is None and has_neutral_start(uid, source):
            entry = {"open": True}
        if entry:
            result[str(uid)] = entry

    for uid, marker in REVIEWED_STARTS.items():
        source = scripts[uid]
        assert marker in source and "State.STARTED" in source
        assert not re.search(r"getClassId\(|getRace\(|isSubClassActive\(", source)
        result[str(uid)] = {"open": True}
    for uid, previous in PREREQUISITES.items():
        assert re.search(rf"Q0*{previous}_", scripts[uid])
        assert result[str(previous)] == {"open": True}
        result[str(uid)] = {"open": True}
    active_classes = eligible_subclasses(root, result, enums, transfers)
    for uid in NOBLESSE:
        assert "isSubClassActive()" in scripts[uid]
        result[str(uid)] = {"classes": active_classes, "subclassOnly": True}

    assert result["401"] == {"classes": ["0"], "targets": ["1"]}
    assert result["70"] == {"classes": ["5"], "targets": ["90"]}
    assert result["2"]["races"] == ["human", "elf"] and "dark-elf" not in result["162"]["races"]
    assert {q for q, r in result.items() if r.get("targets")} == {str(i) for a, b in [(70,100),(211,233),(401,418)] for i in range(a,b+1)}
    return result


def has_neutral_start(uid, source):
    # Require executable start logic, in the ordinary Quest base class. Decline
    # to classify a prerequisite quest, subclass check, or unknown class/race gate.
    if "extends Quest" not in source or not re.search(r"\b(?:startQuest\(\)|setState\(State.STARTED\))", source):
        return False
    if re.search(r"getQuestState\((?!getName\(\))|isQuestCompleted\(|isSubClassActive\(|getActiveClass\(|getBaseClass\(|getClassId\(", source):
        return False
    # Reviewed exceptions: Q257 and Q333 use race or profession for rewards;
    # Q419 starts the quest for each race and assigns a different item.
    if uid not in {257, 333, 419} and re.search(r"getRace\(|isMageClass\(|\b(?:ClassId|Race)\.", source):
        return False
    return bool(re.search(r"State.CREATED|\bisCreated\(\)|\bnewQuestState\(", source))


if __name__ == "__main__":
    quests = build(Path(sys.argv[1]))
    data = {"quests": quests, "revision": REVISION}
    output = "window.AdenQuestEligibility = window.AdenQuestEligibility || {};\n"
    output += "window.AdenQuestEligibility.c4 = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (SITE / "data/quest-eligibility-c4.js").write_text(output, encoding="utf-8", newline="\n")
    print(f"C4: {len(quests)} classified quests")
