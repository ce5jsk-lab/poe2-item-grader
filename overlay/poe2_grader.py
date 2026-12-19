# -*- coding: utf-8 -*-
"""poe2-item-grader — PoE2 1.0 클립보드(Ctrl+C) 아이템 등급 판정 경량 오버레이 프로토타입.

- Exiled-Exchange-2 등 기존 오버레이는 건드리지 않고, 게임에서 아이템에 커서를 올리고 Ctrl+C 로 복사된
  텍스트만 읽어 화면 우상단에 S/A/B/C(또는 타락/분열 = 제작 불가) 판정과 이유·추천 행동을 띄운다.
- 규칙 파일: ../rules/rules-draft.json (poe2db.tw/kr 1.0 데이터에서 생성한 초안)
- 사용법:
    python poe2_grader.py              # Tkinter GUI (클립보드 감시, Windows)
    python poe2_grader.py --stdin < item.txt   # 텍스트를 판정해 콘솔로 출력(테스트/디버그)
    python poe2_grader.py --text "..."         # 문자열 하나 판정
    python poe2_grader.py --rules path/to/rules.json

핵심 로직(파싱·매칭·등급)은 Tkinter 없이 import 가능하도록 분리되어 있다(단위 테스트는 overlay/tests/).
"""
import argparse
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RULES = os.path.normpath(os.path.join(HERE, "..", "rules", "rules-draft.json"))

# ---------------------------------------------------------------------------
# 텍스트 정규화 / 파싱
# ---------------------------------------------------------------------------
DASH_CHARS = "—–−-"
_ANNOTATION_RE = re.compile(
    r"\s*\(\s*(?:implicit|augmented|enchant|crafted|fractured|rune|scourge|고정|인챈트|제작|분열됨|증폭됨|증가|augmented)\s*\)\s*$",
    re.I,
)
_FIELD_RE = {
    "item_class": re.compile(r"^\s*(?:Item Class|아이템\s*종류)\s*:\s*(.+?)\s*$", re.I),
    "rarity": re.compile(r"^\s*(?:Rarity|희귀도)\s*:\s*(.+?)\s*$", re.I),
    "item_level": re.compile(r"^\s*(?:Item Level|아이템\s*레벨)\s*:\s*(\d+)", re.I),
}
_REQ_RE = re.compile(r"^\s*(?:Requires|요구\s*사항)\s*:\s*(.+)$", re.I)
_SEP_RE = re.compile(r"^\s*-{2,}\s*$")

RARITY_KO = {
    "normal": "normal",
    "일반": "normal",
    "magic": "magic",
    "매직": "magic",
    "마법": "magic",
    "rare": "rare",
    "희귀": "rare",
    "unique": "unique",
    "고유": "unique",
    "currency": "currency",
    "화폐": "currency",
    "gem": "gem",
    "젬": "gem",
}


def normalize_text_ws(s):
    """공백·물결표 주변을 정규화한다(poe2db 문구와 클립보드 문구 비교용)."""
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("–", "~").replace("—", "~").replace("−", "~")
    s = re.sub(r"\s*~\s*", "~", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_annotation(line):
    """모드 줄 끝의 주석(예: `(augmented)`, `(implicit)`, `(fractured)`, `(고정)`)을 제거한다.

    숫자가 든 괄호(`(170—179)`)는 수치 밴드 표기이므로 건드리지 않는다 — 클립보드에서는 숫자 단일값으로 나오고 주석은 숫자가 없다.
    """
    s = line.strip()
    prev = None
    while prev != s:
        prev = s
        s = _ANNOTATION_RE.sub("", s).strip()
        s = re.sub(r"\s*\(\s*[^0-9()]*\)\s*$", "", s).strip()
    return s


def parse_item_text(text):
    """PoE2 Ctrl+C 클립보드 텍스트 → 구조화 dict. 한/영 라벨 모두 지원."""
    raw = text or ""
    lines = [ln.rstrip() for ln in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    item = {
        "raw": raw,
        "item_class": None,
        "rarity_raw": None,
        "rarity": None,
        "item_level": None,
        "name": None,
        "base": None,
        "header_lines": [],
        "corrupted": False,
        "fractured": False,
        "fractured_lines": [],
        "mod_lines": [],
        "requires_line": "",
        "sections": [],
    }
    cur_section = []
    for ln in lines:
        if _SEP_RE.match(ln):
            if cur_section:
                item["sections"].append(cur_section)
                cur_section = []
            continue
        cur_section.append(ln.strip())
    if cur_section:
        item["sections"].append(cur_section)

    # 필드 파싱
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        m = _FIELD_RE["item_class"].match(s)
        if m and not item["item_class"]:
            item["item_class"] = m.group(1).strip()
            continue
        m = _FIELD_RE["rarity"].match(s)
        if m and not item["rarity_raw"]:
            item["rarity_raw"] = m.group(1).strip()
            item["rarity"] = RARITY_KO.get(m.group(1).strip().lower(), m.group(1).strip().lower())
            continue
        m = _FIELD_RE["item_level"].match(s)
        if m and item["item_level"] is None:
            item["item_level"] = int(m.group(1))
            continue
        m = _REQ_RE.match(s)
        if m and not item["requires_line"]:
            item["requires_line"] = m.group(1).strip()
            continue
        low = s.lower()
        if low in ("corrupted", "타락함"):
            item["corrupted"] = True
            continue
        if low in ("fractured", "fractured item", "분열됨", "분열된 아이템"):
            item["fractured"] = True
            continue
        if "fractured" in low or "분열" in s:
            # 모드 줄에 붙은 (fractured)/분열됨 주석 — 줄 자체는 모드 줄로도 남긴다(주석은 strip_annotation 이 제거).
            item["fractured"] = True
            item["fractured_lines"].append(s)

    # 헤더(아이템 이름/베이스): Rarity 줄 이후 ~ 첫 구분선 전까지
    for sec in item["sections"]:
        if any(_FIELD_RE["rarity"].match(x) for x in sec):
            hdr = [x for x in sec if x and not _FIELD_RE["rarity"].match(x) and not _FIELD_RE["item_class"].match(x)]
            # Item Class 와 Rarity 가 서로 다른 섹션일 수 있으므로 이름 후보는 Rarity 섹션에서
            item["header_lines"] = hdr
            break
    if item["header_lines"]:
        if len(item["header_lines"]) >= 2:
            item["name"] = item["header_lines"][0]
            item["base"] = item["header_lines"][1]
        else:
            item["name"] = item["header_lines"][0]
            item["base"] = item["header_lines"][0]

    # 모드 줄 추출: 숫자를 포함하고, ':' 로 시작하는 속성 줄이 아닌 줄
    # (클립보드의 속성 줄은 모두 'Quality: +20%' 처럼 콜론을 포함한다. 콜론만으로 걸러낸다.)
    for sec in item["sections"]:
        # 이름/베이스 섹션(헤더)과 필드 섹션은 건너뛴다
        sec_has_rarity = any(_FIELD_RE["rarity"].match(x) for x in sec)
        sec_has_class = any(_FIELD_RE["item_class"].match(x) for x in sec)
        if sec_has_rarity or sec_has_class:
            continue
        for ln in sec:
            s = ln.strip()
            if not s:
                continue
            low = s.lower()
            if low in ("corrupted", "타락함", "fractured", "분열됨"):
                continue
            if ":" in s or "：" in s:
                continue
            if low.startswith(("note:", "메모")):
                continue
            if not re.search(r"\d", s):
                continue
            cleaned = strip_annotation(s)
            if cleaned:
                item["mod_lines"].append(cleaned)
    return item


def looks_like_item_text(text):
    """클립보드 텍스트가 PoE2 아이템 텍스트인지 대략 판별."""
    if not text or len(text) < 40 or len(text) > 20000:
        return False
    t = text.replace("\r\n", "\n")
    has_class = bool(re.search(r"^\s*(?:Item Class|아이템\s*종류)\s*:", t, re.M | re.I))
    has_rarity = bool(re.search(r"^\s*(?:Rarity|희귀도)\s*:", t, re.M | re.I))
    return has_class and has_rarity


# ---------------------------------------------------------------------------
# 규칙 로딩 및 매처 컴파일
# ---------------------------------------------------------------------------
class Rules:
    def __init__(self, data):
        self.data = data
        self.classes = data["classes"]
        self.class_index = data["class_index"]
        self._alias = {}
        for canonical, meta in self.class_index.items():
            for a in meta.get("aliases", []) + [canonical, meta.get("name_kr", "")]:
                if a:
                    self._alias[self._norm(a)] = canonical
        self._matcher_cache = {}

    @staticmethod
    def _norm(s):
        return re.sub(r"\s+", " ", (s or "").strip().lower())

    @classmethod
    def load(cls, path=None):
        with open(path or DEFAULT_RULES, encoding="utf-8") as f:
            return cls(json.load(f))

    def canonical_class(self, raw_class):
        if not raw_class:
            return None
        return self._alias.get(self._norm(raw_class))

    def resolve_variant(self, canonical, item):
        meta = self.classes[canonical]
        variants = meta["variants"]
        if len(variants) == 1:
            return next(iter(variants.keys()))
        texts = [item.get("name") or "", item.get("base") or ""] + [x for x in (item.get("header_lines") or [])]
        joined = " | ".join(t for t in texts if t)
        joined_low = self._norm(joined)
        for slug, v in variants.items():
            for name, info in v.get("base_names", {}).items():
                key = self._norm(name)
                if key and key in joined_low:
                    return slug
            slug_txt = self._norm(slug.replace("_", " "))
            if slug_txt in joined_low:
                return slug
        # 요구 능력치로 변형 추정(힘/민첩/지능)
        req = item.get("requires_line") or ""
        attrs = {k: 0 for k in ("힘", "민첩", "지능")}
        for m in re.finditer(r"(\d+)\s*(힘|민첩|지능)", req):
            attrs[m.group(2)] = int(m.group(1))
        # 영문 요구사항(Str/Dex/Int)
        for m in re.finditer(r"(\d+)\s*(Strength|Str|Dexterity|Dex|Intelligence|Int)\b", req, re.I):
            key = {
                "strength": "힘",
                "str": "힘",
                "dexterity": "민첩",
                "dex": "민첩",
                "intelligence": "지능",
                "int": "지능",
            }[m.group(2).lower()]
            attrs[key] = int(m.group(1))
        want = tuple(k for k in ("힘", "민첩", "지능") if attrs[k] > 0)
        suffix_map = {
            ("힘",): "str",
            ("민첩",): "dex",
            ("지능",): "int",
            ("힘", "민첩"): "str_dex",
            ("힘", "지능"): "str_int",
            ("민첩", "지능"): "dex_int",
            ("힘", "민첩", "지능"): "str_dex_int",
        }
        suf = suffix_map.get(want)
        if suf:
            for slug in variants:
                if slug.endswith("_" + suf):
                    return slug
        return next(iter(variants.keys()))

    # ---- 매처 컴파일 -----------------------------------------------------
    def get_matchers(self, canonical, variant_slug):
        key = (canonical, variant_slug)
        if key in self._matcher_cache:
            return self._matcher_cache[key]
        variant = self.classes[canonical]["variants"][variant_slug]
        families = variant["families"]
        matchers = []  # list of dict: family, tier, ilvl, segments: [{regex, ranges, text_kr, text_en}]
        for fam, fr in families.items():
            for t in fr["tiers"]:
                kr_segs = [s.strip() for s in t["kr"].split(" / ")]
                en_segs = [s.strip() for s in (t.get("en") or "").split(" / ")] if t.get("en") else []
                segs = []
                for i, kseg in enumerate(kr_segs):
                    se = en_segs[i] if i < len(en_segs) else None
                    segs.append(
                        {
                            "kr": _compile_segment(kseg),
                            "en": _compile_segment(se) if se else None,
                            "text_kr": kseg,
                            "text_en": se,
                        }
                    )
                matchers.append(
                    {
                        "family": fam,
                        "gen": fr.get("gen"),
                        "tier": t["tier"],
                        "ilvl": t["ilvl"],
                        "weight": t.get("weight"),
                        "kr_text": t["kr"],
                        "en_text": t.get("en"),
                        "segments": segs,
                    }
                )
        self._matcher_cache[key] = matchers
        return matchers


_RANGE_PAREN_RE = re.compile(r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*[~—–\-]\s*([0-9]+(?:\.[0-9]+)?)\s*\)")
_SINGLE_PAREN_RE = re.compile(r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)")
_NUMCAP = r"([0-9]+(?:\.[0-9]+)?)(?:~([0-9]+(?:\.[0-9]+)?))?"


def _compile_segment(text):
    """poe2db 티어 문구 → (정규식, 숫자밴드 리스트).

    poe2db 문구의 `(lo—hi)` 가 굴려지는 수치이며, 클립보드에서는 `lo~hi` 또는 단일 숫자로 나타난다.
    괄호 밖 숫자(예: '1초마다', '+4')는 고정 리터럴로 유지한다.
    """
    if not text:
        return None
    norm = normalize_text_ws(text)
    # 1) 범위 괄호와 단일 괄호를 placeholder 로 치환
    parts = []
    ranges = []
    pos = 0
    pattern = re.compile(r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*~\s*([0-9]+(?:\.[0-9]+)?)\s*\)|\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)")
    for m in pattern.finditer(norm):
        lit = norm[pos : m.start()]
        parts.append(re.escape(lit))
        if m.group(1) is not None:
            lo, hi = float(m.group(1)), float(m.group(2))
        else:
            lo = hi = float(m.group(3))
        ranges.append((min(lo, hi), max(lo, hi)))
        parts.append(_NUMCAP)
        pos = m.end()
    parts.append(re.escape(norm[pos:]))
    rx = re.compile("^" + "".join(parts) + "$")
    return {"regex": rx, "ranges": ranges, "text": norm}


def _captured_values(m):
    vals = []
    gi = 1
    while gi <= m.re.groups:
        a = m.group(gi)
        b = m.group(gi + 1) if gi + 1 <= m.re.groups else None
        if a is not None:
            vals.append((float(a), float(b) if b is not None else None))
        gi += 2
    return vals


def _seg_matches(seg, line_norm):
    if seg is None:
        return None
    m = seg["regex"].match(line_norm)
    if not m:
        return None
    vals = _captured_values(m)
    if len(vals) != len(seg["ranges"]):
        return None
    for (lo, hi), (v1, v2) in zip(seg["ranges"], vals):
        eps = 1e-6
        if not (lo - eps <= v1 <= hi + eps):
            return None
        if v2 is not None and not (lo - eps <= v2 <= hi + eps):
            return None
    return True


def match_mod_lines(rules, canonical, variant_slug, mod_lines):
    """클립보드 모드 줄 리스트 → 매칭된 모드 리스트.

    반환: [{"family","tier","ilvl","weight","tier_text","lines":[...] , "hybrid": bool}]
    """
    matchers = rules.get_matchers(canonical, variant_slug)
    norm_lines = [normalize_text_ws(strip_annotation(ln)) for ln in mod_lines]
    used = [False] * len(norm_lines)
    results = []

    # 1) 하이브리드(문구가 ' / ' 로 2줄 이상인 패밀리): 연속된 줄을 함께 매칭
    hybrid = [m for m in matchers if len(m["segments"]) >= 2]
    # 티어가 낮은(좋은) 것부터 시도
    hybrid.sort(key=lambda m: (m["tier"], m["family"]))
    for i in range(len(norm_lines)):
        if used[i]:
            continue
        matched = None
        for mt in hybrid:
            nseg = len(mt["segments"])
            if i + nseg > len(norm_lines):
                continue
            if any(used[i + k] for k in range(nseg)):
                continue
            ok = True
            for k, seg in enumerate(mt["segments"]):
                line_norm = norm_lines[i + k]
                if not (_seg_matches(seg["kr"], line_norm) or _seg_matches(seg["en"], line_norm)):
                    ok = False
                    break
            if ok:
                matched = mt
                break
        if matched:
            nseg = len(matched["segments"])
            for k in range(nseg):
                used[i + k] = True
            results.append(_match_record(matched, norm_lines[i : i + nseg], hybrid=True))

    # 2) 단일 문구 패밀리
    singles = [m for m in matchers if len(m["segments"]) == 1]
    singles.sort(key=lambda m: (m["tier"], m["family"]))
    for i, line_norm in enumerate(norm_lines):
        if used[i]:
            continue
        cands = []
        for mt in singles:
            seg = mt["segments"][0]
            if _seg_matches(seg["kr"], line_norm) or _seg_matches(seg["en"], line_norm):
                cands.append(mt)
        if not cands:
            continue
        # 후보가 여러 개면(밴드 겹침) 티어가 좋은 쪽 우선. 겹침 사실은 alternatives 에 남긴다.
        cands.sort(key=lambda m: (m["tier"], m["family"]))
        chosen = cands[0]
        used[i] = True
        rec = _match_record(chosen, [line_norm], hybrid=False)
        alts = sorted(set((c["family"], c["tier"]) for c in cands[1:] if (c["family"], c["tier"]) != (chosen["family"], chosen["tier"])))
        if alts:
            rec["alternatives"] = [{"family": f, "tier": t} for f, t in alts]
        results.append(rec)

    unmatched = [mod_lines[i] for i, u in enumerate(used) if not u]
    return results, unmatched


def _match_record(mt, lines, hybrid):
    return {
        "family": mt["family"],
        "gen": mt["gen"],
        "tier": mt["tier"],
        "ilvl": mt["ilvl"],
        "weight": mt["weight"],
        "tier_text_kr": mt["kr_text"],
        "tier_text_en": mt["en_text"],
        "lines": lines,
        "hybrid": hybrid,
    }


# ---------------------------------------------------------------------------
# 등급 판정
# ---------------------------------------------------------------------------
def _combo_ok(combo, matched_by_family, max_tier):
    """combo 의 각 요구 패밀리가 매칭돼 있고, 그 중 최고 티어가 max_tier 이하인지."""
    got = []
    for req in combo["families"]:
        opts = req if isinstance(req, list) else [req]
        hit = None
        for o in opts:
            m = matched_by_family.get(o)
            if m and m["tier"] <= max_tier:
                if hit is None or m["tier"] < hit["tier"]:
                    hit = m
        if hit is None:
            return None
        got.append(hit)
    return got


def _standalone_hit(standalone_list, matched_by_family):
    for s in standalone_list or []:
        m = matched_by_family.get(s["family"])
        if m and m["tier"] <= int(s.get("tier", 1)):
            return s, m
    return None, None


def _find_essence_offer(class_rules, matched_by_family):
    """아직 없는 코어 패밀리 중 에센스로 확정 가능한 첫 후보."""
    for offer in class_rules.get("essence_offers", []):
        fam = offer.get("family")
        if fam and fam not in matched_by_family:
            return offer
    return None


def grade_item(raw_text, rules):
    """PoE2 아이템 텍스트 → 판정 결과 dict."""
    item = parse_item_text(raw_text)
    out = {
        "grade": "?",
        "grade_label": "판정 불가",
        "blocked": False,
        "block_reason": None,
        "reasons": [],
        "actions": [],
        "matches": [],
        "unmatched_mods": [],
        "essence": None,
        "item": {
            "item_class": item.get("item_class"),
            "rarity": item.get("rarity"),
            "rarity_raw": item.get("rarity_raw"),
            "item_level": item.get("item_level"),
            "corrupted": item.get("corrupted"),
            "fractured": item.get("fractured"),
            "name": item.get("name"),
            "base": item.get("base"),
        },
        "canonical_class": None,
        "variant": None,
        "ilvl_cut": None,
    }
    if not item.get("item_class") or not item.get("rarity"):
        out["reasons"].append("PoE2 아이템 텍스트가 아닙니다 (Item Class / Rarity 없음)")
        return out

    canonical = rules.canonical_class(item["item_class"])
    if not canonical:
        out["reasons"].append("지원하지 않는 아이템 종류: %s" % item["item_class"])
        out["grade"] = "?"
        return out

    cls = rules.classes[canonical]
    variant_slug = rules.resolve_variant(canonical, item)
    variant = cls["variants"][variant_slug]
    out["canonical_class"] = canonical
    out["variant"] = variant_slug
    out["ilvl_cut"] = variant.get("ilvl_cut")
    rarity = item["rarity"]

    # 고유/화폐/젬 등은 등급 판정 대상에서 제외
    if rarity == "unique":
        out["grade"] = "고유"
        out["grade_label"] = "고유 아이템"
        out["reasons"].append("고유 아이템은 등급 판정 대상이 아님 — 고유 창고에 넣고 시세만 확인")
        out["actions"].append("고유 창고 보관 / 시세 확인")
        return out
    if rarity not in ("normal", "magic", "rare"):
        out["grade"] = "-"
        out["grade_label"] = "판정 대상 아님"
        out["reasons"].append("판정 대상이 아닌 희귀도: %s" % (item.get("rarity_raw") or rarity))
        return out

    matches, unmatched = match_mod_lines(rules, canonical, variant_slug, item["mod_lines"])
    out["matches"] = matches
    out["unmatched_mods"] = unmatched

    core = set(cls.get("core_families") or []) | set()
    # 변형별 코어(힘 갑옷에 민첩 방어 패밀리처럼 변형에 없는 패밀리는 제외)
    if variant.get("core_families"):
        core = set(variant["core_families"])
    support = set(cls.get("support_families") or [])
    dead = set(cls.get("dead_families") or [])
    by_family = {}
    for m in matches:
        prev = by_family.get(m["family"])
        if prev is None or m["tier"] < prev["tier"]:
            by_family[m["family"]] = m

    ilvl = item.get("item_level")
    cut = variant.get("ilvl_cut") or {}
    cut_t2 = cut.get("core_t2")
    ilvl = item.get("item_level")

    ilvl_below = ilvl is not None and cut_t2 is not None and ilvl < cut_t2

    # --- 타락/분열 최우선 차단 -------------------------------------------
    blocked = bool(item.get("corrupted") or item.get("fractured"))
    block_reason = None
    if item.get("corrupted"):
        block_reason = "타락함: 제왕·에센스·엑잘 적용 불가 — 제작 추천 끔(판매/사용 가치만)"
    elif item.get("fractured"):
        block_reason = "분열: 합의 규칙상 제작 추천 끔(판매/사용 가치만)"

    # --- 희귀도별 판정 ----------------------------------------------------
    grade = "C"
    reasons = []
    actions = []
    essence = None

    if rarity == "normal":
        bases = variant.get("top_bases") or []
        is_top = _is_top_base(item, bases)
        if is_top:
            grade = "B"
            reasons.append("상위 엔드게임 베이스(일반 등급): 에센스/매직 제작용 베이스로 보관 가치")
            actions.append("상위 베이스 보관(에센스/매직 제작용)")
        else:
            grade = "C"
            reasons.append("일반 등급·하위 베이스: 버림")
            actions.append("버림/상점행")
    elif rarity == "magic":
        grade, reasons, actions, essence = _grade_magic(
            cls, matches, by_family, core, support, dead, ilvl_below, cut
        )
    else:  # rare
        grade, reasons, actions = _grade_rare(cls, matches, by_family, core, support, dead, ilvl_below, cut, item, variant)

    # 단독 S 는 ilvl 컷/베이스 게이트 예외로 유지
    standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
    if standalone_hit and not blocked and ilvl_below:
        grade = "B"
        reasons.append("ilvl 컷 미달 (핵심 T2 컷 iLvl %s): 상위 조합 불가 — 단독 S 옵션은 있음" % cut_t2)

    # 베이스 게이트: S는 상위 베이스에서만
    if not blocked and grade == "S" and rarity in ("rare", "magic"):
        if not _is_top_base(item, variant.get("top_bases") or []):
            grade = "A"
            reasons.append("상위 엔드게임 베이스가 아니어서 S→A로 조정")

    if ilvl_below and not blocked:
        reasons.append("ilvl %s < 핵심 T2 컷 iLvl %s" % (ilvl, cut_t2))

    # --- 타락/분열 오버라이드 ---
    if blocked:
        out["grade"] = "X"
        out["grade_label"] = "제작 불가 (타락/분열)"
        out["blocked"] = True
        out["block_reason"] = block_reason
        out["reasons"] = [block_reason] + (
            ["원본 등급 참고: %s" % grade] if grade in ("S", "A") else []
        ) + reasons
        out["actions"] = ["판매/보관/사용 가치만 확인 — 제작(제왕·에센스·엑잘) 추천 안 함"]
        return out

    out["grade"] = grade
    out["grade_label"] = rules.data["grading"]["grades"].get(grade, {}).get("label", grade)
    out["reasons"] = reasons
    out["actions"] = actions
    out["essence"] = essence
    return out


def _is_top_base(item, top_bases):
    if not top_bases:
        return False
    texts = [normalize_text_ws(item.get("name") or ""), normalize_text_ws(item.get("base") or "")]
    texts += [normalize_text_ws(x) for x in (item.get("header_lines") or [])]
    joined = " | ".join(texts).lower()
    for b in top_bases:
        for cand in (b.get("name_kr"), b.get("name_en"), b.get("slug", "").replace("_", " ")):
            if cand and normalize_text_ws(cand).lower() in joined:
                return True
    return False


def _grade_magic(cls, matches, by_family, core, support, dead, ilvl_below, cut):
    reasons = []
    actions = []
    essence = None
    if not matches:
        return "C", ["매직 옵션을 해석하지 못함(코어 옵션 없음)"], ["버림/상점행"], None

    core_mods = sorted([m for m in matches if m["family"] in core], key=lambda m: m["tier"])
    n = len(matches)

    if n <= 1:
        # 매직 1줄: 핵심 T1이면 확장(Augment) 후 재평가가 먼저다(단독 S여도 1줄은 확장 분기).
        m = core_mods[0] if core_mods else None
        if m and m["tier"] == 1:
            reasons.append("매직 1줄 코어 T1: %s (iLvl %s · %s)" % (m["family"], m["ilvl"], m["tier_text_kr"]))
            essence = _find_essence_offer(cls, by_family)
            if essence:
                actions.append("확장(Augment) → 결과 보고 제왕/에센스")
                reasons.append("에센스 후보: %s (%s)" % (essence["name_kr"], essence["note"]))
            else:
                actions.append("확장(Augment) → 결과 보고 제왕/엑잘")
            return "A", reasons, actions, essence
        if m and m["tier"] == 2:
            reasons.append("매직 1줄 코어 T2: %s (iLvl %s · %s)" % (m["family"], m["ilvl"], m["tier_text_kr"]))
            return "B", reasons, ["확장(Augment) 후 재평가"], None
        if core_mods:
            reasons.append("매직 1줄 코어 저티어(T%d): %s" % (core_mods[0]["tier"], core_mods[0]["tier_text_kr"]))
        else:
            reasons.append("매직 1줄이 코어 옵션이 아님")
        return "C", reasons, ["버림/상점행"], None

    # 2줄 이상(매직은 보통 2줄): 코어 조합 → 단독 S → 코어 T1+보조 순
    combos = cls.get("combos") or []
    for combo in combos:
        got = _combo_ok(combo, by_family, 2)
        if got and any(g["tier"] == 1 for g in got):
            reasons.append("매직 2줄 코어 조합 성립: %s (%s)" % (combo["name"], ", ".join("%s T%d" % (g["family"], g["tier"]) for g in got)))
            return "S", reasons, ["제왕(매직→희귀) 또는 에센스"], None
    # T2+T2 조합은 A(셰리 합의: T2+T2는 A)
    for combo in combos:
        got = _combo_ok(combo, by_family, 2)
        if got:
            reasons.append("매직 2줄 코어 조합 T2+T2: %s (%s)" % (combo["name"], ", ".join("%s T%d" % (g["family"], g["tier"]) for g in got)))
            return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None

    standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
    if standalone_hit:
        reasons.append("단독 S급 옵션 적중: %s T%d" % (standalone_hit["family"], standalone_mod["tier"]))
        return "S", reasons, ["시세 확인 후 판매 / 제왕(매직→희귀) 후보"], None

    if core_mods and core_mods[0]["tier"] == 1:
        m = core_mods[0]
        reasons.append("매직 2줄: 코어 T1 + 추가 옵션 — %s (iLvl %s · %s)" % (m["family"], m["ilvl"], m["tier_text_kr"]))
        live_others = [x for x in matches if x["family"] != m["family"] and (x["family"] in core or x["family"] in support)]
        dead_only = [x for x in matches if x["family"] != m["family"] and x["family"] in dead]
        if live_others and not dead_only:
            essence = _find_essence_offer(cls, by_family)
            if essence:
                reasons.append("에센스 후보: %s (%s)" % (essence["name_kr"], essence["note"]))
                return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], essence
            return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None
        if dead_only:
            reasons.append("2줄 중 나머지가 죽은 옵션(또는 저가치)")
            return "B", reasons, ["제왕 후 재평가(1엑잘 미만이면 버림)"], None
        return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None

    if core_mods:
        reasons.append("매직 2줄: 코어는 있으나 상위 티어 아님 (최고 T%d)" % core_mods[0]["tier"])
        return "B", reasons, ["1엑잘 미만이면 버림/상점행"], None
    reasons.append("매직 2줄 모두 코어 옵션 아님")
    return "C", reasons, ["버림/상점행"], None


def _grade_rare(cls, matches, by_family, core, support, dead, ilvl_below, cut, item, variant):
    reasons = []
    actions = []
    if not matches:
        return "C", ["희귀 옵션을 해석하지 못함(코어 없음)"], ["버림/상점행"]

    core_mods = sorted([m for m in matches if m["family"] in core], key=lambda m: (m["tier"], m["family"]))
    combos = cls.get("combos") or []

    # S: 코어 조합 T1+T1 또는 T1+T2 (게이트: ilvl >= core_t2)
    if not ilvl_below:
        for combo in combos:
            got = _combo_ok(combo, by_family, 2)
            if got and any(g["tier"] == 1 for g in got):
                reasons.append("코어 조합 성립: %s (%s)" % (combo["name"], " + ".join("%s T%d" % (g["family"], g["tier"]) for g in got)))
                actions.append("시세 확인 후 판매 / 엑잘(빈 접두·접미) 후보")
                return "S", reasons, actions
        # A: 코어 조합 T2+T2
        for combo in combos:
            got = _combo_ok(combo, by_family, 2)
            if got:
                reasons.append("코어 조합 T2+T2: %s (%s)" % (combo["name"], " + ".join("%s T%d" % (g["family"], g["tier"]) for g in got)))
                reasons.append("T1이 하나도 없어 S 대신 A")
                actions.append("엑잘/완벽한 에센스 후보 · 판매 시세 확인")
                return "A", reasons, actions

        # 단독 S급(조합이 아니어도) — 게이트 통과 시
        standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
        if standalone_hit:
            reasons.append("단독 S급 옵션 적중: %s T%d (iLvl %s · %s)" % (standalone_hit["family"], standalone_mod["tier"], standalone_mod["ilvl"], standalone_mod["tier_text_kr"]))
            actions.append("시세 확인 후 판매 / 엑잘(빈 접두·접미) 후보")
            return "S", reasons, actions

    # A: 코어 T1 1개 + 죽은 옵션 아닌 다른 옵션
    t1_cores = [m for m in core_mods if m["tier"] == 1]
    if t1_cores and not ilvl_below:
        m = t1_cores[0]
        others = [x for x in matches if x["family"] != m["family"]]
        live_others = [x for x in others if (x["family"] in core or x["family"] in support)]
        dead_others = [x for x in others if x["family"] in dead]
        reasons.append("코어 T1: %s (iLvl %s · %s)" % (m["family"], m["ilvl"], m["tier_text_kr"]))
        if live_others and not dead_others:
            reasons.append("보조 옵션 살아있음: " + ", ".join("%s T%d" % (x["family"], x["tier"]) for x in live_others[:3]))
            actions.append("엑잘/완벽한 에센스 후보 · 판매 시세 확인")
            return "A", reasons, actions
        if dead_others and not live_others:
            reasons.append("나머지가 죽은 옵션뿐 — 제왕/엑잘 추천 보류")
            actions.append("1엑잘 미만이면 버림/상점행")
            return "B", reasons, actions
        # 나머지가 해석 불가(미지의) 옵션만 있음 → 보류
        reasons.append("코어 T1 단독(보조 옵션 미확인)")
        actions.append("1엑잘 미만이면 버림/상점행")
        return "B", reasons, actions

    if core_mods:
        best = core_mods[0]
        reasons.append("코어는 있으나 상위 티어 아님: %s T%d (iLvl %s)" % (best["family"], best["tier"], best["ilvl"]))
        if len(core_mods) >= 2:
            reasons.append("코어 옵션 %d개: %s" % (len(core_mods), ", ".join("%s T%d" % (m["family"], m["tier"]) for m in core_mods[:4])))
        actions.append("1엑잘 미만이면 버림/상점행")
        return "B", reasons, actions

    reasons.append("코어 옵션 없음")
    actions.append("버림/상점행")
    return "C", reasons, actions


# ---------------------------------------------------------------------------
# Tkinter GUI (Windows 클립보드 감시 + 우상단 툴팁)
# ---------------------------------------------------------------------------
class GraderOverlay:
    POLL_MS = 500
    SHOW_MS = 12000
    WIDTH = 380

    def __init__(self, rules, root=None):
        import tkinter as tk  # 지연 import (헤드리스 단위 테스트용)

        self.tk = tk
        self.rules = rules
        self.root = root or tk.Tk()
        self.root.withdraw()
        self.root.title("poe2-item-grader")
        self.last_text = None
        self.popup = None
        self.hide_job = None
        self.root.after(200, self.poll)

    def poll(self):
        try:
            text = self.root.clipboard_get()
        except Exception:
            text = ""
        if text and text != self.last_text and looks_like_item_text(text):
            self.last_text = text
            try:
                res = grade_item(text, self.rules)
                self.show_result(res)
            except Exception as exc:  # noqa: BLE001
                print("판정 오류:", exc, file=sys.stderr)
        self.root.after(self.POLL_MS, self.poll)

    def show_result(self, res):
        tk = self.tk
        if self.popup is not None:
            try:
                self.popup.destroy()
            except Exception:
                pass
        colors = {
            "S": ("#ffd700", "#2b1d00"),
            "A": ("#7CFC00", "#102400"),
            "B": ("#4fc3f7", "#001e2b"),
            "C": ("#9e9e9e", "#1e1e1e"),
            "X": ("#ff5252", "#2b0000"),
            "고유": ("#c084fc", "#1e0a2b"),
        }
        fg, bg = colors.get(res["grade"], ("#e0e0e0", "#202020"))
        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        try:
            top.attributes("-alpha", 0.94)
        except Exception:
            pass
        sw = top.winfo_screenwidth()
        top.geometry("%dx%d+%d+%d" % (self.WIDTH, 10, sw - self.WIDTH - 12, 12))
        outer = tk.Frame(top, bg=bg, highlightbackground=fg, highlightthickness=2)
        outer.pack(fill="both", expand=True)
        head = tk.Frame(outer, bg=bg)
        head.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(head, text=res["grade"], bg=bg, fg=fg, font=("Malgun Gothic", 26, "bold")).pack(side="left")
        title = res.get("grade_label") or ""
        item = res.get("item") or {}
        sub = "%s · %s · iLvl %s" % (item.get("base") or item.get("name") or "?", res.get("canonical_class") or "", item.get("item_level"))
        tk.Label(head, text="%s\n%s" % (title, sub), bg=bg, fg="#ffffff", justify="left", font=("Malgun Gothic", 9)).pack(side="left", padx=(8, 0))
        body = tk.Frame(outer, bg=bg)
        body.pack(fill="x", padx=10, pady=(2, 8))
        for r in (res.get("reasons") or [])[:5]:
            tk.Label(body, text="· " + r, bg=bg, fg="#f0f0f0", justify="left", wraplength=self.WIDTH - 30, anchor="w", font=("Malgun Gothic", 9)).pack(fill="x")
        for a in (res.get("actions") or [])[:2]:
            tk.Label(body, text="➜ " + a, bg=bg, fg=fg, justify="left", wraplength=self.WIDTH - 30, anchor="w", font=("Malgun Gothic", 10, "bold")).pack(fill="x", pady=(2, 0))
        top.update_idletasks()
        h = max(top.winfo_reqheight(), 90)
        top.geometry("%dx%d+%d+%d" % (self.WIDTH, h, sw - self.WIDTH - 12, 12))
        top.bind("<Button-1>", lambda e: top.destroy())
        self.popup = top
        if self.hide_job:
            try:
                self.root.after_cancel(self.hide_job)
            except Exception:
                pass
        self.hide_job = self.root.after(self.SHOW_MS, self._auto_hide)

    def _auto_hide(self):
        if self.popup is not None:
            try:
                self.popup.destroy()
            except Exception:
                pass
            self.popup = None

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def format_result(res):
    lines = []
    lines.append("등급: %s (%s)" % (res.get("grade"), res.get("grade_label")))
    it = res.get("item", {})
    lines.append("아이템: %s | %s | iLvl %s | 타락 %s / 분열 %s" % (it.get("base") or it.get("name"), res.get("canonical_class"), it.get("item_level"), it.get("corrupted"), it.get("fractured")))
    if res.get("variant"):
        lines.append("변형: %s" % res.get("variant"))
    if res.get("ilvl_cut"):
        lines.append("ilvl 컷: %s / %s" % (res["ilvl_cut"].get("core_t1"), res["ilvl_cut"].get("core_t2")))
    if res.get("matches"):
        lines.append("매칭 옵션:")
        for m in res["matches"]:
            lines.append("  - %s T%d (iLvl %s) : %s%s" % (m["family"], m["tier"], m["ilvl"], m["tier_text_kr"], " [hybrid]" if m.get("hybrid") else ""))
    if res.get("unmatched_mods"):
        lines.append("미해석 옵션: " + " | ".join(res["unmatched_mods"]))
    if res.get("reasons"):
        lines.append("이유:")
        for r in res["reasons"]:
            lines.append("  · " + r)
    if res.get("actions"):
        lines.append("행동:")
        for a in res["actions"]:
            lines.append("  ➜ " + a)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="PoE2 1.0 아이템 등급 판정 오버레이 (프로토타입)")
    ap.add_argument("--rules", default=None, help="rules-draft.json 경로")
    ap.add_argument("--stdin", action="store_true", help="표준입력의 아이템 텍스트를 판정해 출력")
    ap.add_argument("--text", default=None, help="이 문자열을 아이템 텍스트로 판정해 출력")
    ap.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")
    ap.add_argument("--gui", action="store_true", help="Tkinter 클립보드 감시 GUI 실행")
    args = ap.parse_args(argv)

    rules = Rules.load(args.rules)
    if args.text is not None or args.stdin:
        text = args.text if args.text is not None else sys.stdin.read()
        res = grade_item(text, rules)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            print(format_result(res))
        return 0
    # 기본: GUI
    try:
        overlay = GraderOverlay(rules)
        overlay.run()
    except Exception as exc:  # noqa: BLE001
        print("GUI를 열 수 없습니다: %s" % exc, file=sys.stderr)
        print("텍스트 판정은 --stdin 또는 --text 로 실행하세요.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
