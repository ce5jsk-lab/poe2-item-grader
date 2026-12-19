# -*- coding: utf-8 -*-
"""poe2db.tw/kr 1.0 클래스 페이지(raw/*.html)에서 ModsView JSON 과 베이스 목록을 추출한다.

- ModsView JSON: 페이지에 내장된 `new ModsView({...})` 인자.
- 티어 계산: poe2db 프런트엔드(ModsView.js)와 동일한 규칙.
    GenGroup = ModGenerationTypeID + ModFamilyList[0]
    같은 GenGroup 안의 Level(필요 아이템 레벨) 값을 내림차순 정렬 → 인덱스+1 = Tier
- 베이스 목록: '<언어>BaseItem' 탭의 whiteitem 카드(요구 레벨·요구 능력치·기본 속성·고정 옵션).

사용:
    python3 tools/extract_poe2db.py            # raw/*.html → data/classes/*.json, data/index.json
"""
import json
import os
import re
import html as htmllib
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
OUT = os.path.join(ROOT, "data", "classes")

# 대상 클래스 페이지(poe2db 슬러그) → 한국어 표기(문서용)
CLASS_PAGES = {
    # 무기
    "Bows": ("활", "weapon"),
    "Crossbows": ("쇠뇌", "weapon"),
    "Spears": ("창", "weapon"),
    "Quarterstaves": ("육척봉", "weapon"),
    "One_Hand_Swords": ("한손 검", "weapon"),
    "Two_Hand_Swords": ("양손 검", "weapon"),
    "One_Hand_Axes": ("한손 도끼", "weapon"),
    "Two_Hand_Axes": ("양손 도끼", "weapon"),
    "One_Hand_Maces": ("한손 철퇴", "weapon"),
    "Two_Hand_Maces": ("양손 철퇴", "weapon"),
    "Claws": ("클로", "weapon"),
    "Daggers": ("단검", "weapon"),
    "Flails": ("도리깨", "weapon"),
    "Wands": ("마법봉", "weapon"),
    "Staves": ("지팡이", "weapon"),
    "Sceptres": ("셉터", "weapon"),
    # 1.0 신규 무기 계열(2026-12-19 추가 확인): 덫(TrapTool)·부적(Talisman)
    "Traps": ("덫", "weapon"),
    "Talismans": ("부적", "weapon"),
    # 보조 장비
    "Quivers": ("화살통", "offhand"),
    "Tower_Shields": ("거대 방패", "offhand"),
    "Targes": ("타지", "offhand"),
    "Bucklers": ("버클러", "offhand"),
    "Crest_Shields": ("문양 방패", "offhand"),
    "Foci": ("집중구", "offhand"),
    # 방어구(능력치 조합별)
    "Gloves_str": ("장갑(힘)", "armour"),
    "Gloves_dex": ("장갑(민첩)", "armour"),
    "Gloves_int": ("장갑(지능)", "armour"),
    "Gloves_str_dex": ("장갑(힘/민첩)", "armour"),
    "Gloves_str_int": ("장갑(힘/지능)", "armour"),
    "Gloves_dex_int": ("장갑(민첩/지능)", "armour"),
    "Helmets_str": ("투구(힘)", "armour"),
    "Helmets_dex": ("투구(민첩)", "armour"),
    "Helmets_int": ("투구(지능)", "armour"),
    "Helmets_str_dex": ("투구(힘/민첩)", "armour"),
    "Helmets_str_int": ("투구(힘/지능)", "armour"),
    "Helmets_dex_int": ("투구(민첩/지능)", "armour"),
    "Boots_str": ("장화(힘)", "armour"),
    "Boots_dex": ("장화(민첩)", "armour"),
    "Boots_int": ("장화(지능)", "armour"),
    "Boots_str_dex": ("장화(힘/민첩)", "armour"),
    "Boots_str_int": ("장화(힘/지능)", "armour"),
    "Boots_dex_int": ("장화(민첩/지능)", "armour"),
    "Body_Armours_str": ("갑옷(힘)", "armour"),
    "Body_Armours_dex": ("갑옷(민첩)", "armour"),
    "Body_Armours_int": ("갑옷(지능)", "armour"),
    "Body_Armours_str_dex": ("갑옷(힘/민첩)", "armour"),
    "Body_Armours_str_int": ("갑옷(힘/지능)", "armour"),
    "Body_Armours_dex_int": ("갑옷(민첩/지능)", "armour"),
    "Body_Armours_str_dex_int": ("갑옷(힘/민첩/지능)", "armour"),
    # 장신구
    "Amulets": ("목걸이", "jewellery"),
    "Rings": ("반지", "jewellery"),
    "Belts": ("허리띠", "jewellery"),
}


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", " / ", s or "")
    s = re.sub(r"<span[^>]*>", "", s)
    s = re.sub(r"</span>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return htmllib.unescape(s).strip()


def extract_modsview(path):
    h = open(path, encoding="utf-8", errors="replace").read()
    key = "new ModsView("
    i = h.find(key)
    if i < 0:
        return None
    i += len(key)
    depth = 0
    instr = False
    esc = False
    j = i
    while j < len(h):
        c = h[j]
        if instr:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
        j += 1
    try:
        return json.loads(h[i:j])
    except Exception as exc:  # noqa: BLE001
        print("  ! ModsView JSON 파싱 실패:", path, exc)
        return None


def parse_bases(page_html):
    """BaseItem 탭에서 베이스 카드 목록 파싱."""
    # 탭 id: 무기/장신구는 '<한글>아이템', 방어구는 '<한글>BaseItem'
    m = re.search(r'<div id="[^"]*(?:BaseItem|아이템)" class="tab-pane[^"]*">', page_html)
    if not m:
        return []
    seg = page_html[m.start():]
    # 다른 탭 시작 전까지 자른다
    nxt = re.search(r'<div id="[^"]+" class="tab-pane', seg[10:])
    if nxt:
        seg = seg[: 10 + nxt.start()]
    blocks = re.split(r'<div class="col">', seg)
    bases = []
    seen = set()
    for b in blocks[1:]:
        a = re.search(
            r'<a class="whiteitem [^"]*"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', b
        )
        if not a:
            continue
        slug = htmllib.unescape(a.group(1))
        name = htmllib.unescape(a.group(2)).strip()
        # 같은 베이스가 룬벼림 등 변형으로 중복 표기될 수 있어 slug 기준 1회만
        if slug in seen:
            continue
        seen.add(slug)
        props = []
        for p in re.findall(r'<div class="property">(.*?)</div>', b, re.S):
            props.append(re.sub(r"\s+", " ", strip_tags(p)))
        req_lvl = None
        req_attrs = {}
        rm = re.search(r'<div class="requirements">(.*?)</div>', b, re.S)
        if rm:
            rtxt = strip_tags(rm.group(1))
            lm = re.search(r"레벨\s*(\d+)", rtxt)
            if lm:
                req_lvl = int(lm.group(1))
            for am in re.finditer(r"(\d+)\s*(힘|민첩|지능)", rtxt):
                req_attrs[am.group(2)] = int(am.group(1))
        implicit = ""
        im = re.search(r'<div class="implicitMod">(.*?)</div>', b, re.S)
        if im:
            implicit = re.sub(r"\s+", " ", strip_tags(im.group(1)))
        bases.append(
            {
                "slug": slug,
                "name": name,
                "req_level": req_lvl,
                "req_attrs": req_attrs,
                "properties": props,
                "implicit": implicit,
            }
        )
    return bases


def compute_mods(modsview, modsview_en=None):
    """normal(매직/희귀 접두·접미) 모드를 poe2db와 같은 규칙으로 티어 매김.

    modsview_en(us 페이지)이 주어지면 같은 순서의 영문 Name/str 을 함께 붙인다.
    """
    normal = modsview.get("normal") or []
    normal_en = (modsview_en or {}).get("normal") or []
    if len(normal_en) != len(normal):
        normal_en = []
    gen_groups = defaultdict(set)
    for m in normal:
        fam = (m.get("ModFamilyList") or ["Unknown"])[0]
        gg = str(m.get("ModGenerationTypeID")) + fam
        gen_groups[gg].add(int(m.get("Level") or 0))
    levels = {k: sorted(v, reverse=True) for k, v in gen_groups.items()}

    rows = []
    for idx, m in enumerate(normal):
        fam = (m.get("ModFamilyList") or ["Unknown"])[0]
        gg = str(m.get("ModGenerationTypeID")) + fam
        lvl = int(m.get("Level") or 0)
        tier = levels[gg].index(lvl) + 1
        tags = [strip_tags(t) for t in (m.get("mod_no") or [])]
        men = normal_en[idx] if normal_en else None
        rows.append(
            {
                "gen": "prefix" if str(m.get("ModGenerationTypeID")) == "1" else "suffix",
                "gen_id": int(m.get("ModGenerationTypeID") or 0),
                "tier": tier,
                "ilvl": lvl,
                "name_kr": (m.get("Name") or "").strip(),
                "name_en": (men.get("Name") or "").strip() if men else None,
                "family": fam,
                "text": strip_tags(m.get("str") or ""),
                "text_en": strip_tags(men.get("str") or "") if men else None,
                "weight": int(m.get("DropChance") or 0),
                "tags": tags,
                "spawn_no": m.get("spawn_no") or [],
            }
        )
    # 가독성 정렬: family → gen → tier
    rows.sort(key=lambda r: (r["family"], r["gen_id"], r["tier"]))
    return rows


def build_families(rows):
    fam = {}
    for r in rows:
        f = fam.setdefault(
            r["family"],
            {"gen": r["gen"], "tags": r["tags"], "tiers": []},
        )
        f["tiers"].append(
            {
                "tier": r["tier"],
                "ilvl": r["ilvl"],
                "text": r["text"],
                "text_en": r.get("text_en"),
                "name_kr": r["name_kr"],
                "name_en": r.get("name_en"),
                "weight": r["weight"],
            }
        )
    for f in fam.values():
        f["tiers"].sort(key=lambda t: t["tier"])
        # T1, T2 요약
        f["t1"] = f["tiers"][0] if f["tiers"] else None
        f["t2"] = f["tiers"][1] if len(f["tiers"]) > 1 else None
        f["t2_ilvl"] = f["t2"]["ilvl"] if f["t2"] else None
        f["t1_ilvl"] = f["t1"]["ilvl"] if f["t1"] else None
    return fam


def main():
    os.makedirs(OUT, exist_ok=True)
    index = []
    missing = []
    for slug, (kr, group) in CLASS_PAGES.items():
        path = os.path.join(RAW, slug + ".html")
        if not os.path.exists(path) or os.path.getsize(path) < 50000:
            missing.append(slug)
            continue
        mv = extract_modsview(path)
        if not mv:
            missing.append(slug + "(no ModsView)")
            continue
        page = open(path, encoding="utf-8", errors="replace").read()
        bases = parse_bases(page)
        # 영문(us) 페이지와 base 이름·영어 옵션 텍스트 보강
        us_path = os.path.join(RAW, "us", slug + ".html")
        mv_en = None
        if os.path.exists(us_path) and os.path.getsize(us_path) > 50000:
            mv_en = extract_modsview(us_path)
            us_bases = parse_bases(open(us_path, encoding="utf-8", errors="replace").read())
            en_by_slug = {b["slug"]: b["name"] for b in us_bases}
            for b in bases:
                b["name_en"] = en_by_slug.get(b["slug"], b["slug"].replace("_", " "))
        rows = compute_mods(mv, mv_en)
        fam = build_families(rows)
        rec = {
            "slug": slug,
            "name_kr": kr,
            "group": group,
            "item_class_code": (mv.get("opt") or {}).get("ItemClassesCode"),
            "item_class_ids": (mv.get("opt") or {}).get("ids"),
            "bases": bases,
            "mods": rows,
            "families": fam,
            "counts": {
                "bases": len(bases),
                "normal_mods": len(rows),
                "families": len(fam),
                "prefix_mods": sum(1 for r in rows if r["gen"] == "prefix"),
                "suffix_mods": sum(1 for r in rows if r["gen"] == "suffix"),
            },
        }
        with open(os.path.join(OUT, slug + ".json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        index.append(
            {
                "slug": slug,
                "name_kr": kr,
                "group": group,
                "bases": len(bases),
                "normal_mods": len(rows),
                "families": len(fam),
            }
        )
        print(
            "%-26s %-16s bases=%-3d mods=%-3d fam=%-3d" % (slug, kr, len(bases), len(rows), len(fam))
        )
    with open(os.path.join(ROOT, "data", "index.json"), "w", encoding="utf-8") as f:
        json.dump({"classes": index, "missing": missing}, f, ensure_ascii=False, indent=1)
    print("MISSING:", missing)


if __name__ == "__main__":
    main()
