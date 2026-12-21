# -*- coding: utf-8 -*-
"""poe2-item-grader — PoE2 1.0 클립보드(Ctrl+C / Ctrl+Alt+C) 아이템 1차 유효옵·티어 감별 오버레이 프로토타입.

- Exiled-Exchange-2 등 기존 오버레이는 건드리지 않고, 게임에서 아이템에 커서를 올리고 Ctrl+C 또는
  Ctrl+Alt+C 로 복사된 텍스트만 읽어 화면 우상단에 선별 결과를 띄운다:
  S/A = 시세 검색 후보 · B = 애매·보류 · C = 패스. 타락/분열/축성은 등급과 분리한 작은 배지로 표시한다.
- Ctrl+Alt+C 고급 복사는 `{ 접두어/접미어 속성 부여 "이름" (등급: N) — 태그 }` 블록 헤더의
  접두/접미·정확한 티어·태그·하이브리드 묶음을 그대로 사용하고, 하단 수치의 범위 표기
  (`78(68-79)%`, `+34(30-39)`)는 매칭용으로 정리해 룰셋 패밀리와 연결한다.
- 일반 Ctrl+C 포맷은 기존처럼 수치 밴드로 티어를 역추정하되, 겹치면 보수적(낮은 품질) 티어를 채택한다.
- 가격을 단정하지 않고 시세 검색 전 1차 예선 역할만 한다.
- 규칙 파일: 기본은 ../rules/rules-scoring.json 우선, 없으면 ../rules/rules-draft.json 폴백
- 사용법:
    python poe2_grader.py              # Tkinter GUI (클립보드 감시 + Ctrl+D 리스너, Windows)
    python poe2_grader.py --gui        # GUI 명시 실행
    python poe2_grader.py --stdin < item.txt   # 텍스트를 판정해 콘솔로 출력(테스트/디버그)
    python poe2_grader.py --text "..."         # 문자열 하나 판정 (--json 병행 가능)
    python poe2_grader.py --rules path/to/rules.json
    python poe2_grader.py --sample-summary     # Ctrl+C 표본 로그 요약
    python poe2_grader.py --no-sample-log      # 표본 로그 기록 끄고 GUI 실행

핵심 로직(파싱·매칭·등급)은 Tkinter 없이 import 가능하도록 분리되어 있다(단위 테스트는 overlay/tests/).
"""
import argparse
import datetime
import functools
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RULES = os.path.normpath(os.path.join(HERE, "..", "rules", "rules-draft.json"))

# 가이드 유효 옵션 데이터의 기준 버전. rules 파일의 meta.guide_valid_options가
# 있으면 그 값을 우선하고, 없으면 이 기본값을 결과·콘솔·오버레이에 표시한다.
# 1.0 초기에는 메타가 빨리 바뀌므로 기준일이 오래되면 갱신 필요를 눈에 띄게 붙인다.
GUIDE_VALID_OPTIONS_DEFAULT = {
    "version": "2026-12-20",
    "date": "2026-12-20",
    "source": "docs/guide-valid-options.md",
}
GUIDE_VALID_OPTIONS_STALE_DAYS = 45


def guide_valid_options_info(rules=None, today=None):
    """유효옵 데이터 버전·기준일·출처를 정규화해 반환한다."""
    raw = None
    data = getattr(rules, "data", None)
    if isinstance(data, dict):
        meta = data.get("meta")
        if isinstance(meta, dict):
            raw = meta.get("guide_valid_options")
        if raw is None:
            grading = data.get("grading")
            scoring = grading.get("scoring") if isinstance(grading, dict) else None
            if isinstance(scoring, dict):
                raw = scoring.get("guide_valid_options")
    info = dict(GUIDE_VALID_OPTIONS_DEFAULT)
    if isinstance(raw, dict):
        for key in ("version", "date", "source"):
            if raw.get(key):
                info[key] = str(raw[key])
    elif raw:
        info["version"] = str(raw)
    info["stale"] = False
    info["age_days"] = None
    try:
        base_date = datetime.date.fromisoformat(str(info.get("date") or "")[:10])
        current = today or datetime.date.today()
        if isinstance(current, datetime.datetime):
            current = current.date()
        age = (current - base_date).days
        info["age_days"] = age
        info["stale"] = age > GUIDE_VALID_OPTIONS_STALE_DAYS
    except (TypeError, ValueError):
        pass
    label = "유효옵 데이터 %s" % info["version"]
    if info.get("date") and info["date"] != info["version"]:
        label += " (기준일 %s)" % info["date"]
    if info["stale"]:
        label += " · 갱신 필요"
    info["label"] = label
    return info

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
    "rarity": re.compile(r"^\s*(?:Rarity|아이템\s*희귀도|희귀도)\s*:\s*(.+?)\s*$", re.I),
    "item_level": re.compile(r"^\s*(?:Item Level|아이템\s*레벨)\s*:\s*(\d+)", re.I),
}
_TRAILING_PAREN_RE = re.compile(r"\s*\(\s*[^0-9()]*\)\s*$")
_REQ_RE = re.compile(r"^\s*(?:Requires|요구\s*사항)\s*:\s*(.+)$", re.I)
# 구분선은 게임 클립보드의 `--------`가 정본이지만, 웹/문서에서 복사하면
# em/en 대시로 바뀐 구분선이 섞일 수 있어 같은 구분선으로 인정한다(통합 감사).
_SEP_RE = re.compile(r"^\s*[-—–−]{2,}\s*$")


def _normalize_clipboard_text(text):
    """클립보드 텍스트 진입점 공통 정규화.

    감사 20차(통합 회귀 재점검): 모드 줄 추출은 전각 콜론(：)을 콜론으로
    취급하는데 필드 정규식(Item Class/Rarity/Item Level/Quality 등)은
    ASCII 콜론만 받아, 전각 콜론 텍스트는 종류·희귀도를 못 읽어 통째로
    판정 불가(?)가 됐다. BOM이 붙은 텍스트도 첫 필드가 깨졌다. 진입점에서
    한 번 정규화해 전 판정 경로(장비·전용·DPS·방어 헤더)가 같은 텍스트를
    보게 한다.
    """
    if not isinstance(text, str):
        return text
    return text.replace("\ufeff", "").replace("：", ":")


# 미식별 상태 줄(감사 13차): `미식별`, `미식별 (등급 5)`, `Unidentified (Tier 5)` 등.
# 옵션 줄이 아니라 상태 표시라 모드 매칭에서 빼고, 등급 판정에서는
# "옵션 없음 = 0점 C(버림)"으로 묻지 않기 위한 플래그로 쓴다.
_UNIDENTIFIED_RE = re.compile(
    r"^\s*(?:미식별|Unidentified)(?:\s*아이템)?"
    r"(?:\s*\(\s*(?:등급|티어|Tier)\s*(\d+)\s*\))?\s*$",
    re.I,
)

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


_DASH_TRANSLATE = str.maketrans({"–": "~", "—": "~", "−": "~"})
_TILDE_WS_RE = re.compile(r"\s*~\s*")
_WS_RUN_RE = re.compile(r"\s+")


@functools.lru_cache(maxsize=4096)
def _normalize_text_ws_cached(s):
    s = unicodedata.normalize("NFC", s)
    s = s.translate(_DASH_TRANSLATE)
    s = _TILDE_WS_RE.sub("~", s)
    return _WS_RUN_RE.sub(" ", s).strip()


def normalize_text_ws(s):
    """공백·물결표 주변을 정규화한다(poe2db 문구와 클립보드 문구 비교용).

    성능·메모리 재점검: 같은 모드 줄·티어 문구가 한 번의 판정 안에서
    수십 번 정규화돼 경계 있는 캐시를 둔다. 긴 문자열은 캐시에 넣지 않아
    큰 붙여넣기가 캐시를 밀어내거나 메모리를 붙잡지 않게 한다.
    """
    s = s or ""
    if len(s) > 256:
        return _normalize_text_ws_cached.__wrapped__(s)
    return _normalize_text_ws_cached(s)


def strip_annotation(line):
    """모드 줄 끝의 주석(예: `(augmented)`, `(implicit)`, `(fractured)`, `(고정)`)을 제거한다.

    숫자가 든 괄호(`(170—179)`)는 수치 밴드 표기이므로 건드리지 않는다 — 클립보드에서는 숫자 단일값으로 나오고 주석은 숫자가 없다.
    """
    s = line.strip()
    if "(" not in s:
        return s
    prev = None
    while prev != s:
        prev = s
        s = _ANNOTATION_RE.sub("", s).strip()
        s = _TRAILING_PAREN_RE.sub("", s).strip()
    return s


_ANNOTATION_KIND = {
    "rune": "rune", "각인": "rune", "각인됨": "rune", "룬": "rune",
    "enchant": "enchant", "인챈트": "enchant", "인챈트됨": "enchant",
    "crafted": "crafted", "제작": "crafted", "제작됨": "crafted",
    "desecrated": "desecrated", "모독": "desecrated", "모독됨": "desecrated",
    "fractured": "fractured", "분열됨": "fractured", "분열": "fractured",
    "implicit": "implicit", "고정": "implicit", "고정 속성": "implicit",
    "augmented": "augmented", "증폭됨": "augmented",
    "scourge": "scourge",
}


_ANNOTATION_KIND_RE = re.compile(r"\(\s*([^0-9()]+?)\s*\)\s*$")


def line_annotation_kind(line):
    """모드 줄 끝 `(rune)`/`(enchant)`/`(crafted)` 등 주석 종류를 반환한다(없으면 None)."""
    s = (line or "").strip()
    if s.startswith("결속됨:") or s.lower().startswith("bonded:"):
        return "rune"
    if "(" not in s:
        return None
    m = _ANNOTATION_KIND_RE.search(s)
    if not m:
        return None
    return _ANNOTATION_KIND.get(m.group(1).strip().lower())


# ---------------------------------------------------------------------------
# Ctrl+Alt+C 고급 복사 포맷 — 블록 헤더 / 굴림 범위 표기
# ---------------------------------------------------------------------------
# 하단 수치에 붙는 범위 표기: `78(68-79)%`, `+34(30-39)`, `+28(26-30)%`
_INLINE_RANGE_RE = re.compile(
    r"(?P<num>[+\-]?\d+(?:\.\d+)?)\s*\(\s*(?P<lo>\d+(?:\.\d+)?)\s*[-~–—−]\s*(?P<hi>\d+(?:\.\d+)?)\s*\)"
)
# `{ 접두어 속성 부여 "무상한" (등급: 4) — 회피, 에너지 보호막 }` / `{ 접미어 속성 부여 "- 실력" (등급: 2) }`
# 분열 옵션은 `{ 분열된 접두어 속성 부여 "차디찬" (등급: 7) — 피해, 원소, 냉기, 공격 }` 처럼
# `분열된 접두어/접미어` 헤더로 나온다 — 헤더 자체를 옵션명으로 쓰지 않고 fractured 플래그로 표시한다.
_KO_MOD_HEADER_RE = re.compile(
    r"^\{\s*(?:(?P<fractured>분열된)|(?P<desecrated>모독된)|(?P<crafted>제작된))?\s*"
    r"(?P<affix_raw>접두어|접미어|고정|인챈트|타락|분열|각인)\s*(?:속성\s*부여)?\s*"
    r"\"(?P<name>[^\"]*)\"\s*(?:\(\s*(?:등급|티어)\s*:\s*(?P<tier>\d+)\s*\))?"
    r"(?:\s*[—–−-]\s*(?P<tags>[^}]+?))?\s*\}\s*$"
)
# 영문 클라이언트 등가 포맷: `{ Prefix Modifier "Radiant" (Tier: 4) — Evasion, Energy Shield }`
# `{ Fractured Prefix Modifier "Frigid" (Tier: 7) — Damage, Cold }`
# 감사 17차: 모독(Desecrated)·제작(Crafted) 헤더도 같은 자리에서 온다.
# 못 읽으면 하이브리드 묶음이 풀려 줄 단위 매칭으로 떨어진다.
_EN_MOD_HEADER_RE = re.compile(
    r"^\{\s*(?:(?P<fractured>Fractured)|(?P<desecrated>Desecrated)|(?P<crafted>Crafted))?\s*"
    r"(?P<affix_raw>Prefix|Suffix|Implicit|Enchant|Fractured|Corrupted|Rune)\s*(?:Modifier)?\s*"
    r"\"(?P<name>[^\"]*)\"\s*(?:\(\s*Tier\s*:\s*(?P<tier>\d+)\s*\))?"
    r"(?:\s*[—–−-]\s*(?P<tags>[^}]+?))?\s*\}\s*$",
    re.I,
)
# 등급·이름 없이 종류·태그만 적힌 고정 속성 헤더 — 실제 클라이언트 표기:
# `{ 고정 속성 부여 — 피해, 물리, 공격 }`, `{ 고정 속성 }` / `{ Implicit Modifier }`
_KO_BARE_IMPLICIT_HEADER_RE = re.compile(
    r"^\{\s*(?P<affix_raw>고정)\s*(?:속성\s*(?:부여)?)?\s*(?:[—–−-]\s*(?P<tags>[^}]+?))?\s*\}\s*$"
)
_EN_BARE_IMPLICIT_HEADER_RE = re.compile(
    r"^\{\s*(?P<affix_raw>Implicit)\s*(?:Modifier)?\s*(?:[—–−-]\s*(?P<tags>[^}]+?))?\s*\}\s*$", re.I
)
_AFFIX_KO = {
    "접두어": "prefix",
    "접미어": "suffix",
    "고정": "implicit",
    "인챈트": "enchant",
    "타락": "corrupted",
    "분열": "fractured",
    "각인": "rune",
}


def parse_mod_header(line):
    """Ctrl+Alt+C 블록 헤더를 파싱한다 → {affix, affix_raw, name, tier, tags, header} (아니면 None).

    - `affix`: prefix / suffix / implicit / enchant / corrupted / fractured / rune
    - `tier`: `등급: N` (1 = 최고 티어)
    - `tags`: 헤더 끝 `— 태그1, 태그2` 목록
    """
    s = (line or "").strip()
    if not (s.startswith("{") and s.endswith("}")):
        return None
    m = _KO_MOD_HEADER_RE.match(s) or _EN_MOD_HEADER_RE.match(s)
    if not m:
        m = _KO_BARE_IMPLICIT_HEADER_RE.match(s) or _EN_BARE_IMPLICIT_HEADER_RE.match(s)
        if not m:
            return None
    gd = m.groupdict()
    raw = m.group("affix_raw")
    affix = _AFFIX_KO.get(raw, raw.lower())
    fractured_flag = bool(gd.get("fractured")) or affix == "fractured"
    tier_raw = gd.get("tier")
    tags_txt = (gd.get("tags") or "").strip()
    tags = [t.strip() for t in re.split(r"[,、]", tags_txt) if t.strip()] if tags_txt else []
    return {
        "affix": affix,
        "affix_raw": raw,
        "name": (gd.get("name") or "").strip(),
        "tier": int(tier_raw) if tier_raw is not None else None,
        "tags": tags,
        "fractured": fractured_flag,
        "desecrated": bool(gd.get("desecrated")),
        "crafted": bool(gd.get("crafted")),
        "header": s,
    }


def extract_inline_ranges(line):
    """`78(68-79)%` / `+34(30-39)` 같은 굴림값+범위 표기 → [{'value','min','max'}]"""
    out = []
    for m in _INLINE_RANGE_RE.finditer(line or ""):
        lo, hi = float(m.group("lo")), float(m.group("hi"))
        out.append({
            "value": float(m.group("num")),
            "min": min(lo, hi),
            "max": max(lo, hi),
        })
    return out


def strip_inline_ranges(line):
    """매칭용으로 굴림 범위 표기를 벗긴다: `78(68-79)% 증가` → `78% 증가`."""
    line = line or ""
    if "(" not in line:
        return line
    return _INLINE_RANGE_RE.sub(lambda m: m.group("num"), line)


def clean_mod_line(line):
    """모드 줄에서 주석·Ctrl+Alt+C 범위 표기를 제거해 룰셋 매칭용 문자열로 만든다."""
    return strip_inline_ranges(strip_annotation(line)).strip()


@functools.lru_cache(maxsize=4096)
def _normalized_mod_line_cached(line):
    return normalize_text_ws(clean_mod_line(line))


def _normalized_mod_line(line):
    """clean_mod_line + normalize_text_ws 결합 캐시(성능·메모리 재점검).

    한 아이템의 같은 줄이 파싱·매칭·채점·표시 경로에서 반복 변환된다.
    긴 줄은 캐시를 우회한다.
    """
    if not isinstance(line, str) or len(line) > 256:
        return normalize_text_ws(clean_mod_line(line))
    return _normalized_mod_line_cached(line)


# 베이스 고정 속성/인챈트성 옵션 중 거래소·복사 표기에서 주석 없이 섞여 들어오는 줄.
# 점수에는 넣지 않고 고정 속성/인챈트로 표시만 하며, 미해석 경고로 남기지 않는다.
_DISPLAY_ONLY_PATTERNS = [
    ("implicit", re.compile(r"^스킬 슬롯 \d+개 추가$")),
    # 허리띠 베이스 고정 속성(거래소 표본에서 명시 옵션과 섞여 들어옴).
    # 명시 접두어 `플라스크로 얻는 생명력/마나 회복 속도`와 문구가 달라 구분된다:
    # 생가죽 허리띠 `플라스크로 회복하는 생명력 N% 증가`,
    # 리넨 허리띠 `플라스크로 얻는 마나 회복 N% 증가`(속도 없음),
    # 유틸리티 허리띠 `플라스크 회복량의 N%를 즉시 회복`, 호신부 슬롯 보유.
    ("implicit", re.compile(r"^플라스크로 회복하는 생명력 \d+(?:\.\d+)?% 증가$")),
    ("implicit", re.compile(r"^플라스크로 얻는 마나 회복 \d+(?:\.\d+)?% 증가$")),
    ("implicit", re.compile(r"^플라스크 회복량의 \d+(?:\.\d+)?%를 즉시 회복$")),
    ("implicit", re.compile(r"^호신부 슬롯 \d+개 보유$")),
    ("implicit", re.compile(r"^\d+(?:\.\d+)?% increased (?:Life|Mana) Recovery from Flasks$", re.I)),
    ("implicit", re.compile(r"^\d+(?:\.\d+)?% of Flask Recovery applied Instantly$", re.I)),
    ("implicit", re.compile(r"^Has \d+ Charm Slots?$", re.I)),
    # 화살통 베이스 고정 속성(기민한 화살통: 화살 속도 20~30% 증가).
    # 명시 옵션에는 없는 문구라 거래소 표본에서 섞여 들어오면 미해석으로 남는다.
    ("implicit", re.compile(r"^화살 속도 \d+(?:\.\d+)?% 증가$")),
    ("implicit", re.compile(r"^\d+(?:\.\d+)?% increased Arrow Speed$", re.I)),
    # 감사 11차(표본 180건 재대조, 미해석 53줄): 룰셋 top_bases 의 베이스
    # 고정 속성인데 명시 옵션과 섞여 들어온 줄들. 명시 패밀리에는 없는
    # 문구/수치대라 표시 전용으로 분리해도 명시 옵션을 삼키지 않는다.
    # 헤비 허리띠 기절 한계치 (20—30)% 증가·웃자알 흉갑 (30—40)% 증가:
    # 명시 기절 한계치는 flat(+)이라 % 형태는 고정 속성뿐이다(표본 24%).
    ("implicit", re.compile(r"^기절 한계치 \d+(?:\.\d+)?% 증가$")),
    ("implicit", re.compile(r"^\d+(?:\.\d+)?% increased Stun Threshold$", re.I)),
    # 절멸자 활 / 수호자 활(25—35%) / 부족장 활 베이스 고정 속성.
    ("implicit", re.compile(r"^활 비 스킬이 발사하는 투사체 개수 50% 증가$")),
    ("implicit", re.compile(r"^투사체 공격 시 (?:2[5-9]|3[0-5])% 확률로 연쇄$")),
    ("implicit", re.compile(r"^대상이 동시에 영향을 받을 수 있는 플레이어의 중독 효과 개수 \+1$")),
    # 톱니 화살통(15—20%) / 맹독성 화살통(15—25%) 베이스 고정 속성.
    ("implicit", re.compile(r"^공격 명중 시 (?:1[5-9]|20)%의 확률로 힘줄 절단$")),
    ("implicit", re.compile(r"^플레이어가 유발하는 중독의 강도 (?:1[5-9]|2[0-5])% 증가$")),
    # 화려한 판금 갑옷 베이스 고정 속성 (1.5—2.5)%.
    ("implicit", re.compile(r"^1초마다 생명력의 \d+(?:\.\d+)?% 재생$")),
    # 태양의 목걸이 정신력 +(10—15)·요술사 외투 +(20—30) 고정 속성.
    # 명시 정신력 최소 티어가 +30이라 +29 이하는 고정 속성으로 본다.
    ("implicit", re.compile(r"^정신력 \+(?:[1-9]|1\d|2\d)$")),
    # 시야 반경은 정확도/마나 재생 하이브리드의 둘째 줄이라 단독 가치가
    # 없다. 거래소 표기에서 떨어져 나오면 미해석·B 하한 사유가 되지 않게
    # 표시 전용으로 분리한다(고정 속성은 아니므로 종류를 따로 둔다).
    ("display", re.compile(r"^시야 반경 \d+(?:\.\d+)?% 증가$")),
    ("display", re.compile(r"^\d+(?:\.\d+)?% increased Light Radius$", re.I)),
    ("enchant", re.compile(r"^최대 퀄리티 \+\d+%$")),
    ("enchant", re.compile(r"^투사체 사거리 \d+% 감소$")),
]

# 수치로 갈리는 고정 속성: 정교한 허리띠 `플라스크가 1초마다 충전
# (0.25—0.33) 획득`은 명시 티어 최소값 0.30과 겹친다. 0.30 미만만
# 고정 속성으로 분리하고, 0.30 이상은 명시 옵션 매칭에 맡긴다.
_FLASK_CHARGE_PER_SEC_RE = re.compile(
    r"^플라스크가 1초마다 충전 (\d+(?:\.\d+)?) 획득$"
)


@functools.lru_cache(maxsize=4096)
def _display_only_kind_cached(line):
    cleaned = _normalized_mod_line(line)
    m = _FLASK_CHARGE_PER_SEC_RE.match(cleaned)
    if m and float(m.group(1)) < 0.30:
        return "implicit"
    for kind, rx in _DISPLAY_ONLY_PATTERNS:
        if rx.match(cleaned):
            return kind
    return None


def display_only_kind(line):
    """고정 속성/인챈트로 표시만 할 줄이면 그 종류를, 아니면 None 을 반환한다."""
    if not isinstance(line, str) or len(line) > 256:
        return _display_only_kind_cached.__wrapped__(line)
    return _display_only_kind_cached(line)


# 파서가 해석하지 못한 옵션 중 C(버림)로 묻으면 거짓 음성 비용이 큰 키워드.
# 숫자 없는 옵션(예: 추가 저주 적용 가능)도 이 키워드가 있으면 모드 줄로 남긴다.
_VALUABLE_UNKNOWN_KEYWORDS = (
    "스킬 레벨", "충전", "투사체", "정신력", "저주", "추가 화살",
    "스킬 부여", "슬롯", "막기 확률", "이동 속도",
    # 감사 10차(표본 180건 대조): 접두/접미 개수 변경(제작 베이스 가치),
    # 징표 등 스킬 제한 +1, 원소 주입 수치 최대치는 룰셋 패밀리가 없어도
    # C(버림)로 묻으면 거짓 음성 비용이 크다.
    "속성 부여의 최대 개수", "스킬 제한", "주입 수치",
    # 감사 17차: 모독·에센스·타락 등 특수 출처 옵션은 그 슬롯의 일반
    # 패밀리 표에 없어 미해석으로 떨어진다. 가이드 유효 개념(소환수·
    # 관통·최대 저항·흡수/회생·범위·쿨다운·주문/공격/시전 속도·모든
    # 능력치·치명타·상태 이상)이면 점수를 못 매겨도 C(버림)로 묻지
    # 않는다. 표본 180건 재대조에서 이 확장으로 새로 B가 되는 C는
    # 없었다(해당 개념은 정상 슬롯에서는 이미 매칭된다).
    "소환수", "관통", "최대 저항", "흡수", "회생", "효과 범위",
    "재사용 대기시간", "주문 피해", "공격 속도", "시전 속도",
    "모든 능력치", "치명타", "상태 이상", "원소 피해", "카오스 피해",
    "근접 피해", "공격 피해", "받는 피해", "스킬 비용", "마나 소모",
    "minion", "penetrat", "maximum resistance", "leech", "recoup",
    "area of effect", "cooldown", "spell damage", "attack speed",
    "cast speed", "all attributes", "critical", "ailment",
    "elemental damage", "chaos damage", "melee damage",
    "damage taken", "mana cost",
    # 감사 21차: 이미 인정한 강한 개념의 표기 변형이 키워드 부분일치에서
    # 빠져 미해석 C(버림)가 됐다. `모든 스킬 젬 레벨 +1`은 "스킬 레벨"
    # 부분일치가 아니고, 숫자 없는 `동결 면역`은 가치 키워드가 없어
    # 파서가 옵션 줄 자체를 버렸으며, 피해 전환·상태 이상 확률·모든
    # 저항·최대 생명력·재생은 슬롯 패밀리 표에 없으면(모독·특수 출처)
    # 그대로 묻혔다. 정상 슬롯에서는 이미 매칭되므로 표본 180건에서
    # 새로 B가 되는 C는 없다(아래 테스트로 고정).
    "젬 레벨", "면역", "전환", "모든 저항", "최대 생명력",
    "생명력 재생", "마나 재생",
    "동결 확률", "점화 확률", "감전 확률", "중독 확률", "출혈 확률",
    "skill gem", "immune", "immunity", "converted", "conversion",
    "all resistances", "maximum life", "life regeneration",
    "mana regeneration", "chance to freeze", "chance to ignite",
    "chance to shock", "chance to poison", "chance to bleed",
    # 감사 22차: 가이드 유효 개념인데 키워드 표에 없어, 그 슬롯 패밀리
    # 표에 없는 출처(모독·타락 등)로 붙으면 미해석 0점 C(버림)였다.
    # 토템·오라·덫/지뢰·쇠뇌·동료·격노·지속시간·강도·기절·재충전이
    # 같은 부류다. 정상 슬롯에서는 이미 매칭되므로 표본 180건 재채점
    # 등급 분포(C98/B73/A9)는 불변이다(아래 테스트로 고정). 단,
    # `생명력 최대치 +N` 플랫과 `명중 시 생명력 2 획득` 같은 소량
    # 획득은 미해석으로 흔히 떨어져(표본 4건 C→B, 기존 룬 테스트
    # 픽스처) 키워드에 넣지 않는다.
    "최대 마나",
    "토템", "오라", "버프 효과", "징표 효과", "쇠뇌", "동료",
    "덫", "지뢰", "격노", "지속시간", "생명력 비용", "예약",
    "플라스크 효과", "호신부 효과",
    "기절", "막기 회복", "강도",
    "감전 효과", "냉각 효과", "위축 효과",
    "재충전",
    # 유형별 받는 피해 감소·적 디버프는 "받는 피해" 부분일치가 아니다.
    "받는 원소 피해", "받는 카오스 피해", "받는 물리 피해",
    "받는 치명타 피해", "적의",
    "totem", "aura", "ballista", "companion", "trap", "mine",
    "rage", "duration", "stun", "block recovery", "recharge",
    # 감사 23차: 룰셋 패밀리 표에 실재하는 개념인데 키워드 표에 없어,
    # 그 패밀리가 없는 슬롯에 특수 출처로 붙으면 미해석 0점 C(버림)였다.
    # 노출 효과·동결 축적·여진·추가 균열·음영/징표 제한·추가 장전·
    # 형태 변환·어둠 최대치·함성·유탄·파괴되는 방어구·튕겨내기·부패·
    # 영광·재장전이 같은 부류다(표기는 rules-scoring.json 패밀리 kr
    # 원문 기준). 정상 슬롯에서는 이미 매칭되므로 표본 180건 재채점
    # 등급 분포(C98/B73/A9)는 불변이다. 단, `화염 피해`·`회피`·
    # `에너지 보호막`·`정확도` 같은 넓은 키워드는 소량 롤 미해석
    # (표본 화살통 `공격 시 화염 피해 3~5 추가` 3건, 투구·장갑·장화
    # `회피 7~12% 증가` 등)이 C→B로 뒤집혀 후보가 폭증하므로 넣지
    # 않는다.
    "노출 효과", "축적", "여진", "균열 1개 추가", "음영 제한",
    "징표 제한", "추가 장전", "형태 변환", "어둠 최대치", "함성",
    "유탄", "파괴되는 방어구", "튕겨내기", "유발하는 부패", "영광",
    "재장전",
    "exposure effect", "freeze buildup", "aftershock",
    "additional fissure", "shade limit", "additional bolts",
    "shapeshifting", "maximum darkness", "warcries", "grenade",
    "deflection", "decay inflicted", "glory",
    # 감사 24차: 패밀리 kr 원문 표기가 기존 키워드 부분일치와 어긋나는
    # 개념들이다. 최대 저항은 방패 패밀리 표기가 `화염 저항 최대치
    # +3%`라 "최대 저항"에 안 걸렸고(고정 속성 정규식만 이 표기를
    # 알고 있었다), 화살통 코어 `활 스킬로 주는 피해`와 허리띠
    # `플라스크로 얻는 생명력/마나 회복 속도`도 키워드가 없어 그
    # 슬롯 패밀리 표에 없는 출처로 붙으면 미해석 0점 C(버림)였다.
    # 표본 180건 재채점 등급 분포(C98/B73/A9)는 불변이다.
    "저항 최대치", "활 스킬로 주는 피해",
    "플라스크로 얻는 생명력 회복", "플라스크로 얻는 마나 회복",
    "maximum fire resistance", "maximum cold resistance",
    "maximum lightning resistance", "maximum chaos resistance",
    "damage with bow skills",
    "flask life recovery", "flask mana recovery",
    # 감사 36차: 영문 클립보드는 한국어 키워드만으로는 같은 개념이
    # 미해석 C(버림)가 됐다. 전 패밀리 T1 영문 원문을 다른 슬롯에
    # 붙여 전수 확인한 결과, 스킬 레벨(`+4 to Level of all
    # Projectile Skills`)·정신력(`+61 to Spirit`)·관통(Pierce)·
    # 막기 확률(Block chance)·최대 원소 저항(Maximum Elemental
    # Resistances 복수형)·이동 속도(Movement Speed)·동료(Presence)·
    # 저주 강도(Curse Magnitudes)·원소 주입(Infusions)·충전
    # (Charge)·투사체(Projectile) 개념에 영문 키워드가 없었다.
    # 한국어 표기는 이미 전부 B 하한이라 영문만 맞춘다. 방어
    # flat·정확도·희귀도·가시처럼 한국어에서도 제외한 넓은 개념은
    # 영문에서도 넣지 않는다.
    "level of all", "spirit", "pierce", "block chance",
    "maximum elemental resistances", "movement speed", "presence",
    "curse", "infusion", "charge", "projectile", "magnitude",
    "enemies take", "additional physical damage reduction",
    "charm charges", "flask charges",
)


def _is_beneficial_reduction(line, low):
    """감소형이지만 이로운 줄(받는 피해·쿨다운·비용 감소 등)인지.

    감사 17차: 감소 줄을 일괄 페널티로 빼면 `받는 피해 10% 감소` 같은
    핵심 방어 개념이 미해석 하한에서 빠진다. 이동 속도 감소 같은 진짜
    페널티는 기존대로 제외한다.

    감사 22차: 유형이 낀 표기(`받는 원소/카오스/물리/치명타 피해 감소`)는
    "받는 피해" 부분일치가 아니어서, 적 저항 감소(`적의 화염 저항 10%
    감소`)·생명력 비용/예약 감소와 함께 여전히 페널티로 제외돼 미해석·
    인챈트 하한에서 빠졌다. 주어가 적인 감소와 유형별 받는 피해 감소는
    이로운 감소다.

    감사 24차: 룰셋 패밀리 원문 중 감소형 이로운 개념이 더 있었다.
    `플레이어에게 적용되는 감전/동결/출혈 지속시간 감소`(갑옷·장화
    패밀리)는 "상태 이상 지속시간" 부분일치가 아니고, `플레이어에 대한
    명중의 치명타 피해 보너스 감소`(타지 방패 패밀리)와 `이동 속도
    페널티 감소`(활·쇠뇌·창 패밀리)도 페널티로 오인돼 미해석·인챈트·
    고정 속성 하한 모두에서 빠졌다.
    """
    if "감소" in line and any(
        k in line
        for k in (
            "받는 피해", "받는 원소 피해", "받는 카오스 피해",
            "받는 물리 피해", "받는 치명타 피해",
            "재사용 대기시간", "스킬 비용", "생명력 비용", "마나 소모",
            "충전 소모량", "충전 소모", "상태 이상 지속시간",
            "적의", "예약",
            "명중의 치명타 피해 보너스", "이동 속도 페널티",
        )
    ):
        return True
    if (
        "감소" in line
        and "플레이어에게 적용되는" in line
        and "지속시간" in line
    ):
        return True
    if "reduced" in low and "damage taken" in low:
        return True
    return any(
        k in low
        for k in (
            "reduced cooldown", "reduced mana cost",
            "reduced cost", "reduced charges per use", "charges used",
            "reduced ailment duration", "reduced duration of ailments",
            "enemy resistance", "enemies have", "reduced reservation",
            "duration on you", "on you", "hits against you",
            "movement speed penalty",
        )
    )


_HIGH_VALUE_CHECKS = tuple(
    (re.compile(pat), threshold)
    for pat, threshold in (
        (r"(?:화염|냉기|번개) 저항 \+(\d+(?:\.\d+)?)%", 36),
        (r"카오스 저항 \+(\d+(?:\.\d+)?)%", 20),
        (r"모든 원소 저항 \+(\d+(?:\.\d+)?)%", 15),
        (r"(?:생명력 최대치|최대 생명력) \+(\d+(?:\.\d+)?)(?!%)", 120),
        (r"물리 피해 (\d+(?:\.\d+)?)% 증가", 135),
        (r"(?:화염|냉기|번개) 피해 (\d+(?:\.\d+)?)% 증가", 29),
        (r"피해의 (\d+(?:\.\d+)?)%를 추가 (?:물리|화염|냉기|번개|카오스) 피해로 획득", 22),
        (r"\+(\d+(?:\.\d+)?)% to (?:fire|cold|lightning) resistance", 36),
        (r"\+(\d+(?:\.\d+)?)% to chaos resistance", 20),
        (r"\+(\d+(?:\.\d+)?)% to all elemental resistances", 15),
        (r"\+(\d+(?:\.\d+)?) to maximum life", 120),
        (r"(\d+(?:\.\d+)?)% increased physical damage", 135),
        (r"(\d+(?:\.\d+)?)% increased (?:fire|cold|lightning) damage", 29),
        (r"gain (\d+(?:\.\d+)?)% of damage as extra", 22),
    )
)
_HIGH_VALUE_FLAT_KO_RE = re.compile(
    r"(?:물리|화염|냉기|번개|카오스) 피해 (\d+(?:\.\d+)?)~(\d+(?:\.\d+)?) 추가"
)
_HIGH_VALUE_FLAT_EN_RE = re.compile(
    r"adds (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?) "
    r"(?:physical|fire|cold|lightning|chaos) damage"
)


@functools.lru_cache(maxsize=4096)
def _is_high_value_broad_line_cached(line):
    return _is_high_value_broad_line_uncached(line)


def _is_high_value_broad_line(line):
    if not isinstance(line, str) or len(line) > 256:
        return _is_high_value_broad_line_uncached(line)
    return _is_high_value_broad_line_cached(line)


def _is_high_value_broad_line_uncached(line):
    """넓은 코어 개념이 룰셋 상위 티어 수치일 때만 True(감사 25차).

    저항·생명력 최대치·물리/원소 피해%·플랫 피해는 코어
    패밀리지만, 키워드만으로 가치 미해석에 넣으면 소량 롤
    (`생명력 최대치 +9`, `공격 시 화염 피해 3~5 추가`, `회피 12%
    증가`)까지 B로 뒤집혀 후보가 폭증해 감사 22·23차에서 제외했다.
    그 결과 반대쪽 거짓 음성이 남았다: 그 패밀리가 없는 슬롯에
    특수 출처로 붙은 `화염 저항 +45%`·`생명력 최대치 +199`·
    `물리 피해 179% 증가` 같은 상위 티어(T1~T3 하한) 수치가
    미해석 0점 C(버림)였고, 고정 속성으로 붙어도 강한 고정 속성
    목록에 없어 명시 옵션이 약하면 C였다. 수치가 상위 티어
    하한을 넘을 때만 하한 대상으로 인정해 소량 롤은 기존대로
    제외한다. 기준값은 rules-scoring.json 패밀리 티어 하한이다
    (단일 원소 저항 T2 36, 카오스 저항 T2 20, 모든 원소 저항
    T2 15, 생명력 반지 T1/장갑 T2 120, 물리 피해% T3 135,
    원소 피해% 반지 T2 29, 추가 피해 획득 완드 T3 22, 플랫
    피해 평균 30은 장갑·반지 T1급). 방어 flat·방어%는 정상
    슬롯에서도 전역 가중치를 낮춰 단독 C가 기존 정책이라
    (감사 6차 테스트) 여기서도 제외한다.
    표본 180건 재채점 등급 분포(C98/B73/A9)는 불변이다.
    """
    s = str(line or "")
    low = s.lower()
    if any(k in low for k in ("감소", "페널티", "reduced", "penalty")):
        return False
    checks = _HIGH_VALUE_CHECKS
    for pattern, threshold in checks:
        m = pattern.search(low)
        if m and float(m.group(1)) >= threshold:
            return True
    # 플랫 피해는 범위 평균으로 본다(소량 롤 3~5는 평균 4라 제외).
    m = _HIGH_VALUE_FLAT_KO_RE.search(s) or _HIGH_VALUE_FLAT_EN_RE.search(low)
    if m and (float(m.group(1)) + float(m.group(2))) / 2.0 >= 30:
        return True
    return False


@functools.lru_cache(maxsize=4096)
def _is_valuable_unknown_line(ln):
    low = ln.lower()
    # 받는 피해·비용 증가는 키워드가 있어도 페널티다. 단, 주어가
    # 적인 경우(`주변 적들이 받는 피해 10% 증가`, 감사 22차)는
    # 디버프라 이롭다.
    if (
        ("받는 피해" in ln and "증가" in ln and "적" not in ln)
        or ("increased damage taken" in low and "enem" not in low)
    ):
        return False
    if any(k in low for k in ("감소", "페널티", "reduced", "penalty")):
        if not _is_beneficial_reduction(ln, low):
            return False
    return any(k in ln or k in low for k in _VALUABLE_UNKNOWN_KEYWORDS) or (
        _is_high_value_broad_line(ln)
    )


def _valuable_unknown_lines(lines):
    """미해석 줄 중 가치 키워드가 있는 줄만 반환한다(페널티 줄 제외).

    같은 줄이 판정 안에서 여러 번 검사돼 줄 단위 결과를 캐시한다
    (성능·메모리 재점검). 긴 줄은 캐시를 우회한다.
    """
    out = []
    for ln in lines or []:
        text = str(ln)
        hit = (
            _is_valuable_unknown_line.__wrapped__(text)
            if len(text) > 256 else _is_valuable_unknown_line(text)
        )
        if hit:
            out.append(ln)
    return out


def _valuable_enchant_lines(lines):
    """채점에 안 들어가는 인챈트 줄 중 분리 불가 가치가 있는 줄만 반환한다.

    감사 14차(거짓 음성): 인챈트(타락·징조 등으로 붙은 분리 불가 옵션)는
    저항 스택 보너스와 표시 외에는 점수에 전혀 들어가지 않아, 명시 옵션이
    약하면 `모든 스킬 젬 레벨 +1 (인챈트)`·`냉기 저항 +69% (enchant)` 같은
    가격 결정 줄이 있어도 C(버림)가 됐다. 인챈트는 베이스 기본값인 고정
    속성과 달리 추가된 가치이므로, 명시 옵션 총점과 무관하게 B 하한 대상이다.
    단, 표시 전용 인챈트(최대 퀄리티·투사체 사거리 감소)와 페널티 줄,
    총합 20% 미만인 저항 전용 인챈트는 후보 폭증을 막기 위해 제외한다.

    감사 19차(거짓 음성): 주요 패시브 할당(주입) 인챈트는 노터블 이름만
    적혀 숫자가 없어, 숫자·가치 키워드 조건에 걸리지 않고 C(버림)가 됐다
    (예: `거대한 반향 할당 (인챈트)`·`Allocates Whispers of Doom` 목걸이
    0점 C). 주입 비용(증류된 감정)이 아이템에 묶인 분리 불가 가치라
    할당 표기가 있으면 숫자 없이도 하한 대상이다.
    """
    lines = [str(ln) for ln in (lines or []) if str(ln).strip()]
    if not lines:
        return []
    enchant_res_total = compute_total_resistances(
        {"enchant_lines": lines}, include_runes=False
    )["total"]
    out = []
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in ("감소", "페널티", "reduced", "penalty")):
            if not _is_beneficial_reduction(ln, low):
                continue
        if display_only_kind(ln) == "enchant":
            continue
        is_resistance = "저항" in ln or "resistance" in low
        # 감사 22차: 적 저항 감소 인챈트는 자기 저항 총합이 아니라
        # 디버프라 총합 20% 미만 제외 대상이 아니다.
        # 감사 24차: 최대 저항 인챈트(`화염 저항 최대치 +3%`)는 수치가
        # 작아 저항 총합 20% 미만 제외에 걸렸지만, 최대 저항은 총합이
        # 아니라 개념 자체가 가격을 만든다(감사 20차 강한 고정 속성과
        # 같은 취급).
        if (
            is_resistance
            and enchant_res_total < 20
            and "적" not in ln
            and "enem" not in low
            and "최대" not in ln
            and "maximum" not in low
        ):
            continue
        if (
            _DIGIT_RE.search(ln)
            or any(k in ln or k in low for k in _VALUABLE_UNKNOWN_KEYWORDS)
            or any(
                k in ln or k in low
                for k in ("할당", "allocates", "instilled", "주입됨", "주요 패시브")
            )
        ):
            out.append(ln)
    return out


_CHARM_SLOT3_KO_RE = re.compile(r"호신부 슬롯\s*3\s*개")
_CHARM_SLOT3_EN_RE = re.compile(r"has\s+3\s+charm\s+slots?", re.I)


def _max_charm_slot_lines(lines):
    """호신부 슬롯 3개(최대 롤) 고정 속성 줄만 반환한다.

    감사 19차(거짓 음성): 호신부 슬롯 3개는 이미 가치 고정 속성 목록에
    있었지만, 고정 속성 하한에 명시 옵션 총점 15점 이상 조건이 붙어 있어
    명시 옵션이 약한 허리띠는 C(버림)가 됐고, 일반 등급 허리띠는 고정
    속성 하한 경로 자체가 없었다. 슬롯 3개는 베이스 최대 롤이라 명시
    옵션을 지워도(제작 베이스) 가치가 남으므로 총점과 무관하게 하한
    대상이다. 슬롯 1~2개는 흔해서 기존대로 제외한다.
    """
    return [
        str(ln)
        for ln in (lines or [])
        if _CHARM_SLOT3_KO_RE.search(str(ln))
        or _CHARM_SLOT3_EN_RE.search(str(ln))
    ]


_MS_IMPLICIT_KO_RE = re.compile(r"이동\s*속도\s*(\d+(?:\.\d+)?)%\s*증가")
_MS_IMPLICIT_EN_RE = re.compile(r"(\d+(?:\.\d+)?)%\s*increased movement speed")
_SPIRIT_IMPLICIT_KO_RE = re.compile(r"정신력\s*\+(\d+)")
_SPIRIT_IMPLICIT_EN_RE = re.compile(r"\+(\d+)\s+to spirit\b")

# 감사 38차: (패턴, 룰셋 top_bases 고정 속성 최대치). 최대치를 넘는
# 수치는 베이스 기본값이 아니라 타락 등으로 붙은 분리 불가 가치다.
# 최대치는 top_bases implicit 원문 기준이다(예: 막기 확률 육척봉·부적
# +(12—18)/(14—18)%, 공격 속도 화살통 (7—10)%, 치명타 명중 확률
# 화살통 (20—30)%, 생명력 갑옷 +(60—80), 최대 퀄리티 균열 반지 +25%).
_BEYOND_BASE_IMPLICIT_CHECKS = tuple(
    (re.compile(pat), float(maximum))
    for pat, maximum in (
        (r"막기 확률 \+(\d+(?:\.\d+)?)%", 18),
        (r"공격 속도 (\d+(?:\.\d+)?)% 증가", 10),
        (r"시전 속도 (\d+(?:\.\d+)?)% 증가", 10),
        (r"스킬 속도 (\d+(?:\.\d+)?)% 증가", 12),
        (r"치명타 명중 확률 (\d+(?:\.\d+)?)% 증가", 30),
        (r"일반 정확도 (\d+(?:\.\d+)?)% 증가", 30),
        (r"정확도 \+(\d+(?:\.\d+)?)(?!%)", 160),
        (r"마나 재생 속도 (\d+(?:\.\d+)?)% 증가", 50),
        (r"격노 최대치 \+(\d+(?:\.\d+)?)", 10),
        (r"소환수가 주는 피해 (\d+(?:\.\d+)?)% 증가", 50),
        (r"어둠 최대치 \+(\d+(?:\.\d+)?)", 7),
        (r"재사용 대기시간 회복 속도 (\d+(?:\.\d+)?)% 증가", 25),
        (r"화살 속도 (\d+(?:\.\d+)?)% 증가", 30),
        (r"최대 퀄리티 \+(\d+(?:\.\d+)?)%", 25),
        (r"최대 룬 수호 \+(\d+(?:\.\d+)?)", 40),
        (r"생명력 최대치 \+(\d+(?:\.\d+)?)(?!%)", 80),
        (r"에너지 보호막 최대치 \+(\d+(?:\.\d+)?)(?!%)", 30),
        (r"정신력 (\d+(?:\.\d+)?)% 증가", 12),
        (r"호신부의 효과 (\d+(?:\.\d+)?)% 증가", 25),
        (r"에너지 보호막 재충전 속도 (\d+(?:\.\d+)?)% 증가", 25),
        (r"원소 상태 이상 한계치 (\d+(?:\.\d+)?)% 증가", 40),
        (r"기절 축적 (\d+(?:\.\d+)?)% 증가", 50),
        (r"기절 한계치 (\d+(?:\.\d+)?)% 증가", 40),
        (r"근접 타격 범위 (\d+(?:\.\d+)?)% 증가", 16),
        (r"중독의 강도 (\d+(?:\.\d+)?)% 증가", 25),
        (r"(\d+(?:\.\d+)?)%의 확률로 힘줄 절단", 20),
        (r"(\d+(?:\.\d+)?)% 확률로 연쇄", 35),
        (r"투사체 개수 (\d+(?:\.\d+)?)% 증가", 50),
        (r"관통할 초과 확률 \+(\d+(?:\.\d+)?)%", 100),
        (r"모든 능력치 \+(\d+(?:\.\d+)?)", 12),
        (r"최대 생명력 (\d+(?:\.\d+)?)% 증가", 6),
        (r"카오스 피해 (\d+(?:\.\d+)?)% 증가", 23),
        (r"1초마다 생명력 (\d+(?:\.\d+)?) 재생", 4),
        (r"1초마다 생명력의 (\d+(?:\.\d+)?)% 재생", 2.5),
        (r"받는 피해의 (\d+(?:\.\d+)?)%를 생명력 대신 마나로 소모", 10),
        (r"비전 쇄도 효과 (\d+(?:\.\d+)?)% 증가", 35),
        (r"회피의 (\d+(?:\.\d+)?)%를 추가 방어도로 획득", 8),
        (r"방어도의 \+(\d+(?:\.\d+)?)%가 원소 피해에도 적용", 25),
        (r"받은 피해의 (\d+(?:\.\d+)?)%를 생명력으로 회생", 14),
        (r"일시적 소환수 스킬 제한 \+(\d+(?:\.\d+)?)", 2),
        # 영문 표기(감사 36차와 같은 원칙으로 맞춘다).
        (r"\+(\d+(?:\.\d+)?)% to block chance", 18),
        (r"(\d+(?:\.\d+)?)% increased attack speed", 10),
        (r"(\d+(?:\.\d+)?)% increased cast speed", 10),
        (r"(\d+(?:\.\d+)?)% increased skill speed", 12),
        (r"(\d+(?:\.\d+)?)% increased critical hit chance", 30),
        (r"(\d+(?:\.\d+)?)% increased global accuracy", 30),
        (r"\+(\d+(?:\.\d+)?) to accuracy rating", 160),
        (r"(\d+(?:\.\d+)?)% increased mana regeneration", 50),
        (r"\+(\d+(?:\.\d+)?) to maximum rage", 10),
        (r"minions deal (\d+(?:\.\d+)?)% increased damage", 50),
        (r"\+(\d+(?:\.\d+)?) to maximum darkness", 7),
        (r"(\d+(?:\.\d+)?)% increased cooldown recovery", 25),
        (r"(\d+(?:\.\d+)?)% increased arrow speed", 30),
        (r"maximum quality[^0-9]*\+?(\d+(?:\.\d+)?)%", 25),
        (r"\+(\d+(?:\.\d+)?) to maximum runic ward", 40),
        (r"\+(\d+(?:\.\d+)?) to maximum life(?!%)", 80),
        (r"\+(\d+(?:\.\d+)?) to maximum energy shield(?!%)", 30),
        (r"(\d+(?:\.\d+)?)% increased spirit", 12),
        (r"(\d+(?:\.\d+)?)% increased effect of charms", 25),
        (r"(\d+(?:\.\d+)?)% increased energy shield recharge", 25),
        (r"(\d+(?:\.\d+)?)% increased elemental ailment threshold", 40),
        (r"(\d+(?:\.\d+)?)% increased stun buildup", 50),
        (r"(\d+(?:\.\d+)?)% increased stun threshold", 40),
        (r"(\d+(?:\.\d+)?)% increased melee strike range", 16),
        (r"(\d+(?:\.\d+)?)% increased magnitude of poison", 25),
        (r"(\d+(?:\.\d+)?)% chance to maim", 20),
        (r"(\d+(?:\.\d+)?)% chance to chain", 35),
        (r"(\d+(?:\.\d+)?)% chance to pierce", 100),
        (r"\+(\d+(?:\.\d+)?) to all attributes", 12),
        (r"(\d+(?:\.\d+)?)% increased maximum life", 6),
        (r"(\d+(?:\.\d+)?)% increased chaos damage", 23),
        (r"regenerate (\d+(?:\.\d+)?) life per second", 4),
        (r"(\d+(?:\.\d+)?)% of life regenerated per second", 2.5),
    )
)
# 반지 고정 속성 물리 플랫은 (6—9)~(11—15) 추가라 평균 최대 12다.
_BEYOND_BASE_FLAT_KO_RE = re.compile(
    r"공격 시 물리 피해 (\d+(?:\.\d+)?)~(\d+(?:\.\d+)?) 추가")
_BEYOND_BASE_FLAT_EN_RE = re.compile(
    r"adds (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?) physical damage to attacks")


def _beyond_base_implicit_value(s, low):
    """베이스 고정 속성 최대치를 넘는 수치인지.

    감사 37차: 룰셋 top_bases 기준 이동 속도 고정 속성은 갑옷
    5%뿐이고 정신력 flat 고정 속성은 갑옷 +(20—30)·목걸이
    +(10—15)가 최대다. 그 이상은 베이스 기본값이 아니라 타락
    등으로 붙은 분리 불가 가치라 강한 고정 속성으로 본다.

    감사 38차: 같은 원칙이 이동 속도·정신력에만 적용돼 있었다.
    막기 확률 +25%·공격 속도 15%·치명타 명중 확률 40%·생명력
    최대치 +100처럼 top_bases 고정 속성 최대치를 넘는 다른 개념도
    명시 옵션이 약하면 0점 C(버림)였다. 개념별 베이스 최대치를
    넘는 수치만 강한 고정 속성으로 인정하고, 베이스 범위 안
    수치(막기 +18%·공격 속도 10% 등)는 기존 명시 총점 15점
    조건을 유지해 후보 폭증을 막는다.
    """
    m = _MS_IMPLICIT_KO_RE.search(s) or _MS_IMPLICIT_EN_RE.search(low)
    if m and float(m.group(1)) >= 10:
        return True
    m = _SPIRIT_IMPLICIT_KO_RE.search(s) or _SPIRIT_IMPLICIT_EN_RE.search(low)
    if m and int(m.group(1)) > 30:
        return True
    for pattern, maximum in _BEYOND_BASE_IMPLICIT_CHECKS:
        m = pattern.search(s) or pattern.search(low)
        if m and float(m.group(1)) > maximum:
            return True
    m = _BEYOND_BASE_FLAT_KO_RE.search(s) or _BEYOND_BASE_FLAT_EN_RE.search(low)
    return bool(m) and (float(m.group(1)) + float(m.group(2))) / 2.0 > 12


def _strong_implicit_lines(lines):
    """명시 옵션 총점과 무관하게 B 하한 대상인 강한 고정 속성 줄.

    감사 20차(거짓 음성): 추가 저주·스킬 레벨·최대 저항·추가 화살/투사체·
    스킬 슬롯 고정 속성(주로 타락 고정 속성)은 가격을 만드는 개념인데,
    고정 속성 하한 키워드 목록에 없거나(추가 저주·스킬 레벨·최대 저항)
    명시 옵션 총점 15점 조건에 걸려(추가 투사체·스킬 슬롯) 명시 옵션이
    약하면 0점 C(버림)가 됐다. 호신부 슬롯 3개(감사 19차)와 같은 원칙으로
    총점·희귀도·전용 판정 무관하게 하한 대상이다. 흔한 베이스 고정 속성
    (단일 저항·정신력 등)은 기존 15점 조건을 유지해 후보 폭증을 막는다.
    감소·페널티 줄은 제외한다.

    감사 21차(거짓 음성): 같은 개념의 표기 변형이 정규식에서 빠져 있었다.
    `모든 스킬 젬 레벨 +1`(젬 삽입), `최대 화염 저항 +3%`·`모든 원소 저항
    최대치 +1%`(원소명/최대치 표기), `저주 제한 +1`, `투사체 1개 추가
    발사`, 숫자 없는 `동결 면역` 고정 속성은 명시 옵션이 약하면 여전히
    0점 C였다. 개념은 감사 20차와 같으므로 표기만 넓힌다.

    감사 22차(거짓 음성): 감소 줄 일괄 제외 때문에 유형별 받는 피해
    감소(`받는 원소 피해 10% 감소`)·적 저항 감소 고정 속성이, 적 디버프
    (`주변 적들이 받는 피해 10% 증가`)와 함께 강한 고정 속성에서 빠져
    명시 옵션이 약하면 C였다. 이로운 감소는 제외하지 않는다.

    감사 23차(거짓 음성): 제한·횟수형 개념(음영/징표 제한, 볼트 추가
    장전, 유탄 재사용 횟수)은 저주 제한·스킬 슬롯과 같은 부류인데
    강한 고정 속성 목록에 없어, 고정 속성으로 붙으면 명시 옵션이
    약할 때 C였다.

    감사 24차(거짓 음성): 이로운 감소 고정 속성 중 유형별 받는 피해
    감소·적 디버프(22차)만 강한 목록에 있고, 상태 이상 지속시간 감소·
    치명타 피해 보너스 감소·이동 속도 페널티 감소는 빠져 있어 고정
    속성으로 붙으면 명시 옵션이 약할 때 C였다.

    감사 25차(거짓 음성): 저항·생명력 등 넓은 코어 개념은 흔한
    베이스 고정 속성이라 15점 조건을 유지하지만, 상위 티어 수치
    (`화염 저항 +45%` 고정 속성 등)는 베이스 기본값이 아니라
    타락 등으로 붙은 분리 불가 가치라 총점과 무관하게 하한
    대상이다(_is_high_value_broad_line 기준값 참조).

    감사 37차(거짓 음성): 이동 속도·정신력 고정 속성은 가치
    목록에 있어도 명시 총점 15점 조건에 걸려, 명시 옵션이 약하면
    C(버림)였다(예: 이동 속도 15% 고정 속성 장화 + 힘 +5,
    정신력 +50 고정 속성 목걸이 + 힘 +5). 룰셋 top_bases 기준
    베이스 고정 속성의 이동 속도는 갑옷 5%가 전부이고 정신력
    flat은 갑옷 +(20—30)·목걸이 +(10—15)가 최대라, 이동 속도
    10% 이상·정신력 +31 이상 고정 속성은 베이스 기본값이 아니라
    타락 등으로 붙은 분리 불가 가치다(인챈트 이동 속도는 이미
    14차에서 총점 무관 하한). 베이스 범위 안 수치(갑옷 이동
    속도 5%·정신력 +30 이하)는 기존 15점 조건을 유지한다.

    감사 38차(거짓 음성): 베이스 최대치 초과 원칙(37차)을 다른
    개념으로 넓힌다. 막기 확률·속도·치명타·생명력 등 top_bases
    고정 속성 최대치를 넘는 수치는 _beyond_base_implicit_value
    표로 같은 하한을 적용한다.
    """
    out = []
    for ln in lines or []:
        s = str(ln)
        low = s.lower()
        if any(k in low for k in ("감소", "페널티", "reduced", "penalty")):
            if not _is_beneficial_reduction(s, low):
                continue
        if (
            any(k in s for k in (
                "추가 저주", "추가 화살", "추가 투사체", "스킬 슬롯",
                "면역",
            ))
            or re.search(r"스킬\s*(?:젬\s*)?레벨\s*\+", s)
            or re.search(
                r"최대\s*(?:화염|냉기|번개|카오스|원소)?\s*저항\s*\+", s)
            or re.search(r"저항\s*최대치\s*\+", s)
            or re.search(r"저주\s*제한\s*\+", s)
            or re.search(r"(?:음영|징표)\s*제한\s*\+", s)
            or re.search(r"볼트.*추가\s*장전", s)
            or re.search(r"유탄.*재사용\s*횟수\s*\+", s)
            or re.search(r"투사체.*추가.*발사", s)
            or re.search(
                r"받는\s*(?:원소|카오스|물리|치명타)?\s*피해.*감소", s)
            or re.search(r"적.*받는\s*피해.*증가", s)
            or re.search(r"적의.*저항.*감소", s)
            or re.search(
                r"플레이어에게 적용되는.*지속시간.*감소", s)
            or re.search(r"명중의 치명타 피해 보너스.*감소", s)
            or re.search(r"이동 속도 페널티.*감소", s)
            or re.search(r"duration on you", low)
            or re.search(r"hits against you.*reduced", low)
            or re.search(r"reduced movement speed penalty", low)
            or any(k in low for k in (
                "additional curse", "additional arrow",
                "additional projectile", "skill slot",
                "immune", "immunity", "curse limit",
            ))
            or re.search(r"level of all .*skills?\s*\+", low)
            or re.search(r"\+\d+\s+to level of all", low)
            or re.search(r"maximum .*resistance\s*\+", low)
            # 감사 36차: 영문 최대 저항은 `+2% to all Maximum
            # Elemental Resistances`처럼 수치가 앞에 오고 복수형이라
            # 위 정규식에 안 걸렸고, 적 디버프·받는 피해 감소 영문
            # 표기도 강한 고정 속성에서 빠져 있었다(한국어는 22차).
            or re.search(r"maximum .*resistances?", low)
            or re.search(r"enemies take .*increased damage", low)
            or re.search(r"reduced .*damage taken", low)
            or re.search(r"damage taken.*reduced", low)
            # 감사 37차: 베이스 고정 속성 최대치(갑옷 이동 속도 5%,
            # 정신력 flat +30)를 넘는 수치는 분리 불가 가치다.
            or _beyond_base_implicit_value(s, low)
            or _is_high_value_broad_line(s)
            or s in _max_charm_slot_lines([s])
        ):
            out.append(s)
    return out


_COMMON_IMPLICIT_KO_KEYWORDS = (
    "추가 투사체", "스킬 슬롯", "호신부 슬롯 3", "정신력",
    "모든 원소 저항", "카오스 저항", "막기 확률", "투사체 개수",
    "확률로 연쇄", "중독 효과 개수", "힘줄 절단", "중독의 강도",
    "공격 속도", "시전 속도", "스킬 속도", "볼트 속도", "화살 속도",
    "치명타", "재사용 대기시간", "어둠 최대치", "모든 능력치",
    "이동 속도", "최대 생명력", "정확도", "관통", "마나 재생",
    "스킬 부여", "속성 부여의 최대 개수", "속성 부여 가능",
    "최대 퀄리티", "격노", "소환수", "스킬 제한", "주입 수치",
    "추가 파생", "투사체 2배", "여진", "방어구 파괴", "호신부 효과",
    "재충전", "상태 이상 한계치", "기절 축적", "근접 타격 범위",
    "함성", "보석 박힘", "룬 수호", "매복",
)
# 감사 39차: 위 한국어 일반 고정 속성 목록의 영문 대응 개념이다.
# 강한 고정 속성(20·37·38차)과 미해석 키워드(36차)는 영문을 맞췄지만,
# 베이스 범위 안 수치에 명시 총점 15점 조건을 거는 일반 고정 속성
# 하한은 한국어 키워드만 봐서, 영문 생명력 +40·공격 속도 10%·
# 정신력 +15·이동 속도 5%·막기 확률 +18% 고정 속성은 명시 코어
# T2(22점)와 붙어도 C(버림)였다. 개념만 영문으로 맞추고 15점
# 조건과 제외(호신부 슬롯 1~2개·생명력 flat +29 이하)는 유지한다.
_COMMON_IMPLICIT_EN_RE = re.compile(
    r"additional projectiles?|skill slots?|has 3 charm slots?|\bspirit\b|"
    r"all elemental resistances|chaos resistance|block chance|"
    r"number of projectiles|chance to chain|"
    r"additional instance of your poison|\bmaim\b|magnitude of poison|"
    r"attack speed|cast speed|skill speed|bolt speed|arrow speed|"
    r"projectile speed|\bcritical\b|cooldown|maximum darkness|"
    r"all attributes|movement speed|increased maximum life|"
    r"\baccuracy\b|pierc(?:e|ing)|mana regeneration|grants skill|"
    r"maximum number of (?:prefix|suffix) modifiers|"
    r"can be enchanted|ring enchantment|maximum quality|\brage\b|"
    r"\bminions?\b|skill limit|infusion|\bfissures?\b|"
    r"projectiles to double|double projectiles|aftershock|"
    r"(?:armour|armor) destruction|destroy (?:armour|armor)|"
    r"effect of charms|\brecharge\b|ailment threshold|stun buildup|"
    r"melee strike range|\bwarcries?\b|socketed gem|runic ward|\bambush\b",
    re.I,
)
_LIFE_IMPLICIT_KO_RE = re.compile(r"생명력 최대치 \+(\d+)")
_LIFE_IMPLICIT_EN_RE = re.compile(r"\+(\d+) to maximum life\b", re.I)


def _valuable_common_implicit_lines(lines, implicit_res_total=0):
    """명시 총점 15점 조건으로 B 하한 대상인 일반 고정 속성 줄.

    강한 고정 속성(_strong_implicit_lines)은 호출부에서 15점 조건을
    면제하므로 여기서도 함께 반환한다. 단일 저항은 고정 속성 저항
    총합 20% 이상일 때만, 생명력 flat은 상위 롤(+30 이상)만 인정한다
    (감사 8·33차). 영문 표기도 같은 개념·같은 조건으로 본다(감사 39차).
    """
    lines = [str(ln) for ln in (lines or [])]
    strong = set(_strong_implicit_lines(lines))
    out = []
    for ln in lines:
        low = ln.lower()
        life = _LIFE_IMPLICIT_KO_RE.search(ln) or _LIFE_IMPLICIT_EN_RE.search(ln)
        if (
            any(k in ln for k in _COMMON_IMPLICIT_KO_KEYWORDS)
            or _COMMON_IMPLICIT_EN_RE.search(ln)
            or ln in strong
            or (
                ("저항" in ln or "resistance" in low)
                and float(implicit_res_total or 0) >= 20
            )
            or (life and int(life.group(1)) >= 30)
        ):
            out.append(ln)
    return out


def _valuable_rune_lines(lines):
    """소켓에 박힌 영혼 핵(결속) 룬 줄만 반환한다.

    감사 15차(거짓 음성): 룬 줄은 저항 총합 표시 외 점수에 전혀 들어가지
    않아, 명시 옵션이 약하면 비싼 영혼 핵이 박힌 아이템도 C(버림)가 됐다
    (예: `지정사수 속성 부여 가능 (rune)` + `결속됨: 투사체 피해 20% 증가`
    장갑이 0점 C). 룬은 교체하면 기존 것이 파괴돼 분리해 팔 수 없으므로
    가치가 아이템에 묶여 있다 — 인챈트(감사 14차)와 같은 취급이다.
    단, 일반 룬(저항·생명력 등)은 싸고 흔해 전부 하한을 걸면 후보가
    폭증하므로 제외한다. 영혼 핵은 `결속됨:`/`Bonded:` 줄이 함께 붙는
    것으로 구분하고, 그 줄과 속성 부여 줄을 근거로 반환한다.
    """
    lines = [str(ln) for ln in (lines or []) if str(ln).strip()]
    bonded = [
        ln for ln in lines
        if ln.strip().startswith("결속됨:")
        or ln.strip().lower().startswith("bonded:")
    ]
    if not bonded:
        return []
    grants = [
        ln for ln in lines
        if ln not in bonded
        and ("속성 부여 가능" in ln or ln.strip().lower().startswith("grants "))
    ]
    return grants + bonded


# 감사 28차(거짓 음성): 홈 하한(15차)은 2홈 이상만 걸려 있어, 원래 홈이
# 없는 슬롯(반지·목걸이·허리띠·화살통)에 타락 등으로 홈 1개가 붙은
# 아이템은 명시 옵션이 약하면 C(버림)였다. 무기·방어구의 1홈은 흔해서
# 제외하지만, 홈 없는 슬롯의 1홈은 그 자체가 분리 불가 가치다.
_NO_SOCKET_CLASSES = frozenset({"Rings", "Amulets", "Belts", "Quivers"})


def _socket_floor_value(item, canonical=None):
    """홈 하한 대상이면 홈 수를, 아니면 None을 반환한다.

    canonical이 None인 전용 판정(주얼·플라스크/호신부·경로석/서판)은
    전부 원래 홈이 없는 종류라 1홈부터 하한 대상이다.
    """
    sockets = (item or {}).get("sockets")
    if sockets is None:
        return None
    if sockets >= 2:
        return sockets
    if sockets >= 1 and (canonical is None or canonical in _NO_SOCKET_CLASSES):
        return sockets
    return None


def _quality_floor_value(item):
    """퀄리티 하한 대상이면 퀄리티를, 아니면 None을 반환한다.

    감사 17차: 퀄리티 20 초과는 분리 불가 가치라 하한 대상이고 20 이하는
    흔해서 제외했다. 단, 촉매 퀄리티(`퀄리티 (생명력 속성): +20%`)는
    종류가 괄호로 붙어 일반 퀄리티와 구분되며, 최대치 20%까지 올리는 데
    촉매 여러 개가 들어 가치가 아이템에 묶인다. 촉매 퀄리티 20%는
    명시 옵션이 약해도 C(버림)로 내리지 않는다. 일반 퀄리티 20%는
    기존대로 제외한다.
    """
    quality = (item or {}).get("quality")
    if quality is None:
        return None
    if quality > 20:
        return quality
    if quality >= 20 and (item or {}).get("quality_type"):
        return quality
    return None


def _weapon_dps_floor_value(weapon_dps, category):
    """무기 DPS 하한 대상이면 총 DPS를, 아니면 None을 반환한다.

    감사 40차(거짓 음성): 헤더 무기 DPS는 낮은 DPS 상한(<120 B·
    <200 A)에만 쓰이고 하한으로는 안 쓰여, 명시 옵션이 점수표에서
    약하게 잡히는 무기(잡옵션만 남은 고베이스·퀄리티 무기 등)는
    총 DPS 675여도 0점 C(버림)였다. 거래소에서는 DPS 구간 자체가
    가격을 만드는 축이라(2026-12-20 실측: 활 400대 매물 15~30카오스,
    500대 약 1신성), 물리 무기(weapon_phys) 총 DPS 400 이상은
    명시 옵션 총점과 무관하게 시세 검색 후보(B)로 남긴다. 주문
    무기(마법봉·지팡이·셉터)는 DPS가 가치가 아니므로 제외하고,
    400 미만은 흔해서 기존대로 제외한다(후보 폭증 방지).
    """
    if category != "weapon_phys" or not weapon_dps:
        return None
    try:
        total = float(weapon_dps.get("total") or 0)
    except (TypeError, ValueError, AttributeError):
        return None
    return total if total >= 400 else None


def _defence_floor_value(defence_ratio, canonical, armour_classes):
    """방어 헤더 하한 대상이면 상위 베이스 대비 비율을, 아니면 None.

    감사 45차(거짓 음성): 헤더 방어 수치는 낮은 베이스 상한
    (비율 0.4/0.65)에만 쓰이고 하한으로는 안 쓰여, 방어 옵션 자체는
    점수표에서 서포트·감쇠로 약하게 잡히는 고방어 장비는 방어도
    2000 갑옷(상위 베이스 496의 4배)·ES 900 갑옷(153의 5.9배)도
    0점 C(버림)였다. 무기 DPS 하한(감사 40차)과 같은 이유로,
    방어 부위 헤더 수치가 상위 베이스 최대치의 2.5배 이상이면
    방어 구간 자체가 가격 축이라 B 하한으로 남긴다. 2.5배 미만
    (방어% 한 줄 수준)은 흔해서 기존대로 제외한다.
    """
    if canonical not in (armour_classes or []):
        return None
    if not _is_finite_number(defence_ratio):
        return None
    return float(defence_ratio) if float(defence_ratio) >= 2.5 else None


def _fractured_floor_lines(item, contributions):
    """분열로 고정된 코어/서포트 T1~T2 옵션 줄만 반환한다.

    감사 29차(거짓 음성): 분열 옵션은 나머지 옵션을 다시 굴려도
    그대로 남아 제작 베이스 가치가 아이템에 묶이는데, 점수는 현재
    옵션 조합만 봐서 나머지 옵션이 약하면 분열 코어 T2(예: 활 물리
    피해 165% 증가 T2 + 잡옵션 22점)도 C(버림)였다. 단독 코어
    T2는 원래 B 승격 대상이 아니지만, 분열된 T2는 재굴림으로
    살릴 수 있는 고정 옵션이라 인챈트·영혼 핵(감사 14·15차)과
    같은 분리 불가 가치로 본다. 짝 조건 게이트(정신력% T1)나
    슬롯 가중치 할인(화살통 관통 T1)에 막힌 경우도 마찬가지다.
    서포트 T1~T2와 아키타입 표 밖(other) T1~T2(마법봉 저주 강도
    등 주문 서포트)도 같은 이유로 포함하되, 무효(dead) 옵션과
    T3 이하 저티어 분열은 후보 폭증 방지 위해 제외한다.
    """
    item = item or {}
    fractured_texts = set()
    for ln in item.get("fractured_lines") or []:
        fractured_texts.add(_normalized_mod_line(str(ln)))
    mod_lines = item.get("mod_lines") or []
    for ln, meta in zip(mod_lines, item.get("mod_line_meta") or []):
        if isinstance(meta, dict) and meta.get("fractured"):
            fractured_texts.add(_normalized_mod_line(str(ln)))
    out = []
    for c in contributions or []:
        if not isinstance(c, dict):
            continue
        role = c.get("role")
        if role not in ("core", "support", "other"):
            continue
        try:
            tier = int(c.get("tier") or 99)
        except (TypeError, ValueError):
            continue
        if tier > 2:
            continue
        if role != "other" and float(c.get("points") or 0) <= 0 \
                and float(c.get("credited") or 0) <= 0:
            continue
        lines = [str(ln) for ln in (c.get("lines") or []) if str(ln).strip()]
        if not lines:
            continue
        if c.get("fractured") or any(
            _normalized_mod_line(ln) in fractured_texts
            for ln in lines
        ):
            out.append(" / ".join(lines))
    return out


def _state_badges(item):
    """타락·분열·축성·복제 상태 배지(등급과 분리해 표시)."""
    item = item or {}
    blocked = bool(item.get("corrupted") or item.get("sanctified") or item.get("mirrored"))
    badges = []
    if item.get("corrupted"):
        badges.append("타락(제작 불가)")
    if item.get("fractured"):
        badges.append("분열(고정%s)" % ("" if blocked else " · 제작 가능"))
    if item.get("sanctified"):
        badges.append("축성")
    if item.get("mirrored"):
        badges.append("복제(제작 불가)")
    return badges


def _label_with_badges(label, badges):
    badges = [b for b in (badges or []) if b and b not in label]
    return ("%s · %s" % (label, " / ".join(badges))) if badges else label


def _join_display_parts(parts, sep=" · "):
    """빈 조각을 빼고 표시 문구를 잇는다(끝에 구분자만 남는 표시 방지)."""
    return sep.join(str(p) for p in (parts or []) if p not in (None, ""))


def _item_display_name(res):
    item = (res or {}).get("item") or {}
    return item.get("base") or item.get("name") or "알 수 없음"


def _item_display_class(res):
    item = (res or {}).get("item") or {}
    return (
        class_display_name((res or {}).get("canonical_class"))
        or item.get("item_class")
        or "종류 미상"
    )


def _item_display_ilvl(res):
    item = (res or {}).get("item") or {}
    ilvl = item.get("item_level")
    return ilvl if ilvl is not None else "?"


def _dedicated_key_options(contributions, limit=2):
    """전용 판정 기여점수 상위 핵심 옵션(등급 확정 후 다시 뽑을 수 있게 분리)."""
    ranked = sorted(
        (c for c in (contributions or []) if float(c.get("credited") or 0) > 0),
        key=lambda c: -float(c["credited"]),
    )[:limit]
    opts = []
    for c in ranked:
        line = str(c.get("line") or c.get("label") or c.get("family") or "")
        label = c.get("label") or c.get("family") or line
        opts.append({
            "family": label,
            "families": [label],
            "tier": c.get("pseudo_tier") or c.get("tier"),
            "role": c.get("role") or "core",
            "credited": c["credited"],
            # 한국어 매핑 재점검: 영문 원문 줄을 잘라 핵심 라벨로 쓰지 않는다.
            # 한국어 원문은 기존대로, 영문은 한국어 표시명 + 수치로 요약.
            "label": _concise_key_label(label, [line]) if line else label,
            "lines": [line] if line else [],
        })
    return opts


def _refresh_dedicated_key_options(out):
    """하한으로 C→B가 된 뒤 핵심 옵션을 최종 등급 기준으로 다시 채운다.

    전용 판정은 C일 때 핵심 옵션을 비워 두므로, 분리 불가 가치 하한으로
    B가 되면 오버레이·판정 사유가 '핵심 없음'으로 남았다(표시 불일치).
    """
    if out.get("grade") not in ("S", "A", "B"):
        return out
    contributions = out.get("score_contributions")
    if contributions is None and isinstance(out.get("score"), dict):
        contributions = out["score"].get("contributions")
    key_opts = _dedicated_key_options(contributions)
    out["key_options"] = key_opts
    out["key_summary"] = format_key_options(key_opts)
    if isinstance(out.get("score"), dict):
        out["score"]["key_options"] = key_opts
        out["score"]["key_summary"] = out["key_summary"]
    return out


def _dedicated_base_floor_label(out):
    """감사 43차: 일반 등급이면 B/A인 전용 베이스의 표시명, 아니면 None.

    경로석 13등급 이상(일반 B, 16등급 A)과 다이아몬드 주얼(일반 B)은
    베이스 자체가 제작/판매 재료 가치라, 매직·희귀 옵션이 약하거나
    위험 옵션뿐이어도 그 가치가 사라지지 않는다(카오스 재굴림·제작
    베이스·판매). 그런데 옵션 점수만 보면 전부 C(버림)였다.
    일반 등급은 전용 판정이 이미 베이스로 판정하므로 제외하고,
    플라스크·호신부처럼 매직 저롤이 흔하고 재굴림이 어려운 베이스와
    낮은 등급 경로석·일반 주얼 베이스는 후보 폭증을 막으려 제외한다.
    """
    if (out.get("item") or {}).get("rarity") not in ("magic", "rare"):
        return None
    wt = out.get("waystone_tablet") or {}
    if wt.get("kind") == "waystone" and (wt.get("tier") or 0) >= 13:
        return "%d등급 경로석 베이스" % wt["tier"]
    jewel = out.get("jewel") or {}
    if normalize_text_ws(str(jewel.get("base") or "")).lower() in (
            "다이아몬드", "diamond"):
        return "다이아몬드 주얼 베이스"
    return None


def _apply_dedicated_separable_floors(item, out, include_enchant=True):
    """전용 판정(주얼·플라스크/호신부·경로석/서판) 결과에 분리 불가 가치 하한 적용.

    감사 18차(거짓 음성): 인챈트(14차)·영혼 핵 룬/2홈(15차)·퀄리티 20
    초과(17차) B 하한은 일반 장비 최종 경로에만 걸려 있어, 전용 판정으로
    빠지는 주얼·플라스크·경로석은 같은 가치가 있어도 C(버림)가 됐다
    (예: 퀄리티 25 주얼, 인챈트 붙은 플라스크, 퀄리티 30 경로석).
    전용 점수에 안 들어가는 가치라는 점은 일반 장비와 같으므로 하한을
    통일한다. 단, 경로석·서판 인챈트는 보상 점수에 이미 들어가므로
    호출 쪽에서 include_enchant=False로 제외해 이중 계산을 막는다.
    제작 잠김(blocked) 상태에서도 하한은 적용하고 행동 안내는 유지한다
    (감사 14~16차와 같은 원칙).
    """
    if out.get("grade") != "C":
        return out
    floors = []  # (out 키, 값, 사유 문구, verdict 라벨)
    if include_enchant:
        valuable_enchant = _valuable_enchant_lines(item.get("enchant_lines") or [])
        if valuable_enchant:
            floors.append((
                "enchant_floor", valuable_enchant,
                "인챈트 하한 적용: %s — 인챈트 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
                % " | ".join(valuable_enchant),
                "인챈트 하한",
            ))
    valuable_rune = _valuable_rune_lines(item.get("rune_lines") or [])
    if valuable_rune:
        floors.append((
            "rune_floor", valuable_rune,
            "룬 하한 적용: %s — 영혼 핵 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(valuable_rune),
            "룬 하한",
        ))
    # 감사 20차: 강한 고정 속성(추가 저주·최대 저항 등)도 전용 판정
    # 점수에 안 들어가므로 같은 하한을 적용한다.
    strong_implicit = _strong_implicit_lines(item.get("implicit_lines") or [])
    if strong_implicit:
        floors.append((
            "implicit_floor", strong_implicit,
            "고정 속성 하한 적용: %s — 베이스 고정 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(strong_implicit),
            "고정 속성 하한",
        ))
    # 감사 28차: 전용 판정 종류는 원래 홈이 없어 1홈부터, 촉매 퀄리티
    # 20%도 하한 대상이다(_socket_floor_value/_quality_floor_value 참조).
    sockets = _socket_floor_value(item)
    if sockets is not None:
        floors.append((
            "socket_floor", sockets,
            "홈 하한 적용: 홈 %d개 — 홈 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % sockets,
            "홈 하한",
        ))
    quality = _quality_floor_value(item)
    if quality is not None:
        floors.append((
            "quality_floor", quality,
            "퀄리티 하한 적용: 퀄리티 +%s%% — %s 퀄리티 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % (_fmt_pts(quality),
               "촉매" if item.get("quality_type") and quality <= 20 else "20 초과"),
            "퀄리티 하한",
        ))
    # 감사 29차: 분열 코어/서포트 T1~T2도 전용 판정 점수에 제작
    # 베이스 가치가 안 들어가므로 같은 하한을 적용한다. 단, 낮은
    # 베이스/등급/잔여 횟수 게이트 상한 C는 의도된 정책이라
    # 분열 하한이 덮지 않는다(판정 불가 하한과 같은 취급).
    score = out.get("score") if isinstance(out.get("score"), dict) else {}
    if score.get("base_cap") != "C" and score.get("gate_cap") != "C":
        fractured = _fractured_floor_lines(
            item, out.get("score_contributions") or [])
        if fractured:
            floors.append((
                "fractured_floor", fractured,
                "분열 하한 적용: %s — 분열 고정 옵션의 제작 베이스 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
                % " | ".join(fractured),
                "분열 하한",
            ))
    # 감사 43차: 일반 등급이면 B/A인 전용 베이스(13등급+ 경로석·
    # 다이아몬드 주얼)는 매직·희귀 옵션이 약해도 베이스 가치가
    # 남으므로 B 하한. 낮은 베이스 게이트 상한 C 대상은 위 조건에
    # 걸리지 않아 의도된 정책이 그대로 유지된다.
    base_floor = _dedicated_base_floor_label(out)
    if base_floor:
        floors.append((
            "base_floor", base_floor,
            "베이스 하한 적용: %s — 일반 등급이면 보관 대상인 베이스라 "
            "옵션이 약해도 C(버림) 금지, B(시세 검색 후보)로 올림" % base_floor,
            "베이스 하한",
        ))
    if not floors:
        return out
    out["grade"] = "B"
    _refresh_dedicated_key_options(out)
    label = out.get("grade_label") or ""
    if GRADE_LABELS_UI["C"] in label:
        out["grade_label"] = label.replace(
            GRADE_LABELS_UI["C"], GRADE_LABELS_UI["B"], 1)
    else:
        out["grade_label"] = GRADE_LABELS_UI["B"]
    for key, value, reason, _label in floors:
        out[key] = value
        if isinstance(out.get("score"), dict):
            out["score"][key] = value
        out.setdefault("reasons", []).append(reason)
    verdict = out.get("verdict_reason") or ""
    if out.get("key_summary"):
        verdict = verdict.replace("핵심 없음", out["key_summary"], 1)
    if verdict.startswith("C등급"):
        verdict = "B등급" + verdict[len("C등급"):]
    floor_labels = " / ".join(f[3] for f in floors)
    out["verdict_reason"] = (
        "%s · %s" % (verdict, floor_labels) if verdict else "B등급 · %s" % floor_labels
    )
    if not out.get("blocked"):
        out["actions"] = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    return out


_DPS_RANGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[-~–]\s*(\d+(?:\.\d+)?)")


def compute_weapon_dps(text):
    """무기 클립보드 텍스트에서 총 DPS · 물리 DPS · 원소 DPS(· 카오스 DPS)를 계산한다."""
    if not text:
        return None
    text = _normalize_clipboard_text(text)
    phys = 0.0
    elem = 0.0
    chaos = 0.0
    aps = 0.0
    for raw_ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        ln = strip_annotation(raw_ln).strip()
        if not ln or ":" not in ln:
            continue
        label, val = ln.split(":", 1)
        label_l = label.strip().lower()
        if label_l in ("초당 공격 횟수", "attacks per second"):
            m = _NUMBER_RE.search(val)
            if m:
                aps = float(m.group(0))
            continue
        ranges = _DPS_RANGE_RE.findall(val)
        if not ranges:
            continue
        avg_sum = sum((float(a) + float(b)) / 2.0 for a, b in ranges)
        if label_l in ("물리 피해", "physical damage"):
            phys += avg_sum
        elif label_l in ("원소 피해", "화염 피해", "냉기 피해", "번개 피해", "elemental damage", "fire damage", "cold damage", "lightning damage"):
            elem += avg_sum
        elif label_l in ("카오스 피해", "chaos damage"):
            chaos += avg_sum
    if aps <= 0 or (phys + elem + chaos) <= 0:
        return None
    # 등급 경계 반올림 재점검: DPS 상한 경계(120·200)와 표시가 같은 0.5 올림을 쓴다.
    pdps = _round_half_up_places(phys * aps, 1)
    edps = _round_half_up_places(elem * aps, 1)
    cdps = _round_half_up_places(chaos * aps, 1)
    total = _round_half_up_places((phys + elem + chaos) * aps, 1)
    return {"total": total, "pdps": pdps, "edps": edps, "cdps": cdps, "aps": aps}


_QUALITY_RE = re.compile(
    r"^(?:퀄리티|Quality)(?:\s*\(([^)]*)\))?\s*:\s*\+?(\d+(?:\.\d+)?)\s*%", re.I
)
_SOCKETS_RE = re.compile(r"^(?:홈|Sockets)\s*:\s*(.+)$", re.I)
_SOCKET_LETTER_RE = re.compile(r"[A-Za-z]")
_DIGIT_RE = re.compile(r"\d")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def parse_item_text(text):
    """PoE2 Ctrl+C 클립보드 텍스트 → 구조화 dict. 한/영 라벨 모두 지원."""
    raw = _normalize_clipboard_text(text or "")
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
        "sanctified": False,
        "mirrored": False,
        "unidentified": False,
        "unidentified_tier": None,
        "fractured_lines": [],
        "rune_lines": [],
        "enchant_lines": [],
        "implicit_lines": [],
        "display_lines": [],
        "mod_lines": [],
        "mod_line_meta": [],
        "mod_groups": [],
        "copy_mode": "ctrl_c",
        "requires_line": "",
        "sections": [],
        # 퀄리티·홈은 등급 점수에 넣지 않지만(퀄리티는 올리기 쉽고 홈 부재로
        # 깎으면 거짓 음성이 된다) 파싱해 결과에 노출한다 — 감사에서
        # "미반영"으로 지적된 항목이라 최소한 보이게는 한다.
        "quality": None,
        "quality_type": None,
        "sockets": None,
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
        # 촉매 퀄리티는 `퀄리티 (생명력 속성): +20%`처럼 종류가 괄호로 붙는다.
        # 감사 28차: 종류를 버리면 촉매 퀄리티 20%와 일반 퀄리티 20%를
        # 구분할 수 없어 하한 판정이 안 되므로 quality_type에 남긴다.
        m = _QUALITY_RE.match(s) if ":" in s else None
        if m and item["quality"] is None:
            item["quality_type"] = (m.group(1) or "").strip() or None
            item["quality"] = float(m.group(2))
            continue
        m = _SOCKETS_RE.match(s) if ":" in s else None
        if m and item["sockets"] is None:
            item["sockets"] = len(_SOCKET_LETTER_RE.findall(m.group(1)))
            continue
        low = s.lower()
        if low in ("corrupted", "타락함", "타락", "타락됨"):
            item["corrupted"] = True
            continue
        if low in ("fractured", "fractured item", "분열됨", "분열된 아이템", "분열"):
            item["fractured"] = True
            continue
        if low in ("sanctified", "축성", "축성됨", "성화", "성화됨"):
            item["sanctified"] = True
            continue
        if low in ("mirrored", "복제됨", "복제"):
            item["mirrored"] = True
            continue
        m_unid = _UNIDENTIFIED_RE.match(s)
        if m_unid:
            item["unidentified"] = True
            if m_unid.group(1):
                item["unidentified_tier"] = int(m_unid.group(1))
            continue
        if "fractured" in low or "분열" in s:
            # 모드 줄에 붙은 (fractured)/분열됨 주석이나 `{ 분열된 접두어 속성 부여 … }` 헤더.
            # 상태 플래그만 여기서 세우고, 실제 분열 모드 문구는 아래 섹션 루프에서 뽑아 fractured_lines 에 넣는다
            # (헤더 문자열이 배지에 들어가지 않도록).
            item["fractured"] = True
            continue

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

    # Ctrl+Alt+C 고급 복사: `{ ... }` 블록 헤더와 그 하위 모드 줄 묶음(하이브리드 포함)
    mod_groups = []
    cur_group = None
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if _SEP_RE.match(s):
            cur_group = None
            continue
        hdr = parse_mod_header(s)
        if hdr is not None:
            cur_group = dict(hdr)
            cur_group["raw_lines"] = []
            cur_group["lines"] = []
            cur_group["ranges"] = []
            mod_groups.append(cur_group)
            continue
        if cur_group is None:
            continue
        low = s.lower()
        if low in ("corrupted", "타락함", "타락", "타락됨", "fractured", "분열됨", "분열", "mirrored", "복제됨", "복제"):
            continue
        if ":" in s or "：" in s:
            continue
        if low.startswith(("note:", "메모")):
            continue
        cleaned_raw = strip_annotation(s)
        # 헤더가 있는 블록 안의 줄은 숫자 없는 옵션(추가 저주 등)도 옵션이다.
        if not cleaned_raw:
            continue
        cur_group["raw_lines"].append(s)
        cur_group["lines"].append(strip_inline_ranges(cleaned_raw))
        cur_group["ranges"].append(extract_inline_ranges(cleaned_raw))
    if mod_groups:
        item["copy_mode"] = "ctrl_alt_c"
    # 룬/인챈트/고정 속성 그룹은 일반 명시적 옵션 매칭 대상이 아니다(별도 목록으로 분리).
    item["mod_groups"] = [g for g in mod_groups if g.get("affix") not in ("rune", "enchant", "implicit")]

    group_queue = list(mod_groups)

    # 모드 줄 추출: 숫자를 포함하고, ':' 로 시작하는 속성 줄이 아닌 줄
    # (클립보드의 속성 줄은 모두 'Quality: +20%' 처럼 콜론을 포함한다. 콜론만으로 걸러낸다.)
    ilvl_section_idx = next(
        (
            i for i, sec in enumerate(item["sections"])
            if any(_FIELD_RE["item_level"].match(x) for x in sec)
        ),
        None,
    )
    _sec_flags = [
        (
            any(_FIELD_RE["rarity"].match(x) for x in sec),
            any(_FIELD_RE["item_class"].match(x) for x in sec),
        )
        for sec in item["sections"]
    ]
    for sec_idx, sec in enumerate(item["sections"]):
        # 이름/베이스 섹션(헤더)과 필드 섹션은 건너뛴다
        sec_has_rarity, sec_has_class = _sec_flags[sec_idx]
        if sec_has_rarity or sec_has_class:
            continue
        sec_has_digit_mod = any(
            _DIGIT_RE.search(x) and ":" not in x and "：" not in x
            for x in sec
        )
        current_affix = None
        current_group_remaining = 0
        current_group_fractured = False
        current_group_desecrated = False
        current_group_crafted = False
        for ln in sec:
            s = ln.strip()
            if not s:
                continue
            low = s.lower()
            if low in ("corrupted", "타락함", "타락", "타락됨", "fractured", "분열됨", "분열", "sanctified", "축성", "축성됨", "성화", "성화됨", "mirrored", "복제됨", "복제"):
                continue
            if _UNIDENTIFIED_RE.match(s):
                # `미식별 (등급 5)`의 숫자가 옵션 줄로 새지 않게 한다(감사 13차).
                continue
            hdr = parse_mod_header(s)
            if hdr is not None:
                current_affix = hdr.get("affix")
                current_group_fractured = bool(hdr.get("fractured")) or hdr.get("affix") == "fractured"
                current_group_desecrated = bool(hdr.get("desecrated"))
                current_group_crafted = bool(hdr.get("crafted"))
                current_group_remaining = 0
                for idx, grp in enumerate(group_queue):
                    if grp.get("header") == hdr.get("header"):
                        current_group_remaining = len(grp.get("lines") or [])
                        del group_queue[idx]
                        break
                continue
            if current_group_remaining == 0:
                current_affix = None
                current_group_fractured = False
                current_group_desecrated = False
                current_group_crafted = False
            kind = line_annotation_kind(s)
            effective_kind = kind or current_affix
            is_fractured = kind == "fractured" or effective_kind == "fractured" or current_group_fractured
            if current_group_remaining > 0:
                current_group_remaining -= 1
            if effective_kind == "rune":
                item["rune_lines"].append(s)
                continue
            if effective_kind == "enchant":
                item["enchant_lines"].append(s)
                continue
            if effective_kind == "implicit":
                # 고정 속성(implicit)은 베이스 고정 옵션 — 명시적 모드 매칭/unmatched 에서 분리한다.
                item["implicit_lines"].append(s)
                continue
            display_kind = display_only_kind(s)
            if display_kind == "implicit":
                item["implicit_lines"].append(clean_mod_line(s))
                continue
            if display_kind == "enchant":
                item["enchant_lines"].append(clean_mod_line(s))
                continue
            # display 종류(시야 반경)는 여기서 빼지 않는다: 정확도/마나 재생
            # 하이브리드의 둘째 줄이라 매칭 전에 빼면 하이브리드가 깨진다.
            # 매칭 후 남은 줄만 grade_item 에서 display_lines 로 분리한다.
            if low.startswith(("note:", "메모")):
                continue
            # 속성 줄(콜론 포함)은 제외하되, 스킬 부여처럼 콜론이 옵션 문구의
            # 일부인 줄은 미해석 옵션으로 남겨 C로 묻지 않는다.
            if (":" in s or "：" in s) and not (
                s.startswith("스킬 부여:") or low.startswith("grants skill:")
            ):
                continue
            # 숫자 없는 줄은 보통 설명문이지만, 가치 키워드가 있거나 고급 복사
            # 헤더 블록 안이면 옵션이다(예: 추가 저주 적용 가능).
            if not _DIGIT_RE.search(s) and not (
                current_affix in ("prefix", "suffix", "fractured", "corrupted")
                or (
                    _valuable_unknown_lines([s])
                    and (
                        sec_has_digit_mod
                        or (ilvl_section_idx is not None and sec_idx == ilvl_section_idx + 1)
                    )
                )
            ):
                continue
            cleaned = clean_mod_line(s)
            if cleaned:
                if is_fractured:
                    item["fractured"] = True
                    item["fractured_lines"].append(cleaned)
                item["mod_lines"].append(cleaned)
                item["mod_line_meta"].append(
                    {
                        "annotation": kind,
                        "affix": current_affix,
                        "crafted": kind == "crafted" or current_group_crafted,
                        "desecrated": kind == "desecrated" or current_group_desecrated,
                        "fractured": is_fractured,
                    }
                )
    return item


_RES_PATTERNS = {
    "fire": [re.compile(r"(?<!최대 )화염 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"), re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to Fire Resistance", re.I)],
    "cold": [re.compile(r"(?<!최대 )냉기 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"), re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to Cold Resistance", re.I)],
    "lightning": [re.compile(r"(?<!최대 )번개 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"), re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to Lightning Resistance", re.I)],
    "chaos": [re.compile(r"(?<!최대 )카오스 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"), re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to Chaos Resistance", re.I)],
}
_RES_ALL_ELEM_PATTERNS = [
    re.compile(r"모든 원소 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"),
    re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to all Elemental Resistances", re.I),
]
_RES_ALL_PATTERNS = [
    re.compile(r"모든 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"),
    re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to all Resistances", re.I),
]
# 쌍저항 고정 속성(쌍보석 반지 등): `화염 및 냉기 저항 +16%`는 단일 패턴이
# 뒤 속성만 잡아 앞 속성이 누락됐다. 두 속성을 함께 더하고 단일 패턴은 건너뛴다.
_RES_KO = {"화염": "fire", "냉기": "cold", "번개": "lightning", "카오스": "chaos"}
_RES_EN = {"fire": "fire", "cold": "cold", "lightning": "lightning", "chaos": "chaos"}
_RES_DUAL_PATTERNS = [
    (re.compile(r"(화염|냉기|번개|카오스) 및 (화염|냉기|번개|카오스) 저항\s*([+-]?\d+(?:\.\d+)?)\s*%"), _RES_KO),
    (re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%\s*to (Fire|Cold|Lightning|Chaos) and (Fire|Cold|Lightning|Chaos) Resistances", re.I), _RES_EN),
]


def compute_total_resistances(item, include_runes=True):
    """일반 옵션+고정 속성+인챈트(+룬) 줄의 저항 수치를 합산한다.

    화면 표시용 `total_resistances` 는 기본값(include_runes=True)으로 룬까지 포함한 실전 수치다.
    저항 스택 보너스(resistance_stack_bonus) 임계치 계산은 반드시 include_runes=False 로 써서
    **룬 제외 · 고정 속성·인챈트 포함** 기준으로 분리 계산한다. 베이스 고정 저항도
    실제 저항합을 만드는 수치라 스택 임계치에 포함한다(감사 8차).
    최대 저항(maximum resistance)은 실제 저항 합에 넣지 않는다. 모든 원소 저항은
    화염/냉기/번개에, 모든 저항은 카오스까지 각각 더하고, 쌍저항
    (`화염 및 냉기 저항 +16%`)은 두 속성에 각각 더한다.
    """
    totals = {"fire": 0.0, "cold": 0.0, "lightning": 0.0, "chaos": 0.0}
    # 성능·메모리 재점검: 패턴 dict·정규식을 호출마다 다시 만들지 않고 모듈 상수를 쓴다.
    # 저항 문구가 없는 줄은 정규식 14개를 돌리기 전에 건너뛴다.
    line_groups = [
        item.get("mod_lines") or [],
        item.get("implicit_lines") or [],
        item.get("enchant_lines") or [],
    ]
    if include_runes:
        line_groups.append(item.get("rune_lines") or [])
    for group in line_groups:
        for raw in group:
            if "저항" not in raw and "esistance" not in raw:
                continue
            line = clean_mod_line(raw)
            # 결속됨: 접두는 저항 문구 탐색에 방해되지 않지만, 콜론 뒤 문구만 남긴다.
            if line.startswith("결속됨:"):
                line = line.split(":", 1)[1].strip()
            dual_hit = False
            for pat, name_map in _RES_DUAL_PATTERNS:
                for m in pat.finditer(line):
                    dual_hit = True
                    if name_map is _RES_KO:
                        first, second, value = m.group(1), m.group(2), m.group(3)
                    else:
                        value, first, second = m.group(1), m.group(2).lower(), m.group(3).lower()
                    totals[name_map[first]] += float(value)
                    totals[name_map[second]] += float(value)
            if dual_hit:
                continue
            for key, pats in _RES_PATTERNS.items():
                for pat in pats:
                    for m in pat.finditer(line):
                        totals[key] += float(m.group(1))
            for pat in _RES_ALL_ELEM_PATTERNS:
                for m in pat.finditer(line):
                    v = float(m.group(1))
                    totals["fire"] += v
                    totals["cold"] += v
                    totals["lightning"] += v
            for pat in _RES_ALL_PATTERNS:
                for m in pat.finditer(line):
                    v = float(m.group(1))
                    for key in totals:
                        totals[key] += v
    def clean_num(v):
        return int(v) if abs(v - round(v)) < 1e-9 else round(v, 2)
    out = {k: clean_num(v) for k, v in totals.items()}
    out["elemental_total"] = clean_num(totals["fire"] + totals["cold"] + totals["lightning"])
    out["total"] = clean_num(sum(totals.values()))
    return out

# 실제 아이템 복사는 수 KB 수준이다. 이보다 긴 텍스트는 클립보드 잡음/붙여넣기
# 사고로 보고 앞부분만 판정해 오버레이가 수 초씩 멈추는 것을 막는다(감사 15차).
MAX_ITEM_TEXT_CHARS = 20000


_LOOKS_CLASS_RE = re.compile(r"^\s*(?:Item Class|아이템\s*종류)\s*:", re.M | re.I)
_LOOKS_RARITY_RE = re.compile(r"^\s*(?:Rarity|아이템\s*희귀도|희귀도)\s*:", re.M | re.I)


def looks_like_item_text(text):
    """클립보드 텍스트가 PoE2 아이템 텍스트인지 대략 판별."""
    if not isinstance(text, str) or len(text) < 40 or len(text) > MAX_ITEM_TEXT_CHARS:
        return False
    t = _normalize_clipboard_text(text)
    has_class = bool(_LOOKS_CLASS_RE.search(t))
    has_rarity = bool(_LOOKS_RARITY_RE.search(t))
    return has_class and has_rarity


# ---------------------------------------------------------------------------
# 규칙 로딩 및 매처 컴파일
# ---------------------------------------------------------------------------
_ADDED_DAMAGE_ALIAS_RE = re.compile(r"^(물리|화염|냉기|번개|카오스) 피해 \(")


@functools.lru_cache(maxsize=4096)
def _kr_alias_variants_cached(text):
    return tuple(_kr_alias_variants_uncached(text))


def _kr_alias_variants(text):
    # 티어 문구는 유한 집합이라 캐시한다. 반환은 복사본이라 호출자가 바꿔도
    # 캐시가 오염되지 않는다(성능·메모리 재점검).
    if not isinstance(text, str) or len(text) > 256:
        return _kr_alias_variants_uncached(text)
    return list(_kr_alias_variants_cached(text))


def _kr_alias_variants_uncached(text):
    """룰셋(poe2db) 문구와 거래소/인게임 복사 표기가 다른 경우의 별칭 문구 목록.

    - 공격 추가피해: 룰셋 `공격 시 화염 피해 … 추가`(화살통·반지 등) 또는
      `화염 피해 … 추가`(활 등) ↔ 거래소 `명중 시 화염 피해 … 추가`
    - 정신력: 룰셋 `정신력 +(…)` ↔ 거래소 `정신력 최대치 +N`
    - 치명타 확률: 룰셋 `공격 치명타 명중 확률 …` ↔ 거래소 `치명타 확률 N% 증가`
    원문 문구는 그대로 두고 별칭을 추가로 매칭하므로 기존 표기도 계속 잡힌다.
    """
    t = normalize_text_ws(text or "")
    variants = []
    if t.startswith("공격 시 ") and "피해" in t and t.endswith("추가"):
        variants.append("명중 시 " + t[len("공격 시 "):])
        variants.append(t[len("공격 시 "):])
    elif _ADDED_DAMAGE_ALIAS_RE.match(t) and t.endswith("추가"):
        variants.append("명중 시 " + t)
        variants.append("공격 시 " + t)
    if t.startswith("정신력 +("):
        variants.append("정신력 최대치 " + t[len("정신력 "):])
    if t.startswith("공격 치명타 명중 확률 "):
        variants.append("치명타 확률 " + t[len("공격 치명타 명중 확률 "):])
    # 소환수: 룰셋 `소환수 최대 생명력 …` ↔ 인게임 `소환수의 최대 생명력 …`
    if t.startswith("소환수 "):
        variants.append("소환수의 " + t[len("소환수 "):])
    return variants


# 룰셋 JSON 에 아직 없는 패밀리 보완(2026-12-20 경매장 샘플 검증에서 발견).
# 티어 구간은 poe2db 유사 옵션 기준 추정치다 — 확정 데이터가 아니므로 과장하지 않고
# 기존 코어 티어 점수 체계(T1=30/T2=22/T3=15/T4=10)에 맞춰 보수적으로 잡았다.
# 룰셋 재생성 시 이 패밀리들이 JSON 에 들어오면 이 보완 표는 제거해도 된다.
EXTRA_FAMILIES = {
    "Quivers": [
        {
            "family": "AdditionalArrowFlat",
            "gen": "suffix",
            # 추가 화살 +1 은 화살통 핵심 옵션이라 단일 티어 T1(코어 30점)로 둔다.
            "tiers": [(1, 1, "활 공격 시 화살 (1)개 추가 발사")],
        },
    ],
    "Amulets": [
        {
            "family": "MinionDamageIncrease",
            "gen": "prefix",
            # 추정 구간: 소환수 피해% 접두어 유사 옵션(주문 피해 T1 39~45% 등)보다
            # 살짝 높게 잡은 추정치. 샘플 34%는 T3(코어 15점)가 된다.
            "tiers": [
                (1, 1, "소환수가 주는 피해 (46—50)% 증가"),
                (2, 1, "소환수가 주는 피해 (40—45)% 증가"),
                (3, 1, "소환수가 주는 피해 (30—39)% 증가"),
                (4, 1, "소환수가 주는 피해 (20—29)% 증가"),
                (5, 1, "소환수가 주는 피해 (10—19)% 증가"),
            ],
        },
    ],
}

# EXTRA_FAMILIES 패밀리는 아키타입 core 목록에 없어도 코어로 채점한다.
EXTRA_CORE_FAMILIES = {"AdditionalArrowFlat", "MinionDamageIncrease"}

# ---------------------------------------------------------------------------
# 슬롯 게이트(slot_affix_gate) — 2026-12-20 셰리·투들스 승인(1.0 슬롯별 가능 옵션)
# 파서·채점 앞단에서 슬롯상 붙을 수 없는 옵션과 상한 초과 스킬 레벨 표기만 걸러낸다.
#   - 상한은 필수 조건이 아니다: 상한 미달(+1, +2 등)은 탈락이 아니라 정상 티어·채점.
#   - 무효 옵션은 그 옵션 1줄만 제외하고, 아이템의 나머지 유효 옵션은 그대로 채점한다.
#   - 점수·감점 수치는 표본 대조 전 미확정이므로 여기서 새 숫자를 만들지 않는다.
# ---------------------------------------------------------------------------
SLOT_AFFIX_GATE_RULES = {
    # 집중구: 1.0 에서 개별 속성 주문 스킬 레벨은 붙지 않는다.
    # 유효 스킬 레벨은 `모든 주문 스킬 레벨 +1` 과 아마나무(모독) `모든 소환수 스킬 레벨 +1` 뿐(상한 +1).
    "Foci": {
        "label": "집중구",
        "skill_level_caps": {"all_spell": 1, "minion": 1},
        "exclude_other_skill_level_scopes": True,
        "provisional_families": [],
    },
    # 마법봉: 모든 주문 스킬 레벨 최대 +3 / 특정 속성 주문 스킬 레벨 최대 +4.
    "Wands": {
        "label": "마법봉",
        "skill_level_caps": {"all_spell": 3, "attribute_spell": 4},
        "exclude_other_skill_level_scopes": False,
        "provisional_families": [],
    },
    # 지팡이: 모든 주문 스킬 레벨 최대 +4 / 특정 속성 주문 스킬 레벨 최대 +5.
    "Staves": {
        "label": "지팡이",
        "skill_level_caps": {"all_spell": 4, "attribute_spell": 5},
        "exclude_other_skill_level_scopes": False,
        "provisional_families": [],
    },
    # 화살통: 모든 투사체 스킬 레벨 최대 +1.
    # 추가 화살 계열(초과 확률·추가 화살)은 옵션 자체는 인식하되, 얼음 화살 파편 적용 여부
    # 충돌로 표본 대조 전까지 확정 고득점·단독 승격에서 제외한다(새 가중치 숫자를 만들지 않고
    # 코어/서포트 채점과 standalone_s 승격에서 뺀다 → role "other", 기여 0).
    "Quivers": {
        "label": "화살통",
        "skill_level_caps": {"projectile": 1},
        "exclude_other_skill_level_scopes": False,
        "provisional_families": ["AdditionalArrows", "AdditionalArrowFlat"],
    },
}

# 슬롯 식별자(클래스 키·한국어·영문 별칭) → 정규 슬롯 키
SLOT_AFFIX_GATE_ALIASES = {
    "foci": "Foci", "focus": "Foci", "집중구": "Foci",
    "wands": "Wands", "wand": "Wands", "마법봉": "Wands",
    "staves": "Staves", "staff": "Staves", "지팡이": "Staves",
    "quivers": "Quivers", "quiver": "Quivers", "화살통": "Quivers",
}

# 아마나무(모독, ilvl 65) `모든 소환수 스킬 레벨 +1`은 rules-scoring.json의
# Foci > IncreaseSocketedGemLevel 티어로 명시돼 있다(2026-12-20 정합 정리).
# 코드 쪽 보완 매처를 따로 두지 않는다.


def _is_finite_number(value):
    """JSON 숫자이되 bool·NaN·Infinity가 아닌 값인지.

    설정 파일의 ``true``가 1점으로, ``NaN`` 컷이 비교를 전부 거짓으로
    만드는 식의 조용한 오판정을 막는다.
    """
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _config_number(value, default):
    return float(value) if _is_finite_number(value) else float(default)


def _config_str_list(value):
    """설정 패밀리 목록 정규화: 문자열 하나는 1개 목록, 그 외 비목록은 빈 목록.

    문자열을 그대로 set()에 넣으면 글자 단위로 쪼개져 코어 패밀리가
    통째로 사라지는 오판정이 되므로 여기서 막는다.
    """
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, (list, tuple, set, frozenset)):
        return [x for x in value if isinstance(x, str) and x]
    return []


def _copy_config_value(value):
    if isinstance(value, dict):
        return {k: _copy_config_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_copy_config_value(v) for v in value]
    return value


def _sanitize_config_value(default, value):
    """기본값 구조를 템플릿으로 설정값을 정제한다(타입이 어긋난 항목은 기본값 유지).

    오버레이 실행·설정 오류 경로 재점검: 최상위 타입만 검사하면
    ``cuts.S="bad"``·``core_points.1="bad"`` 같은 중첩 오타가 판정
    도중 ValueError로 터졌다. dict는 기본값 위에 유효한 항목만 덮고,
    숫자 표(family_weights 등)의 새 키는 유한 숫자일 때만 받는다.
    """
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if _is_finite_number(default):
        return value if _is_finite_number(value) else default
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    if isinstance(default, list):
        if default and isinstance(default[0], dict):
            if not isinstance(value, list):
                return _copy_config_value(default)
            return [
                _sanitize_config_value(default[0], item)
                for item in value
                if isinstance(item, dict)
            ]
        if default and all(isinstance(x, str) for x in default):
            if isinstance(value, (str, list, tuple)):
                return _config_str_list(value)
            return list(default)
        if default and all(_is_finite_number(x) for x in default):
            if (
                isinstance(value, list)
                and value
                and all(_is_finite_number(x) for x in value)
            ):
                return list(value)
            return list(default)
        return _copy_config_value(value) if isinstance(value, list) else _copy_config_value(default)
    if isinstance(default, dict):
        if not isinstance(value, dict):
            return _copy_config_value(default)
        merged = _copy_config_value(default)
        default_values = list(default.values())
        for key, item in value.items():
            if not isinstance(key, str):
                continue
            if key in default:
                merged[key] = _sanitize_config_value(default[key], item)
            elif default_values and all(_is_finite_number(x) for x in default_values):
                if _is_finite_number(item):
                    merged[key] = item
            elif default_values and all(isinstance(x, str) for x in default_values):
                if isinstance(item, str):
                    merged[key] = item
            elif default_values and all(isinstance(x, dict) for x in default_values):
                if isinstance(item, dict):
                    merged[key] = _sanitize_config_value(default_values[0], item)
        return merged
    return value


class RulesLoadError(ValueError):
    """규칙(설정) 파일을 읽을 수 없거나 구조가 잘못됐을 때."""


class Rules:
    def __init__(self, data):
        if not isinstance(data, dict):
            raise RulesLoadError("규칙 파일 최상위가 객체(JSON object)가 아닙니다")
        classes = data.get("classes")
        class_index = data.get("class_index")
        if not isinstance(classes, dict) or not classes:
            raise RulesLoadError("규칙 파일에 classes 객체가 없거나 비어 있습니다")
        if not isinstance(class_index, dict) or not class_index:
            raise RulesLoadError("규칙 파일에 class_index 객체가 없거나 비어 있습니다")
        for canonical, meta in classes.items():
            if not isinstance(meta, dict) or not isinstance(meta.get("variants"), dict) or not meta["variants"]:
                raise RulesLoadError("규칙 파일 클래스 %r 에 variants 객체가 없습니다" % (canonical,))
            # 핵심 데이터(families/tiers)는 판정 도중 KeyError·AttributeError로
            # 터지지 않게 로드 시점에 구조를 확정한다. archetypes·top_bases 같은
            # 선택 설정은 사용 지점에서 정제해 기본 동작으로 떨어진다.
            for slug, variant in meta["variants"].items():
                if not isinstance(variant, dict) or not isinstance(variant.get("families"), dict):
                    raise RulesLoadError(
                        "규칙 파일 클래스 %r 변형 %r 에 families 객체가 없습니다"
                        % (canonical, slug)
                    )
                for family, spec in variant["families"].items():
                    if not isinstance(spec, dict) or not isinstance(spec.get("tiers"), list) or not spec["tiers"]:
                        raise RulesLoadError(
                            "규칙 파일 클래스 %r 변형 %r 패밀리 %r 에 tiers 목록이 없습니다"
                            % (canonical, slug, family)
                        )
                    for tier in spec["tiers"]:
                        if (
                            not isinstance(tier, dict)
                            or not _is_finite_number(tier.get("tier"))
                            or not _is_finite_number(tier.get("ilvl"))
                            or not isinstance(tier.get("kr"), str)
                            or not tier["kr"]
                            or (tier.get("en") is not None and not isinstance(tier.get("en"), str))
                            or (tier.get("weight") is not None and not _is_finite_number(tier.get("weight")))
                        ):
                            raise RulesLoadError(
                                "규칙 파일 클래스 %r 변형 %r 패밀리 %r 티어 항목 구조가 잘못됐습니다"
                                % (canonical, slug, family)
                            )
        self.data = data
        self.classes = classes
        self.class_index = class_index
        self._alias = {}
        for canonical, meta in self.class_index.items():
            if not isinstance(meta, dict):
                continue
            for a in _config_str_list(meta.get("aliases")) + [canonical, meta.get("name_kr", "")]:
                if a and isinstance(a, str):
                    self._alias[self._norm(a)] = canonical
        self._matcher_cache = {}
        self._matcher_index_cache = {}

    @staticmethod
    def _norm(s):
        return re.sub(r"\s+", " ", (s or "").strip().lower())

    @classmethod
    def load(cls, path=None):
        if path is not None and (
            not isinstance(path, (str, bytes, os.PathLike)) or not path
        ):
            raise RulesLoadError("규칙 파일 경로가 잘못됐습니다: %r" % (path,))
        target = path if path is not None else DEFAULT_RULES
        try:
            # utf-8-sig: 윈도우 메모장 등으로 저장해 BOM이 붙은 설정 파일도 읽는다.
            with open(target, encoding="utf-8-sig") as f:
                data = json.load(f)
        except FileNotFoundError:
            raise RulesLoadError("규칙 파일을 찾을 수 없습니다: %s" % target) from None
        except IsADirectoryError:
            raise RulesLoadError("규칙 파일 경로가 폴더입니다: %s" % target) from None
        except PermissionError:
            raise RulesLoadError("규칙 파일을 읽을 권한이 없습니다: %s" % target) from None
        except UnicodeDecodeError as exc:
            raise RulesLoadError("규칙 파일 인코딩이 UTF-8이 아닙니다: %s (%s)" % (target, exc)) from None
        except json.JSONDecodeError as exc:
            raise RulesLoadError(
                "규칙 파일 JSON 문법 오류: %s (%d행 %d열: %s)"
                % (target, exc.lineno, exc.colno, exc.msg)
            ) from None
        except OSError as exc:
            raise RulesLoadError("규칙 파일을 읽을 수 없습니다: %s (%s)" % (target, exc)) from None
        try:
            return cls(data)
        except RulesLoadError as exc:
            raise RulesLoadError("%s: %s" % (target, exc)) from None

    def canonical_class(self, raw_class):
        if not raw_class or not isinstance(raw_class, str):
            return None
        return self._alias.get(self._norm(raw_class))

    def resolve_variant(self, canonical, item):
        return self.resolve_variant_info(canonical, item)[0]

    def resolve_variant_info(self, canonical, item):
        """(변형 slug, 확정 여부). 베이스명·요구 능력치로 확정 못 하면
        첫 변형으로 떨어지며 확정 여부 False — 이때만 모드 문구로 변형을
        다시 추정할 수 있다(감사 10차)."""
        meta = self.classes[canonical]
        variants = meta["variants"]
        if len(variants) == 1:
            return next(iter(variants.keys())), True
        texts = [item.get("name") or "", item.get("base") or ""] + [
            x for x in (item.get("header_lines") or []) if isinstance(x, str)
        ]
        joined = " | ".join(t for t in texts if isinstance(t, str) and t)
        joined_low = self._norm(joined)
        for slug, v in variants.items():
            base_names = v.get("base_names") if isinstance(v, dict) else None
            for name in base_names if isinstance(base_names, dict) else ():
                key = self._norm(name)
                if key and key in joined_low:
                    return slug, True
            slug_txt = self._norm(slug.replace("_", " "))
            if slug_txt in joined_low:
                return slug, True
        # 요구 능력치로 변형 추정(힘/민첩/지능)
        # `33 (augmented) 민첩` 처럼 수치 뒤 주석이 끼는 클립보드 표기를 정리한다.
        req = re.sub(r"\([^)]*\)", " ", item.get("requires_line") or "")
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
                    return slug, True
        return next(iter(variants.keys())), False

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
                    aliases = _kr_alias_variants(kseg)
                    segs.append(
                        {
                            "kr": _compile_segment(kseg),
                            "kr_alts": [_compile_segment(v) for v in aliases],
                            "en": _compile_segment(se) if se else None,
                            "text_kr": kseg,
                            "texts": [kseg] + aliases,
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
        # 룰셋에 없는 패밀리 보완(EXTRA_FAMILIES) — 이미 있으면 중복 추가하지 않는다.
        existing = {m["family"] for m in matchers}
        for extra in EXTRA_FAMILIES.get(canonical, []):
            if extra["family"] in existing:
                continue
            for tier, ilvl, kr_text in extra["tiers"]:
                matchers.append(
                    {
                        "family": extra["family"],
                        "gen": extra.get("gen"),
                        "tier": tier,
                        "ilvl": ilvl,
                        "weight": None,
                        "kr_text": kr_text,
                        "en_text": None,
                        "segments": [
                            {
                                "kr": _compile_segment(kr_text),
                                "kr_alts": [],
                                "en": None,
                                "text_kr": kr_text,
                                "texts": [kr_text],
                                "text_en": None,
                            }
                        ],
                    }
                )
        self._matcher_cache[key] = matchers
        return matchers

    def get_matcher_indexes(self, canonical, variant_slug):
        """첫 세그먼트 문구 서명 → 매처 후보 인덱스(줄마다 전 매처 정규식 방지).

        서명은 숫자를 지운 문구라 실제 매칭 줄은 반드시 같은 서명을 갖는다.
        후보를 좁힐 뿐 최종 판정은 기존 정규식이 그대로 한다(감사 15차).
        """
        key = (canonical, variant_slug)
        cached = self._matcher_index_cache.get(key)
        if cached is not None:
            return cached
        matchers = self.get_matchers(canonical, variant_slug)
        singles_list = [m for m in matchers if len(m["segments"]) == 1]
        # 성능·메모리 재점검: 판정마다 전 매처를 다시 나눠 목록을 만들지 않도록
        # 인덱스와 함께 참조만 캐시한다(매처 dict 자체는 공유).
        added_by_family = _added_damage_matchers_by_family(singles_list)
        added_by_signature = {}
        for mts in added_by_family.values():
            for mt in mts:
                seg = mt["segments"][0]
                for compiled in [seg.get("kr")] + list(seg.get("kr_alts") or []):
                    if compiled is not None:
                        added_by_signature.setdefault(
                            _segment_signature(compiled["text"]), []
                        ).append(mt)
        indexes = {
            "all": {}, "singles": {}, "hybrid": {},
            "singles_list": singles_list,
            "hybrid_list": [m for m in matchers if len(m["segments"]) >= 2],
            "added_damage_by_family": added_by_family,
            "added_damage_by_signature": added_by_signature,
        }
        for mt in matchers:
            seg = mt["segments"][0]
            compiled = [seg.get("kr"), seg.get("en")] + list(seg.get("kr_alts") or [])
            sigs = {
                _segment_signature(c["text"]) for c in compiled if c is not None
            }
            bucket = "singles" if len(mt["segments"]) == 1 else "hybrid"
            for sig in sigs:
                indexes["all"].setdefault(sig, []).append(mt)
                indexes[bucket].setdefault(sig, []).append(mt)
        self._matcher_index_cache[key] = indexes
        return indexes


_RANGE_PAREN_RE = re.compile(r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*[~—–\-]\s*([0-9]+(?:\.[0-9]+)?)\s*\)")
_SINGLE_PAREN_RE = re.compile(r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)")
_NUMCAP = r"([0-9]+(?:\.[0-9]+)?)(?:~([0-9]+(?:\.[0-9]+)?))?"
_SIGNATURE_STRIP_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?|[()~—–−]")


@functools.lru_cache(maxsize=4096)
def _segment_signature_cached(text):
    return _WS_RUN_RE.sub(
        " ", _SIGNATURE_STRIP_RE.sub("", normalize_text_ws(text).lower())
    ).strip()


def _segment_signature(text):
    """매칭 후보를 좁히는 문구 서명: 숫자와 범위 표기를 지우고 소문자화한다.

    룰셋 문구의 `(lo—hi)`와 클립보드의 굴림값은 양쪽 다 사라지고, 고정
    숫자(`1초마다`, `+4`)도 양쪽 다 사라지므로 매칭되는 줄은 서명이 같다.
    같은 줄 서명을 하이브리드·단일·추가피해 경로에서 반복 계산해 캐시한다.
    """
    if not isinstance(text, str) or len(text) > 256:
        return _segment_signature_cached.__wrapped__(text)
    return _segment_signature_cached(text)


_SEGMENT_RANGE_RE = re.compile(
    r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*~\s*([0-9]+(?:\.[0-9]+)?)\s*\)"
    r"|\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)"
)
_SEGMENT_ABOVE_RE = re.compile(
    r"\(\s*([0-9]+(?:\.[0-9]+)?)\s*~\s*([0-9]+(?:\.[0-9]+)?)\s*\)"
    r"|\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)"
    r"|([0-9]+(?:\.[0-9]+)?)"
)


@functools.lru_cache(maxsize=4096)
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
    for m in _SEGMENT_RANGE_RE.finditer(norm):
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
    # 영문 클립보드 표기는 poe2db 문구와 대소문자가 다를 수 있다
    # (예: `30% increased Block Chance` vs 룰셋 `Block chance`). 감사 8차.
    rx = re.compile("^" + "".join(parts) + "$", re.I)

    # T1 초과 허용용: 괄호 범위뿐 아니라 고정값 숫자(예: 이동 속도 35% 증가)도 캡처한다.
    # desecrated/축성 등으로 43%가 되면 고정값 T1 문구와 정확히 같지 않아도 T1 이상으로 본다.
    above_parts = []
    above_ranges = []
    pos = 0
    for m in _SEGMENT_ABOVE_RE.finditer(norm):
        above_parts.append(re.escape(norm[pos : m.start()]))
        if m.group(1) is not None:
            lo = float(m.group(1))
        elif m.group(3) is not None:
            lo = float(m.group(3))
        else:
            lo = float(m.group(4))
        above_ranges.append((lo, lo))
        above_parts.append(_NUMCAP)
        pos = m.end()
    above_parts.append(re.escape(norm[pos:]))
    above_rx = re.compile("^" + "".join(above_parts) + "$", re.I) if above_ranges else None
    return {
        "regex": rx,
        "ranges": ranges,
        "above_regex": above_rx,
        "above_ranges": above_ranges,
        "text": norm,
    }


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


def _seg_matches(seg, line_norm, allow_above_max=False):
    if seg is None:
        return None
    if allow_above_max and seg.get("above_regex") is not None:
        m = seg["above_regex"].match(line_norm)
        if not m:
            return None
        vals = _captured_values(m)
        if len(vals) != len(seg.get("above_ranges") or []):
            return None
        for (lo, _hi), (v1, v2) in zip(seg["above_ranges"], vals):
            eps = 1e-6
            if v1 < lo - eps:
                return None
            if v2 is not None and v2 < lo - eps:
                return None
        return True
    m = seg["regex"].match(line_norm)
    if not m:
        return None
    vals = _captured_values(m)
    if len(vals) != len(seg["ranges"]):
        return None
    for (lo, hi), (v1, v2) in zip(seg["ranges"], vals):
        eps = 1e-6
        if allow_above_max:
            if v1 < lo - eps:
                return None
            if v2 is not None and v2 < lo - eps:
                return None
        else:
            if not (lo - eps <= v1 <= hi + eps):
                return None
            if v2 is not None and not (lo - eps <= v2 <= hi + eps):
                return None
    return True


def _segment_matches(seg, line_norm, allow_above_max=False):
    """세그먼트 1개가 줄과 맞는지 — 룰셋 문구·별칭 문구·영문 문구 중 하나라도 맞으면 True."""
    if _seg_matches(seg["kr"], line_norm, allow_above_max=allow_above_max):
        return True
    for alt in seg.get("kr_alts") or []:
        if _seg_matches(alt, line_norm, allow_above_max=allow_above_max):
            return True
    return bool(_seg_matches(seg["en"], line_norm, allow_above_max=allow_above_max))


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
        "uncertain": False,
        "alternatives": [],
    }


def _group_candidates(matchers, group_norm, allow_above_t1=False, index=None):
    """Ctrl+Alt+C 한 블록(헤더 1개 + 하위 1~N줄)에 문구·밴드가 모두 맞는 매처 후보.

    블록 줄 수 == 매처 세그먼트 수인 패밀리만 후보로 본다(하이브리드는 묶음 전체가 한 패밀리).
    """
    n = len(group_norm)
    if index is not None:
        matchers = index.get(_segment_signature(group_norm[0]), [])
    cands = []
    for mt in matchers:
        if allow_above_t1 and mt.get("tier") != 1:
            continue
        segs = mt["segments"]
        if len(segs) != n:
            continue
        ok = True
        for seg, line_norm in zip(segs, group_norm):
            if not (
                _segment_matches(seg, line_norm, allow_above_max=allow_above_t1)
            ):
                ok = False
                break
        if ok:
            cands.append(mt)
    return cands


_ADDED_DAMAGE_FAMILIES = {"PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage", "ChaosDamage"}


def _added_damage_matchers_by_family(singles):
    by_family = {}
    for mt in singles:
        if mt["family"] in _ADDED_DAMAGE_FAMILIES:
            by_family.setdefault(mt["family"], []).append(mt)
    return by_family


def _added_damage_band_crossing(singles, line_norm, by_family=None, candidates=None):
    """추가피해 `A~B` 에서 A·B 가 서로 다른 티어 밴드에 걸친 경우의 보수적 매칭.

    거래소 표기 수치가 룰셋 티어 밴드 경계를 넘나들면(예: 냉기 9~13 — 하한은 T4,
    상한은 T5 밴드) 어느 티어에도 정확히 안 들어가 미해석이 됐다. 하한·상한이 각각
    같은 패밀리의 어느 티어 밴드엔 들어갈 때만, 더 나쁜(큰) 티어 번호로 채택한다.
    """
    if candidates is not None:
        # 성능·메모리 재점검: 서명이 맞는 추가피해 매처만 스캔한다. 미해석 줄마다
        # 전 추가피해 매처 정규식을 돌리던 경로를 끊는다.
        if not candidates:
            return None
        grouped = {}
        for mt in candidates:
            grouped.setdefault(mt["family"], []).append(mt)
        by_family = grouped
    elif by_family is None:
        by_family = _added_damage_matchers_by_family(singles)
    for fam, mts in by_family.items():
        lo_tiers = []
        hi_tiers = []
        textual = False
        for mt in mts:
            seg = mt["segments"][0]
            ranges = seg["kr"]["ranges"] if seg.get("kr") else []
            if len(ranges) != 2:
                continue
            # texts[0]은 seg["kr"], 나머지는 kr_alts와 1:1 대응하는 이미 컴파일된
            # 세그먼트다. 줄마다 다시 컴파일하면 반복 판정의 최대 병목이 된다.
            compiled_segs = [seg.get("kr")] + list(seg.get("kr_alts") or [])
            for compiled in compiled_segs:
                if compiled is None:
                    continue
                m = compiled["regex"].match(line_norm)
                if not m:
                    continue
                vals = _captured_values(m)
                if len(vals) != 2:
                    continue
                textual = True
                v_lo = vals[0][0]
                v_hi = vals[1][0]
                if ranges[0][0] - 1e-6 <= v_lo <= ranges[0][1] + 1e-6:
                    lo_tiers.append(mt["tier"])
                if ranges[1][0] - 1e-6 <= v_hi <= ranges[1][1] + 1e-6:
                    hi_tiers.append(mt["tier"])
        if textual and lo_tiers and hi_tiers:
            want = max(min(lo_tiers), min(hi_tiers))
            for mt in mts:
                if mt["tier"] == want:
                    return mt
            # 해당 티어 레코드가 없으면 가장 가까운 더 나쁜 티어
            worse = [mt for mt in mts if mt["tier"] > want]
            if worse:
                return min(worse, key=lambda m: m["tier"])
    return None


def resolve_slot_affix_gate_slot(slot):
    """슬롯 식별자(정규 키·한국어·영문) → SLOT_AFFIX_GATE_RULES 키(모르면 None)."""
    if not slot:
        return None
    raw = normalize_text_ws(str(slot))
    if raw in SLOT_AFFIX_GATE_RULES:
        return raw
    return SLOT_AFFIX_GATE_ALIASES.get(raw.lower() if raw.isascii() else raw)


_KO_SKILL_LEVEL_LINE_RE = re.compile(
    r"^모든\s*(?P<scope>.*?)\s*(?:스킬\s*(?:젬\s*)?레벨|젬\s*레벨)\s*\+\s*(?P<level>\d+)$"
)
_EN_SKILL_LEVEL_LINE_RE = re.compile(
    r"^\+\s*(?P<level>\d+)\s+to\s+level\s+of\s+all\s+(?P<scope>.+?)\s+(?:skill\s+gems?|skills?)$",
    re.I,
)

_SKILL_SCOPE_KO = {
    "all_spell": "모든 주문 스킬",
    "attribute_spell": "속성별 주문 스킬",
    "minion": "모든 소환수 스킬",
    "projectile": "모든 투사체 스킬",
    "other": "기타 스킬",
}


def _skill_level_scope_kind(scope_text, lang):
    s = normalize_text_ws(scope_text or "")
    if lang == "ko":
        if s == "주문":
            return "all_spell"
        if s.endswith("주문"):
            return "attribute_spell"
        if s == "소환수":
            return "minion"
        if s == "투사체":
            return "projectile"
        return "other"
    low = s.lower()
    if low == "spell":
        return "all_spell"
    if low.endswith(" spell"):
        return "attribute_spell"
    if low == "minion":
        return "minion"
    if low == "projectile":
        return "projectile"
    return "other"


def parse_skill_level_option(line):
    """스킬 레벨 옵션 1줄 → {scope, scope_text, level, lang} 또는 None.

    예: `모든 주문 스킬 레벨 +1` → all_spell/+1,
        `모든 화염 주문 스킬 레벨 +4` → attribute_spell/+4,
        `모든 소환수 스킬 레벨 +1` → minion/+1,
        `모든 투사체 스킬 레벨 +1` → projectile/+1.
    """
    norm = _normalized_mod_line(line)
    if not norm:
        return None
    m = _KO_SKILL_LEVEL_LINE_RE.match(norm)
    if m:
        scope_text = (m.group("scope") or "").strip()
        return {
            "lang": "ko",
            "scope_text": scope_text,
            "scope": _skill_level_scope_kind(scope_text, "ko"),
            "level": int(m.group("level")),
        }
    m = _EN_SKILL_LEVEL_LINE_RE.match(norm)
    if m:
        scope_text = (m.group("scope") or "").strip()
        return {
            "lang": "en",
            "scope_text": scope_text,
            "scope": _skill_level_scope_kind(scope_text, "en"),
            "level": int(m.group("level")),
        }
    return None


def slot_affix_gate(slot, mod_lines, mod_line_meta=None):
    """슬롯 게이트 — 파서·채점 앞단에서 붙을 수 없는 옵션·상한 초과 표기만 걸러낸다.

    반환 dict:
      enabled / slot / label : 게이트 적용 여부와 슬롯
      kept_lines, kept_meta, kept_indices : 통과한 모드 줄(순서 유지)
      excluded : 제외된 줄 레코드 [{line, reason, scope, scope_text, level, cap, label}]
                 reason 은 `slot_incompatible`(슬롯상 붙을 수 없음) 또는
                 `slot_cap_exceeded`(슬롯 상한 초과)
      provisional_families : 옵션은 인식하되 확정 고득점·단독 승격에서 제외할 패밀리

    상한 미달(+1, +2 등)은 탈락시키지 않고 그대로 통과시켜 정상 티어·채점으로 보낸다.
    제외된 줄은 그 줄만 빠지고 나머지 유효 옵션은 그대로 남는다.
    """
    canonical = resolve_slot_affix_gate_slot(slot)
    lines = list(mod_lines or [])
    metas = list(mod_line_meta or [])
    result = {
        "enabled": False,
        "slot": canonical,
        "label": None,
        "kept_lines": [],
        "kept_meta": [],
        "kept_indices": [],
        "excluded": [],
        "provisional_families": [],
    }
    rules = SLOT_AFFIX_GATE_RULES.get(canonical) if canonical else None
    if not rules:
        result["kept_lines"] = lines
        result["kept_meta"] = metas[: len(lines)] if metas else []
        result["kept_indices"] = list(range(len(lines)))
        return result

    result["enabled"] = True
    result["label"] = rules.get("label") or canonical
    result["provisional_families"] = list(rules.get("provisional_families") or [])
    caps = rules.get("skill_level_caps") or {}
    for i, raw in enumerate(lines):
        parsed = parse_skill_level_option(raw)
        excluded = None
        if parsed:
            scope = parsed["scope"]
            level = parsed["level"]
            scope_text = parsed["scope_text"] or scope
            if scope in caps:
                cap = int(caps[scope])
                if level > cap:
                    excluded = {
                        "line": raw,
                        "reason": "slot_cap_exceeded",
                        "scope": scope,
                        "scope_text": scope_text,
                        "level": level,
                        "cap": cap,
                        "label": "%s %s 상한 +%d 초과(+%d) — 이 옵션만 제외"
                        % (result["label"], _SKILL_SCOPE_KO.get(scope, scope_text), cap, level),
                    }
            elif rules.get("exclude_other_skill_level_scopes"):
                excluded = {
                    "line": raw,
                    "reason": "slot_incompatible",
                    "scope": scope,
                    "scope_text": scope_text,
                    "level": level,
                    "cap": None,
                    "label": "%s에는 '%s 스킬 레벨 +%d' 옵션이 붙을 수 없음 — 이 옵션만 제외"
                    % (result["label"], scope_text, level),
                }
        if excluded is not None:
            result["excluded"].append(excluded)
            continue
        result["kept_indices"].append(i)
        result["kept_lines"].append(raw)
        if i < len(metas):
            result["kept_meta"].append(metas[i])
    return result


def match_mod_lines(rules, canonical, variant_slug, mod_lines, mod_groups=None, mod_line_meta=None):
    """클립보드 모드 줄 리스트 → (매칭된 모드 리스트, 미해석 줄 리스트).

    - Ctrl+Alt+C(mod_groups 있음): 헤더의 접두/접미·정확한 등급(`등급: N`)·태그로 그룹 단위 정확 매칭.
    - Ctrl+C(mod_groups 없음): 수치 밴드로 티어를 역추정한다. 밴드가 겹치면 낙관(작은 티어 번호) 대신
      보수적(큰 티어 번호 = 낮은 품질) 티어를 채택하고 `uncertain=True` + `alternatives` 를 남긴다.
    """
    matchers = rules.get_matchers(canonical, variant_slug)
    indexes = rules.get_matcher_indexes(canonical, variant_slug)
    norm_lines = [_normalized_mod_line(ln) for ln in mod_lines]
    used = [False] * len(norm_lines)
    results = []
    meta = list(mod_line_meta or [])

    def _attach_meta(rec, start, count):
        rows = [meta[j] for j in range(start, start + count) if j < len(meta) and isinstance(meta[j], dict)]
        rec["crafted"] = any(r.get("crafted") for r in rows)
        rec["desecrated"] = any(r.get("desecrated") for r in rows)
        rec["fractured"] = any(r.get("fractured") for r in rows)
        rec["annotations"] = [r.get("annotation") for r in rows if r.get("annotation")]
        return rec

    def _find_group_start(group_norm):
        n = len(group_norm)
        for i in range(len(norm_lines) - n + 1):
            if any(used[i : i + n]):
                continue
            if norm_lines[i : i + n] == group_norm:
                return i
        return None

    # 0) Ctrl+Alt+C 헤더 그룹 — 정확한 티어·접두/접미·태그·하이브리드 묶음을 그대로 사용
    for grp in (mod_groups or []):
        group_norm = [_normalized_mod_line(x) for x in (grp.get("lines") or [])]
        group_norm = [x for x in group_norm if x]
        if not group_norm:
            continue
        i = _find_group_start(group_norm)
        if i is None:
            continue
        cands = _group_candidates(matchers, group_norm, index=indexes["all"])
        hdr_tier = grp.get("tier")
        if not cands and hdr_tier in (None, 1):
            cands = _group_candidates(matchers, group_norm, allow_above_t1=True, index=indexes["all"])
        if not cands:
            continue
        grp_affix = grp.get("affix")
        exact = [c for c in cands if hdr_tier is None or c["tier"] == hdr_tier]
        if exact:
            # 같은 등급 후보가 여럿이면 접두/접미(gen) 일치 후보 우선
            exact.sort(
                key=lambda m: (
                    0 if (grp_affix not in ("prefix", "suffix") or m.get("gen") == grp_affix) else 1,
                    m["family"],
                )
            )
            chosen = exact[0]
            tier_source = "ctrl_alt_c"
            uniq = sorted({(c["family"], c["tier"]) for c in exact})
            uncertain = len(uniq) > 1
        else:
            # 헤더 등급과 같은 룰셋 티어가 없으면 보수적으로 더 나쁜(큰) 티어 채택 + 불확정
            cands.sort(key=lambda m: (-m["tier"], m["family"]))
            chosen = cands[0]
            tier_source = "fallback"
            uncertain = True
            uniq = sorted({(c["family"], c["tier"]) for c in cands})
        n = len(group_norm)
        for k in range(n):
            used[i + k] = True
        rec = _match_record(chosen, norm_lines[i : i + n], hybrid=(n >= 2))
        rec["tier_source"] = tier_source
        rec["tier_exact"] = tier_source == "ctrl_alt_c"
        if tier_source == "ctrl_alt_c" and hdr_tier is not None:
            rec["tier"] = hdr_tier
        elif hdr_tier is not None and chosen["tier"] < hdr_tier:
            rec["tier"] = hdr_tier
        rec["affix"] = grp_affix
        rec["affix_name"] = grp.get("name")
        rec["tags"] = list(grp.get("tags") or [])
        rec["header_tier"] = hdr_tier
        rec["roll_ranges"] = grp.get("ranges")
        if grp.get("fractured") or grp_affix == "fractured":
            rec["fractured"] = True
        rec["uncertain"] = uncertain
        rec["alternatives"] = [
            {"family": f, "tier": t} for f, t in uniq if (f, t) != (chosen["family"], chosen["tier"])
        ]
        if tier_source != "ctrl_alt_c":
            rec["tier_mismatch"] = {"header": hdr_tier, "rules": chosen["tier"]}
        _attach_meta(rec, i, n)
        # 헤더 플래그가 메타보다 우선한다(_attach_meta가 덮어쓰므로 뒤에서 OR).
        rec["fractured"] = bool(rec.get("fractured") or grp.get("fractured"))
        rec["desecrated"] = bool(rec.get("desecrated") or grp.get("desecrated"))
        rec["crafted"] = bool(rec.get("crafted") or grp.get("crafted"))
        results.append(rec)

    singles = indexes.get("singles_list")
    if singles is None:
        singles = [m for m in matchers if len(m["segments"]) == 1]
    added_damage_by_signature = indexes.get("added_damage_by_signature")
    _exact_single_cache = {}

    def _has_exact_single(line_norm):
        cached = _exact_single_cache.get(line_norm)
        if cached is None:
            cached = any(
                _segment_matches(mt["segments"][0], line_norm)
                for mt in indexes["singles"].get(_segment_signature(line_norm), [])
            )
            _exact_single_cache[line_norm] = cached
        return cached

    # 1) 하이브리드(문구가 ' / ' 로 2줄 이상인 패밀리): 연속된 줄을 함께 매칭(헤더 없는 Ctrl+C 등)
    hybrid = indexes.get("hybrid_list")
    if hybrid is None:
        hybrid = [m for m in matchers if len(m["segments"]) >= 2]
    for i in range(len(norm_lines)):
        if used[i]:
            continue
        hybrid_cands = indexes["hybrid"].get(
            _segment_signature(norm_lines[i]), []
        )
        cands = []
        for mt in hybrid_cands:
            nseg = len(mt["segments"])
            if i + nseg > len(norm_lines):
                continue
            if any(used[i + k] for k in range(nseg)):
                continue
            ok = True
            for k, seg in enumerate(mt["segments"]):
                line_norm = norm_lines[i + k]
                if not _segment_matches(seg, line_norm):
                    ok = False
                    break
            if ok:
                cands.append(mt)
        if not cands:
            # 하이브리드도 T1 고정값/범위 초과(desecrated·축성)를 T1 이상으로 인정한다.
            # 단, 각 줄이 단일 옵션으로 정확히 해석되면 별도 접두/접미를 하이브리드로 삼키지 않는다.
            for mt in hybrid_cands:
                if mt.get("tier") != 1:
                    continue
                nseg = len(mt["segments"])
                if i + nseg > len(norm_lines):
                    continue
                if any(used[i + k] for k in range(nseg)):
                    continue
                if any(_has_exact_single(norm_lines[i + k]) for k in range(nseg)):
                    continue
                ok = True
                for k, seg in enumerate(mt["segments"]):
                    line_norm = norm_lines[i + k]
                    if not (
                        _segment_matches(seg, line_norm, allow_above_max=True)
                    ):
                        ok = False
                        break
                if ok:
                    cands.append(mt)
        if not cands:
            continue
        # 겹침 시 줄 수가 많은 묶음을 먼저 본다. 3줄 하이브리드 T1(방어 flat+방어%)를
        # 2줄 하이브리드 T6(방어 flat)이 먼저 삼키면 점수가 22→3으로 무너진다.
        # 같은 줄 수 안에서는 보수적(큰 티어 번호 = 낮은 품질) 채택을 유지한다.
        cands.sort(key=lambda m: (-len(m["segments"]), -m["tier"], m["family"]))
        chosen = cands[0]
        nseg = len(chosen["segments"])
        for k in range(nseg):
            used[i + k] = True
        rec = _match_record(chosen, norm_lines[i : i + nseg], hybrid=True)
        uniq = sorted({(c["family"], c["tier"]) for c in cands})
        if len(uniq) > 1:
            rec["uncertain"] = True
            rec["alternatives"] = [
                {"family": f, "tier": t} for f, t in uniq if (f, t) != (chosen["family"], chosen["tier"])
            ]
        _attach_meta(rec, i, nseg)
        results.append(rec)

    # 2) 단일 문구 패밀리
    for i, line_norm in enumerate(norm_lines):
        if used[i]:
            continue
        line_sig = _segment_signature(line_norm)
        single_cands = indexes["singles"].get(line_sig, [])
        cands = []
        for mt in single_cands:
            seg = mt["segments"][0]
            if _segment_matches(seg, line_norm):
                cands.append(mt)
        if not cands:
            # T1 상한 초과 수치(예: 생명력 +181 > T1 140~159)는 T1 이상으로 처리
            for mt in single_cands:
                if mt["tier"] != 1:
                    continue
                seg = mt["segments"][0]
                if _segment_matches(seg, line_norm, allow_above_max=True):
                    cands.append(mt)
        if not cands:
            crossing = _added_damage_band_crossing(
                singles, line_norm,
                candidates=(
                    added_damage_by_signature.get(line_sig, [])
                    if added_damage_by_signature is not None else None
                ),
            )
            if crossing is not None:
                cands = [crossing]
        if not cands:
            continue
        # 밴드 겹침 시 낙관(작은 티어 번호) 대신 보수적(큰 티어 번호) 티어 채택 + 불확정 표시
        cands.sort(key=lambda m: (-m["tier"], m["family"]))
        chosen = cands[0]
        used[i] = True
        rec = _match_record(chosen, [line_norm], hybrid=False)
        uniq = sorted({(c["family"], c["tier"]) for c in cands})
        if len(uniq) > 1:
            rec["uncertain"] = True
            rec["alternatives"] = [
                {"family": f, "tier": t} for f, t in uniq if (f, t) != (chosen["family"], chosen["tier"])
            ]
        _attach_meta(rec, i, 1)
        results.append(rec)

    unmatched = [
        mod_lines[i]
        for i, u in enumerate(used)
        if not u and display_only_kind(mod_lines[i]) is None
    ]
    return results, unmatched


# ---------------------------------------------------------------------------
# 등급 판정
# ---------------------------------------------------------------------------
def _combo_ok(combo, matched_by_family, max_tier):
    """combo 의 각 요구 패밀리가 매칭돼 있고, 그 중 최고 티어가 max_tier 이하인지."""
    if not isinstance(combo, dict) or not isinstance(combo.get("families"), list):
        return None
    got = []
    for req in combo["families"]:
        opts = _config_str_list(req)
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
    if not isinstance(standalone_list, list):
        return None, None
    for s in standalone_list:
        if not isinstance(s, dict) or not isinstance(s.get("family"), str):
            continue
        m = matched_by_family.get(s["family"])
        if m and (m.get("slot_provisional") or m.get("slot_gate_excluded")):
            # 슬롯 게이트의 미확정 고득점 제외·조합 무효 패밀리는 단독 승격하지 않는다.
            continue
        # 단독 핵심 C 금지 티어 하한: 규칙표가 더 느슨해도 T1~T2만 효력
        if m and m["tier"] <= min(2, int(_config_number(s.get("tier", 1), 1))):
            return s, m
    return None, None


def _find_essence_offer(class_rules, matched_by_family):
    """아직 없는 코어 패밀리 중 에센스로 확정 가능한 첫 후보."""
    offers = class_rules.get("essence_offers") if isinstance(class_rules, dict) else None
    for offer in offers if isinstance(offers, list) else ():
        if not isinstance(offer, dict):
            continue
        fam = offer.get("family")
        if isinstance(fam, str) and fam and fam not in matched_by_family:
            return offer
    return None


# ---------------------------------------------------------------------------
# 연속식 60% 점수제 엔진 (2026-12-19 셋톡 합의: 셰리·투들스)
# ---------------------------------------------------------------------------
# 적용 순서(합의 그대로):
#   ① 아키타입(빌드 유형) 1개 확정 — `archetypes` 가 있으면 유형별로 계산해 최고 점수 1개 채택,
#      없으면 기존 core_families/support_families 를 기본 아키타입으로 호환
#   ② 코어 점수 — 공통 티어 배점표(T1=30/T2=22/T3=15/T4=10) + T5 이하 저티어는 줄마다 감쇠하고
#      합산 상한(8점)을 둬서 저티어 4줄이 중티어 1줄(T4=10)을 이기지 못하게 한다
#   ③ 서포트 인정점 = min(서포트 합, 코어 점수 × 0.6) — 코어 0점이면 서포트 인정 0점(→ C 상한),
#      코어 19점↔21점 경계에서 점수가 튀지 않는 연속식
#   ④ 그 뒤에 필수옵 누락(장화 이속 등)·iLvl 컷·불확정 티어(uncertain=True) 상한(B)을 씌운다.
#      상한은 내리기만 한다 — 원래 C 인 아이템은 상한 때문에 B 가 되지 않고 C 그대로.
# 가이드 기반 슬롯별 가중치(docs/guide-valid-options.md, 2026-12-20).
# 전역 family_weights 위에 슬롯(canonical class)별 값을 우선 적용한다.
# 필수 옵션은 1.0, 선택 옵션은 낮춘다. 같은 생명력·저항이라도 투구(필수 1.0)와
# 장갑(공격 옵션이 우선이라 0.8)처럼 슬롯마다 가치가 다르다는 주인님 지적 반영.
# 수치는 가이드 필수/선택 구분을 옮긴 1차 추정치이며 실거래 검증값이 아니다.
# 단, 확정 경계 기준(T1 단독 30점·짝 합산·카오스 풀점수 등)을 깨는 코어 패밀리는
# 슬롯 표에서도 1.0을 유지한다. 슬롯 차이는 방어·정확도·재생·플라스크·능력치류와
# 장갑 생명력/저항처럼 가이드상 우선순위가 슬롯마다 갈리는 곳에 적용한다.
def _res_weights(v):
    return {k: v for k in ("FireResistance", "ColdResistance", "LightningResistance", "ChaosResistance")}


_WEAPON_SLOT_WEIGHTS = {
    "LocalPhysicalDamagePercent": 1.0,
    "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": 1.0,
    "PhysicalDamage": 1.0,
    "IncreasedWeaponElementalDamagePercent": 1.0,
    "FireDamage": 1.0, "ColdDamage": 1.0, "LightningDamage": 1.0,
    "IncreasedAttackSpeed": 1.0,
    "CriticalStrikeChanceIncrease": 1.0, "CriticalStrikeMultiplier": 1.0,
    "IncreaseSocketedGemLevel": 1.0,
}
_CASTER_SLOT_WEIGHTS = {
    "WeaponCasterDamagePrefix": 1.0, "SpellDamageAndMana": 1.0,
    "IncreasedCastSpeed": 1.0, "SpellCriticalStrikeChanceIncrease": 1.0,
    "CriticalStrikeMultiplier": 1.0, "IncreaseSocketedGemLevel": 1.0,
}
_SHIELD_SLOT_WEIGHTS = {
    "IncreasedLife": 1.0, "DefencesPercent": 0.9, "BaseLocalDefences": 0.6,
    "IncreasedShieldBlockPercentage": 1.0, "MaximumResistances": 0.95,
    "MaximumChaosResistance": 0.95, "MaximumFireResist": 0.95,
    "MaximumColdResist": 0.95, "MaximumLightningResistance": 0.95,
    "ReducedPhysicalDamageTaken": 0.85, "ReducedExtraDamageFromCrits": 0.8,
    "AllResistances": 0.95, "ArmourAppliesToElementalDamage": 0.55,
    "EvasionAppliesToDeflection": 0.55, "EnergyShieldRegeneration": 0.6,
    **_res_weights(1.0),
}
SLOT_FAMILY_WEIGHTS = {
    **{c: dict(_WEAPON_SLOT_WEIGHTS) for c in (
        "Bows", "Crossbows", "Spears", "Quarterstaves", "One Hand Swords",
        "Two Hand Swords", "One Hand Axes", "Two Hand Axes", "One Hand Maces",
        "Two Hand Maces", "Claws", "Daggers", "Flails")},
    "Traps": {**_WEAPON_SLOT_WEIGHTS, "TrapCooldownRecoveryWeapon": 1.0, "TrapGlobalLimit": 1.0},
    "Talismans": {**_WEAPON_SLOT_WEIGHTS, "WarcriesExertAnAdditionalAttack": 1.0, "DruidShapeshiftEffect": 1.0},
    **{c: dict(_CASTER_SLOT_WEIGHTS) for c in ("Wands", "Staves")},
    "Sceptres": {
        "LocalIncreasedSpiritPercent": 1.0, "AllDamage": 1.0, "MinionLife": 0.85,
        "IncreaseSocketedGemLevel": 1.0, "IncreasedCastSpeed": 0.8,
        "IncreasedAttackSpeed": 0.7, "PresenceRadius": 0.7,
        "CriticalStrikeChanceIncrease": 0.75, "CriticalStrikeMultiplier": 0.75,
    },
    "Quivers": {
        # 화살통 부풀림 방지: 물리 플랫·공속만 풀점수, 원소 플랫·활 피해%·치명타는
        # 겹겹이 쌓여 총점을 부풀리므로 슬롯 가중치로 낮춘다(2026-12-20 표본).
        "DamageWithWeaponTypeSkill": 0.85, "AdditionalArrows": 1.0,
        "IncreasedAttackSpeed": 1.0, "CriticalStrikeChanceIncrease": 0.85,
        "CriticalStrikeMultiplier": 0.85, "PhysicalDamage": 1.0,
        "FireDamage": 0.75, "ColdDamage": 0.75, "LightningDamage": 0.75,
        "ChanceToPierce": 0.7, "ProjectileSpeed": 0.7,
    },
    **{c: dict(_SHIELD_SLOT_WEIGHTS) for c in ("Tower Shields", "Targes", "Bucklers", "Crest Shields")},
    "Foci": {
        "DefencesPercent": 0.8, "BaseLocalDefences": 0.55,
        "BaseLocalDefencesAndMana": 0.7, "IncreasedCastSpeed": 0.85,
        "SpellCriticalStrikeChanceIncrease": 0.85, "CriticalStrikeMultiplier": 0.85,
        "IncreasedMana": 0.85, "IncreaseSocketedGemLevel": 1.0,
        "WeaponCasterDamagePrefix": 1.0,
    },
    "Gloves": {
        "IncreasedLife": 0.8, "DefencesPercent": 0.7, "BaseLocalDefences": 0.45,
        "BaseLocalDefencesAndLife": 0.8, "ArmourAppliesToElementalDamage": 0.45,
        "EvasionAppliesToDeflection": 0.45, "EnergyShieldRegeneration": 0.55,
        "IncreasedAttackSpeed": 1.0, "CriticalStrikeChanceIncrease": 0.85,
        "IncreasedAccuracy": 0.7, "IncreaseSocketedGemLevel": 1.0,
        **_res_weights(0.8),
    },
    "Boots": {
        "MovementVelocity": 1.0, "IncreasedLife": 1.0, "DefencesPercent": 0.85,
        "BaseLocalDefences": 0.5, "DefencesPercentAndStunThreshold": 0.65,
        "StunThreshold": 0.35, "ArmourAppliesToElementalDamage": 0.45,
        "EvasionAppliesToDeflection": 0.45, "EnergyShieldRegeneration": 0.55,
        "LifeRegeneration": 0.35, **_res_weights(1.0),
    },
    "Body Armours": {
        "IncreasedLife": 1.0, "DefencesPercent": 0.85, "BaseLocalDefences": 0.5,
        "BaseLocalDefencesAndDefencePercent": 0.75, "BaseLocalDefencesAndLife": 0.9,
        "BaseSpirit": 1.0, "ArmourAppliesToElementalDamage": 0.5,
        "EvasionAppliesToDeflection": 0.5, "EnergyShieldRegeneration": 0.6,
        "LifeRegeneration": 0.4, **_res_weights(1.0),
    },
    "Helmets": {
        "IncreasedLife": 1.0, "DefencesPercent": 0.85, "BaseLocalDefences": 0.5,
        "BaseLocalDefencesAndLife": 0.9, "BaseLocalDefencesAndMana": 0.6,
        "ArmourAppliesToElementalDamage": 0.5, "EvasionAppliesToDeflection": 0.5,
        "EnergyShieldRegeneration": 0.6, "IncreaseSocketedGemLevel": 1.0,
        "CriticalStrikeChanceIncrease": 0.8, "IncreasedAccuracy": 0.5,
        **_res_weights(1.0),
    },
    "Amulets": {
        "IncreaseSocketedGemLevel": 1.0, "BaseSpirit": 1.0, "IncreasedLife": 1.0,
        "AllResistances": 1.0, "CriticalStrikeChanceIncrease": 1.0,
        "CriticalStrikeMultiplier": 1.0, "IncreasedCastSpeed": 1.0,
        "SpellDamage": 1.0, "MaximumLifeIncreasePercent": 0.9,
        "MaximumManaIncreasePercent": 0.85, "AllAttributes": 0.75,
        "IncreasedEnergyShield": 0.7, "EnergyShieldPercent": 0.7,
        "EvasionRatingPercent": 0.7, "IncreasedPhysicalDamageReductionRatingPercent": 0.7,
        "PercentDamageGoesToMana": 0.7, "DamageTakenGainedAsLife": 0.7,
        **_res_weights(1.0),
    },
    "Rings": {
        "IncreasedLife": 1.0, "AllResistances": 1.0, "IncreasedCastSpeed": 0.85,
        "PhysicalDamage": 1.0, "FireDamage": 1.0, "ColdDamage": 1.0,
        "LightningDamage": 1.0, "FireDamagePercentage": 1.0,
        "ColdDamagePercentage": 1.0, "LightningDamagePercentage": 1.0,
        "IncreasedChaosDamage": 1.0, "IncreasedAccuracy": 0.7,
        "Dexterity": 1.0, "Intelligence": 1.0, "Strength": 1.0,
        "AllAttributes": 0.75, "IncreasedMana": 0.85, "ManaRegeneration": 0.7,
        **_res_weights(1.0),
    },
    "Belts": {
        "IncreasedLife": 1.0, "BeltFlaskChargesGained": 0.85,
        "BeltCharmChargesGained": 0.75, "BeltFlaskChargesUsed": 0.85,
        "BeltCharmChargesUsed": 0.75, "BeltFlaskRecoveryRate": 0.85,
        "FlaskChargeGeneration": 0.85, "BeltCharmDuration": 0.75,
        "IncreasedPhysicalDamageReductionRating": 0.45, "StunThreshold": 0.35,
        "Strength": 0.7, "IncreasedMana": 0.7, **_res_weights(1.0),
    },
}

# 슬롯별 등급 컷(2026-12-20 주인님 확정: 활 S와 반지 S는 기준이 다르다).
# 무기는 물리%·플랫·공속·젬레벨 등 코어가 겹겹이 쌓여 총점이 100을 쉽게 넘고
# (실측 미러 활 143점), 반지·장화·허리띠는 가격 코어 칸이 적어 같은 총점의
# 희귀도가 다르다. 그래서 S컷(무기는 A컷도)만 슬롯별로 나누고, B컷 30은 전 슬롯 유지한다
# A컷을 장화·목걸이에서 움직이면 확정 경계(장화 52점 B, 목걸이 저항 55점 A)가 깨져서다.
# (T1 코어 단독 30점=B라는 확정 경계와 단독 핵심 옵션 하한을 깨지 않기 위해서다).
# 수치는 실거래 분포 검증값이 아닌 1차 추정치이며 샘플이 쌓이면 조정한다.
_WEAPON_CUTS = {"S": 80, "A": 60, "B": 30}
_OFFHAND_CUTS = {"S": 75, "A": 55, "B": 30}
_ARMOUR_CUTS = {"S": 70, "A": 55, "B": 30}
_SMALL_CUTS = {"S": 65, "A": 55, "B": 30}
SLOT_CUTS = {
    **{c: dict(_WEAPON_CUTS) for c in (
        "Bows", "Crossbows", "Spears", "Quarterstaves", "One Hand Swords",
        "Two Hand Swords", "One Hand Axes", "Two Hand Axes", "One Hand Maces",
        "Two Hand Maces", "Claws", "Daggers", "Flails", "Traps", "Talismans",
        "Wands", "Staves", "Sceptres")},
    **{c: dict(_OFFHAND_CUTS) for c in (
        "Quivers", "Foci", "Tower Shields", "Targes", "Bucklers", "Crest Shields",
        "Amulets")},
    **{c: dict(_ARMOUR_CUTS) for c in ("Helmets", "Body Armours", "Gloves")},
    **{c: dict(_SMALL_CUTS) for c in ("Boots", "Belts", "Rings")},
    # 주얼 전용 컷: 옵션 최대 4칸이라 코어 2개=A, 코어 3개급=S로 본다.
    "Jewels": {"S": 80, "A": 60, "B": 35},
}

DEFAULT_SCORING = {
    "core_points": {"1": 30, "2": 22, "3": 15, "4": 10},
    "core_low_points": {"5": 5, "6": 4},
    "core_low_default": 3,
    "core_low_from_tier": 5,
    "core_low_decay": [1.0, 0.5, 0.25, 0.125],
    "core_low_cap": 8.0,
    "support_points": {"1": 15, "2": 11, "3": 8, "4": 5},
    "support_low_default": 2,
    "support_core_ratio": 0.6,
    # 패밀리별 가치 가중치(2026-12-20 주인님 지적: "아무리 T1이라도 일률적으로
    # 그런식으로 줘버리는건 말이 안되지 않아?"). 티어 배점에 곱하는 추정 가중치다.
    # 같은 T1이라도 가격을 만드는 옵션(생명력·젬 레벨·추가 화살 등, 가중치 1.0)과
    # 방어 flat·재생·기절 한계치 같은 보조 성격 옵션은 점수가 달라야 한다.
    # 수치는 실거래 분포로 검증된 값이 아니라 1차 선별용 추정치이며, 샘플이 쌓이면 조정한다.
    #   방어 flat(BaseLocalDefences 등) T1: 30 → 15 (생명력 없는 투구가 방어 T1만으로
    #   S 구간에 가던 문제). 방어%는 베이스 방어력을 실제로 키우므로 0.85로 덜 깎는다.
    #   생명력 재생 서포트 T1: 15 → 6. 기절 한계치·정확도는 코어에서 서포트로 내리고
    #   가중치도 낮춘다(role_demotions).
    "family_weights": {
        "BaseLocalDefences": 0.5,
        "IncreasedEnergyShield": 0.5,
        "IncreasedEvasionRating": 0.5,
        "IncreasedPhysicalDamageReductionRating": 0.5,
        "BaseLocalDefencesAndMana": 0.65,
        "BaseLocalDefencesAndDefencePercent": 0.75,
        "BaseLocalDefencesAndLife": 0.9,
        "DefencesPercent": 0.85,
        "EnergyShieldPercent": 0.85,
        "EvasionRatingPercent": 0.85,
        "IncreasedPhysicalDamageReductionRatingPercent": 0.85,
        "DefencesPercentAndStunThreshold": 0.7,
        "ArmourAppliesToElementalDamage": 0.5,
        "EvasionAppliesToDeflection": 0.5,
        "EnergyShieldRegeneration": 0.6,
        "LifeRegeneration": 0.4,
        "StunThreshold": 0.4,
        "IncreasedAccuracy": 0.6,
        "LifeLeech": 0.6,
        "ManaLeech": 0.6,
        "ManaRegeneration": 0.6,
        "ProjectileSpeed": 0.6,
        "ChanceToPierce": 0.7,
        "ReducedAilmentDuration": 0.5,
        "Thorns": 0.3,
    },
    # 슬롯별 가중치: 전역 family_weights보다 우선한다(compute_score의 canonical 기준).
    "slot_family_weights": SLOT_FAMILY_WEIGHTS,
    # 코어 목록에 있어도 실제로는 보조 성격이라 서포트로 내리는 패밀리.
    # 서포트 인정점 상한(코어×0.6) 안에 들어가므로 단독으로 등급을 끌어올리지 못한다.
    "role_demotions": {
        "ArmourAppliesToElementalDamage": "support",
        "EvasionAppliesToDeflection": "support",
        "LifeRegeneration": "support",
        "StunThreshold": "support",
        "IncreasedAccuracy": "support",
    },
    # 방어 부위 기초 부족 상한(추정 기준): 투구·갑옷·장갑·신발·벨트·방패류 희귀에서
    # 생명력도, 강한 에너지 보호막도 없고 저항 총합도 낮으며, 가격을 만드는 standout
    # 코어(가중 후 22점 이상)도 없으면 최대 B. 옵션 칸까지 4칸 이하면 제작 여지를
    # 살릴 기존 옵션이 약하다는 뜻이라 최대 C(버림)로 본다. 반대로 생명력/ES/저항
    # 스택/standout 중 하나라도 있으면 빈 칸은 엑잘 제작 여지로 보고 상한을 걸지 않는다.
    "armour_foundation": {
        "classes": [
            "Helmets",
            "Body Armours",
            "Gloves",
            "Boots",
            "Belts",
            "Tower Shields",
            "Targes",
            "Bucklers",
            "Crest Shields",
        ],
        "min_resistance_total": 70,
        "sparse_max_mods": 4,
        "standout_min_points": 22,
    },
    "cuts": {"S": 70, "A": 55, "B": 30},
    # 슬롯별 등급 컷: 전역 cuts보다 우선한다(cuts_for_slot). B컷은 전 슬롯 30 유지.
    "slot_cuts": SLOT_CUTS,
    # 원소 저항 합산 기여점 상한 — 원소 저항 3줄만으로 A가 되지 않게 B(30점)에 머문다.
    # 카오스 저항은 상한에서 분리한다(2026-12-19 주인님 승인): 1티어 24~27%로 수치가 낮고
    # 붙을 확률이 원소 저항의 1/4이라 희귀한데, 상한에 묶이면 원소 저항에 묻혀 깎였다.
    # 카오스는 티어 점수 그대로 기여한다. resistance_families(카오스 포함)는 S 게이트의
    # "저항 외 코어" 계산용으로 유지하고, 상한 대상은 resistance_cap_families(원소만)다.
    "resistance_cap": 30,
    "resistance_families": [
        "FireResistance",
        "ColdResistance",
        "LightningResistance",
        "ChaosResistance",
        "AllResistances",
    ],
    "resistance_cap_families": [
        "FireResistance",
        "ColdResistance",
        "LightningResistance",
        "AllResistances",
    ],
    # 방어 이중 계산 축소(확정: 2026-12-19 셋톡 #253~#263): 방어군(ES·회피·방어도 및 하이브리드 방어 패밀리
    # 전체 — 종류별 분리 없이 합산) 매칭 줄 중 최고 점수 1줄만 풀점수(1.0x), 나머지 줄은 defence_decay(0.5x)
    # 감쇠하고, 감쇠 후 합산이 defence_cap(45)을 넘으면 45로 상한한다.
    "defence_decay": 0.5,
    "defence_cap": 45,
    "defence_families": [
        "BaseLocalDefences",
        "BaseLocalDefencesAndLife",
        "BaseLocalDefencesAndDefencePercent",
        "BaseLocalDefencesAndMana",
        "DefencesPercent",
        "DefencesPercentAndStunThreshold",
        "EnergyShieldPercent",
        "EvasionRatingPercent",
        "IncreasedEnergyShield",
        "IncreasedEvasionRating",
        "IncreasedPhysicalDamageReductionRating",
        "IncreasedPhysicalDamageReductionRatingPercent",
    ],
    # 저항 스택 채점(확정: 2026-12-19 셋톡 #253~#263, 카오스 분리 2026-12-19 주인님 승인):
    # 룬 제외·고정 속성·인챈트 포함 **원소 저항 합계**(화염+냉기+번개) 기준 2단계 보너스.
    # 카오스는 상한 밖에서 티어 점수를 그대로 받으므로, 스택 총합에도 넣으면 같은 줄이
    # 이중으로 보상받는다. 임계치 140/160도 원소 3줄(45×3=135 일반, 47×3=141 경계) 기준으로
    # 잡힌 값이라 원소 합계로 분리한다.
    #   2단계: 원소 저항합 >= 160% 또는 단일 원소(화염/냉기/번개) >= 110% → +20
    #   1단계: 원소 저항합 >= 140% 또는 단일 원소 >= 100% → +10
    # S 상한 게이트: 보너스로 S가 되려면 보너스 제외 코어가 A컷(55) 이상이어야 한다
    #   (= 원소 저항 상한 30을 뺀 저항 외 코어 >= 25). 저항 외 코어가 약하면 최대 A로 묶는다.
    "resistance_stack_bonus": {
        "enabled": True,
        "exclude_runes": True,
        "include_enchant": True,
        "tiers": [
            {"tier": 2, "min_total": 160, "min_single": 110, "bonus": 20},
            {"tier": 1, "min_total": 140, "min_single": 100, "bonus": 10},
        ],
        "s_min_non_resistance_core": 25,
    },
    # 단독 코어 B 예외표(확정: 2026-12-19 셋톡 #171~#175): family → 허용 최대 티어 번호.
    # 총점 30점 미만이어도 점수와 무관하게 B로 승격한다. 단독 예외는 이 3종뿐이다.
    #   MovementVelocity T1 · BaseSpirit T1 · IncreaseSocketedGemLevel T2 이하
    "single_core_b_allowlist": {
        "MovementVelocity": 1,
        "BaseSpirit": 1,
        "IncreaseSocketedGemLevel": 2,
    },
    # 짝 조건 게이트(paired_core_gates — 7e2ea7e 확정 룰 구조): 패밀리별
    # apply_from_tier 이상 티어가 코어로 붙으면 requires_any 중 하나가 짝으로 기여(credited>0)하고
    # 합산이 min_score 이상일 때만 통과한다. 미통과(짝 없음/점수 미달)는 C로 막는다.
    #   MovementVelocity T2(+생명력/저항) · 물리%/물리%+정확도 T2(+플랫/공속/치명) ·
    #   SpellDamage·WeaponCasterDamagePrefix T2(+시전속도/주문치명/젬레벨) ·
    #   LocalIncreasedSpiritPercent 전체(+스피릿/소환수 코어 짝) — 짝 없으면 T1 30점도 C.
    "paired_core_gates": {
        "MovementVelocity": {
            "apply_from_tier": 2,
            "requires_any": [
                "IncreasedLife",
                "FireResistance",
                "ColdResistance",
                "LightningResistance",
                "ChaosResistance",
                "AllResistances",
                "BaseLocalDefences",
                "DefencesPercent",
                "BaseLocalDefencesAndLife",
                "BaseLocalDefencesAndDefencePercent",
                "IncreasedEnergyShield",
                "EnergyShieldPercent",
            ],
            "min_score": 30,
        },
        "LocalPhysicalDamagePercent": {
            "apply_from_tier": 2,
            "requires_any": [
                "PhysicalDamage",
                "IncreasedAttackSpeed",
                "CriticalStrikeChanceIncrease",
                "CriticalStrikeMultiplier",
            ],
            "min_score": 30,
        },
        "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": {
            "apply_from_tier": 2,
            "requires_any": [
                "PhysicalDamage",
                "IncreasedAttackSpeed",
                "CriticalStrikeChanceIncrease",
                "CriticalStrikeMultiplier",
            ],
            "min_score": 30,
        },
        "SpellDamage": {
            "apply_from_tier": 2,
            "requires_any": ["IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease", "IncreaseSocketedGemLevel"],
            "min_score": 30,
        },
        "WeaponCasterDamagePrefix": {
            "apply_from_tier": 2,
            "requires_any": ["IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease", "IncreaseSocketedGemLevel"],
            "min_score": 30,
        },
        "LocalIncreasedSpiritPercent": {
            "apply_from_tier": 1,
            "requires_any": [
                "BaseSpirit",
                "LocalIncreasedSpiritAndMana",
            ],
            "min_score": 30,
        },
    },
    # 공통+군별 오버레이: 저항·생명력 같은 공통 유효옵은 archetype_common에 한 번만 두고,
    # 각 아키타입의 core/support/dead_families에는 군별 추가분만 적는다.
    # 클래스/변형 archetype_common은 전역 공통표에 합집합으로 더해진다.
    "archetype_common": {
        "core_families": [],
        "support_families": [],
        "dead_families": [],
    },
    # 점수제 등급을 실제 최종 등급으로 쓸지 여부. rules 에 `grading.scoring.enabled` 또는
    # 클래스/변형 `archetypes` 가 정의되면 켜진다. 꺼져 있으면 기존 등급 규칙을 유지하고
    # 점수는 참고용으로만 계산·표시한다(기존 회귀 테스트 보호).
    "enabled": False,
}

# 부위별 필수옵. rules 의 variant/class `required_families` 로 덮어쓸 수 있다.
# 문자열 항목은 대체 불가 hard 필수옵(누락 시 최대 B)이다. dict 항목은 soft 필수옵으로,
# `substitutes` 중 서로 다른 선택 옵션이 `min_substitutes`개 이상, 각 T`max_tier` 이하,
# 인정점 합계 `min_substitute_points` 이상이면 필수옵 누락 상한을 적용하지 않는다.
# 장화 이동 속도는 다른 옵션으로 기능이 대체되지 않으므로 hard로 유지한다.
# 투구·갑옷 생명력은 ES·방어·저항·정신력·젬 레벨 조합이 실제로 수요를 만들 수 있어
# soft로 두고, 대체 조합까지 약할 때만 S 진입을 막는다(최대 A, 버림 판정은 아님).
_SOFT_LIFE_REQUIRED = {
    "family": "IncreasedLife",
    "cap": "A",
    "substitutes": [
        "MaximumLifeIncreasePercent",
        "BaseLocalDefencesAndLife",
        "DefencesPercent",
        "BaseLocalDefences",
        "BaseLocalDefencesAndDefencePercent",
        "BaseLocalDefencesAndMana",
        "EnergyShieldPercent",
        "IncreasedEnergyShield",
        "BaseSpirit",
        "IncreaseSocketedGemLevel",
        "FireResistance",
        "ColdResistance",
        "LightningResistance",
        "ChaosResistance",
        "AllResistances",
        "CriticalStrikeChanceIncrease",
        "IncreasedAccuracy",
    ],
    "min_substitutes": 2,
    "min_substitute_points": 30,
    "max_tier": 2,
}
DEFAULT_REQUIRED_FAMILIES = {
    "Boots": ["MovementVelocity"],
    "Helmets": [dict(_SOFT_LIFE_REQUIRED)],
    "Body Armours": [dict(_SOFT_LIFE_REQUIRED)],
}

GRADE_RANK = {"S": 3, "A": 2, "B": 1, "C": 0}
ROLE_KO = {"core": "코어", "support": "서포트", "dead": "무효", "other": "기타"}

# 옵션 패밀리 내부 키 → 화면 표시용 한국어 명칭. 내부 키/파싱/점수 로직은 그대로 두고
# 사용자 화면(오버레이·이유·기여점수·매칭 옵션)에 나올 때만 이 표로 바꿔 표시한다.
# 명칭은 rules 데이터의 한국어 티어 문구(poe2db 정본)를 기준으로 짧게 줄인 것이다.
FAMILY_DISPLAY_NAMES_KO = {
    "AdditionalAmmo": "추가 장전 볼트",
    "AdditionalArrows": "추가 투사체 초과 확률",
    "AdditionalArrowFlat": "추가 화살",
    "MinionDamageIncrease": "소환수 피해",
    "AdditionalChargeChance": "격분 충전 추가 획득 확률",
    "AdditionalShadeLimit": "음영 제한",
    "AftershockChance": "여진 초과 확률",
    "AilmentEffect": "상태 이상 강도",
    "AllAttributes": "모든 능력치",
    "AllDamage": "동료 피해",
    "AllResistances": "모든 원소 저항",
    "ArmourAppliesToElementalDamage": "방어도 원소 피해 적용",
    "ArmourBreak": "파괴되는 방어구",
    "BaseLocalDefences": "기본 방어력",
    "BaseLocalDefencesAndDefencePercent": "기본 방어력·방어%",
    "BaseLocalDefencesAndLife": "방어%·최대 생명력",
    "BaseLocalDefencesAndMana": "에너지 보호막%·최대 마나",
    "BaseSpirit": "정신력",
    "BeltCharmChargesGained": "호신부 충전량",
    "BeltCharmChargesUsed": "호신부 충전 소모량 감소",
    "BeltCharmDuration": "호신부 효과 지속시간",
    "BeltFlaskChargesGained": "플라스크 충전량",
    "BeltFlaskChargesUsed": "플라스크 충전 소모량 감소",
    "BeltFlaskRecoveryRate": "플라스크 생명력 회복 속도",
    "ChanceToPierce": "관통 초과 확률",
    "ChaosDamage": "카오스 추가 피해",
    "ChaosResistance": "카오스 저항",
    "ColdDamage": "냉기 추가 피해",
    "ColdDamagePercentage": "냉기 피해%",
    "ColdResistance": "냉기 저항",
    "CriticalStrikeChanceIncrease": "치명타 확률",
    "CriticalStrikeMultiplier": "치명타 피해 배율",
    "CurseEffectiveness": "저주 강도",
    "DamageTakenGainedAsLife": "받은 피해 생명력 회생",
    "DamageWithWeaponTypeSkill": "무기 스킬 피해%",
    "DefencesPercent": "방어%",
    "DefencesPercentAndStunThreshold": "방어%·기절 한계치",
    "Dexterity": "민첩",
    "DruidShapeshiftEffect": "형상 변환 보너스",
    "ElementalInfusion": "원소 주입 최대치",
    "ElementalResistance": "원소 저항",
    "EnergyShieldPercent": "에너지 보호막%",
    "EnergyShieldRegeneration": "에너지 보호막 재충전 속도",
    "EvasionAppliesToDeflection": "회피 기반 튕겨내기",
    "EvasionRatingPercent": "회피%",
    "ExposureEffect": "노출 효과",
    "FireDamage": "화염 추가 피해",
    "FireDamagePercentage": "화염 피해%",
    "FireResistance": "화염 저항",
    "FissureChance": "추가 균열 확률",
    "FlaskChargeGeneration": "플라스크 초당 충전",
    "FreezeDamageIncrease": "동결 축적",
    "GloryGeneration": "처치 시 영광 생성",
    "GrenadeCooldownUse": "유탄 재사용 횟수",
    "IgniteChanceIncrease": "인화성 강도",
    "IncreaseSocketedGemLevel": "스킬 레벨",
    "IncreasedAccuracy": "정확도",
    "IncreasedAttackSpeed": "공격 속도",
    "IncreasedCastSpeed": "시전 속도",
    "IncreasedChaosDamage": "카오스 피해%",
    "IncreasedDecay": "부패 강도",
    "IncreasedEnergyShield": "최대 에너지 보호막",
    "IncreasedEvasionRating": "회피",
    "IncreasedLife": "최대 생명력",
    "IncreasedMana": "최대 마나",
    "IncreasedPhysicalDamageReductionRating": "방어도",
    "IncreasedPhysicalDamageReductionRatingPercent": "방어도%",
    "IncreasedShieldBlockPercentage": "막기 확률",
    "IncreasedWeaponElementalDamagePercent": "원소 공격 피해%",
    "Intelligence": "지능",
    "ItemFoundRarityIncrease": "아이템 희귀도",
    "ItemFoundRarityIncreasePrefix": "아이템 희귀도",
    "LifeGainPerTarget": "명중 시 생명력 획득",
    "LifeGainedFromEnemyDeath": "처치 시 생명력 획득",
    "LifeLeech": "생명력 흡수",
    "LifeRegeneration": "생명력 재생",
    "LightRadiusAndAccuracy": "정확도·시야 반경",
    "LightRadiusAndManaRegeneration": "마나 재생·시야 반경",
    "LightningDamage": "번개 추가 피해",
    "LightningDamagePercentage": "번개 피해%",
    "LightningResistance": "번개 저항",
    "LocalAttributeRequirements": "능력치 요구사항 감소",
    "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": "물리 피해%·정확도",
    "LocalIncreasedSpiritAndMana": "정신력%·최대 마나",
    "LocalIncreasedSpiritPercent": "정신력%",
    "LocalPhysicalDamagePercent": "물리 피해%",
    "ManaGainedFromEnemyDeath": "처치 시 마나 획득",
    "ManaLeech": "마나 흡수",
    "ManaRegeneration": "마나 재생 속도",
    "MaximumChaosResistance": "카오스 저항 최대치",
    "MaximumColdResist": "냉기 저항 최대치",
    "MaximumDarkness": "어둠 최대치",
    "MaximumFireResist": "화염 저항 최대치",
    "MaximumLifeIncreasePercent": "최대 생명력%",
    "MaximumLightningResistance": "번개 저항 최대치",
    "MaximumManaIncreasePercent": "최대 마나%",
    "MaximumRage": "격노 최대치",
    "MaximumResistances": "모든 원소 저항 최대치",
    "MinionLife": "소환수 최대 생명력%",
    "MovementVelocity": "이동 속도",
    "MovementVelocityPenalty": "이동 속도 페널티 감소",
    "PercentDamageGoesToMana": "받은 피해 마나 회생",
    "PhysicalDamage": "물리 추가 피해",
    "PresenceRadius": "접근 효과 범위",
    "ProjectileSpeed": "투사체 속도",
    "ReducedAilmentDuration": "감전 지속시간 감소",
    "ReducedExtraDamageFromCrits": "받는 치명타 피해 보너스 감소",
    "ReducedPhysicalDamageTaken": "받는 물리 피해 추가 감소",
    "ShockChanceIncrease": "감전 확률",
    "SpellCriticalStrikeChanceIncrease": "주문 치명타 확률",
    "SpellDamage": "주문 피해%",
    "SpellDamageAndMana": "주문 피해 증폭·최대 마나",
    "SpellsFire2AdditionalProjectileChance": "주문 추가 투사체 확률",
    "Strength": "힘",
    "StunDamageIncrease": "기절 축적",
    "StunThreshold": "기절 한계치",
    "Thorns": "물리 가시 피해",
    "TrapCooldownRecoveryWeapon": "덫 재사용 대기시간 회복 속도",
    "TrapGlobalLimit": "덫 제한",
    "WarcriesExertAnAdditionalAttack": "함성 추가 강화",
    "WeaponCasterDamagePrefix": "주문 피해 증폭",
    "WitheredEffect": "위축 강도",
}


def family_display_name(family):
    """내부 패밀리 키를 화면 표시용 한국어 명칭으로 바꾼다. 매핑에 없으면 원본 유지."""
    if not family:
        return family
    return FAMILY_DISPLAY_NAMES_KO.get(str(family), family)

# 감사 14차: 옵션 패밀리는 전수 매핑돼 있었으나, 화면에 함께 나가는
# 클래스명(canonical_class)·접두/접미 종류·영문 클라이언트 태그가
# 영어 내부 키 그대로 표시됐다. 표시 계층에서만 한국어로 바꾼다.
CLASS_DISPLAY_NAMES_KO = {
    "Bows": "활", "Crossbows": "쇠뇌", "Spears": "창",
    "Quarterstaves": "육척봉", "One Hand Swords": "한손 검",
    "Two Hand Swords": "양손 검", "One Hand Axes": "한손 도끼",
    "Two Hand Axes": "양손 도끼", "One Hand Maces": "한손 철퇴",
    "Two Hand Maces": "양손 철퇴", "Claws": "클로", "Daggers": "단검",
    "Flails": "도리깨", "Wands": "마법봉", "Staves": "지팡이",
    "Sceptres": "셉터", "Traps": "덫", "Talismans": "부적",
    "Quivers": "화살통", "Tower Shields": "거대 방패", "Targes": "타지",
    "Bucklers": "버클러", "Crest Shields": "문양 방패", "Foci": "집중구",
    "Gloves": "장갑", "Boots": "장화", "Body Armours": "갑옷",
    "Helmets": "투구", "Amulets": "목걸이", "Rings": "반지",
    "Belts": "허리띠", "Jewels": "주얼", "Charms": "호신부",
    "Life Flasks": "생명력 플라스크", "Mana Flasks": "마나 플라스크",
    "Waystones": "경로석", "Tablets": "서판",
}


def class_display_name(canonical):
    if not canonical:
        return canonical
    return CLASS_DISPLAY_NAMES_KO.get(str(canonical), canonical)


AFFIX_DISPLAY_NAMES_KO = {
    "prefix": "접두어", "suffix": "접미어", "implicit": "고정 속성",
    "enchant": "인챈트", "corrupted": "타락", "fractured": "분열",
    "rune": "각인", "crafted": "제작", "desecrated": "모독",
    # 한국어 매핑 재점검: 주석 종류(line_annotation_kind)로만 들어오는 값도 표에 둔다.
    "augmented": "증폭", "scourge": "스컬지",
}

TAG_DISPLAY_NAMES_KO = {
    "attack": "공격", "elemental": "원소", "damage": "피해",
    "resistance": "저항", "life": "생명력", "physical": "물리",
    "lightning": "번개", "fire": "화염", "cold": "냉기", "mana": "마나",
    "attribute": "능력치", "armour": "방어도", "energy shield": "에너지 보호막",
    "evasion": "회피", "critical": "치명타", "chaos": "카오스",
    "speed": "속도", "ailment": "상태 이상", "caster": "시전",
    "gem": "젬", "minion": "소환수", "charm": "호신부", "curse": "저주",
    "aura": "오라", "projectile": "투사체", "melee": "근접",
    "spell": "주문", "duration": "지속시간", "defence": "방어",
    "defense": "방어",
    # 한국어 매핑 재점검: 영문 클라이언트 헤더 태그 중 빠져 있던 능력치·플라스크 계열.
    "strength": "힘", "dexterity": "민첩", "intelligence": "지능",
    "flask": "플라스크", "jewel": "주얼", "block": "막기",
    "stun": "기절", "bleed": "출혈", "poison": "중독",
    "ignite": "점화", "shock": "감전", "freeze": "동결",
    "chill": "냉각", "wither": "위축", "companion": "동료",
}


def tag_display_name(tag):
    return TAG_DISPLAY_NAMES_KO.get(str(tag).strip().lower(), tag)


# 한국어 매핑 재점검: 전용 판정의 "판정 대상이 아닌 희귀도" 이유에 영문 원문이
# 그대로 나가던 것을 표시 계층에서 한국어로 바꾼다(파싱 값은 그대로).
RARITY_DISPLAY_NAMES_KO = {
    "normal": "일반", "magic": "매직", "rare": "희귀", "unique": "고유",
    "currency": "화폐", "gem": "젬", "divination card": "점술 카드",
    "quest": "퀘스트",
}


def rarity_display_name(raw, rarity=None):
    for cand in (raw, rarity):
        if cand and str(cand).strip().lower() in RARITY_DISPLAY_NAMES_KO:
            return RARITY_DISPLAY_NAMES_KO[str(cand).strip().lower()]
    return raw or rarity

# 아이템 희귀도는 서포트 점수를 주지 않는다. 룰셋 아키타입에 서포트로 남아 있어도 무효로 고정한다.
ALWAYS_DEAD_FAMILIES = {"ItemFoundRarityIncrease", "ItemFoundRarityIncreasePrefix"}

# 미지원 신규 클래스(기준표 미비) → C 로 뭉개지 말고 별도 '판정 보류' 상태로 표시한다(셰리·투들스 합의).
# 2026-12-19 poe2db 1.0 재확인으로 덫(Traps, ItemClassesCode TrapTool)·부적(Talismans, ItemClassesCode Talisman)이
# 실제 아이템 클래스로 존재함이 확인되어 기준표(rules-draft/rules-scoring)에 반영하고 보류를 해제했다.
HOLD_CLASS_ALIASES = set()
HOLD_GRADE = "보류"
HOLD_LABEL = "판정 보류 (미지원 신규 클래스 — 추후 기준표 추가 예정)"


def is_hold_class(item_class):
    """`덫`/`Traps`, `부적`/`Talismans` 처럼 기준표가 아직 없는 신규 클래스인지."""
    if not item_class:
        return False
    s = re.sub(r"\s+", "", unicodedata.normalize("NFC", str(item_class))).lower()
    return s in HOLD_CLASS_ALIASES


def merge_scoring_config(rules=None):
    """DEFAULT_SCORING 에 rules 의 `grading.scoring`(또는 `scoring`) 설정을 덮어쓴다."""
    cfg = {k: _copy_config_value(v) for k, v in DEFAULT_SCORING.items()}
    raw = None
    if rules is not None and isinstance(getattr(rules, "data", None), dict):
        grading = rules.data.get("grading")
        if isinstance(grading, dict):
            raw = grading.get("scoring")
        if raw is None:
            raw = rules.data.get("scoring")
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k == "single_core_b_allowlist":
                # 예외표는 통째로 덮어쓴다(빈 표로 끌 수도 있게). 값이 숫자가
                # 아닌 항목은 버리고, 표 자체가 깨졌으면 기본 예외표를 유지한다.
                if isinstance(v, dict):
                    cfg[k] = {
                        family: int(max_tier)
                        for family, max_tier in v.items()
                        if isinstance(family, str) and _is_finite_number(max_tier)
                    }
                elif isinstance(v, list) and not v:
                    cfg[k] = {}
            elif k == "paired_core_gates":
                if isinstance(v, dict):
                    gates = {}
                    for family, spec in v.items():
                        if not isinstance(family, str) or not isinstance(spec, dict):
                            continue
                        gates[family] = {
                            "apply_from_tier": int(_config_number(spec.get("apply_from_tier", 1), 1)),
                            "requires_any": _config_str_list(spec.get("requires_any")),
                            "min_score": _config_number(spec.get("min_score", 30), 30),
                        }
                    cfg[k] = gates
                elif isinstance(v, list) and not v:
                    cfg[k] = {}
            elif k == "archetype_common" and isinstance(v, dict):
                merged = {
                    key: list((DEFAULT_SCORING.get(k) or {}).get(key) or [])
                    for key in ("core_families", "support_families", "dead_families")
                }
                for key in merged:
                    seen = set(merged[key])
                    for family in _config_str_list(v.get(key)):
                        if family not in seen:
                            seen.add(family)
                            merged[key].append(family)
                cfg[k] = merged
            elif k in ("slot_family_weights", "slot_cuts") and isinstance(v, dict):
                # 슬롯→패밀리 2단계 표라 슬롯 단위로 통째 교체하지 않고 패밀리 단위로 덮는다.
                # 값이 숫자가 아닌 항목은 기본 가중치·컷을 유지한다(조용한 점수 변동 방지).
                merged = {slot: dict(w) for slot, w in (DEFAULT_SCORING.get(k) or {}).items()}
                for slot, weights in v.items():
                    if not isinstance(slot, str) or not isinstance(weights, dict):
                        continue
                    target = merged.setdefault(slot, {})
                    for family, weight in weights.items():
                        if isinstance(family, str) and _is_finite_number(weight):
                            target[family] = weight
                cfg[k] = merged
            elif k in DEFAULT_SCORING:
                # 중첩 항목까지 기본값 구조로 정제한다(cuts.S·core_points.1 등).
                cfg[k] = _sanitize_config_value(DEFAULT_SCORING[k], v)
            else:
                cfg[k] = v
    return cfg


def _tier_points(table, tier, default=None):
    if not isinstance(table, dict):
        return default
    for key in (tier, str(tier)):
        if key in table:
            return float(table[key]) if _is_finite_number(table[key]) else default
    return default


def support_credit(core_score, support_sum, ratio=0.6):
    """서포트 인정점 = min(서포트 합, 코어 점수 × ratio). 코어 0이면 0(연속식)."""
    core_score = _config_number(core_score, 0.0)
    support_sum = _config_number(support_sum, 0.0)
    if core_score <= 0 or support_sum <= 0:
        return 0.0
    return min(support_sum, core_score * _config_number(ratio, 0.6))


def _round_half_up(v):
    """0.5는 항상 올리는 반올림. 파이썬 round()의 은행가 반올림은 컷이
    짝수(70·30)면 69.5·29.5가 통과하고 홀수(55·35)면 54.5·34.5가
    떨어져 경계 동작이 컷마다 달라지므로 쓰지 않는다.

    등급 경계 반올림 재점검: 기여점수(소수 2~4자리) 합산이 수학적으로는 54.5인데
    부동소수점 오차로 54.49999999999999가 되면 경계에서 떨어진다.
    1e-9 허용오차를 둬 합산 오차만 흡수하고, 54.499999(1e-6 아래)처럼
    실제로 경계 아래인 값은 그대로 떨어뜨린다."""
    v = _config_number(v, 0.0)
    if v >= 0:
        return int(math.floor(v + 0.5 + 1e-9))
    return int(math.ceil(v - 0.5 - 1e-9))


def _round_half_up_places(v, places=1):
    """소수 places 자리 0.5 올림(표시·DPS 경계용). round()/%.1f의
    은행가 반올림·이진 표현 때문에 199.95가 199.9로 떨어져 무기 DPS
    상한(200) 경계 동작이 값마다 달라지는 것을 막는다."""
    scale = 10 ** int(_config_number(places, 1))
    return _round_half_up(_config_number(v, 0.0) * scale) / scale


def grade_from_total(total, cuts=None):
    """총점 → 점수제 등급(S/A/B/C). 표시 총점(반올림 정수)과 같은 값으로 판정한다."""
    if not isinstance(cuts, dict):
        cuts = DEFAULT_SCORING["cuts"]
    t = float(_round_half_up(_config_number(total, 0.0)))
    if t >= _config_number(cuts.get("S", 70), 70):
        return "S"
    if t >= _config_number(cuts.get("A", 55), 55):
        return "A"
    if t >= _config_number(cuts.get("B", 30), 30):
        return "B"
    return "C"


def cuts_for_slot(cfg=None, canonical=None):
    """슬롯별 등급 컷. 슬롯 표에 있으면 그 값을, 없으면 전역 cuts를 쓴다."""
    cfg = cfg if isinstance(cfg, dict) else merge_scoring_config(None)
    base = _sanitize_config_value(DEFAULT_SCORING["cuts"], cfg.get("cuts"))
    slot_cuts = cfg.get("slot_cuts")
    slot = slot_cuts.get(canonical) if isinstance(slot_cuts, dict) else None
    if isinstance(slot, dict):
        for grade, cut in slot.items():
            if grade in base and _is_finite_number(cut):
                base[grade] = cut
    return base

def _allocate_rounded(weights, target, step=1.0):
    """가중치 비례 배분하되 반올림 오차가 누적되지 않도록 최대잔여법으로 합계를 target 에 정확히 맞춘다.

    step=1.0 이면 정수 배분, 0.1 이면 소수 첫째 자리 배분. 비례 축소한 기여점수들이
    표시 반올림 때문에 29/31 처럼 어긋나는 것을 막는다(합계는 항상 target).
    """
    weights = [max(0.0, float(w or 0.0)) for w in weights]
    total_w = sum(weights)
    if not weights or total_w <= 0:
        return [0.0 for _ in weights]
    # 등급 경계 반올림 재점검: round() 은행가 반올림이면 target 54.5·34.5(짝수 쪽)가
    # 54·34로 배분돼 표시 총점(55·35)과 합계가 어긋난다. 0.5 올림 통일.
    units_total = _round_half_up(float(target) / float(step))
    raw_units = [w / total_w * units_total for w in weights]
    floors = [int(math.floor(x + 1e-9)) for x in raw_units]
    remainder = units_total - sum(floors)
    if remainder > 0:
        order = sorted(
            range(len(weights)), key=lambda i: (raw_units[i] - floors[i], -i), reverse=True
        )
        for i in order[:remainder]:
            floors[i] += 1
    elif remainder < 0:
        order = sorted(range(len(weights)), key=lambda i: (raw_units[i] - floors[i], i))
        for i in order[: (-remainder)]:
            floors[i] -= 1
    return [round(u * float(step), 10) for u in floors]


def grade_with_allowlist(total, allowlist_elig, cuts=None, gate_block=None):
    """점수 → 등급. 총점이 B컷 미만(C)이어도 단독 코어 B 예외표에 해당하면 B로 승격한다.

    gate_block 이 있으면(paired_core_gates 미통과 — 짝 없음 또는 합산 min_score 미달)
    총점이 30점에 닿아도 C로 막는다. 반환: (grade, promoted). 예외는 '끌어올리기'만 하며,
    이 뒤에 씌우는 상한(필수옵·iLvl·불확정)은 여전히 최대 B로 내리기만 한다.
    """
    if gate_block:
        return "C", False
    g = grade_from_total(total, cuts)
    if g == "C" and allowlist_elig:
        return "B", True
    return g, False


@functools.lru_cache(maxsize=4096)
def _roll_percentile_cached(tier_kr, tier_en, lines, roll_ranges):
    match = {
        "tier_text_kr": tier_kr,
        "tier_text_en": tier_en,
        "lines": list(lines),
        "roll_ranges": [
            [{"min": lo, "max": hi, "value": v} for (lo, hi, v) in group]
            for group in roll_ranges
        ] or None,
    }
    return _roll_percentile_uncached(match)


def _roll_percentile(match):
    # 성능·메모리 재점검: 같은 매칭이 아키타입 조합마다 다시 채점돼 굴림 위치를
    # 반복 계산한다. 입력이 같으면 결과도 같아 경계 있는 캐시를 둔다.
    try:
        lines = tuple(match.get("lines") or [])
        roll_ranges = tuple(
            tuple((float(r["min"]), float(r["max"]), float(r["value"])) for r in (group or []))
            for group in (match.get("roll_ranges") or [])
        )
        return _roll_percentile_cached(
            match.get("tier_text_kr"), match.get("tier_text_en"), lines, roll_ranges
        )
    except (TypeError, ValueError, KeyError, AttributeError):
        return _roll_percentile_uncached(match)


def _roll_percentile_uncached(match):
    """매칭 옵션의 티어 구간 내 굴림 위치(0=하한, 1=상한). 모르면 None.

    Ctrl+Alt+C 굴림 범위(roll_ranges)가 있으면 그걸 우선 쓰고, 없으면 티어 문구의
    `(lo—hi)` 구간과 실제 줄 수치를 컴파일된 세그먼트 캡처로 대조한다.
    구간 폭이 0인 고정값은 제외한다.
    """
    pcts = []
    for group in match.get("roll_ranges") or []:
        for r in group or []:
            lo, hi, v = float(r["min"]), float(r["max"]), float(r["value"])
            if hi > lo:
                pcts.append(min(1.0, max(0.0, (v - lo) / (hi - lo))))
    if pcts:
        return round(sum(pcts) / len(pcts), 4)
    lines = [_normalized_mod_line(x) for x in (match.get("lines") or [])]
    for text_key in ("tier_text_kr", "tier_text_en"):
        text = match.get(text_key)
        if not text:
            continue
        segs = [s.strip() for s in str(text).split(" / ")]
        if len(segs) != len(lines):
            continue
        cand = []
        ok = True
        for seg_text, line in zip(segs, lines):
            compiled = None
            for variant in [seg_text] + _kr_alias_variants(seg_text):
                c = _compile_segment(variant)
                if c and c["regex"].match(line):
                    compiled = c
                    break
            if compiled is None:
                ok = False
                break
            vals = _captured_values(compiled["regex"].match(line))
            if len(vals) != len(compiled["ranges"]):
                ok = False
                break
            for (lo, hi), (v1, v2) in zip(compiled["ranges"], vals):
                if hi <= lo:
                    continue
                v = v1 if v2 is None else (v1 + v2) / 2.0
                cand.append(min(1.0, max(0.0, (v - lo) / (hi - lo))))
        if ok and cand:
            return round(sum(cand) / len(cand), 4)
    return None


_DEFENCE_HEADER_LABELS = {
    "방어도": "armour", "armour": "armour", "armor": "armour",
    "회피": "evasion", "evasion": "evasion",
    "에너지 보호막": "energy_shield", "energy shield": "energy_shield",
    # 방패 막기 확률은 노출용으로 파싱하되 베이스 방어 비율에는 넣지 않는다
    # (같은 클래스 상위 베이스는 막기 확률이 같아 비율을 희석만 한다). 감사 8차.
    "막기 확률": "block_chance", "block chance": "block_chance",
}


def compute_defence_header(text):
    """헤더 방어 수치(방어도/회피/에너지 보호막/막기 확률) 파싱. 없으면 None."""
    out = {}
    for raw in (_normalize_clipboard_text(text or "")).replace("\r\n", "\n").split("\n"):
        ln = strip_annotation(raw).strip()
        if ":" not in ln:
            continue
        label, val = ln.split(":", 1)
        key = _DEFENCE_HEADER_LABELS.get(label.strip().lower())
        if not key or key in out:
            continue
        m = _NUMBER_RE.search(val)
        if m:
            out[key] = float(m.group(0))
    return out or None


def _sanitized_ilvl_cut(variant):
    """변형 ilvl_cut에서 숫자 컷만 남긴다(깨진 값은 컷 없음으로)."""
    raw = variant.get("ilvl_cut") if isinstance(variant, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {
        key: raw[key]
        for key in ("core_t1", "core_t2")
        if _is_finite_number(raw.get(key))
    }


def _defence_base_ratios(header, top_bases):
    """스탯별 (헤더 ÷ 상위 베이스 최대) 비율 목록. 모르면 빈 목록."""
    if not isinstance(header, dict) or not header or not isinstance(top_bases, list):
        return []
    refs = {}
    for base in top_bases:
        if not isinstance(base, dict):
            continue
        for prop in _config_str_list(base.get("properties")):
            if ":" not in prop:
                continue
            label, val = prop.split(":", 1)
            key = _DEFENCE_HEADER_LABELS.get(label.strip().lower())
            if not key or key == "block_chance":
                continue
            m = _NUMBER_RE.search(val)
            if m:
                refs[key] = max(refs.get(key, 0.0), float(m.group(0)))
    return [
        header[k] / refs[k]
        for k in header
        if k != "block_chance" and refs.get(k, 0) > 0 and _is_finite_number(header[k])
    ]


def defence_base_ratio(header, top_bases):
    """헤더 방어 수치 ÷ 상위 베이스 최대 방어 수치(스탯별 평균 비율). 모르면 None.

    헤더 수치는 옵션·퀄리티가 반영된 값이라 비율이 1을 넘을 수 있다.
    낮은 베이스는 방어% 옵션이 붙어도 절대 수치가 낮게 남아 여기서 걸린다.
    낮은 베이스 상한(0.4/0.65)은 이 평균 기준을 유지한다(F4).
    """
    ratios = _defence_base_ratios(header, top_bases)
    if not ratios:
        return None
    return round(sum(ratios) / len(ratios), 4)


def defence_base_ratio_max(header, top_bases):
    """스탯별 비율 중 최대값. 모르면 None.

    F4/F2(셰리 판정): 방어 하한은 평균이 아니라 스탯별 최대 비율로
    본다. 하이브리드(2특성·3특성 모두)는 한 스탯이 2.5배를 넘어도
    다른 스탯이 평균을 끌어내려 하한이 안 열리던 비대칭이 있었다.
    한 스탯이라도 상위 베이스 2.5배면 그 구간 가치는 실재한다.
    """
    ratios = _defence_base_ratios(header, top_bases)
    if not ratios:
        return None
    return round(max(ratios), 4)


def compute_score(matches, core_families, support_families, dead_families=None, cfg=None, resistance_totals=None, canonical=None):
    """매칭된 모드들 → 코어/서포트 인정점/총점/옵션별 기여점수.

    - 패밀리 단위로 1회만 계산한다(하이브리드 2줄은 매칭 레코드 1개 = 1개 모드, 이중 계산 없음).
      단, 스킬 레벨(IncreaseSocketedGemLevel)은 범위(모든 주문/화염 주문/투사체 등)가 다른 줄이
      같은 스킬에 겹쳐 붙을 수 있어 줄 단위로 남긴다. 서로 다른 빌드 축의 줄은 조합 분리
      (_slot_gate_combo_variants)가 제외하므로 여기서 합산되는 것은 같은 축 줄뿐이다.
    - 원소 저항(resistance_cap_families)의 코어/서포트 합산 기여점은 resistance_cap(기본 30)이 상한이다.
      초과하면 원소 저항 레코드들의 점수를 비례 축소하고 각 레코드에 uncapped_points / capped_by 를 남긴다.
      카오스 저항은 상한 밖에서 티어 점수 그대로 기여한다(수치 낮고 희귀 — 원소에 묻히지 않게 분리).
    - 방어군(defence_families)은 최고 점수 1줄만 풀점수, 나머지 줄은 defence_decay(0.5x) 감쇠 후
      합산이 defence_cap(45)을 넘으면 최대잔여법으로 45에 맞춰 축소한다(defence_decay / defence_cap 기록).
      종류(ES/회피/방어도) 구분 없이 방어군 전체를 합산한다.
    - 저항 스택 보너스(resistance_stack_bonus): resistance_totals(룬 제외·고정 속성·인챈트 포함 **원소** 저항 합계)가
      임계치를 넘으면 2단계(+20)·1단계(+10) 보너스를 총점에 더한다. 룬·카오스는 제외하고 인챈트는 포함한다
      (카오스는 상한 밖 풀점수로 이미 보상받으므로 스택 총합에서 빼 이중 보상을 막는다).
    - T5 이하 코어는 줄마다 감쇠(100%→50%→25%…) + 합산 상한(기본 8점).
    - 서포트 인정점은 min(서포트 합, 코어 × 0.6) 비례 배분.
    - 단독 코어 B 예외(single_core_b_allowlist): 코어 기여 레코드가 정확히 1개이고 그 패밀리가
      single_core_b_allowlist 에 있으며 티어가 허용 최대 티어 이하면
      single_core_allowlist 후보로 남긴다(등급 승격은 grade_with_allowlist).
    - 짝 조건 게이트(paired_core_gates): apply_from_tier 이상 티어의 패밀리가 코어일 때
      requires_any 중 하나가 짝으로 기여(credited>0)하고 합산이 min_score 이상이면 통과,
      아니면 paired_gate_block 으로 남겨 grade_with_allowlist 가 C로 막는다.
    """
    cfg = cfg if isinstance(cfg, dict) and cfg else merge_scoring_config(None)
    core_set = set(_config_str_list(core_families)) | EXTRA_CORE_FAMILIES
    sup_set = set(_config_str_list(support_families))
    # 패밀리별 가치 가중치 + 역할 강등(코어→서포트). 가중치는 티어 배점에 곱한다.
    family_weights = cfg.get("family_weights")
    family_weights = family_weights if isinstance(family_weights, dict) else {}
    # 가이드 기반 슬롯별 가중치: canonical 슬롯 표에 있으면 전역 가중치보다 우선한다.
    slot_table = cfg.get("slot_family_weights")
    slot_weights = slot_table.get(canonical) if isinstance(slot_table, dict) else None
    slot_weights = slot_weights if isinstance(slot_weights, dict) else {}
    role_demotions = cfg.get("role_demotions")
    role_demotions = role_demotions if isinstance(role_demotions, dict) else {}

    def _weight_value(raw):
        if not _is_finite_number(raw):
            return 1.0
        # 가중치는 티어 배점의 할인율이다. rules 오타(예: 8.5)가 등급을
        # 폭주시키지 않도록 0~1로 제한한다.
        return min(1.0, max(0.0, float(raw)))

    def _weight(fam):
        if fam in slot_weights:
            return _weight_value(slot_weights[fam])
        return _weight_value(family_weights.get(fam, 1.0))
    dead_set = set(_config_str_list(dead_families)) | ALWAYS_DEAD_FAMILIES
    res_set = set(_config_str_list(cfg.get("resistance_families")))
    # 상한 대상은 원소 저항만. 구버전 rules 에 resistance_cap_families 가 없으면
    # resistance_families 에서 카오스만 빼서 같은 동작을 보장한다.
    cap_families = _config_str_list(cfg.get("resistance_cap_families"))
    if cap_families:
        res_cap_set = set(cap_families)
    else:
        res_cap_set = res_set - {"ChaosResistance"}
    def_set = set(_config_str_list(cfg.get("defence_families")))

    by_family = {}
    skill_level_matches = []
    seen_skill_lines = set()
    for m in matches or []:
        fam = m.get("family")
        if fam is None:
            continue
        if fam == "IncreaseSocketedGemLevel":
            # 감사 5차: 모든 주문 +3과 화염 주문 +4처럼 범위가 다른 스킬 레벨 줄은
            # 같은 패밀리라는 이유로 최고 티어 1줄만 남기면 나머지 줄이 통째로 사라진다.
            # 줄 단위로 남기고, 축이 다른 줄(화염/냉기, 주문/소환수)은 조합 분리에서 제외한다.
            key = tuple(m.get("lines") or [])
            if key not in seen_skill_lines:
                seen_skill_lines.add(key)
                skill_level_matches.append(m)
            continue
        prev = by_family.get(fam)
        if prev is None or int(m.get("tier", 99)) < int(prev.get("tier", 99)):
            by_family[fam] = m

    records = []
    record_sources = []
    for fam, m in list(by_family.items()) + [
        ("IncreaseSocketedGemLevel", m) for m in skill_level_matches
    ]:
        tier = int(m.get("tier", 99))
        records.append(
            {
                "family": fam,
                "tier": tier,
                "hybrid": bool(m.get("hybrid")),
                "lines": list(m.get("lines") or []),
                "role": "other",
                "points": 0.0,
                "credited": 0.0,
                "crafted": bool(m.get("crafted")),
                "desecrated": bool(m.get("desecrated")),
                "fractured": bool(m.get("fractured")),
                "slot_provisional": bool(m.get("slot_provisional")),
            }
        )
        record_sources.append(m)

    low_from = int(_config_number(cfg.get("core_low_from_tier", 5), 5))
    core_high_recs = []
    core_low = []
    sup_recs = []
    for rec, source in zip(records, record_sources):
        fam = rec["family"]
        tier = rec["tier"]
        rec["weight"] = _weight(fam)
        rec["global_weight"] = _weight_value(family_weights.get(fam, 1.0))
        rec["weight_source"] = "slot" if fam in slot_weights else "global"
        # 티어 내 굴림 위치(감사 3차): 점수에는 곱하지 않는다 — T1 단독 30점=B 같은
        # 확정 경계 기준이 굴림값 때문에 흔들리면 안 된다. 대신 기여 레코드에
        # roll_percentile/roll_factor 를 노출해 하한·상한 굴림을 구분해 보여준다.
        # 점수 반영 폭은 표본 대조 후 정책 합의가 필요하다.
        pct = _roll_percentile(source)
        rec["roll_percentile"] = pct
        rec["roll_factor"] = round(0.95 + 0.10 * pct, 4) if pct is not None else 1.0
        if rec.get("slot_provisional"):
            # 슬롯 게이트가 "옵션은 인식하되 확정 고득점에서 제외"로 표시한 패밀리(화살통 추가 화살 계열).
            # 새 가중치 숫자를 만들지 않고 코어/서포트 채점과 단독 승격에서만 뺀다(기록은 유지).
            rec["role"] = "other"
            rec["score_excluded_reason"] = "slot_provisional_high_score_excluded"
            continue
        demoted = role_demotions.get(fam) == "support" and fam in core_set
        if fam in ALWAYS_DEAD_FAMILIES:
            rec["role"] = "dead"
        elif fam in core_set and not demoted:
            rec["role"] = "core"
            pts = _tier_points(cfg.get("core_points"), tier)
            if pts is not None and tier < low_from:
                rec["base_points"] = pts
                rec["points"] = round(pts * rec["weight"], 4)
                rec["credited"] = rec["points"]
                core_high_recs.append(rec)
            else:
                core_low.append(rec)
        elif fam in sup_set or demoted:
            rec["role"] = "support"
            if demoted:
                rec["demoted_from"] = "core"
            pts = _tier_points(cfg.get("support_points"), tier)
            if pts is None or tier >= low_from:
                pts = _config_number(cfg.get("support_low_default", 2), 2)
            rec["base_points"] = pts
            rec["points"] = round(pts * rec["weight"], 4)
            sup_recs.append(rec)
        elif fam in dead_set:
            rec["role"] = "dead"

    # ② 코어 저티어(T5 이하): 줄마다 감쇠 + 합산 상한
    core_low.sort(key=lambda r: (r["tier"], r["family"]))
    decay = _sanitize_config_value(DEFAULT_SCORING["core_low_decay"], cfg.get("core_low_decay"))
    weighted = []
    for i, rec in enumerate(core_low):
        base = _tier_points(cfg.get("core_low_points"), rec["tier"])
        if base is None:
            base = _config_number(cfg.get("core_low_default", 3), 3)
        rec["base_points"] = float(base)
        w = float(decay[min(i, len(decay) - 1)])
        weighted.append(float(base) * rec.get("weight", 1.0) * w)
    raw_low = sum(weighted)
    cap_low = _config_number(cfg.get("core_low_cap", 8.0), 8.0)
    scale_low = (cap_low / raw_low) if (raw_low > cap_low and raw_low > 0) else 1.0
    low_credited = (
        _allocate_rounded(weighted, cap_low, 1.0) if scale_low < 1.0 else [wv * scale_low for wv in weighted]
    )
    for rec, wv, cred in zip(core_low, weighted, low_credited):
        rec["points"] = wv
        rec["credited"] = cred

    # ②-a 방어 이중 계산 축소: 방어군 매칭 줄 중 최고 점수 1줄만 풀점수(1.0x), 나머지는 defence_decay(0.5x)
    # 감쇠 → 감쇠 후 합산이 defence_cap(45)을 넘으면 최대잔여법(정수)으로 45에 맞춰 상한한다.
    def_decay = _config_number(cfg.get("defence_decay", 0.5), 0.5)
    def_cap = cfg.get("defence_cap")
    if def_cap is not None and not _is_finite_number(def_cap):
        def_cap = DEFAULT_SCORING["defence_cap"]
    def_recs = [
        r
        for r in records
        if r["role"] in ("core", "support") and r["family"] in def_set and r["points"] > 0
    ]
    defence_decay = {
        "factor": def_decay,
        "applied": False,
        "top": None,
        "before": 0.0,
        "after": 0.0,
        "rows": [],
    }
    defence_cap = {
        "cap": def_cap,
        "raw": 0.0,
        "total": 0.0,
        "applied": False,
        "capped": [],
    }
    if def_recs:
        # 최고 점수 1줄이 풀점수(동점이면 낮은 티어 → family 이름순으로 결정적 선택)
        ordered = sorted(def_recs, key=lambda r: (-float(r["points"]), int(r["tier"]), r["family"]))
        top = ordered[0]
        defence_decay["top"] = {
            "family": top["family"],
            "tier": top["tier"],
            "role": top["role"],
            "points": round(float(top["points"]), 4),
        }
        before_total = sum(float(r["points"]) for r in ordered)
        for idx, r in enumerate(ordered):
            base = float(r["points"])
            factor = 1.0 if idx == 0 else def_decay
            after = base if factor == 1.0 else round(base * factor, 10)
            if after != base:
                r["raw_points"] = round(base, 4)
                r["defence_decay_factor"] = factor
                r["points"] = after
                if r["role"] == "core":
                    r["credited"] = after
                defence_decay["applied"] = True
            defence_decay["rows"].append(
                {
                    "family": r["family"],
                    "tier": r["tier"],
                    "role": r["role"],
                    "raw": round(base, 4),
                    "factor": factor,
                    "points_after": round(after, 4),
                }
            )
        after_total = sum(float(r["points"]) for r in ordered)
        defence_decay["before"] = round(before_total, 4)
        defence_decay["after"] = round(after_total, 4)
        defence_cap["raw"] = round(after_total, 4)
        defence_cap["total"] = round(after_total, 4)
        if def_cap is not None and float(def_cap) < after_total:
            # 표시 반올림 오차가 누적되지 않도록 최대잔여법(정수)으로 배분한다(합계는 정확히 defence_cap).
            def_alloc = _allocate_rounded([r["points"] for r in ordered], float(def_cap), 1.0)
            capped_rows = []
            for r, new_pts in zip(ordered, def_alloc):
                before = r["points"]
                r["uncapped_points"] = round(before, 4)
                r["points"] = float(new_pts)
                r["credited"] = float(new_pts) if r["role"] == "core" else 0.0
                r["capped_by"] = "defence_cap"
                capped_rows.append(
                    {
                        "family": r["family"],
                        "tier": r["tier"],
                        "role": r["role"],
                        "raw": round(before, 4),
                        "points_after": round(float(new_pts), 4),
                    }
                )
            defence_cap["applied"] = True
            defence_cap["total"] = round(sum(r["points"] for r in ordered), 4)
            defence_cap["capped"] = capped_rows

    # ②-b 원소 저항 합산 상한: 코어/서포트를 불문하고 원소 저항 패밀리 기여점 합을 cap 이하로 비례 축소.
    # 카오스 저항은 상한 밖 — 티어 점수 그대로 기여한다.
    res_cap = cfg.get("resistance_cap")
    if res_cap is not None and not _is_finite_number(res_cap):
        res_cap = DEFAULT_SCORING["resistance_cap"]
    res_recs = [
        r
        for r in records
        if r["role"] in ("core", "support") and r["family"] in res_cap_set and r["points"] > 0
    ]
    chaos_recs = [
        r
        for r in records
        if r["role"] in ("core", "support") and r["family"] == "ChaosResistance" and r["points"] > 0
    ]
    raw_res = sum(r["points"] for r in res_recs)
    resistance_cap = {
        "cap": res_cap,
        "families": sorted(res_cap_set),
        "raw": round(raw_res, 4),
        "total": round(raw_res, 4),
        "applied": False,
        "capped": [],
        # 상한에서 분리된 카오스 기여(표시·검증용)
        "chaos_excluded_points": round(sum(r["points"] for r in chaos_recs), 4),
    }
    if res_cap is not None and raw_res > 0 and float(res_cap) < raw_res:
        # 비례 축소 시 표시 반올림 오차가 누적되지 않도록 최대잔여법(정수)으로 배분한다.
        # (합계는 정확히 resistance_cap — 표시 합이 29/31 로 새지 않는다)
        res_alloc = _allocate_rounded([r["points"] for r in res_recs], float(res_cap), 1.0)
        capped_rows = []
        for r, new_pts in zip(res_recs, res_alloc):
            before = r["points"]
            r["uncapped_points"] = round(before, 4)
            r["points"] = float(new_pts)
            r["credited"] = float(new_pts) if r["role"] == "core" else 0.0
            r["capped_by"] = "resistance_cap"
            capped_rows.append(
                {
                    "family": r["family"],
                    "tier": r["tier"],
                    "role": r["role"],
                    "raw": round(before, 4),
                    "points_after": round(float(new_pts), 4),
                }
            )
        resistance_cap["applied"] = True
        resistance_cap["total"] = round(sum(r["points"] for r in res_recs), 4)
        resistance_cap["capped"] = capped_rows

    # ②-d 저항 스택 보너스(확정 #253~#263, 카오스 분리): 룬 제외·고정 속성·인챈트 포함 **원소** 저항 합계 기준 2단계(+20/+10).
    # 카오스는 상한 밖 풀점수를 받으므로 스택 총합에서 제외한다(이중 보상 방지).
    stack_cfg = _sanitize_config_value(
        DEFAULT_SCORING["resistance_stack_bonus"], cfg.get("resistance_stack_bonus")
    )
    stack_enabled = bool(stack_cfg.get("enabled", True))
    stack_tiers = [dict(t) for t in stack_cfg.get("tiers") or []]
    stack_totals = {}
    stack_total = 0.0
    stack_grand_total = 0.0
    stack_max_single = 0.0
    stack_max_element = None
    stack_bonus = 0
    stack_tier_hit = None
    if isinstance(resistance_totals, dict):
        for k in ("fire", "cold", "lightning", "chaos"):
            stack_totals[k] = round(_config_number(resistance_totals.get(k), 0.0), 4)
        # 스택 총합 = 원소 저항합(화염+냉기+번개). 카오스 포함 총합(total)은 표시용으로만 남긴다.
        stack_total = round(
            stack_totals.get("fire", 0.0) + stack_totals.get("cold", 0.0) + stack_totals.get("lightning", 0.0),
            4,
        )
        stack_grand_total = round(
            _config_number(
                resistance_totals.get("total"), sum(stack_totals.values())
            ),
            4,
        )
        # 단일 원소 저항 = 화염/냉기/번개 중 최대(카오스는 원소에 포함하지 않는다)
        for k in ("fire", "cold", "lightning"):
            if stack_totals.get(k, 0.0) > stack_max_single:
                stack_max_single = stack_totals[k]
                stack_max_element = k
    if stack_enabled and stack_tiers and (stack_total > 0 or stack_max_single > 0):
        for spec in sorted(stack_tiers, key=lambda s: -_config_number(s.get("bonus", 0), 0)):
            min_total = _config_number(spec.get("min_total", 1e9), 1e9)
            min_single = _config_number(spec.get("min_single", 1e9), 1e9)
            if stack_total >= min_total or stack_max_single >= min_single:
                stack_bonus = int(_config_number(spec.get("bonus", 0), 0))
                stack_tier_hit = spec
                break
    resistance_stack_bonus = {
        "enabled": stack_enabled,
        "applied": bool(stack_bonus > 0),
        "tier": int(_config_number(stack_tier_hit.get("tier", 0), 0)) if stack_tier_hit else 0,
        "bonus": stack_bonus,
        "basis": "rune_excluded_enchant_included_elemental_only",
        "exclude_runes": bool(stack_cfg.get("exclude_runes", True)),
        "include_enchant": bool(stack_cfg.get("include_enchant", True)),
        "total": stack_total,
        "elemental_total": stack_total,
        "grand_total": stack_grand_total,
        "chaos": round(stack_totals.get("chaos", 0.0), 4),
        "max_single": stack_max_single,
        "max_element": stack_max_element,
        "elements": stack_totals,
        "threshold": (
            {
                "min_total": _config_number(stack_tier_hit.get("min_total", 0), 0),
                "min_single": _config_number(stack_tier_hit.get("min_single", 0), 0),
            }
            if stack_tier_hit
            else None
        ),
        "thresholds": stack_tiers,
        "s_min_non_resistance_core": _config_number(stack_cfg.get("s_min_non_resistance_core", 0), 0),
    }

    core_score = sum(r["credited"] for r in records if r["role"] == "core")
    res_core_score = sum(
        r["credited"] for r in records if r["role"] == "core" and r["family"] in res_set
    )
    non_res_core_score = core_score - res_core_score
    resistance_stack_bonus["resistance_core"] = round(res_core_score, 4)
    resistance_stack_bonus["non_resistance_core"] = round(non_res_core_score, 4)
    resistance_stack_bonus["core_side_total"] = round(core_score + stack_bonus, 4)

    # ③ 서포트 인정점 = min(서포트 합, 코어 × 0.6) — 표시 합이 총점과 일치하도록 정수 배분
    sup_sum = sum(r["points"] for r in sup_recs)
    credit_exact = support_credit(core_score, sup_sum, cfg.get("support_core_ratio", 0.6))
    credit = float(_round_half_up(credit_exact)) if credit_exact > 0 else 0.0
    if sup_sum > 0 and credit > 0:
        sup_alloc = _allocate_rounded([r["points"] for r in sup_recs], credit, 1.0)
        for rec, cpts in zip(sup_recs, sup_alloc):
            rec["credited"] = cpts
    else:
        credit = 0.0
        for rec in sup_recs:
            rec["credited"] = 0.0

    # ②-c 단독 코어 B 예외 후보 + 짝 조건 게이트(paired_core_gates — 7e2ea7e 룰 구조)
    allow = cfg.get("single_core_b_allowlist") or {}
    gates = cfg.get("paired_core_gates") or {}
    allow_elig = None
    gate_records = []
    gate_block = None
    core_recs = [r for r in records if r["role"] == "core" and r["credited"] > 0]
    if len(core_recs) == 1 and isinstance(allow, dict):
        only = core_recs[0]
        max_tier = allow.get(only["family"])
        if _is_finite_number(max_tier) and only["tier"] <= min(2, int(max_tier)):
            allow_elig = {"family": only["family"], "tier": only["tier"], "max_tier": min(2, int(max_tier))}
    total_exact = core_score + credit + float(stack_bonus)
    if isinstance(gates, dict):
        for fam, spec in gates.items():
            rec = next((r for r in core_recs if r["family"] == fam), None)
            if rec is None or not isinstance(spec, dict):
                continue
            apply_from = int(_config_number(spec.get("apply_from_tier", 1), 1))
            if rec["tier"] < apply_from:
                # 예: apply_from_tier=2 → T1 단독은 게이트 대상이 아니라 일반 점수 판정(30점=B)
                continue
            min_score = _config_number(spec.get("min_score", 30), 30)
            req = _config_str_list(spec.get("requires_any"))
            pairs = [
                r
                for r in records
                if r is not rec
                and r["role"] in ("core", "support")
                and r["credited"] > 0
                and (not req or r["family"] in req)
            ]
            # 게이트 취지는 약한 단독 코어의 B 승격 방지다. 게이트 대상을 빼고도
            # 나머지 코어만으로 B컷(30)에 닿는 아이템은 독립 가치가 있으므로
            # 짝 목록에 없다는 이유만으로 A/S 점수를 C로 버리지 않는다.
            # 감사 27차: 기준이 55(A컷)로 잡혀 있어 나머지 코어 30~54점인
            # 아이템(활 물리% T2+화염 플랫 T1 합산 52점)이 C로 버려졌다.
            other_core = sum(r["credited"] for r in core_recs if r is not rec)
            # 등급 경계 반올림 재점검: 등급 컷은 반올림 총점으로 판정하므로(29.5→30=B)
            # 짝 게이트 min_score·독립 통과(30)도 같은 반올림 기준으로 본다.
            # 미반올림으로 보면 총점 표시 30점 B인데 게이트만 C로 막는다.
            independent = _round_half_up(other_core) >= 30
            passed = (bool(pairs) and _round_half_up(total_exact) >= min_score) or independent
            state = {
                "family": fam,
                "tier": rec["tier"],
                "apply_from_tier": apply_from,
                "requires_any": req,
                "pairs": [p["family"] for p in pairs],
                "pair_credited": round(sum(p["credited"] for p in pairs), 4),
                "other_core_credited": round(other_core, 4),
                "independent_pass": independent,
                "min_score": min_score,
                "total": _round_half_up(total_exact),
                "passed": passed,
            }
            gate_records.append(state)
            if not passed and gate_block is None:
                gate_block = state

    records.sort(key=lambda r: (-r["credited"], r["tier"], r["family"]))
    return {
        "core": round(core_score, 4),
        "support_raw": round(sup_sum, 4),
        "support_credit": round(credit, 4),
        "resistance_stack_bonus_total": float(stack_bonus),
        "total_exact": round(total_exact, 4),
        "total": _round_half_up(total_exact),
        "contributions": records,
        "defence_decay": defence_decay,
        "defence_cap": defence_cap,
        "resistance_cap": resistance_cap,
        "resistance_stack_bonus": resistance_stack_bonus,
        "single_core_allowlist": allow_elig,
        "paired_core_gates": gate_records,
        "paired_gate_block": gate_block,
    }


def _archetype_common_sets(cls, variant, common=None):
    """전역→클래스→변형 archetype_common을 합집합으로 모은다."""
    merged = {
        "core_families": set(),
        "support_families": set(),
        "dead_families": set(),
    }
    for source in (
        common,
        (cls or {}).get("archetype_common"),
        (variant or {}).get("archetype_common"),
    ):
        if not isinstance(source, dict):
            continue
        for key in merged:
            merged[key].update(_config_str_list(source.get(key)))
    return merged


def resolve_archetypes(cls, variant, common=None):
    """① 아키타입 목록 확정.

    공통 유효옵은 전역/클래스/변형 `archetype_common`에 한 번만 두고, 각
    아키타입의 core/support/dead_families는 군별 오버레이로 해석한다.
    기존처럼 아키타입마다 전체 목록을 펼친 rules도 그대로 동작한다.
    `archetypes`가 없으면 기존 core/support를 기본 아키타입으로 호환한다.
    """
    cls = cls if isinstance(cls, dict) else {}
    variant = variant if isinstance(variant, dict) else {}
    common_sets = _archetype_common_sets(cls, variant, common)
    raw = None
    if isinstance(variant.get("archetypes"), (dict, list)) and variant.get("archetypes"):
        raw = variant["archetypes"]
    elif isinstance(cls.get("archetypes"), (dict, list)) and cls.get("archetypes"):
        raw = cls["archetypes"]
    archs = []
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = [(None, spec) for spec in raw]
    else:
        items = []
    for idx, (key, spec) in enumerate(items):
        if isinstance(spec, dict):
            core = _config_str_list(spec.get("core_families"))
            core += _config_str_list(spec.get("core_overlay_families"))
            core += _config_str_list(spec.get("overlay_core_families"))
            sup = _config_str_list(spec.get("support_families"))
            sup += _config_str_list(spec.get("support_overlay_families"))
            sup += _config_str_list(spec.get("overlay_support_families"))
            dead = _config_str_list(spec.get("dead_families"))
            dead += _config_str_list(spec.get("dead_overlay_families"))
            dead += _config_str_list(spec.get("overlay_dead_families"))
            tag = spec.get("tag") or spec.get("name") or key
            name = spec.get("name") or key or tag or ("archetype%d" % (idx + 1))
        elif isinstance(spec, (list, tuple)):
            core = _config_str_list(spec)
            sup = []
            dead = []
            tag = key
            name = key or ("archetype%d" % (idx + 1))
        else:
            continue
        archs.append(
            {
                "name": name,
                "tag": tag,
                "core_families": (
                    common_sets["core_families"] | set(core)
                ) - ALWAYS_DEAD_FAMILIES,
                "support_families": (
                    common_sets["support_families"] | set(sup)
                ) - ALWAYS_DEAD_FAMILIES,
                "dead_families": (
                    common_sets["dead_families"] | set(dead)
                ) | ALWAYS_DEAD_FAMILIES,
                "common_core_count": len(common_sets["core_families"]),
                "common_support_count": len(common_sets["support_families"]),
                "common_dead_count": len(common_sets["dead_families"]),
                "explicit": True,
            }
        )
    if archs:
        return archs, True
    core = set(_config_str_list(variant.get("core_families")) or _config_str_list(cls.get("core_families")))
    sup = set(_config_str_list(cls.get("support_families")))
    dead = set(_config_str_list(cls.get("dead_families")))
    return (
        [
            {
                "name": "기본",
                "tag": None,
                "core_families": core - ALWAYS_DEAD_FAMILIES,
                "support_families": sup - ALWAYS_DEAD_FAMILIES,
                "dead_families": dead | ALWAYS_DEAD_FAMILIES,
                "explicit": False,
            }
        ],
        False,
    )


_MELEE_CLASSES = {
    "Spears", "Quarterstaves", "One Hand Swords", "Two Hand Swords",
    "One Hand Axes", "Two Hand Axes", "One Hand Maces", "Two Hand Maces",
    "Claws", "Daggers", "Flails",
}
_SHIELD_CLASSES = {"Tower Shields", "Targes", "Bucklers", "Crest Shields"}
# 로컬 물리%와 원소 추가 피해가 함께 붙는 무기군 — 물리 축과 원소 축을
# 한 조합에 합산하지 않는다(가이드 15개 조합표: 근접·얼음 화살·소이 사격·
# 십자 베기 부적·덫). 마법봉/지팡이의 '추가 피해로 획득'과 화살통·장갑·반지의
# 공격 추가 피해는 원소끼리 겹쳐 먹는 축이라 제외한다.
_WEAPON_ELEMENTAL_PREFIX = {
    "Bows": "활",
    "Crossbows": "석궁",
    "Talismans": "부적",
    "Traps": "덫",
}
_ELEMENTAL_ADDED = {"FireDamage": "화염", "ColdDamage": "냉기", "LightningDamage": "번개"}
_PHYSICAL_FAMILIES = {
    "LocalPhysicalDamagePercent",
    "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
    "PhysicalDamage",
}
_LIFE_FAMILIES = {"IncreasedLife", "MaximumLifeIncreasePercent", "BaseLocalDefencesAndLife"}
_ES_FAMILIES = {
    "IncreasedEnergyShield", "EnergyShieldPercent", "BaseLocalDefencesAndMana",
    "BaseLocalDefences", "DefencesPercent",
}
_SHIELD_BODY_FAMILIES = {"BaseSpirit", "LocalIncreasedSpiritPercent", "MovementVelocity"}
_SHIELD_ARMOUR_FAMILIES = {
    "BaseLocalDefences", "DefencesPercent", "IncreasedPhysicalDamageReductionRating",
    "IncreasedPhysicalDamageReductionRatingPercent",
}
# 반지 속성 피해%: 화염/냉기/번개/카오스는 서로 다른 빌드 축이라 한 조합에 합산하지 않는다.
# (공격 추가 피해 플랫은 원소끼리 겹쳐 먹지만, 피해% 증가는 해당 속성 피해에만 붙는다.)
_RING_DAMAGE_PERCENT = {
    "FireDamagePercentage": "화염",
    "ColdDamagePercentage": "냉기",
    "LightningDamagePercentage": "번개",
    "IncreasedChaosDamage": "카오스",
}
_SKILL_AXIS_LABELS = {
    "all": "모든 스킬",
    "all_spell": "주문",
    "minion": "소환",
    "projectile": "투사체",
    "melee": "근접",
    "trap": "덫",
}
_SKILL_AXIS_HINTS = {
    "all_spell": "주문",
    "minion": "소환",
    "projectile": "공격",
    "melee": "공격",
    "trap": "공격",
}
_SKILL_ATTRIBUTE_KO = {
    "화염": "화염", "냉기": "냉기", "번개": "번개", "카오스": "카오스", "물리": "물리",
    "fire": "화염", "cold": "냉기", "lightning": "번개", "chaos": "카오스",
    "physical": "물리",
}


def _skill_level_axis(line):
    """스킬 레벨 줄 → 빌드 축 키. 예: 모든 화염 주문 → attr:화염, 모든 투사체 → projectile."""
    parsed = parse_skill_level_option(line)
    if not parsed:
        return None
    scope = parsed["scope"]
    if scope != "attribute_spell":
        if scope == "other":
            text = normalize_text_ws(parsed.get("scope_text") or "")
            low = text.lower()
            if not text:
                return "all"
            if "근접" in text or "melee" in low:
                return "melee"
            if "덫" in text or "trap" in low:
                return "trap"
            return "other:%s" % text
        return scope
    text = normalize_text_ws(parsed.get("scope_text") or "")
    low = text.lower()
    for key, ko in _SKILL_ATTRIBUTE_KO.items():
        if key in text or key in low:
            return "attr:%s" % ko
    return "attr:%s" % text


def _skill_axes_compatible(axis, other):
    """두 스킬 레벨 축이 같은 스킬에 겹쳐 붙을 수 있는가.

    모든 주문+화염 주문, 주문+투사체(투사체 주문), 덫+투사체는 겹친다.
    화염/냉기, 주문/소환수, 근접/투사체는 서로 다른 축이라 합산하지 않는다.
    """
    if axis == other or axis == "all" or other == "all":
        return True
    pair = {axis, other}
    if "all_spell" in pair and (
        any(a.startswith("attr:") for a in pair) or "projectile" in pair
    ):
        return True
    if "projectile" in pair and (
        any(a.startswith("attr:") for a in pair) or "trap" in pair
    ):
        return True
    return False


def _skill_axis_tag(axes):
    """채택된 스킬 레벨 축 집합 → 빌드 태그와 아키타입 힌트."""
    axes = set(axes or [])
    attrs = sorted(a.split(":", 1)[1] for a in axes if a.startswith("attr:"))
    if attrs:
        tag = "주문×%s" % attrs[0]
        if "projectile" in axes:
            tag += "×투사체"
        return tag, "주문"
    if "all_spell" in axes and "projectile" in axes:
        return "주문×투사체", "주문"
    if "trap" in axes and "projectile" in axes:
        return "공격×덫×투사체", "공격"
    for axis in ("all_spell", "minion", "projectile", "melee", "trap"):
        if axis in axes:
            label = _SKILL_AXIS_LABELS[axis]
            hint = _SKILL_AXIS_HINTS.get(axis)
            tag = label if hint == label else "%s×%s" % (hint, label)
            return tag, hint
    if "all" in axes:
        return "모든 스킬", None
    return None, None


def _slot_gate_combo_variants(canonical, matches):
    """대표 케이스 조합 변형 — 조합별로 따로 계산해 최고 한 조합만 채택한다.

    제외된 옵션은 쓰레기 칸으로 세지 않고 기여 0으로만 기록한다(무효 옵션만 제외).
    """
    fams = {m.get("family") for m in matches or []}
    # 조합 차원(무기 축·스킬 축·방어 단계 등)은 서로 독립이라 교차곱으로 결합한다.
    # 차원을 대안으로 나열만 하면 한 차원의 변형에서 다른 차원의 합산이 되살아난다.
    dimensions = []

    def variant(name, dead=(), excluded_lines=(), badges=(), hint=None):
        return {
            "name": name,
            "dead_families": set(dead),
            "excluded_lines": set(excluded_lines),
            "badges": list(badges),
            "archetype_hint": hint,
        }

    if canonical in _MELEE_CLASSES or canonical in _WEAPON_ELEMENTAL_PREFIX:
        present = [f for f in _ELEMENTAL_ADDED if f in fams]
        if len(present) >= 2:
            prefix = _WEAPON_ELEMENTAL_PREFIX.get(canonical, "근접")
            dim = [variant("%s×물리" % prefix, dead=set(_ELEMENTAL_ADDED) | {"IncreasedWeaponElementalDamagePercent"})]
            for fam, ko in _ELEMENTAL_ADDED.items():
                if fam in present:
                    if canonical == "Crossbows" and fam == "FireDamage":
                        name = "소이 사격(물리·화염)"
                    elif canonical == "Crossbows" and fam == "ColdDamage":
                        name = "영구 결빙 볼트(물리·냉기)"
                    else:
                        name = "%s×물리·%s" % (prefix, ko)
                    dim.append(variant(name, dead=set(_ELEMENTAL_ADDED) - {fam}))
            dim.append(variant("%s×원소" % prefix, dead=set(_PHYSICAL_FAMILIES)))
            dimensions.append(dim)

    if canonical == "Rings":
        present = [f for f in _RING_DAMAGE_PERCENT if f in fams]
        if present:
            # 한 속성만 있어도 빌드 태그를 그 속성으로 붙이고, 여러 속성이면
            # 최고 한 속성 조합만 채택한다(화염+냉기+번개% T1x3 = 90점 합산 방지).
            dimensions.append([
                variant(
                    "주문×%s" % _RING_DAMAGE_PERCENT[fam],
                    dead=set(_RING_DAMAGE_PERCENT) - {fam},
                    hint="주문",
                )
                for fam in present
            ])

    # 마법봉·지팡이·목걸이에서 확인한 축 분리는 다른 슬롯의 스킬 레벨에도 같은 원리다.
    # 집중구는 기존 조합 이름(마법/소환수 조합)을 유지하므로 아래에서 따로 다룬다.
    if canonical != "Foci":
        skill_lines = []
        for m in matches or []:
            if m.get("family") != "IncreaseSocketedGemLevel":
                continue
            for line in m.get("lines") or []:
                axis = _skill_level_axis(line)
                if axis:
                    skill_lines.append((line, axis))
        if skill_lines:
            dim = []
            seen_excluded = set()
            for _line, axis in skill_lines:
                excluded = [
                    ln for ln, other in skill_lines
                    if not _skill_axes_compatible(axis, other)
                ]
                key = frozenset(excluded)
                if key in seen_excluded:
                    continue
                seen_excluded.add(key)
                kept_axes = {
                    other for _ln, other in skill_lines
                    if _skill_axes_compatible(axis, other)
                }
                tag, hint = _skill_axis_tag(kept_axes)
                dim.append(variant(tag, excluded_lines=excluded, hint=hint))
            if dim:
                dimensions.append(dim)

    if canonical == "Foci":
        spell_lines, minion_lines = [], []
        for m in matches or []:
            if m.get("family") != "IncreaseSocketedGemLevel":
                continue
            for line in m.get("lines") or []:
                parsed = parse_skill_level_option(line)
                if not parsed:
                    continue
                if parsed["scope"] == "minion":
                    minion_lines.append(line)
                elif parsed["scope"] in ("all_spell", "attribute_spell"):
                    spell_lines.append(line)
        # 한쪽만 있어도 조합 태그는 그쪽으로 붙인다(소환수 집중구가
        # 공격 아키타입 태그로 나가는 오표기 방지). 양쪽이면 서로 제외해 분리.
        dim = []
        if spell_lines:
            dim.append(variant("마법(주문) 조합", excluded_lines=minion_lines, hint="주문"))
        if minion_lines:
            dim.append(variant("소환수 조합", excluded_lines=spell_lines, hint="소환"))
        if dim:
            dimensions.append(dim)

    # 방어 단계 분리: 생명력+ES(얼음 폭발)와 ES 전용(정수 흡수·전기불꽃 전환,
    # 생명력 무효)을 따로 계산한다. 카오스 저항 유무와 무관하게 갈라야 하며,
    # 방어도/회피 플랫(BaseLocalDefences 등)은 ES가 아니므로 줄 문구로 확인한다.
    def _is_es_match(m):
        fam = m.get("family")
        if fam in ("IncreasedEnergyShield", "EnergyShieldPercent"):
            return True
        if fam in _ES_FAMILIES or fam == "BaseLocalDefencesAndLife":
            return any(
                "에너지 보호막" in ln or "Energy Shield" in ln
                for ln in (m.get("lines") or [])
            )
        return False

    if (
        fams & _LIFE_FAMILIES
        and any(_is_es_match(m) for m in matches or [])
        and canonical not in _SHIELD_CLASSES
    ):
        es_only = "카오스·에너지 보호막 조합" if "ChaosResistance" in fams else "에너지 보호막 조합"
        dimensions.append([
            variant("생명력+에너지 보호막 조합"),
            variant(es_only, dead=set(_LIFE_FAMILIES)),
        ])

    if canonical in _SHIELD_CLASSES:
        badges = ["shield_armour_base"] if fams & _SHIELD_ARMOUR_FAMILIES else []
        dimensions.append([
            variant("방패의 벽 조합", dead=set(_SHIELD_BODY_FAMILIES), badges=badges)
        ])

    variants = [variant(None)]
    for dim in dimensions:
        combined = []
        for base in variants:
            for item in dim:
                names = [n for n in (base["name"], item["name"]) if n]
                combined.append({
                    "name": " · ".join(names) if names else None,
                    "dead_families": set(base["dead_families"]) | set(item["dead_families"]),
                    "excluded_lines": set(base["excluded_lines"]) | set(item["excluded_lines"]),
                    "badges": list(base["badges"]) + list(item["badges"]),
                    "archetype_hint": item.get("archetype_hint") or base.get("archetype_hint"),
                })
        variants = combined
    return variants


def _rank_grade_after_caps(result, cfg, canonical, rarity, matches, unmatched, resistance_total):
    """조합 선택용 상한 후 등급.

    상한 전 등급만으로 최고 조합을 고르면, A77 조합이 유효 코어 칸 상한으로
    B가 되는 동안 상한 없는 A75 조합을 버리는 거짓 음성이 생긴다. grade_item이
    나중에 씌우는 조합 의존 상한(쓰레기 칸·유효 코어 칸·방어 기초·치명타 단독·
    서포트 단독 돌파·저항 스택 S 게이트)을 여기서 먼저 반영해 순위를 매긴다.
    필수옵·iLvl·불확정·무기 DPS·베이스 방어 상한은 조합 공통이라 순위에 넣지 않는다.
    """
    grade = result.get("base_grade") or "C"
    caps = []
    contributions = result.get("contributions") or []
    trash_slots = sum(
        1 for c in contributions if c.get("role") == "dead" and not c.get("crafted")
    )
    if trash_slots >= 2:
        caps.append("B")
    elif trash_slots == 1:
        caps.append("A")
    valid_core_slots = sum(1 for c in contributions if c.get("role") == "core")
    if rarity == "rare" and len(matches or []) >= 5 and valid_core_slots < 4:
        caps.append("B")
    for cap in armour_foundation_caps(
        canonical, rarity, matches, unmatched, contributions, resistance_total, cfg
    ):
        caps.append(cap.get("grade") or cap.get("max_grade") or "B")
    crit_families = {
        "CriticalStrikeChanceIncrease",
        "CriticalStrikeMultiplier",
        "SpellCriticalStrikeChanceIncrease",
    }
    credited = [
        c for c in contributions
        if c.get("role") in ("core", "support") and float(c.get("credited") or 0) > 0
    ]
    if len(credited) >= 2 and all(c.get("family") in crit_families for c in credited):
        caps.append("B")
    cuts = cuts_for_slot(cfg, canonical)
    core_side = float(_round_half_up(
        float(result.get("core") or 0.0)
        + float((result.get("resistance_stack_bonus") or {}).get("bonus") or 0.0)
    ))
    if core_side < float(cuts.get("B", 30)) and not result.get("allowlist_promoted") and grade in ("S", "A", "B"):
        caps.append("C")
    elif core_side < float(cuts.get("A", 55)) and grade in ("S", "A"):
        caps.append("B")
    elif core_side < float(cuts.get("S", 70)) and grade == "S":
        caps.append("A")
    stack = result.get("resistance_stack_bonus") or {}
    if float(stack.get("bonus") or 0.0) > 0:
        min_non_res = float(stack.get("s_min_non_resistance_core") or 0.0)
        # 등급 경계 반올림 재점검: 저항 외 코어 24.5는 표시·컷 기준 25이므로 같은
        # 반올림 기준으로 게이트를 본다(미반올림이면 S만 막힌다).
        if min_non_res > 0 and _round_half_up(stack.get("non_resistance_core")) < min_non_res:
            caps.append("A")
    for cap in caps:
        if GRADE_RANK.get(grade, -1) > GRADE_RANK.get(cap, 0):
            grade = cap
    return grade


_RANGED_CLASSES = {"Bows", "Crossbows", "Quivers", "Traps"}


def _evaluation_profile_group(canonical, archetype, tag=None, combo=None):
    """아키타입 결과를 4군 평가 프로필(근접/원거리/마법/소환수)로 표시한다.

    아이템을 한 군으로 분류하는 게 아니라, 각 프로필로 채점한 결과 중
    최고점을 채택했다는 표시용 이름이다. 방어구·장신구처럼 공격 옵션이
    근접/원거리 양쪽에 쓰이는 슬롯은 한쪽으로 단정하지 않고 공통으로 둔다.
    """
    name = str(archetype or "")
    text = " ".join(str(x or "") for x in (tag, combo))
    if name in ("spell", "주문") or text.startswith("주문"):
        return "마법"
    if name in ("minion", "소환", "소환수") or text.startswith("소환"):
        return "소환수"
    if name in ("attack", "공격"):
        if any(k in text for k in ("투사체", "활", "석궁", "화살")) or canonical in _RANGED_CLASSES:
            return "원거리"
        if "근접" in text or canonical in _MELEE_CLASSES or canonical == "Talismans":
            return "근접"
        return "근접/원거리 공통"
    if name == "공통" or text == "공통":
        return "공통"
    return name or "기본"


def score_item_matches(
    cls, variant, matches, rules=None, cfg=None, resistance_totals=None, canonical=None,
    rarity=None, unmatched=None, resistance_total=None,
):
    """아키타입×조합별로 점수를 계산해 최고 1개를 채택한다(합산 금지).

    순위는 상한 전 총점이 아니라 조합 의존 상한을 반영한 등급을 먼저 본다.
    """
    cfg = cfg if isinstance(cfg, dict) and cfg else merge_scoring_config(rules)
    archs, explicit = resolve_archetypes(
        cls, variant, common=cfg.get("archetype_common")
    )
    combos = _slot_gate_combo_variants(canonical, matches)
    results = []
    for a in archs:
        for combo in combos:
            dead = set(a["dead_families"]) | set(combo["dead_families"])
            kept, excluded = [], []
            for m in matches or []:
                lines = set(m.get("lines") or [])
                if m.get("family") in combo["dead_families"] or lines & combo["excluded_lines"]:
                    excluded.append(m)
                else:
                    kept.append(m)
            r = compute_score(
                kept,
                a["core_families"],
                a["support_families"],
                dead,
                cfg,
                resistance_totals=resistance_totals,
                canonical=canonical,
            )
            seen = set()
            seen_lines = set()
            for m in excluded:
                fam = m.get("family")
                # 같은 패밀리라도 스킬 레벨처럼 줄이 다르면 제외 기록을 줄 단위로 남긴다.
                line_key = (fam, tuple(m.get("lines") or []))
                if line_key in seen_lines:
                    continue
                seen_lines.add(line_key)
                seen.add(fam)
                r["contributions"].append({
                    "family": fam,
                    "tier": int(m.get("tier", 99)),
                    "hybrid": bool(m.get("hybrid")),
                    "lines": list(m.get("lines") or []),
                    "role": "other",
                    "points": 0.0,
                    "credited": 0.0,
                    "crafted": bool(m.get("crafted")),
                    "desecrated": bool(m.get("desecrated")),
                    "fractured": bool(m.get("fractured")),
                    "slot_provisional": bool(m.get("slot_provisional")),
                    "slot_gate_excluded": True,
                    "score_excluded_reason": "slot_gate_combo_excluded",
                })
            r["archetype"] = a["name"]
            # 빌드 태그는 비우지 않는다: 조합 태그 → 아키타입 태그 → 아키타입 이름 순.
            r["tag"] = combo.get("name") or a["tag"] or a["name"]
            r["archetype_hint"] = combo.get("archetype_hint")
            r["combo"] = combo.get("name")
            r["profile_group"] = _evaluation_profile_group(
                canonical, r["archetype"], r["tag"], r["combo"]
            )
            r["badges"] = list(combo["badges"])
            r["slot_gate_excluded_families"] = sorted(seen)
            r["slot_gate_excluded_lines"] = sorted(
                {ln for m in excluded for ln in (m.get("lines") or [])}
            )
            r["base_grade"], r["allowlist_promoted"] = grade_with_allowlist(
                r["total"], r.get("single_core_allowlist"), cuts_for_slot(cfg, canonical), r.get("paired_gate_block")
            )
            r["rank_grade"] = _rank_grade_after_caps(
                r, cfg, canonical, rarity, matches, unmatched, resistance_total
            )
            results.append(r)
    # 최고 1개 채택: 상한 후 등급이 높은 쪽 우선, 같으면 상한 전 등급·총점 우선.
    # 동점이면 조합이 가리키는 아키타입(주문 스킬 레벨 → 주문 등)을 우선해
    # 마법봉·목걸이가 첫 아키타입인 공격으로 나가는 오표기를 막는다.
    def _rank(r):
        return (
            GRADE_RANK.get(r.get("rank_grade"), -1),
            GRADE_RANK.get(r["base_grade"], -1),
            r["total_exact"],
            1 if r.get("archetype_hint") and r.get("archetype_hint") == r.get("archetype") else 0,
        )

    best = results[0]
    for r in results[1:]:
        if _rank(r) > _rank(best):
            best = r
    # 생명력·저항 같은 공통 옵션만으로 전 아키타입이 동점이면 특정 빌드로 단정하지 않는다.
    tied_archs = {
        r["archetype"]
        for r in results
        if r.get("combo") == best.get("combo")
        and GRADE_RANK.get(r.get("rank_grade"), -1) == GRADE_RANK.get(best.get("rank_grade"), -1)
        and GRADE_RANK.get(r["base_grade"], -1) == GRADE_RANK.get(best["base_grade"], -1)
        and r["total_exact"] == best["total_exact"]
    }
    if (
        explicit
        and len(tied_archs) > 1
        and not best.get("combo")
        and not best.get("archetype_hint")
    ):
        best["tag"] = "공통"
        best["profile_group"] = "공통"
    summary = [
        {
            "name": r["archetype"],
            "tag": r["tag"],
            "profile_group": r.get("profile_group"),
            "combo": r.get("combo"),
            "badges": r.get("badges") or [],
            "slot_gate_excluded_families": r.get("slot_gate_excluded_families") or [],
            "total": r["total"],
            "total_exact": r["total_exact"],
            "grade": r["base_grade"],
            "rank_grade": r.get("rank_grade"),
        }
        for r in results
    ]
    # 4군 평가 프로필: 군마다 최고 결과 1개씩 남기고, 전체 최고점을 채택한다.
    # (군별 점수를 합산하지 않는다. 공통 슬롯의 공격은 근접/원거리 공통으로 표시.)
    _profile_best = {}
    for r in results:
        group = r.get("profile_group") or "기본"
        if group not in _profile_best or _rank(r) > _rank(_profile_best[group]):
            _profile_best[group] = r
    _profile_order = {"근접": 0, "원거리": 1, "근접/원거리 공통": 2, "마법": 3, "소환수": 4, "공통": 5}
    evaluation_profile = {
        "group": best.get("profile_group") or "기본",
        "archetype": best.get("archetype"),
        "tag": best.get("tag"),
        "total": best["total"],
        "grade": best.get("base_grade"),
        "rank_grade": best.get("rank_grade"),
        "alternatives": [
            {
                "group": group,
                "archetype": r.get("archetype"),
                "tag": r.get("tag"),
                "total": r["total"],
                "grade": r.get("base_grade"),
                "rank_grade": r.get("rank_grade"),
            }
            for group, r in sorted(
                _profile_best.items(), key=lambda kv: _profile_order.get(kv[0], 99)
            )
        ],
    }
    return {
        "best": best,
        "evaluation_profile": evaluation_profile,
        "archetypes": summary,
        "archetype_common": {
            key: list((cfg.get("archetype_common") or {}).get(key) or [])
            for key in ("core_families", "support_families", "dead_families")
        },
        "explicit": explicit,
        "cuts": cuts_for_slot(cfg, canonical),
        "slot_cuts": {slot: dict(c) for slot, c in (cfg.get("slot_cuts") or {}).items()},
        "support_ratio": float(cfg.get("support_core_ratio", 0.6)),
    }



# 가격을 만드는 핵심 옵션: 기여점수 상위권을 EE2에서 먼저 켤 옵션으로 짧게 요약한다.
# 동점이면 젬 레벨처럼 한 줄로 가격이 뛰는 패밀리를 먼저 보여준다(소환수 젬 +3 사례).
PRICE_KEY_PRIORITY = {
    "IncreaseSocketedGemLevel": 0,
    "BaseSpirit": 1,
    "MovementVelocity": 2,
    "ElementalResistance": 3,
    "ChaosResistance": 4,
    "LocalPhysicalDamagePercent": 5,
    "PhysicalDamage": 6,
    "IncreasedAttackSpeed": 7,
}

ELEMENTAL_RESISTANCE_FAMILIES = (
    "FireResistance",
    "ColdResistance",
    "LightningResistance",
    "AllResistances",
)

# 저항 패밀리 → (짧은 이름, total_resistances 키)
RESISTANCE_KEY_NAMES = {
    "FireResistance": ("화염저항", "fire"),
    "ColdResistance": ("냉기저항", "cold"),
    "LightningResistance": ("번개저항", "lightning"),
    "AllResistances": ("모든원소저항", None),
    "ChaosResistance": ("카오스저항", "chaos"),
}

# 패밀리 → (짧은 이름, 값 형식). pct 는 `+N%`, flat 은 `+N`.
KEY_OPTION_NAMES = {
    "IncreasedLife": ("생명력", "flat"),
    "MaximumLifeIncreasePercent": ("생명력%", "pct"),
    "IncreasedEnergyShield": ("에너지보호막", "flat"),
    "EnergyShieldPercent": ("에너지보호막%", "pct"),
    "IncreasedMana": ("마나", "flat"),
    "MaximumManaIncreasePercent": ("마나%", "pct"),
    "ManaRegeneration": ("마나 재생%", "pct"),
    "LifeRegeneration": ("생명력 재생", "flat"),
    "LocalPhysicalDamagePercent": ("물리%", "pct"),
    "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": ("물리%", "pct"),
    "IncreasedAttackSpeed": ("공속", "pct"),
    "IncreasedCastSpeed": ("시전속도", "pct"),
    "SpellDamage": ("주문%", "pct"),
    "WeaponCasterDamagePrefix": ("주문%", "pct"),
    "SpellDamageAndMana": ("주문%", "pct"),
    "IncreasedWeaponElementalDamagePercent": ("원소 공격피해%", "pct"),
    "FireDamagePercentage": ("화염 피해%", "pct"),
    "ColdDamagePercentage": ("냉기 피해%", "pct"),
    "LightningDamagePercentage": ("번개 피해%", "pct"),
    "CriticalStrikeChanceIncrease": ("치명타 확률", "pct"),
    "SpellCriticalStrikeChanceIncrease": ("주문 치명타 확률", "pct"),
    "CriticalStrikeMultiplier": ("치명타 피해", "pct"),
    "MinionLife": ("소환수 생명력%", "pct"),
    "PresenceRadius": ("접근 범위%", "pct"),
    "AllDamage": ("동료 피해%", "pct"),
    "Strength": ("힘", "flat"),
    "Dexterity": ("민첩", "flat"),
    "Intelligence": ("지능", "flat"),
    "AllAttributes": ("모든 능력치", "flat"),
    "IncreasedShieldBlockPercentage": ("막기 확률", "pct"),
    "AdditionalArrows": ("추가 투사체 초과 확률", "pct"),
    "AdditionalArrowFlat": ("추가 화살", "flat"),
    "BaseLocalDefences": ("방어도", "flat"),
    "IncreasedEvasionRating": ("회피", "flat"),
    "EvasionRatingPercent": ("회피%", "pct"),
    "IncreasedPhysicalDamageReductionRating": ("방어도", "flat"),
    "IncreasedPhysicalDamageReductionRatingPercent": ("방어도%", "pct"),
    "DefencesPercent": ("방어도%", "pct"),
    "LocalIncreasedSpiritAndMana": ("정신력", "pct"),
    "LocalIncreasedSpiritPercent": ("정신력", "pct"),
    "StunThreshold": ("기절 한계치", "flat"),
    "MaximumResistances": ("모든 원소저항 최대치", "pct"),
    "MaximumFireResist": ("화염 저항 최대치", "pct"),
    "MaximumColdResist": ("냉기 저항 최대치", "pct"),
    "MaximumLightningResistance": ("번개 저항 최대치", "pct"),
    "MaximumChaosResistance": ("카오스 저항 최대치", "pct"),
    "EnergyShieldRegeneration": ("에너지보호막 재충전%", "pct"),
    "ReducedPhysicalDamageTaken": ("물리 피해 감소", "pct"),
    "IncreasedAccuracy": ("정확도", "flat"),
    "ProjectileSpeed": ("투사체 속도%", "pct"),
    "ItemFoundRarityIncrease": ("아이템 희귀도", "pct"),
    "ItemFoundRarityIncreasePrefix": ("아이템 희귀도", "pct"),
    # 한국어 매핑 재점검: 아래 패밀리는 핵심 라벨 표에 없어 원문 줄을 잘라 표시했다.
    # 영문 클라이언트 입력이면 핵심 요약이 영문으로 새므로 전 패밀리를 채운다.
    "AdditionalAmmo": ("추가 장전 볼트", "flat"),
    "AdditionalChargeChance": ("격분 충전 추가 확률", "pct"),
    "AdditionalShadeLimit": ("음영 제한", "flat"),
    "AftershockChance": ("여진 초과 확률", "pct"),
    "AilmentEffect": ("상태 이상 강도", "pct"),
    "ArmourAppliesToElementalDamage": ("방어도 원소 적용", "pct"),
    "ArmourBreak": ("방어구 파괴", "pct"),
    "BaseLocalDefencesAndDefencePercent": ("기본 방어력·방어%", "pct"),
    "BaseLocalDefencesAndLife": ("방어%·생명력", "pct"),
    "BaseLocalDefencesAndMana": ("에너지보호막%·마나", "pct"),
    "BeltCharmChargesGained": ("호신부 충전량", "pct"),
    "BeltCharmChargesUsed": ("호신부 충전 소모량 감소", "pct"),
    "BeltCharmDuration": ("호신부 지속시간", "pct"),
    "BeltFlaskChargesGained": ("플라스크 충전량", "pct"),
    "BeltFlaskChargesUsed": ("플라스크 충전 소모량 감소", "pct"),
    "BeltFlaskRecoveryRate": ("플라스크 회복 속도", "pct"),
    "ChanceToPierce": ("관통 초과 확률", "pct"),
    "CurseEffectiveness": ("저주 강도", "pct"),
    "DamageTakenGainedAsLife": ("생명력 회생", "pct"),
    "DamageWithWeaponTypeSkill": ("무기 스킬 피해%", "pct"),
    "DefencesPercentAndStunThreshold": ("방어%·기절 한계치", "pct"),
    "DruidShapeshiftEffect": ("형상 변환 보너스", "pct"),
    "ElementalInfusion": ("원소 주입 최대치", "flat"),
    "ElementalResistance": ("원소저항", "pct"),
    "EvasionAppliesToDeflection": ("회피 기반 튕겨내기", "pct"),
    "ExposureEffect": ("노출 효과", "pct"),
    "FissureChance": ("추가 균열 확률", "pct"),
    "FlaskChargeGeneration": ("플라스크 초당 충전", "flat"),
    "FreezeDamageIncrease": ("동결 축적", "pct"),
    "GloryGeneration": ("영광 생성", "flat"),
    "GrenadeCooldownUse": ("유탄 재사용 횟수", "flat"),
    "IgniteChanceIncrease": ("인화성 강도", "pct"),
    "IncreasedChaosDamage": ("카오스 피해%", "pct"),
    "IncreasedDecay": ("부패 강도", "pct"),
    "LifeGainPerTarget": ("명중 시 생명력", "flat"),
    "LifeGainedFromEnemyDeath": ("처치 시 생명력", "flat"),
    "LifeLeech": ("생명력 흡수", "pct"),
    "LightRadiusAndAccuracy": ("정확도·시야 반경", "flat"),
    "LightRadiusAndManaRegeneration": ("마나 재생·시야 반경", "pct"),
    "LocalAttributeRequirements": ("요구사항 감소", "pct"),
    "ManaGainedFromEnemyDeath": ("처치 시 마나", "flat"),
    "ManaLeech": ("마나 흡수", "pct"),
    "MaximumDarkness": ("어둠 최대치", "flat"),
    "MaximumRage": ("격노 최대치", "flat"),
    "MinionDamageIncrease": ("소환수 피해%", "pct"),
    "MovementVelocityPenalty": ("이속 페널티 감소", "pct"),
    "PercentDamageGoesToMana": ("마나 회생", "pct"),
    "ReducedAilmentDuration": ("감전 지속시간 감소", "pct"),
    "ReducedExtraDamageFromCrits": ("받는 치명타 피해 감소", "pct"),
    "ShockChanceIncrease": ("감전 확률", "pct"),
    "SpellsFire2AdditionalProjectileChance": ("주문 추가 투사체 확률", "pct"),
    "StunDamageIncrease": ("기절 축적", "pct"),
    "Thorns": ("물리 가시 피해", "flat"),
    "TrapCooldownRecoveryWeapon": ("덫 쿨타임 회복", "pct"),
    "TrapGlobalLimit": ("덫 제한", "flat"),
    "WarcriesExertAnAdditionalAttack": ("함성 추가 강화", "flat"),
    "WitheredEffect": ("위축 강도", "pct"),
}

ADDED_DAMAGE_KEY_NAMES = {
    "PhysicalDamage": "물리 추가피해",
    "FireDamage": "화염 추가피해",
    "ColdDamage": "냉기 추가피해",
    "LightningDamage": "번개 추가피해",
    "ChaosDamage": "카오스 추가피해",
}

# 2번째 핵심 옵션으로 인정할 최소 기여점수(코어 T3 = 15점) — 그 미만은 1개만 표시.
KEY_OPTION_SECOND_MIN_CREDITED = 15.0
# 젬 레벨은 실질 기여(T2 = 22점 이상)가 있으면 가격 1순위로 맨 앞에 둔다.
KEY_OPTION_GEM_LEAD_MIN_CREDITED = 22.0


def _fmt_key_num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return str(s)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.2f" % v).rstrip("0").rstrip(".")


def _pct_value(text):
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", text or "")
    return _fmt_key_num(m.group(1)) if m else None


def _flat_value(text):
    m = re.search(r"\+\s*(\d+(?:\.\d+)?)", text or "")
    if not m:
        m = re.search(r"(\d+(?:\.\d+)?)", text or "")
    return _fmt_key_num(m.group(1)) if m else None


def _gem_level_key_label(lines):
    """`모든 소환수 스킬 레벨 +3` / `+3 to Level of all Minion Skills` → `소환수 젬 +3`."""
    text = " / ".join(str(x).strip() for x in (lines or []) if str(x).strip())
    m = re.search(r"\+\s*(\d+)", text)
    if not m:
        m = re.search(r"(\d+)\s*$", text)
    n = m.group(1) if m else None
    low = text.lower()
    if "소환수" in text or "minion" in low:
        kind = "소환수 젬"
    elif "투사체" in text or "projectile" in low:
        kind = "투사체 젬"
    elif "주문" in text or "spell" in low:
        elem = ""
        for ko, en in (("화염", "fire"), ("냉기", "cold"), ("번개", "lightning"), ("카오스", "chaos"), ("물리", "physical")):
            if ko in text or en in low:
                elem = ko + " "
                break
        kind = (elem + "주문 젬") if elem else "모든 주문 젬"
    elif "근접" in text or "melee" in low:
        kind = "근접 젬"
    elif "덫" in text or "trap" in low:
        kind = "덫 젬"
    else:
        kind = "젬"
    return ("%s +%s" % (kind, n)) if n is not None else kind


def _concise_key_label(family, lines):
    """기여 옵션 1개를 EE2 검색에 쓰는 짧은 한국어 라벨(실제 수치 포함)로 요약한다."""
    lines = [str(x).strip() for x in (lines or []) if str(x).strip()]
    text = " / ".join(lines)
    if not text:
        return str(family_display_name(family) or "")
    low = text.lower()
    if family == "IncreaseSocketedGemLevel" or "스킬 레벨" in text or ("level of all" in low and "skill" in low):
        return _gem_level_key_label(lines)
    if family == "MovementVelocity":
        v = _pct_value(text)
        return ("이속 +%s%%" % v) if v is not None else "이속"
    if family == "BaseSpirit":
        v = _flat_value(text)
        return ("정신력 +%s" % v) if v is not None else "정신력"
    if family in RESISTANCE_KEY_NAMES:
        name, _ = RESISTANCE_KEY_NAMES[family]
        v = _pct_value(text)
        return ("%s +%s%%" % (name, v)) if v is not None else name
    if family in ADDED_DAMAGE_KEY_NAMES or family == "Thorns":
        name = ADDED_DAMAGE_KEY_NAMES.get(family, "물리 가시 피해")
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:[~～–—-]|to)\s*(\d+(?:\.\d+)?)", text)
        if m:
            return "%s %s~%s" % (name, _fmt_key_num(m.group(1)), _fmt_key_num(m.group(2)))
        v = _flat_value(text)
        return ("%s +%s" % (name, v)) if v is not None else name
    if family in KEY_OPTION_NAMES:
        name, kind = KEY_OPTION_NAMES[family]
        v = _pct_value(text) if kind == "pct" else _flat_value(text)
        if v is None:
            v = _flat_value(text)
            kind = "flat"
        if v is None:
            return name
        return ("%s +%s%%" % (name, v)) if kind == "pct" else ("%s +%s" % (name, v))
    first = lines[0]
    if not re.search(r"[가-힣]", first):
        # 한국어 매핑 재점검: 전용 판정 라벨(주얼·플라스크 등)이나 미래 패밀리처럼
        # 핵심 라벨 표에 없는 경우, 영문 원문 줄을 잘라 내보내지 않고
        # 한국어 표시명 + 수치로 요약한다. 한국어 원문은 기존대로 유지.
        name = str(family_display_name(family) or "").strip()
        if name and re.search(r"[가-힣]", name):
            v = _pct_value(text)
            if v is not None:
                return "%s +%s%%" % (name, v)
            v = _flat_value(text)
            if v is not None:
                return "%s +%s" % (name, v)
            return name
    if len(first) > 24:
        first = first[:23] + "…"
    return first


def _key_candidate(c, resistance_totals=None):
    fam = c.get("family")
    lines = [str(x).strip() for x in (c.get("lines") or []) if str(x).strip()]
    if fam in RESISTANCE_KEY_NAMES:
        name, key = RESISTANCE_KEY_NAMES[fam]
        v = None
        if resistance_totals and key and resistance_totals.get(key):
            v = _fmt_key_num(resistance_totals.get(key))
        if v is None:
            v = _pct_value(" / ".join(lines))
        label = ("%s +%s%%" % (name, v)) if v is not None else name
    else:
        label = _concise_key_label(fam, lines)
    return {
        "family": fam,
        "families": [fam],
        "tier": c.get("tier"),
        "role": c.get("role"),
        "credited": c.get("credited"),
        "label": label,
        "lines": lines,
    }


def _elemental_res_key_label(elem_recs, resistance_totals=None):
    v = None
    if resistance_totals and resistance_totals.get("elemental_total"):
        v = resistance_totals.get("elemental_total")
    else:
        lines = []
        for c in elem_recs:
            lines.extend(c.get("lines") or [])
        totals = compute_total_resistances({"mod_lines": lines})
        v = totals.get("elemental_total")
    if v is None:
        return "원소저항"
    return "원소저항 +%s%%" % _fmt_key_num(v)


def _rarity_display_candidate(contributions, resistance_totals=None):
    rarity_recs = [
        c for c in (contributions or [])
        if c.get("family") in ALWAYS_DEAD_FAMILIES and int(c.get("tier", 99)) <= 2
    ]
    if not rarity_recs:
        return None
    best_rarity = min(rarity_recs, key=lambda c: int(c.get("tier", 99)))
    cand = _key_candidate(best_rarity, resistance_totals)
    cand["display_only"] = True
    return cand


def key_options(contributions, limit=2, resistance_totals=None, rarity_only=False):
    """EE2 시세 검색에서 먼저 켤 핵심 옵션 1~2개(기여점수 상위, 실제 수치 요약 라벨).

    - 원소 저항(화염/냉기/번개/모든 원소)이 2줄 이상이면 합산 기여로 묶어 `원소저항 +135%` 하나로 요약한다.
    - `IncreaseSocketedGemLevel`은 실질 기여(>=22점, T2 이상)가 있으면 가격 1순위라 맨 앞에 둔다.
    - 2번째는 코어이면서 기여 15점(T3) 이상일 때만 표시한다(1위가 압도적이거나 1줄이면 1개).
    - 아이템 희귀도는 점수(ALWAYS_DEAD)는 그대로 두고, T1~T2일 때만 빈 2번째 자리에
      표시 전용으로 얹는다(EE2에서 켤 옵션 힌트, 등급·점수에는 영향 없음).
    - `rarity_only=True`(C등급 감사 예외): 다른 핵심은 숨기고 희귀도 T1~T2만 단독 표시한다.
      희귀도 때문에 C로 묻힌 거짓 음성 표본을 모으기 위함이며 등급·점수는 그대로다.
    """
    if rarity_only:
        cand = _rarity_display_candidate(contributions, resistance_totals)
        return [cand] if cand else []
    recs = [c for c in (contributions or []) if float(c.get("credited") or 0) > 0]
    # 감사 8차: 화살통 추가 화살은 확정 고득점에서 제외(기여 0)되지만
    # EE2에서 먼저 켜야 할 옵션이라 핵심 표시에는 display_only로 얹는다.
    provisional_recs = [
        c for c in (contributions or [])
        if c.get("slot_provisional") and int(c.get("tier", 99)) <= 2
    ]
    if not recs and not provisional_recs:
        return []
    elem_recs = [c for c in recs if c.get("family") in ELEMENTAL_RESISTANCE_FAMILIES]
    other_recs = [c for c in recs if c.get("family") not in ELEMENTAL_RESISTANCE_FAMILIES]

    cands = []
    if len(elem_recs) >= 2:
        cands.append(
            {
                "family": "ElementalResistance",
                "families": [c.get("family") for c in elem_recs],
                "tier": min(int(c.get("tier", 99)) for c in elem_recs),
                "role": "core" if any(c.get("role") == "core" for c in elem_recs) else elem_recs[0].get("role"),
                "credited": sum(float(c.get("credited") or 0) for c in elem_recs),
                "label": _elemental_res_key_label(elem_recs, resistance_totals),
                "lines": [ln for c in elem_recs for ln in (c.get("lines") or [])],
            }
        )
    elif len(elem_recs) == 1:
        cands.append(_key_candidate(elem_recs[0], resistance_totals))
    for c in other_recs:
        cands.append(_key_candidate(c, resistance_totals))

    def _is_gem_lead(c):
        return c.get("family") == "IncreaseSocketedGemLevel" and float(c.get("credited") or 0) >= KEY_OPTION_GEM_LEAD_MIN_CREDITED

    cands.sort(
        key=lambda c: (
            0 if _is_gem_lead(c) else 1,
            -float(c.get("credited") or 0),
            PRICE_KEY_PRIORITY.get(c.get("family"), 99),
            int(c.get("tier", 99)),
            str(c.get("family") or ""),
        )
    )

    out = []
    limit = max(1, int(limit or 1))
    if cands:
        out.append(cands[0])
    for c in cands[1:]:
        if len(out) >= limit:
            break
        if c.get("role") == "core" and float(c.get("credited") or 0) >= KEY_OPTION_SECOND_MIN_CREDITED:
            out.append(c)
    if out and len(out) < limit:
        cand = _rarity_display_candidate(contributions, resistance_totals)
        if cand:
            out.append(cand)
    if provisional_recs:
        prov = _key_candidate(
            min(provisional_recs, key=lambda c: int(c.get("tier", 99))),
            resistance_totals,
        )
        prov["display_only"] = True
        # 젬 레벨 1순위 규칙은 유지하고, 그 다음 자리에 추가 화살을 넣는다.
        insert_at = 1 if out and _is_gem_lead(out[0]) else 0
        out = (out[:insert_at] + [prov] + out[insert_at:])[:limit]
    return out


def format_key_options(opts):
    """핵심 옵션 목록 → `소환수 젬 +3, 정신력 +45` 같은 한 줄 요약."""
    labels = []
    for o in opts or []:
        if isinstance(o, dict):
            lab = str(o.get("label") or family_display_name(o.get("family")) or "").strip()
        else:
            lab = str(o).strip()
        if lab:
            labels.append(lab)
    return ", ".join(labels)


def _public_score_state(state, resistance_totals=None, key_opts=None):
    """결과 JSON 에 싣는 점수 상세(내부 set 등은 제거)."""
    best = state["best"]
    if key_opts is None:
        key_opts = key_options(best["contributions"], resistance_totals=resistance_totals)
    return {
        "applied": bool(state.get("score_applied")),
        "engine": "score" if state.get("score_applied") else "legacy",
        "total": best["total"],
        "total_exact": best["total_exact"],
        "core": best["core"],
        "support_raw": best["support_raw"],
        "support_credit": best["support_credit"],
        "base_grade": state.get("base_grade"),
        "archetype": best.get("archetype"),
        "archetype_tag": best.get("tag"),
        "profile_group": best.get("profile_group"),
        "evaluation_profile": state.get("evaluation_profile"),
        "archetype_explicit": bool(state.get("explicit")),
        "archetypes": state.get("archetypes") or [],
        "archetype_common": state.get("archetype_common") or {},
        "guide_valid_options": state.get("guide_valid_options"),
        "required_families": state.get("required_families") or [],
        "required_status": state.get("required_status") or [],
        "required_substitutions": state.get("required_substitutions") or [],
        "missing_required": state.get("missing_required") or [],
        "caps": state.get("caps") or [],
        "applied_caps": state.get("applied_caps") or [],
        "cuts": state.get("cuts") or dict(DEFAULT_SCORING["cuts"]),
        "slot_cuts": state.get("slot_cuts") or {},
        "support_ratio": state.get("support_ratio", 0.6),
        "defence_decay": best.get("defence_decay"),
        "defence_cap": best.get("defence_cap"),
        "resistance_cap": best.get("resistance_cap"),
        "resistance_stack_bonus": best.get("resistance_stack_bonus"),
        "single_core_allowlist": best.get("single_core_allowlist"),
        "paired_core_gates": best.get("paired_core_gates") or [],
        "paired_gate_block": best.get("paired_gate_block"),
        "allowlist_promoted": bool(state.get("allowlist_promoted")),
        "standalone_floor": state.get("standalone_floor"),
        "support_near_miss_b": bool(state.get("support_near_miss_b")),
        "slot_weight_floor": state.get("slot_weight_floor"),
        "unmatched_floor": state.get("unmatched_floor"),
        "implicit_floor": state.get("implicit_floor"),
        "enchant_floor": state.get("enchant_floor"),
        "provisional_floor": state.get("provisional_floor"),
        "contributions": best["contributions"],
        "key_options": key_opts,
        "key_summary": format_key_options(key_opts),
    }


def _normalize_required_specs(raw):
    """required_families 항목을 hard/soft 필수옵 명세로 정규화한다."""
    specs = []
    if isinstance(raw, (str, dict)):
        raw = [raw]
    for item in raw if isinstance(raw, list) else ():
        if isinstance(item, str):
            specs.append(
                {
                    "family": item,
                    "cap": "B",
                    "substitutes": [],
                    "min_substitutes": 0,
                    "min_substitute_points": 0.0,
                    "max_tier": 2,
                    "hard": True,
                }
            )
        elif isinstance(item, dict):
            family = item.get("family") or item.get("name")
            if not isinstance(family, str) or not family:
                continue
            substitutes = _config_str_list(
                item.get("substitutes")
                or item.get("substitute_families")
                or item.get("optional_substitutes")
            )
            cap = str(item.get("cap") or item.get("max_grade") or "B").upper()
            if cap not in GRADE_RANK:
                cap = "B"
            try:
                min_substitutes = int(
                    item.get("min_substitutes", item.get("min_count", 2 if substitutes else 0))
                )
            except (TypeError, ValueError, OverflowError):
                min_substitutes = 2 if substitutes else 0
            try:
                min_points = float(
                    item.get(
                        "min_substitute_points",
                        item.get("min_points", 30 if substitutes else 0),
                    )
                )
            except (TypeError, ValueError, OverflowError):
                min_points = 30.0 if substitutes else 0.0
            try:
                max_tier = int(
                    item.get("max_tier", item.get("substitute_max_tier", 2))
                )
            except (TypeError, ValueError, OverflowError):
                max_tier = 2
            if not math.isfinite(min_points):
                min_points = 30.0 if substitutes else 0.0
            specs.append(
                {
                    "family": family,
                    "cap": cap,
                    "substitutes": substitutes,
                    "min_substitutes": max(0, min_substitutes),
                    "min_substitute_points": max(0.0, min_points),
                    "max_tier": max(1, max_tier),
                    "hard": not bool(substitutes),
                }
            )
    return specs


def required_specs_for(canonical, cls, variant):
    cls = cls if isinstance(cls, dict) else {}
    variant = variant if isinstance(variant, dict) else {}
    req = variant.get("required_families")
    if req is None:
        req = cls.get("required_families")
    if req is None:
        req = DEFAULT_REQUIRED_FAMILIES.get(canonical, [])
    return _normalize_required_specs(req)


def required_families_for(canonical, cls, variant):
    """기존 호출 호환용: 필수 패밀리 이름만 반환한다."""
    return [spec["family"] for spec in required_specs_for(canonical, cls, variant)]


def evaluate_required_specs(specs, by_family, contributions=None):
    """필수옵 충족/선택 조합 대체/누락을 판정한다.

    대체는 서로 다른 선택 패밀리의 확정 인정점만 센다. 미확정·슬롯 게이트
    제외 옵션은 대체 근거로 쓰지 않는다.
    """
    by_family = by_family or {}
    credited = {}
    for contrib in contributions or []:
        family = contrib.get("family")
        points = float(contrib.get("credited") or 0.0)
        if (
            not family
            or points <= 0
            or contrib.get("role") not in ("core", "support")
            or contrib.get("slot_provisional")
            or contrib.get("slot_gate_excluded")
        ):
            continue
        prev = credited.get(family)
        if prev is None or points > float(prev.get("credited") or 0.0):
            credited[family] = contrib

    statuses = []
    substitutions = []
    missing = []
    for spec in specs or []:
        family = spec["family"]
        status = {
            "family": family,
            "cap": spec.get("cap") or "B",
            "hard": bool(spec.get("hard")),
            "status": "missing",
            "substitutes": [],
            "substitute_points": 0.0,
            "min_substitutes": int(spec.get("min_substitutes") or 0),
            "min_substitute_points": float(
                spec.get("min_substitute_points") or 0.0
            ),
            "max_tier": int(spec.get("max_tier") or 2),
        }
        if family in by_family:
            status["status"] = "satisfied"
            statuses.append(status)
            continue
        hits = []
        for substitute in spec.get("substitutes") or []:
            contrib = credited.get(substitute)
            if not contrib:
                continue
            tier = int(contrib.get("tier") or 99)
            if tier > status["max_tier"]:
                continue
            hits.append(
                {
                    "family": substitute,
                    "tier": tier,
                    "credited": round(float(contrib.get("credited") or 0.0), 4),
                }
            )
        hits.sort(key=lambda x: (-x["credited"], x["tier"], x["family"]))
        points = round(sum(x["credited"] for x in hits), 4)
        status["substitutes"] = hits
        status["substitute_points"] = points
        if (
            hits
            and len(hits) >= status["min_substitutes"]
            and points + 1e-9 >= status["min_substitute_points"]
        ):
            status["status"] = "substituted"
            substitutions.append(dict(status))
        else:
            missing.append(family)
        statuses.append(status)
    return {
        "required_families": [spec["family"] for spec in specs or []],
        "required_status": statuses,
        "required_substitutions": substitutions,
        "missing_required": missing,
    }


def compute_caps(
    ilvl_below, ilvl, cut_t2, uncertain, missing_required, required_status=None
):
    """④ 점수 뒤에 씌우는 상한 목록. 내리기만 한다."""
    caps = []
    if required_status:
        missing_by_cap = {}
        for status in required_status:
            if status.get("status") != "missing":
                continue
            cap = status.get("cap") or "B"
            missing_by_cap.setdefault(cap, []).append(status)
        for cap, rows in missing_by_cap.items():
            families = [row["family"] for row in rows]
            soft = any(not row.get("hard") for row in rows)
            label = "필수옵 누락: %s — 최대 %s" % (
                ", ".join(family_display_name(f) for f in families),
                cap,
            )
            if soft:
                label += " (선택 조합 대체 미충족)"
            caps.append(
                {
                    "code": "missing_required",
                    "grade": cap,
                    "max_grade": cap,
                    "families": families,
                    "label": label,
                }
            )
    elif missing_required:
        caps.append(
            {
                "code": "missing_required",
                "grade": "B",
                "max_grade": "B",
                "families": list(missing_required),
                "label": "필수옵 누락: %s — 최대 B" % ", ".join(family_display_name(f) for f in missing_required),
            }
        )
    if ilvl_below:
        caps.append(
            {
                "code": "ilvl_cut",
                "grade": "B",
                "label": "iLvl 컷 미달 (%s < %s) — 최대 B" % (ilvl, cut_t2),
            }
        )
    if uncertain:
        caps.append(
            {
                "code": "uncertain",
                "grade": "A",
                "label": "불확정 티어 포함 — 최대 A",
            }
        )
    return caps


def armour_foundation_caps(canonical, rarity, matches, unmatched, contributions, resistance_total, cfg=None):
    """방어 부위 기초 부족 상한. 생명력/강한 ES/저항 스택/standout 코어 중 하나라도
    있으면 걸지 않는다(ES 전용 빌드와 빈 칸 제작 여지를 죽이지 않기 위해서다).
    기초가 약한데 옵션 칸까지 4칸 이하면 최대 C, 칸이 차 있으면 최대 B."""
    cfg = cfg if isinstance(cfg, dict) and cfg else merge_scoring_config(None)
    spec = _sanitize_config_value(
        DEFAULT_SCORING["armour_foundation"], cfg.get("armour_foundation")
    )
    if rarity != "rare" or canonical not in _config_str_list(spec.get("classes")):
        return []
    by_family = {}
    for m in matches or []:
        fam = m.get("family")
        if fam and (fam not in by_family or int(m.get("tier", 99)) < int(by_family[fam].get("tier", 99))):
            by_family[fam] = m

    def _has(families, max_tier):
        return any(
            fam in by_family and int(by_family[fam].get("tier", 99)) <= max_tier for fam in families
        )

    has_life = _has(
        ("IncreasedLife", "MaximumLifeIncreasePercent", "BaseLocalDefencesAndLife"), 6
    )
    # F1(셰리 판정): BaseLocalDefencesAndMana는 방어도/회피+마나 변형도
    # 같은 패밀리라 줄 내용 확인 없이 ES 기초로 인정하면 힘/민첩 투구가
    # 통과한다. 아래 줄 내용 확인 경로에서 순수 ES일 때만 인정한다.
    has_es = _has(
        ("IncreasedEnergyShield", "EnergyShieldPercent"), 4
    )
    # 감사 44차(거짓 음성): 방어 부위 룰셋에는 IncreasedEnergyShield·
    # EnergyShieldPercent 패밀리가 아예 없고(목걸이 전용), 순수 ES는
    # BaseLocalDefences(flat)·DefencesPercent(%)로 들어온다. 패밀리명만
    # 보면 ES flat T1+ES% T1+저항 T2 장갑(45점)도 "강한 ES 없음"으로
    # 기초 부족 C 상한에 걸렸다. 같은 패밀리가 방어도/회피 변형에도
    # 쓰이므로 실제 옵션 줄이 순수 ES일 때만 기초로 인정한다.
    # 방어도+ES 하이브리드(주인님 투구 사례)는 기존대로 기초가 아니다.
    if not has_es:
        for m in matches or []:
            if m.get("family") not in (
                "BaseLocalDefencesAndMana",
                "BaseLocalDefences",
                "DefencesPercent",
                "BaseLocalDefencesAndDefencePercent",
                "DefencesPercentAndStunThreshold",
            ) or int(m.get("tier", 99)) > 4:
                continue
            text = " ".join(
                [str(x) for x in (m.get("lines") or [])]
                + [str(m.get("tier_text_kr") or ""), str(m.get("tier_text_en") or "")]
            ).lower()
            if ("에너지 보호막" in text or "energy shield" in text) and not any(
                k in text for k in ("방어도", "회피", "armour", "evasion")
            ):
                has_es = True
                break
    resist_total = _config_number(resistance_total, 0.0)
    min_resist = _config_number(spec.get("min_resistance_total", 70), 70)
    standout_min = _config_number(spec.get("standout_min_points", 22), 22)
    standout = any(
        c.get("role") == "core"
        and max(
            _config_number(c.get("points"), 0.0),
            _config_number(c.get("credited"), 0.0),
            _config_number(c.get("uncapped_points"), 0.0),
        )
        >= standout_min
        for c in contributions or []
    )
    if has_life or has_es or resist_total >= min_resist or standout:
        return []
    mod_count = len(matches or []) + len(unmatched or [])
    sparse_max = int(_config_number(spec.get("sparse_max_mods", 4), 4))
    detail = "생명력·강한 에너지 보호막 없음 · 저항 총합 %s%% < %s%% · standout 코어 없음" % (
        _fmt_pts(resist_total),
        _fmt_pts(min_resist),
    )
    if mod_count <= sparse_max and not unmatched:
        return [
            {
                "code": "armour_foundation_sparse",
                "grade": "C",
                "max_grade": "C",
                "label": "방어 부위 기초 부족 + 옵션 %d칸 이하(%s) → 최대 C (빈 칸 제작 여지를 살릴 기존 옵션이 약함)"
                % (mod_count, detail),
            }
        ]
    return [
        {
            "code": "armour_foundation_weak",
            "grade": "B",
            "max_grade": "B",
            "label": "방어 부위 기초 부족(%s) → 최대 B" % detail,
        }
    ]


def apply_grade_caps(grade, caps):
    """상한을 순서대로 적용해 내리기만 한다(C 는 B 가 되지 않는다)."""
    g = grade
    applied = []
    for cap in caps or []:
        cap_grade = cap.get("grade") or cap.get("max_grade") or "B"
        if GRADE_RANK.get(g, -1) > GRADE_RANK.get(cap_grade, 0):
            g = cap_grade
            applied.append(cap)
    return g, applied


def _fmt_pts(v):
    v = float(v or 0.0)
    if abs(v - round(v)) < 0.05:
        return "%d" % _round_half_up(v)
    # 등급 경계 반올림 재점검: %.1f 은행가 반올림이면 2.25가 "2.2"로 표시돼
    # 기여점수 표시 합이 총점 반올림 기준과 어긋난다.
    return ("%.1f" % _round_half_up_places(v, 1)).rstrip("0").rstrip(".")


def _score_actions(grade, rarity):
    if rarity == "magic":
        if grade == "S":
            return ["제왕(매직→희귀) 또는 에센스"]
        if grade == "A":
            return ["에센스(매직→희귀) 또는 제왕"]
        if grade == "B":
            return ["애매·보류 — 확장(Augment)/제왕 후 재평가"]
        return ["패스 — 버림/상점행"]
    if grade == "S":
        return ["시세 검색 후보 — 시세 확인 후 판매 / 엑잘(빈 접두·접미) 제작 판단"]
    if grade == "A":
        return ["시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인"]
    if grade == "B":
        return ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    return ["패스 — 버림/상점행"]


# 1차 유효옵·티어 감별기 문구 — 시세(가격)를 단정하지 않는다.
GRADE_LABELS_UI = {
    "S": "시세 검색 후보 (S)",
    "A": "시세 검색 후보 (A)",
    "B": "애매·보류 (B)",
    "C": "패스 (C)",
    HOLD_GRADE: HOLD_LABEL,
}


def detect_craft_base(
    rarity, item, matches, unmatched, contributions=None, core_families=None, ilvl_cut=None
):
    """제작 베이스 별도 표시 판정(등급·점수에는 영향 없음).

    핵심 유효 옵션(채택 아키타입 코어, T3 이하)이 1~3개뿐인데 빈 옵션 칸이
    많으면(희귀 6칸 중 3칸 이상, 매직 2칸 중 1칸 이상) 제작 베이스로 본다.
    단, 코어 1개뿐이면 T1이어야 한다. 타락·축성·복제는 제작 자체가
    막히므로 제외한다.

    감사 41차(거짓 음성): 무효(dead) 옵션과 가치 없는 미해석 잡옵션
    (예: 지능 변형 장갑의 힘 +5)은 칸 하나를 차지할 뿐인데, 하나라도
    있으면 제작 베이스 표시 자체가 사라져 방어 T1 두 개가 붙은 장갑도
    C(버림/상점행)로 안내됐다. 잡옵션은 차지한 칸 수로만 세고, 빈 칸이
    기준 이상 남으면 베이스로 본다. 가치 있는 미해석 옵션은 핵심일 수
    있어 판정 불가 B 하한이 따로 걸리므로 기존대로 제외한다.

    ilvl 컷(핵심 T2 컷)은 표시를 지우는 조건이 아니라 별도 상태로 분리한다.
    컷 미달이면 빈 칸에 상위 티어를 붙일 수 없어 보관 우선순위가 낮지만,
    이미 붙은 핵심 옵션 가치까지 버림으로 단정하지 않는다.
    """
    if rarity not in ("rare", "magic"):
        return None
    if item.get("corrupted") or item.get("sanctified") or item.get("mirrored"):
        return None
    if _valuable_unknown_lines(unmatched or []):
        return None
    max_slots = 6 if rarity == "rare" else 2
    # 미해석 잡옵션 줄도 옵션 칸을 차지한다(하이브리드 2줄이면 보수적으로
    # 2칸으로 세어 빈 칸을 과대평가하지 않는다).
    occupied = len(matches or []) + len(unmatched or [])
    empty_slots = max_slots - occupied
    min_empty = 3 if rarity == "rare" else 1
    if empty_slots < min_empty or occupied == 0:
        return None
    core_recs = []
    if contributions:
        # 무효(dead) 옵션도 차지한 칸 수(matches에 이미 포함)로만 센다.
        seen = set()
        for c in contributions:
            if c.get("role") != "core" or float(c.get("credited") or 0) <= 0:
                continue
            # 감사 8차: 스킬 레벨 두 줄(모든 주문+화염 주문)은 같은 패밀리라도
            # 옵션 칸 2개를 차지하는 핵심 2개다. 패밀리 dedup에서 제외한다.
            if int(c.get("tier", 99)) > 3:
                continue
            if c.get("family") != "IncreaseSocketedGemLevel" and c.get("family") in seen:
                continue
            seen.add(c.get("family"))
            core_recs.append({"family": c.get("family"), "tier": int(c.get("tier", 0))})
    else:
        core_set = set(core_families or [])
        for m in matches or []:
            if m.get("family") in core_set and int(m.get("tier", 99)) <= 3:
                core_recs.append({"family": m.get("family"), "tier": int(m.get("tier", 0))})
    if not (1 <= len(core_recs) <= 3):
        return None
    if len(core_recs) == 1 and core_recs[0]["tier"] > 1:
        return None
    item_level = item.get("item_level")
    cut = ilvl_cut.get("core_t2") if isinstance(ilvl_cut, dict) else ilvl_cut
    if not _is_finite_number(cut):
        cut = None
    ilvl_ok = None
    if _is_finite_number(item_level) and cut is not None:
        ilvl_ok = int(item_level) >= int(cut)
    if ilvl_ok is False:
        status = "ilvl_below"
        label = "제작 베이스 후보(핵심 %d개·빈 칸 %d개·ilvl %s<%s 컷 미달)" % (
            len(core_recs), empty_slots, item_level, cut,
        )
    elif ilvl_ok is True:
        status = "ready"
        label = "제작 베이스(핵심 %d개·빈 칸 %d개·ilvl %s≥%s 컷 충족)" % (
            len(core_recs), empty_slots, item_level, cut,
        )
    else:
        status = "unknown"
        label = "제작 베이스(핵심 %d개·빈 칸 %d개)" % (len(core_recs), empty_slots)
    return {
        "label": label,
        "status": status,
        "item_level": item_level,
        "ilvl_cut": cut,
        "ilvl_ok": ilvl_ok,
        "core_count": len(core_recs),
        "core_options": core_recs,
        "occupied_slots": occupied,
        "empty_slots": empty_slots,
        "max_slots": max_slots,
    }


# ---------------------------------------------------------------------------
# 주얼 판정 (2026-12-20 설계)
# - 전용 컷 S80/A60/B35, 굴림 위치 의사 티어, 같은 아키타입만 합산,
#   서포트 인정 상한 코어×60%, 오래된(범위) 주얼은 잠정 판정,
#   고유·무궁한 주얼은 배지로 분리한다.
# 주얼 옵션은 룰셋 클래스 표에 없으므로 여기서 키워드 분류로 채점한다.
# ---------------------------------------------------------------------------
JEWEL_CUTS = {"S": 80, "A": 60, "B": 35}
JEWEL_BASE_KINDS = {
    "루비": "basic", "ruby": "basic",
    "에메랄드": "basic", "emerald": "basic",
    "사파이어": "basic", "sapphire": "basic",
    "다이아몬드": "basic", "diamond": "basic",
    "오래된 루비": "time_lost", "time-lost ruby": "time_lost", "time lost ruby": "time_lost",
    "오래된 에메랄드": "time_lost", "time-lost emerald": "time_lost", "time lost emerald": "time_lost",
    "오래된 사파이어": "time_lost", "time-lost sapphire": "time_lost", "time lost sapphire": "time_lost",
    "오래된 다이아몬드": "time_lost", "time-lost diamond": "time_lost", "time lost diamond": "time_lost",
    "무궁한 주얼": "timeless", "timeless jewel": "timeless",
}
JEWEL_ARCHETYPE_TAGS = {
    "attack": "공격",
    "spell": "주문",
    "minion": "소환수",
    "ailment": "상태 이상",
    "defence": "방어·생존",
    "utility": "유틸·범위",
}

# (정규식, 아키타입들, 역할, 가중치, 최고 티어 굴림 구간 lo/hi 또는 None, 표시명)
# 구간은 1.0 주얼 옵션 최고 티어 범위(대략)이며 Ctrl+C에서 굴림 위치를 역추정할 때만 쓴다.
_JEWEL_MOD_PATTERNS = [
    (r"반경 내 (주요|소형) 패시브.*효과.*증가|notables? in radius|small passives in radius",
     ("utility",), "core", 1.0, (16, 24), "반경 내 패시브 효과"),
    (r"반경이 (중형|대형)으로 업그레이드|radius.*upgraded|upgrades radius",
     ("utility",), "core", 1.0, None, "반경 업그레이드"),
    (r"(화염|냉기|번개) 저항 최대치|maximum (fire|cold|lightning) resistance",
     ("defence",), "core", 1.0, None, "저항 최대치"),
    (r"저주 강도|curse effect|effect of your curses",
     ("spell", "utility"), "core", 1.0, None, "저주 강도"),
    (r"이동 속도.*증가|increased movement speed",
     ("defence", "utility"), "core", 1.0, None, "이동 속도"),
    (r"소환수.*(피해|생명력|공격|시전|치명타)|minions? (deal|have|increased)|increased minion",
     ("minion",), "core", 1.0, None, "소환수"),
    (r"반려수|companion",
     ("minion",), "core", 1.0, (12, 18), "반려수"),
    (r"토템.*피해|totem damage",
     ("utility", "spell"), "core", 1.0, (12, 16), "토템 피해"),
    (r"주문 피해|spell damage",
     ("spell",), "core", 1.0, (8, 12), "주문 피해"),
    (r"시전 속도|cast speed",
     ("spell",), "core", 1.0, (1, 2), "시전 속도"),
    (r"공격 속도|attack speed",
     ("attack",), "core", 1.0, (1, 2), "공격 속도"),
    (r"치명타 피해 보너스|critical damage bonus|critical strike multiplier",
     ("attack", "spell"), "core", 1.0, (6, 9), "치명타 피해 보너스"),
    (r"치명타.*확률|critical.*chance",
     ("attack", "spell"), "core", 1.0, None, "치명타 확률"),
    (r"(활|석궁|철퇴|창|검|단검|육척봉) 사용 시 피해|damage with (bows|crossbows|maces|spears|swords|daggers|quarterstaves)",
     ("attack",), "core", 1.0, (9, 12), "무기 피해"),
    (r"공격 피해|attack damage",
     ("attack",), "core", 1.0, (8, 12), "공격 피해"),
    (r"근접 피해|melee damage",
     ("attack",), "core", 1.0, (8, 12), "근접 피해"),
    (r"투사체 피해|projectile damage",
     ("attack",), "core", 0.7, (1, 2), "투사체 피해"),
    (r"원소 피해.*증가|increased elemental damage",
     ("attack", "spell"), "core", 0.5, (1, 2), "원소 피해"),
    (r"(화염|냉기|번개|카오스|물리) 피해.*증가|increased (fire|cold|lightning|chaos|physical) damage",
     ("attack", "spell"), "core", 1.0, (8, 12), "속성 피해"),
    (r"투사체 속도|projectile speed",
     ("attack",), "support", 1.0, (4, 8), "투사체 속도"),
    (r"정확도|accuracy",
     ("attack",), "support", 1.0, (6, 9), "정확도"),
    (r"저항 관통|penetrate.*resistance|resistance penetration",
     ("spell", "attack"), "core", 1.0, None, "저항 관통"),
    (r"(상태 이상|출혈|중독|점화|감전|꿰뚫기|위축|인화성).*강도|magnitude of|ailment magnitude",
     ("ailment",), "core", 1.0, (8, 12), "상태 이상 강도"),
    (r"동결 축적|freeze buildup",
     ("ailment",), "support", 1.0, (6, 9), "동결 축적"),
    (r"효과 범위|area of effect",
     ("utility", "spell"), "support", 1.0, (4, 6), "효과 범위"),
    (r"에너지 보호막 최대치|maximum energy shield",
     ("defence",), "core", 1.0, (12, 18), "에너지 보호막 최대치"),
    (r"(회피|방어도).*증가|increased (evasion|armour|armor)",
     ("defence",), "support", 1.0, (12, 18), "방어"),
    (r"막기 확률|block chance",
     ("defence",), "core", 1.0, (4, 6), "막기 확률"),
    (r"생명력 최대치|maximum life",
     ("defence",), "core", 1.0, None, "생명력 최대치"),
    (r"격노 최대치|maximum rage",
     ("attack",), "support", 1.0, (1, 2), "격노 최대치"),
    (r"피해.*증가|increased damage",
     ("attack", "spell", "minion", "ailment"), "core", 0.8, None, "피해 증가"),
]

_JEWEL_SUPPORT_KEYWORDS = (
    "지속시간", "duration", "충전량", "charges gained", "플라스크", "flask",
    "호신부", "charm", "정확도", "accuracy", "투사체 속도", "projectile speed",
    "재사용 대기시간", "cooldown", "재생", "regeneration", "흡수", "leech",
    "기절 한계치", "stun threshold", "확률 증가", "chance to",
)


def _is_penalty_mod_line(line):
    """음수 수치·감소형 페널티 줄인지. 충전 소모량 감소처럼 좋은 감소는 제외한다.

    특수 판정(주얼·플라스크·경로석·서판)은 수치 절대값으로 채점하는 구간이 있어,
    '-12% 증가'·'피해 12% 감소' 같은 줄이 양수 점수로 뒤집히지 않게 막는다(감사 10차).
    """
    text = _normalized_mod_line(line)
    low = text.lower()
    if re.search(r"-\s*\d", text):
        return True
    if any(k in low for k in ("감소", "reduced", "less ", "페널티", "penalty")):
        # 좋은 감소: 충전 소모량, 받는 피해, 요구사항, 지속시간(상태 이상) 등
        if any(k in low for k in ("소모량", "충전 소모", "받는", "taken", "요구", "requirement",
                                   "charges per use", "charges used", "상태 이상 지속", "ailment duration", "on you")):
            return False
        return True
    return False


def _dedupe_special_entries(entries):
    """특수 판정 옵션 항목에서 동일 줄 중복을 제거한다(감사 10차).

    실제 아이템에 같은 옵션 줄이 두 번 붙을 수 없는데, 중복 줄이 그대로
    합산돼 점수가 폭주하던 문제(주얼 중복 20줄 300점)를 막는다.
    """
    seen = set()
    out = []
    for e in entries or []:
        key = _normalized_mod_line(e.get("line") or "").lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return out


def _jewel_base_kind(item):
    for cand in (item.get("base"), item.get("name")) + tuple(item.get("header_lines") or []):
        if not cand:
            continue
        key = normalize_text_ws(str(cand)).lower()
        if key in JEWEL_BASE_KINDS:
            return JEWEL_BASE_KINDS[key], cand
        for base_name, kind in JEWEL_BASE_KINDS.items():
            if key.endswith(base_name):
                return kind, cand
    return None, item.get("base")


def _is_jewel_item(item):
    cls = normalize_text_ws(item.get("item_class") or "").lower()
    if cls in ("주얼", "jewel", "jewels"):
        return True
    kind, _ = _jewel_base_kind(item)
    return kind is not None


def _jewel_pseudo_tier(percentile):
    """굴림 위치(0=하한, 1=상한) → 의사 티어. 상한 근처일수록 T1."""
    if percentile is None:
        return 3
    if percentile >= 0.8:
        return 1
    if percentile >= 0.55:
        return 2
    if percentile >= 0.3:
        return 3
    return 4


def _jewel_classify_mod(line, ranges=None, header_tier=None):
    """주얼 옵션 1줄 → 아키타입·역할·의사 티어·굴림 위치. 모르면 None."""
    text = _normalized_mod_line(line)
    low = text.lower()
    if _is_penalty_mod_line(text):
        # 페널티 줄은 양수 점수로 뒤집지 않고 0점 dead로 기록한다.
        return {
            "line": text, "label": "페널티 옵션",
            "archetypes": list(JEWEL_ARCHETYPE_TAGS),
            "role": "dead", "weight": 0.0, "tier": 4, "pseudo_tier": 4,
            "roll_percentile": None, "roll_unknown": False,
        }
    hit = None
    for rx, archs, role, weight, band, label in _JEWEL_MOD_PATTERNS:
        if re.search(rx, low, re.I):
            hit = (archs, role, weight, band, label)
            break
    if hit is None:
        # 키워드 폴백: 아키타입만이라도 잡히면 서포트로 본다.
        archs = []
        if any(k in low for k in ("소환수", "minion", "반려수", "companion")):
            archs.append("minion")
        if any(k in low for k in ("주문", "spell", "저주", "curse")):
            archs.append("spell")
        if any(k in low for k in ("공격", "attack", "근접", "melee", "투사체", "projectile")):
            archs.append("attack")
        if any(k in low for k in ("상태 이상", "ailment", "출혈", "bleed", "중독", "poison", "점화", "ignite", "감전", "shock", "동결", "freeze")):
            archs.append("ailment")
        if any(k in low for k in ("생명력", "life", "에너지 보호막", "energy shield", "회피", "evasion", "방어도", "armour", "armor", "저항", "resistance")):
            archs.append("defence")
        if not archs:
            return None
        hit = (tuple(archs), "support", 0.7, None, text[:24])
    archs, role, weight, band, label = hit
    if role == "core" and any(k in low for k in _JEWEL_SUPPORT_KEYWORDS):
        # 지속시간·충전량 같은 보조 성격 줄은 코어 패턴에 걸려도 서포트로 내린다.
        if not any(k in low for k in ("피해", "damage", "속도 증가", "speed")):
            role = "support"
    # 굴림 위치: Ctrl+Alt+C 범위 표기 > 알려진 최고 구간 대조 > 헤더 티어 > 미상(T3 잠정)
    percentile = None
    for r in ranges or []:
        lo, hi, v = float(r["min"]), float(r["max"]), float(r["value"])
        if hi > lo:
            percentile = min(1.0, max(0.0, (v - lo) / (hi - lo)))
            break
    if percentile is None and band:
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
        # 줄 앞부분의 첫 숫자가 굴림값인 경우가 대부분이다(조건부 문구의 '최근 4초' 제외).
        nums = [n for n in nums if n != 4 or band[0] <= 4]
        if nums:
            v = nums[0]
            lo, hi = float(band[0]), float(band[1])
            if v >= lo:
                percentile = min(1.0, (v - lo) / (hi - lo)) if hi > lo else 1.0
            else:
                # 최고 구간 아래면 하위 티어 굴림으로 보고 위치를 낮게 잡는다.
                percentile = max(0.0, 0.3 * v / lo) if lo > 0 else 0.0
    if label in ("반경 업그레이드", "저항 최대치", "저주 강도", "이동 속도"):
        # 고정값 옵션은 굴림 위치가 없으므로 최고 의사 티어로 본다.
        percentile = 1.0
        pseudo = 1
    elif percentile is not None:
        pseudo = _jewel_pseudo_tier(percentile)
    elif header_tier:
        pseudo = min(4, max(1, int(header_tier)))
        percentile = {1: 0.9, 2: 0.65, 3: 0.4, 4: 0.15}[pseudo]
    else:
        pseudo = 3
    return {
        "line": text,
        "label": label,
        "archetypes": list(archs),
        "role": role,
        "weight": float(weight),
        "tier": pseudo,
        "pseudo_tier": pseudo,
        "roll_percentile": (round(percentile, 4) if percentile is not None else None),
        "roll_unknown": percentile is None,
    }


def _jewel_mod_entries(item):
    """주얼 옵션 항목 목록: Ctrl+Alt+C 그룹(범위·티어 포함) 우선, 없으면 Ctrl+C 줄."""
    entries = []
    groups = item.get("mod_groups") or []
    if groups:
        for g in groups:
            for ln, ranges in zip(g.get("lines") or [], g.get("ranges") or []):
                entries.append({
                    "line": ln,
                    "ranges": ranges,
                    "header_tier": g.get("tier"),
                    "affix": g.get("affix"),
                    "tags": g.get("tags") or [],
                    "fractured": bool(g.get("fractured")),
                })
        return _dedupe_special_entries(entries)
    seen = set()
    for ln in item.get("mod_lines") or []:
        entries.append({"line": ln, "ranges": extract_inline_ranges(ln),
                        "header_tier": None, "affix": None, "tags": [], "fractured": False})
        seen.add(_normalized_mod_line(ln))
    # 숫자 없는 반경 옵션은 일반 파서가 버리므로 원본 섹션에서 건져낸다.
    for sec in item.get("sections") or []:
        for ln in sec:
            s = _normalized_mod_line(ln)
            if not s or s in seen:
                continue
            if re.search(r"반경이 (중형|대형)으로 업그레이드|radius.*upgraded", s, re.I):
                entries.append({"line": s, "ranges": [], "header_tier": None,
                                "affix": None, "tags": [], "fractured": False})
                seen.add(s)
    return _dedupe_special_entries(entries)


def _grade_jewel(item, out, raw_text):
    """주얼 전용 판정. out 골격에 결과를 채워 반환한다."""
    kind, base_name = _jewel_base_kind(item)
    kind = kind or "basic"
    rarity = item.get("rarity")
    out["canonical_class"] = "Jewels"
    out["variant"] = kind
    out["variant_ko"] = {"basic": "일반 주얼", "time_lost": "오래된 주얼", "timeless": "무궁한 주얼"}.get(kind, kind)
    out["jewel"] = {
        "kind": kind,
        "base": base_name,
        "provisional": kind == "time_lost",
        "timeless": kind == "timeless",
        "cuts": dict(JEWEL_CUTS),
    }
    badges = []
    if kind == "timeless":
        badges.append("무궁한 주얼")
    if kind == "time_lost":
        badges.append("오래된 주얼(범위·잠정)")
    if rarity == "unique":
        badges = ["고유 주얼"] + badges + _state_badges(item)
        out["grade"] = "고유"
        out["craft_badges"] = badges
        out["grade_label"] = "고유 아이템 · " + " / ".join(badges)
        out["reasons"] = ["고유 주얼은 등급 판정 대상이 아님 — 고유 창고에 넣고 시세만 확인"]
        if kind == "timeless":
            out["reasons"].append("무궁한 주얼: 범위 내 패시브를 정복하는 고유 전용 베이스 — 시세 확인 필수")
        out["actions"] = ["고유 창고 보관 / 시세 확인"]
        out["verdict_reason"] = _join_display_parts(
            ["고유 주얼", base_name] + badges[1:])
        return out
    if rarity not in ("normal", "magic", "rare"):
        out["grade"] = "-"
        for _b in _state_badges(item):
            if not any(_b.split("(")[0] == _x.split("(")[0] for _x in badges):
                badges.append(_b)
        out["grade_label"] = _label_with_badges("판정 대상 아님", badges)
        out["craft_badges"] = badges
        out["reasons"] = ["판정 대상이 아닌 희귀도: %s" % rarity_display_name(item.get("rarity_raw"), rarity)]
        out["verdict_reason"] = "판정 대상 아님 · 희귀도 %s" % (
            rarity_display_name(item.get("rarity_raw"), rarity))
        return out

    blocked = bool(item.get("corrupted") or item.get("sanctified") or item.get("mirrored"))
    if item.get("corrupted"):
        badges.append("타락(제작 불가)")
    if item.get("fractured"):
        badges.append("분열(고정%s)" % ("" if blocked else " · 제작 가능"))
    if item.get("sanctified"):
        badges.append("축성")
    if item.get("mirrored"):
        badges.append("복제(제작 불가)")

    if rarity == "normal":
        # 다이아몬드/오래된 베이스는 제작 재료 가치가 있어 버리지 않는다.
        valuable_base = normalize_text_ws(str(base_name or "")).lower() in (
            "다이아몬드", "diamond") or kind == "time_lost"
        grade = "B" if valuable_base else "C"
        out["grade"] = grade
        out["craft_badges"] = badges
        base_label = GRADE_LABELS_UI.get(grade, grade)
        out["grade_label"] = ("%s · %s" % (base_label, " / ".join(badges))) if badges else base_label
        out["reasons"] = [
            "일반 등급 주얼 베이스(%s)%s" % (
                base_name or kind,
                " — 제작용 보관 가치" if valuable_base else " — 패스 대상"),
        ]
        if kind == "time_lost":
            out["reasons"].append("오래된 주얼은 범위 효과라 슬롯 위치에 따라 가치가 갈림 — 잠정 판정")
        out["actions"] = ["제작 베이스 보관"] if valuable_base else ["패스 — 버림/상점행"]
        out["provisional"] = kind == "time_lost"
        out["verdict_reason"] = "%s등급 · 주얼 베이스 %s" % (grade, base_name or kind)
        return out

    entries = _jewel_mod_entries(item)
    classified = []
    unmatched = []
    for e in entries:
        c = _jewel_classify_mod(e["line"], e.get("ranges"), e.get("header_tier"))
        if c is None:
            unmatched.append(e["line"])
            continue
        c.update({"affix": e.get("affix"), "tags": e.get("tags") or [],
                  "header_tier": e.get("header_tier"),
                  "fractured": bool(e.get("fractured"))})
        classified.append(c)
    out["unmatched_mods"] = unmatched
    out["matches"] = [
        {
            "family": c["label"],
            "tier": c["pseudo_tier"],
            "pseudo_tier": c["pseudo_tier"],
            "ilvl": item.get("item_level"),
            "tier_text_kr": c["line"],
            "lines": [c["line"]],
            "affix": c.get("affix"),
            "header_tier": c.get("header_tier"),
            "tags": c.get("tags") or [],
            "fractured": c.get("fractured"),
            "uncertain": bool(c.get("roll_unknown")),
            "archetypes": c["archetypes"],
            "role": c["role"],
            "roll_percentile": c.get("roll_percentile"),
        }
        for c in classified
    ]

    cfg = merge_scoring_config(None)
    core_table = cfg.get("core_points") or {}
    support_table = cfg.get("support_points") or {}

    def _points(c):
        table = core_table if c["role"] == "core" else support_table
        pts = _tier_points(table, c["pseudo_tier"], 10 if c["role"] == "core" else 5)
        return round(float(pts) * float(c["weight"]), 2)

    # 옵션 칸 상한: 매직 2칸·희귀 4칸을 넘는 줄은 합산하지 않는다(감사 10차).
    slot_limit = 2 if rarity == "magic" else 4
    ranked = sorted(
        (c for c in classified if c["role"] != "dead"),
        key=lambda c: -_points(c))
    for c in ranked[slot_limit:]:
        c["role"] = "dead"
        c["weight"] = 0.0
        c["slot_excluded"] = True

    # 같은 아키타입만 합산: 아키타입마다 따로 계산해 최고 1개만 채택한다.
    arch_results = []
    for arch, tag in JEWEL_ARCHETYPE_TAGS.items():
        contribs = []
        core_sum = 0.0
        support_sum = 0.0
        for c in classified:
            if arch in c["archetypes"]:
                pts = _points(c)
                if c["role"] == "core":
                    core_sum += pts
                else:
                    support_sum += pts
                contribs.append({**c, "family": c["label"], "points": pts,
                                 "credited": pts, "lines": [c["line"]]})
            else:
                contribs.append({**c, "family": c["label"], "points": 0.0,
                                 "credited": 0.0, "role": "dead", "lines": [c["line"]]})
        credit = support_credit(core_sum, support_sum, 0.6)
        # 서포트 인정 상한(코어×60%)을 기여점수에 비례 배분한다.
        if support_sum > 0 and credit < support_sum:
            sup_idx = [i for i, x in enumerate(contribs)
                       if x["role"] == "support" and x["points"] > 0]
            alloc = _allocate_rounded([contribs[i]["points"] for i in sup_idx], credit, step=0.1)
            for i, v in zip(sup_idx, alloc):
                contribs[i]["credited"] = v
        total_exact = core_sum + credit
        arch_results.append({
            "archetype": arch,
            "tag": "주얼·" + tag,
            "core": round(core_sum, 2),
            "support_raw": round(support_sum, 2),
            "support_credit": round(credit, 2),
            "total_exact": round(total_exact, 2),
            "total": _round_half_up(total_exact),
            "contributions": contribs,
        })
    arch_results.sort(key=lambda a: (a["total"], a["core"]), reverse=True)
    best = arch_results[0] if arch_results else {
        "archetype": None, "tag": "주얼", "core": 0.0, "support_raw": 0.0,
        "support_credit": 0.0, "total_exact": 0.0, "total": 0, "contributions": [],
    }
    grade = grade_from_total(best["total"], JEWEL_CUTS)

    reasons = [
        "주얼 전용 컷 S%d/A%d/B%d · 총점 %d점 (%s) — 코어 %s + 서포트 인정 %s (서포트 합 %s, 상한 코어×0.6)"
        % (JEWEL_CUTS["S"], JEWEL_CUTS["A"], JEWEL_CUTS["B"], best["total"], best["tag"],
           _fmt_pts(best["core"]), _fmt_pts(best["support_credit"]), _fmt_pts(best["support_raw"])),
        "같은 아키타입만 합산: " + ", ".join(
            "%s %d점" % (a["tag"], a["total"]) for a in arch_results if a["total"] > 0
        ) if any(a["total"] > 0 for a in arch_results) else "같은 아키타입만 합산: 유효 옵션 없음",
    ]
    for c in best["contributions"]:
        if c["role"] == "dead":
            if c.get("slot_excluded"):
                reasons.append("%s — 옵션 칸 초과라 합산 제외" % c["line"])
            elif c.get("label") == "페널티 옵션":
                reasons.append("%s — 페널티 옵션이라 점수 없음" % c["line"])
            else:
                reasons.append("%s — 다른 아키타입이라 합산 제외" % c["line"])
        else:
            roll_txt = ("굴림 %d%%" % _round_half_up(float(c["roll_percentile"]) * 100)
                        if c.get("roll_percentile") is not None else "굴림 미상")
            reasons.append(
                "%s [의사 T%d·%s·%s] +%s" % (
                    c["line"], c["pseudo_tier"], roll_txt,
                    ROLE_KO.get(c["role"], c["role"]), _fmt_pts(c["credited"])))
    if kind == "time_lost":
        reasons.append("오래된 주얼(범위)은 슬롯 위치·반경 내 노드에 따라 가치가 갈려 잠정 판정 — 버리기 전 시세 확인")
    if unmatched:
        reasons.append("미해석 옵션: " + " | ".join(unmatched))

    # 미해석·굴림 미상 옵션이 있으면 C(버림)로 묻지 않는다.
    indeterminate = []
    if unmatched:
        indeterminate.append("미등록·미해석 옵션")
    if any(c.get("roll_unknown") and c["role"] == "core" for c in classified):
        indeterminate.append("굴림 위치 미상")
    if kind == "time_lost":
        indeterminate.append("오래된 주얼 잠정")
    out["indeterminate"] = bool(indeterminate)
    out["indeterminate_reasons"] = indeterminate
    out["provisional"] = kind == "time_lost"
    # 감사 16차(거짓 음성): blocked(타락·축성·복제)는 제작만 막을 뿐
    # 판매 가치는 남는다. 미해석 옵션이 가격을 만들 수 있는데 제작 잠김을
    # 이유로 하한을 빼면 C(버림) 거짓 음성이 된다(감사 14·15차와 같은 원칙).
    if grade == "C" and indeterminate:
        grade = "B"
        reasons.append("판정 불가(%s) — C(버림) 금지, B(시세 검색 후보)로 올림"
                       % ", ".join(indeterminate))

    # 감사 42차(거짓 음성): 주얼 코어 의사 T1은 30점인데 주얼 전용
    # B컷이 35라, 매직 주얼 단일 코어 T1(주문 피해 12%·공격 속도 8%)
    # 이나 희귀 주얼 코어 T1+잡옵션이 구조적으로 C(버림)였다. 일반
    # 장비에서는 코어 T1 30점이 B 확정 경계인데 주얼만 예외였던 것.
    # 코어 T1이 하나라도 있으면 B 하한으로 남긴다(제작 베이스·시세
    # 후보). 코어 T2(22점) 단독은 일반 장비와 같이 승격하지 않아
    # 후보 폭증을 막는다. 타락 등 제작 잠김에서도 판매 가치는 남는다.
    jewel_core_floor = [
        c["line"] for c in classified
        if c["role"] == "core" and c["pseudo_tier"] == 1
        and not c.get("slot_excluded")
    ] if grade == "C" else []
    out["jewel_core_floor"] = jewel_core_floor or None
    if jewel_core_floor:
        grade = "B"
        reasons.append(
            "주얼 코어 T1 하한 적용: %s — 코어 T1 30점이 주얼 B컷 35에 "
            "못 미쳐도 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(jewel_core_floor))

    key_opts = _dedicated_key_options(
        best["contributions"]
    ) if grade in ("S", "A", "B") else []
    out["key_options"] = key_opts
    out["key_summary"] = format_key_options(key_opts)
    out["total_score"] = best["total"]
    out["archetype_tag"] = best["tag"]
    out["score_contributions"] = best["contributions"]
    out["score"] = {
        "applied": True,
        "display": True,
        "engine": "jewel",
        "total": best["total"],
        "total_exact": best["total_exact"],
        "core": best["core"],
        "support_raw": best["support_raw"],
        "support_credit": best["support_credit"],
        "base_grade": grade_from_total(best["total"], JEWEL_CUTS),
        "archetype": best["archetype"],
        "archetype_tag": best["tag"],
        "archetype_explicit": True,
        "archetypes": [
            {"name": a["archetype"], "tag": a["tag"], "total": a["total"],
             "core": a["core"], "support_credit": a["support_credit"]}
            for a in arch_results
        ],
        "archetype_common": {},
        "guide_valid_options": out.get("guide_valid_options"),
        "required_families": [],
        "required_status": [],
        "required_substitutions": [],
        "missing_required": [],
        "caps": [],
        "applied_caps": [],
        "cuts": dict(JEWEL_CUTS),
        "slot_cuts": {"Jewels": dict(JEWEL_CUTS)},
        "support_ratio": 0.6,
        "contributions": best["contributions"],
        "key_options": key_opts,
        "key_summary": out["key_summary"],
        "provisional": kind == "time_lost",
        "jewel_kind": kind,
        "jewel_core_floor": out["jewel_core_floor"],
    }
    out["grade"] = grade
    out["craft_badges"] = badges
    base_label = GRADE_LABELS_UI.get(grade, grade)
    out["grade_label"] = ("%s · %s" % (base_label, " / ".join(badges))) if badges else base_label
    out["verdict_reason"] = "%s등급 · 총점 %d점 · %s%s%s%s" % (
        grade, best["total"], out["key_summary"] or "핵심 없음",
        " · 주얼 코어 T1 하한" if jewel_core_floor else "",
        " · 오래된 주얼 잠정" if kind == "time_lost" else "",
        " · 판정 불가: " + ", ".join(indeterminate) if indeterminate else "")
    if blocked:
        out["blocked"] = True
        lock_name = "타락" if item.get("corrupted") else ("축성" if item.get("sanctified") else "복제")
        out["block_reason"] = "%s(제작 불가): 제작 화폐 적용 불가 — 판매/경매장 가치만 확인" % lock_name
        out["reasons"] = [out["block_reason"]] + reasons
        out["actions"] = ["%s(제작 불가) — 판매/경매장 가치만 확인" % lock_name]
        return out
    out["reasons"] = reasons
    out["actions"] = _score_actions(grade, rarity)
    return out


# ---------------------------------------------------------------------------
# 플라스크·호신부 판정 (2026-12-20 설계)
# - 전용 컷 S80/A60/B35. 매직 전용이라 접두어·접미어 각 1칸만 채점한다.
# - 접두어/접미어 코어 점수 T1 45 / T2 36 / T3 27 (이하 18/12/8/5/3).
# - 퀄리티 보정: 퀄리티 1%당 +0.5점, 최대 +10점(퀄리티 20% 기준).
# - 베이스 게이트: 궁극 플라스크만 상한 없음, 초월 A·거대급 B·그 이하 C 상한.
#   호신부는 베이스 종류 자체가 용도라 알려진 베이스면 상한을 걸지 않는다.
# - 고유 플라스크·호신부는 등급 대신 고유 배지로 분리한다.
# ---------------------------------------------------------------------------
FLASK_CHARM_CUTS = {"S": 80, "A": 60, "B": 35}
FLASK_CHARM_TIER_POINTS = {1: 45, 2: 36, 3: 27, 4: 18, 5: 12, 6: 8, 7: 5, 8: 3}
FLASK_CHARM_QUALITY_PER_POINT = 0.5
FLASK_CHARM_QUALITY_BONUS_CAP = 10.0

# (키워드들, 순위, 등급 상한 or None, 표시명) — 순위 9=궁극(최상위 베이스)
_FLASK_BASE_TIERS = [
    (("ultimate", "궁극"), 9, None, "궁극 플라스크"),
    (("transcendent", "초월"), 8, "A", "초월 플라스크"),
    (("gargantuan", "초대형"), 7, "B", "초대형 플라스크"),
    (("colossal", "거대한"), 6, "B", "거대한 플라스크"),
    (("giant", "거인"), 5, "C", "거인 플라스크"),
    (("grand", "웅장"), 4, "C", "웅장한 플라스크"),
    (("greater", "상급"), 3, "C", "상급 플라스크"),
    (("medium", "중급"), 2, "C", "중급 플라스크"),
    (("lesser", "하급"), 1, "C", "하급 플라스크"),
]

_CHARM_BASE_TYPES = [
    ("thawing", "해동"), ("staunching", "지혈"), ("antidote", "해독"),
    ("dousing", "소화"), ("grounding", "접지"), ("stone", "돌"),
    ("silver", "은"), ("ruby", "루비"), ("sapphire", "사파이어"),
    ("topaz", "토파즈"), ("amethyst", "자수정"), ("cleansing", "정화"),
    ("golden", "황금"), ("granite", "화강암"), ("jade", "비취"),
    ("stibnite", "휘안석"), ("sulphur", "유황"), ("basalt", "현무암"),
    ("bismuth", "비스무트"), ("quartz", "석영"), ("aquamarine", "아쿠아마린"),
]

# (정규식, 접두/접미, 티어 하한값 목록(T1부터), 표시명, 고정 티어 or None)
# 하한값은 1.0 옵션 티어 구간 하한이다. Ctrl+C에서는 수치로 티어를 역추정하고,
# Ctrl+Alt+C 헤더 등급이 있으면 그 값을 우선한다.
_FLASK_CHARM_MOD_PATTERNS = [
    # --- 플라스크 접두어 ---
    (r"회복량\s*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased amount recovered",
     "prefix", [76, 71, 66, 61, 56, 51, 46, 41], "회복량 증가", None),
    (r"회복 속도\s*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased recovery rate",
     "prefix", [66, 61, 56, 51, 46, 41], "회복 속도 증가", None),
    (r"낮은 (?:생명력|마나).*회복\D*(\d+(?:\.\d+)?)%|(\d+(?:\.\d+)?)% more recovery if used while on low (?:life|mana)",
     "prefix", [91, 81, 71, 61, 51], "낮은 자원 회복 증폭", None),
    (r"회복량의\s*(\d+(?:\.\d+)?)%를 즉시 회복|(\d+(?:\.\d+)?)% of recovery applied instantly",
     "prefix", [28, 24, 20], "일부 즉시 회복", None),
    (r"소환수.*생명력 회복의\s*(\d+(?:\.\d+)?)%|grants\s*(\d+(?:\.\d+)?)% of life recovery to minions",
     "prefix", [75, 69, 63, 57, 51], "소환수 생명력 회복 부여", None),
    (r"회복하는 (?:생명력|마나)\s*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased (?:life|mana) recovered",
     "prefix", [93, 85, 77, 69, 61], "회복 자원 증가(대가형)", None),
    (r"^즉시 회복$|^instant recovery$",
     "prefix", [], "즉시 회복", 2),
    # --- 호신부 접두어 ---
    (r"사용 시 생명력\s*(\d+(?:\.\d+)?)\s*회복|recover\s*(\d+(?:\.\d+)?)\s*life when used",
     "prefix", [285, 235, 185, 134, 96, 63, 35, 8], "사용 시 생명력 회복", None),
    (r"사용 시 마나\s*(\d+(?:\.\d+)?)\s*회복|recover\s*(\d+(?:\.\d+)?)\s*mana when used",
     "prefix", [230, 185, 150, 115, 80, 55, 33, 16], "사용 시 마나 회복", None),
    (r"가호\s*(\d+(?:\.\d+)?)\s*(?:추가로\s*)?부여|(?:also\s+)?grants\s*(\d+(?:\.\d+)?)\s*guard",
     "prefix", [355, 285, 220, 165, 110, 44], "가호 부여", None),
    (r"지속시간\s*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased duration",
     "prefix", [36, 31, 26, 21, 16], "지속시간 증가", None),
    # --- 공통 접미어 (충전) ---
    (r"충전 소모량\s*(\d+(?:\.\d+)?)%\s*감소|(\d+(?:\.\d+)?)% reduced charges per use",
     "suffix", [30, 27, 24, 21, 18, 15], "충전 소모량 감소", None),
    (r"최대 충전\D*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased maximum charges",
     "suffix", [63, 55, 47, 39, 31, 23], "최대 충전 증가", None),
    (r"충전(?:량| 획득량)?\s*(\d+(?:\.\d+)?)%\s*증가|(\d+(?:\.\d+)?)% increased charges gained",
     "suffix", [63, 55, 47, 39, 31, 23], "충전량 증가", None),
    (r"초당 충전\s*(\d+(?:\.\d+)?)|gains\s*(\d+(?:\.\d+)?)\s*charges per second",
     "suffix", [0.25, 0.20, 0.15], "초당 충전 획득", None),
    (r"적 처치 시 충전 획득 확률\s*(\d+(?:\.\d+)?)%|(\d+(?:\.\d+)?)% chance to gain a charge when you kill",
     "suffix", [31, 26, 21], "처치 시 충전 획득 확률", None),
]

# 베이스 속성·대가형 접두어의 부속 줄이라 옵션으로 채점하지 않는 줄.
_FLASK_CHARM_PROPERTY_PATTERNS = [
    r"사용 시 충전\s*\d+\s*/\s*\d+\s*소모",
    r"consumes\s*\d+\s*of\s*\d+\s*charges",
    r"\d+(?:\.\d+)?초 동안 (?:생명력|마나)\s*\d+\s*회복",
    r"recovers\s*\d+\s*(?:life|mana)\s*over\s*\d",
    r"^지속시간\s*\d+(?:\.\d+)?초$",
    r"^lasts\s*\d+(?:\.\d+)?\s*seconds?$",
    r"사용 시 .*제거|used when you",
    r"회복한 생명력의\s*\d+%.*마나.*제거|removes\s*\d+%\s*of life recovered from mana",
    r"회복한 마나의\s*\d+%.*생명력.*제거|removes\s*\d+%\s*of mana recovered from life",
    r"회복량\s*\d+% 감소$|\d+% reduced amount recovered$",
    r"^요구 레벨|^requires level",
]


def _flask_charm_kind(item):
    """('flask'|'charm'|None, variant) — 클래스 우선, 베이스명 보조."""
    cls = normalize_text_ws(item.get("item_class") or "").lower()
    names = " ".join(str(x or "") for x in (
        item.get("base"), item.get("name")) + tuple(item.get("header_lines") or [])).lower()
    if "호신부" in cls or "charm" in cls:
        return "charm", "charm"
    if "플라스크" in cls or "flask" in cls:
        if "마나" in cls or "mana" in cls:
            return "flask", "mana"
        return "flask", "life"
    if "호신부" in names or re.search(r"\bcharm\b", names):
        return "charm", "charm"
    if "플라스크" in names or re.search(r"\bflask\b", names):
        return "flask", "mana" if ("마나" in names or "mana" in names) else "life"
    return None, None


def _is_flask_charm_item(item):
    return _flask_charm_kind(item)[0] is not None


def _flask_base_gate(item, kind):
    """베이스 게이트: (순위, 등급 상한 or None, 표시명, 알려진 베이스 여부)."""
    names = " ".join(str(x or "") for x in (
        item.get("base"), item.get("name")) + tuple(item.get("header_lines") or [])).lower()
    if kind == "charm":
        for en, ko in _CHARM_BASE_TYPES:
            if en in names or ko + " 호신부" in names:
                return None, None, "%s 호신부" % ko, True
        if "호신부" in names or "charm" in names:
            return None, None, "호신부", True
        return None, None, item.get("base"), False
    for keywords, rank, cap, label in _FLASK_BASE_TIERS:
        if any(k in names for k in keywords):
            return rank, cap, label, True
    return None, None, item.get("base"), False


def _flask_charm_classify_mod(line, ranges=None, header_tier=None, header_affix=None):
    """옵션 1줄 → 접두/접미·티어·점수. 베이스 속성이면 'property', 모르면 None."""
    text = _normalized_mod_line(line)
    low = text.lower()
    for rx in _FLASK_CHARM_PROPERTY_PATTERNS:
        if re.search(rx, low, re.I):
            return "property"
    for rx, affix, thresholds, label, fixed_tier in _FLASK_CHARM_MOD_PATTERNS:
        m = re.search(rx, low, re.I)
        if not m:
            continue
        value = None
        for g in m.groups():
            if g is not None:
                value = float(g)
                break
        if header_tier:
            tier = min(8, max(1, int(header_tier)))
        elif fixed_tier:
            tier = fixed_tier
        elif value is not None and thresholds:
            tier = len(thresholds) + 1
            for idx, lo in enumerate(thresholds):
                if value >= lo:
                    tier = idx + 1
                    break
            tier = min(8, tier)
        else:
            tier = 3
        percentile = None
        for r in ranges or []:
            lo, hi, v = float(r["min"]), float(r["max"]), float(r["value"])
            if hi > lo:
                percentile = min(1.0, max(0.0, (v - lo) / (hi - lo)))
                break
        return {
            "line": text,
            "label": label,
            "affix": header_affix if header_affix in ("prefix", "suffix") else affix,
            "tier": tier,
            "value": value,
            "points": float(FLASK_CHARM_TIER_POINTS.get(tier, 3)),
            "roll_percentile": (round(percentile, 4) if percentile is not None else None),
        }
    return None


def _flask_charm_mod_entries(item):
    """옵션 항목: Ctrl+Alt+C 그룹(티어·접두/접미 포함) 우선, 없으면 Ctrl+C 줄."""
    groups = item.get("mod_groups") or []
    if groups:
        entries = []
        for g in groups:
            for ln, ranges in zip(g.get("lines") or [], g.get("ranges") or []):
                entries.append({
                    "line": ln, "ranges": ranges,
                    "header_tier": g.get("tier"), "affix": g.get("affix"),
                    "tags": g.get("tags") or [],
                    "fractured": bool(g.get("fractured")),
                })
        return _dedupe_special_entries(entries)
    return _dedupe_special_entries([
        {"line": ln, "ranges": extract_inline_ranges(ln),
         "header_tier": None, "affix": None, "tags": [], "fractured": False}
        for ln in item.get("mod_lines") or []
    ])


def _grade_flask_charm(item, out, raw_text):
    """플라스크·호신부 전용 판정. out 골격에 결과를 채워 반환한다."""
    kind, variant = _flask_charm_kind(item)
    rarity = item.get("rarity")
    kind_ko = "호신부" if kind == "charm" else "플라스크"
    out["canonical_class"] = "Charms" if kind == "charm" else (
        "Mana Flasks" if variant == "mana" else "Life Flasks")
    out["variant"] = variant
    out["variant_ko"] = {"life": "생명력", "mana": "마나", "charm": "호신부"}.get(variant, variant)
    rank, base_cap, base_label, base_known = _flask_base_gate(item, kind)
    quality = float(item.get("quality") or 0.0)
    quality_bonus = round(min(quality, 20.0) * FLASK_CHARM_QUALITY_PER_POINT, 2)
    if quality_bonus > FLASK_CHARM_QUALITY_BONUS_CAP:
        quality_bonus = FLASK_CHARM_QUALITY_BONUS_CAP
    out["flask_charm"] = {
        "kind": kind,
        "variant": variant,
        "base": base_label,
        "base_rank": rank,
        "base_cap": base_cap,
        "base_known": base_known,
        "quality": quality,
        "quality_bonus": quality_bonus,
        "cuts": dict(FLASK_CHARM_CUTS),
        "tier_points": dict(FLASK_CHARM_TIER_POINTS),
    }
    badges = []
    if rarity == "unique":
        badges.append("고유 %s" % kind_ko)
        badges += _state_badges(item)
        out["grade"] = "고유"
        out["craft_badges"] = badges
        out["grade_label"] = "고유 아이템 · " + " / ".join(badges)
        out["reasons"] = ["고유 %s는 등급 판정 대상이 아님 — 고유 창고에 넣고 시세만 확인" % kind_ko]
        out["actions"] = ["고유 창고 보관 / 시세 확인"]
        out["verdict_reason"] = _join_display_parts(
            ["고유 %s" % kind_ko, base_label or item.get("base")])
        return out
    if rarity not in ("normal", "magic", "rare"):
        out["grade"] = "-"
        for _b in _state_badges(item):
            if not any(_b.split("(")[0] == _x.split("(")[0] for _x in badges):
                badges.append(_b)
        out["grade_label"] = _label_with_badges("판정 대상 아님", badges)
        out["craft_badges"] = badges
        out["reasons"] = ["판정 대상이 아닌 희귀도: %s" % rarity_display_name(item.get("rarity_raw"), rarity)]
        out["verdict_reason"] = "판정 대상 아님 · 희귀도 %s" % (
            rarity_display_name(item.get("rarity_raw"), rarity))
        return out

    blocked = bool(item.get("corrupted") or item.get("sanctified") or item.get("mirrored"))
    if item.get("corrupted"):
        badges.append("타락(제작 불가)")
    if item.get("fractured"):
        badges.append("분열(고정%s)" % ("" if blocked else " · 제작 가능"))
    if item.get("sanctified"):
        badges.append("축성")
    if item.get("mirrored"):
        badges.append("복제(제작 불가)")
    if rarity == "rare":
        # 플라스크·호신부는 희귀 등급이 없어 표기 확인이 필요하다(버리지 않는다).
        badges.append("희귀 표기 확인")

    ilvl = item.get("item_level") or 0
    if rarity == "normal":
        # 제작 베이스 가치: 궁극 플라스크(iLvl 81+ 또는 퀄리티 20) / 호신부(iLvl 81+).
        craft_base = False
        if kind == "flask" and rank == 9 and (ilvl >= 81 or quality >= 20):
            craft_base = True
        if kind == "charm" and base_known and (ilvl >= 81 or quality >= 20):
            craft_base = True
        grade = "B" if craft_base else "C"
        if base_cap and GRADE_RANK.get(grade, 0) > GRADE_RANK.get(base_cap, 0):
            grade = base_cap
        out["grade"] = grade
        out["total_score"] = _round_half_up(quality_bonus)
        out["craft_badges"] = badges
        base_grade_label = GRADE_LABELS_UI.get(grade, grade)
        out["grade_label"] = ("%s · %s" % (base_grade_label, " / ".join(badges))) if badges else base_grade_label
        out["reasons"] = [
            "일반 등급 %s 베이스(%s, iLvl %s, 퀄리티 %s%%)%s" % (
                kind_ko, base_label or item.get("base"), ilvl or "?",
                _fmt_pts(quality),
                " — 제작용 보관 가치" if craft_base else " — 패스 대상"),
        ]
        if base_cap:
            out["reasons"].append("베이스 게이트: %s는 최대 %s등급" % (base_label, base_cap))
        out["actions"] = ["제작 베이스 보관"] if craft_base else ["패스 — 버림/상점행"]
        out["verdict_reason"] = _join_display_parts(
            ["%s등급" % grade, "%s 베이스" % kind_ko,
             base_label or item.get("base")])
        out["score"] = {
            "applied": True, "display": False, "engine": "flask_charm",
            "total": out["total_score"],
            "quality_bonus": quality_bonus, "base_cap": base_cap,
            "cuts": dict(FLASK_CHARM_CUTS), "contributions": [],
        }
        return out

    classified = []
    unmatched = []
    for e in _flask_charm_mod_entries(item):
        c = _flask_charm_classify_mod(
            e["line"], e.get("ranges"), e.get("header_tier"), e.get("affix"))
        if c == "property":
            continue
        if c is None:
            unmatched.append(_normalized_mod_line(e["line"]))
            continue
        c.update({"tags": e.get("tags") or [], "header_tier": e.get("header_tier"),
                  "fractured": bool(e.get("fractured"))})
        classified.append(c)
    out["unmatched_mods"] = unmatched
    out["matches"] = [
        {
            "family": c["label"], "tier": c["tier"], "ilvl": item.get("item_level"),
            "tier_text_kr": c["line"], "lines": [c["line"]],
            "affix": c["affix"], "header_tier": c.get("header_tier"),
            "tags": c.get("tags") or [], "fractured": c.get("fractured"),
            "uncertain": False, "role": "core",
            "roll_percentile": c.get("roll_percentile"),
        }
        for c in classified
    ]

    # 접두어·접미어 각 1칸만 채점한다(매직 전용 구조). 같은 칸이 여럿이면 최고점만.
    contributions = []
    prefix_points = 0.0
    suffix_points = 0.0
    for affix in ("prefix", "suffix"):
        same = [c for c in classified if c["affix"] == affix]
        same.sort(key=lambda c: -c["points"])
        for idx, c in enumerate(same):
            credited = c["points"] if idx == 0 else 0.0
            if affix == "prefix":
                prefix_points += credited
            else:
                suffix_points += credited
            contributions.append({
                **c, "family": c["label"], "role": "core" if idx == 0 else "dead",
                "credited": credited, "lines": [c["line"]],
                "slot_excluded": idx > 0,
            })
    mod_total = prefix_points + suffix_points
    total_exact = mod_total + quality_bonus
    total = _round_half_up(total_exact)
    grade = grade_from_total(total, FLASK_CHARM_CUTS)

    affix_ko = {"prefix": "접두어", "suffix": "접미어"}
    reasons = [
        "%s 전용 컷 S%d/A%d/B%d · 총점 %d점 — 접두어 %s + 접미어 %s + 퀄리티 보정 %s (퀄리티 %s%%)"
        % (kind_ko, FLASK_CHARM_CUTS["S"], FLASK_CHARM_CUTS["A"], FLASK_CHARM_CUTS["B"],
           total, _fmt_pts(prefix_points), _fmt_pts(suffix_points),
           _fmt_pts(quality_bonus), _fmt_pts(quality)),
    ]
    for c in contributions:
        if c.get("slot_excluded"):
            reasons.append("%s — %s 칸 초과라 합산 제외" % (c["line"], affix_ko[c["affix"]]))
        else:
            reasons.append("%s [%s T%d·코어] +%s" % (
                c["line"], affix_ko[c["affix"]], c["tier"], _fmt_pts(c["credited"])))
    if not classified:
        reasons.append("유효 옵션 없음 — 퀄리티 보정만으로 판정")

    caps = []
    applied_caps = []
    if base_cap:
        caps.append({"code": "flask_base_gate", "grade": base_cap,
                     "label": "베이스 게이트: %s는 최대 %s등급" % (base_label, base_cap)})
        if GRADE_RANK.get(grade, 0) > GRADE_RANK.get(base_cap, 0):
            grade = base_cap
            applied_caps.append("flask_base_gate")
            reasons.append(caps[-1]["label"] + " — 상한 적용")

    indeterminate = []
    if unmatched:
        # 페널티 줄만 미해석인 경우는 판정 불가 사유가 아니다(감사 10차).
        if any(not _is_penalty_mod_line(u) for u in unmatched):
            indeterminate.append("미등록·미해석 옵션")
        reasons.append("미해석 옵션: " + " | ".join(unmatched))
    if not base_known:
        indeterminate.append("베이스 미확인")
    if rarity == "rare":
        indeterminate.append("희귀 표기 확인")
    out["indeterminate"] = bool(indeterminate)
    out["indeterminate_reasons"] = indeterminate
    # 감사 16차(거짓 음성): blocked여도 판매 가치는 남으므로 판정 불가
    # B 하한을 적용한다. 낮은 베이스 게이트(base_cap C)는 의도된 상한이라 유지.
    if grade == "C" and indeterminate and base_cap != "C":
        grade = "B"
        reasons.append("판정 불가(%s) — C(버림) 금지, B(시세 검색 후보)로 올림"
                       % ", ".join(indeterminate))

    key_opts = _dedicated_key_options(
        contributions
    ) if grade in ("S", "A", "B") else []
    out["key_options"] = key_opts
    out["key_summary"] = format_key_options(key_opts)
    out["total_score"] = total
    out["archetype_tag"] = kind_ko
    out["score_contributions"] = contributions
    out["score"] = {
        "applied": True,
        "display": True,
        "engine": "flask_charm",
        "total": total,
        "total_exact": round(total_exact, 2),
        "mod_total": round(mod_total, 2),
        "core": round(mod_total, 2),
        "support_raw": 0.0,
        "support_credit": 0.0,
        "prefix_points": round(prefix_points, 2),
        "suffix_points": round(suffix_points, 2),
        "quality": quality,
        "quality_bonus": quality_bonus,
        "base_rank": rank,
        "base_cap": base_cap,
        "base_known": base_known,
        "base_grade": grade_from_total(total, FLASK_CHARM_CUTS),
        "archetype": kind,
        "archetype_tag": kind_ko,
        "archetype_explicit": True,
        "required_families": [],
        "missing_required": [],
        "caps": caps,
        "applied_caps": applied_caps,
        "cuts": dict(FLASK_CHARM_CUTS),
        "slot_cuts": {out["canonical_class"]: dict(FLASK_CHARM_CUTS)},
        "tier_points": dict(FLASK_CHARM_TIER_POINTS),
        "contributions": contributions,
        "key_options": key_opts,
        "key_summary": out["key_summary"],
    }
    out["grade"] = grade
    out["craft_badges"] = badges
    base_grade_label = GRADE_LABELS_UI.get(grade, grade)
    out["grade_label"] = ("%s · %s" % (base_grade_label, " / ".join(badges))) if badges else base_grade_label
    out["verdict_reason"] = "%s등급 · 총점 %d점 · %s%s" % (
        grade, total, out["key_summary"] or "핵심 없음",
        " · 판정 불가: " + ", ".join(indeterminate) if indeterminate else "")
    if blocked:
        out["blocked"] = True
        lock_name = "타락" if item.get("corrupted") else ("축성" if item.get("sanctified") else "복제")
        out["block_reason"] = "%s(제작 불가): 제작 화폐 적용 불가 — 판매/경매장 가치만 확인" % lock_name
        out["reasons"] = [out["block_reason"]] + reasons
        out["actions"] = ["%s(제작 불가) — 판매/경매장 가치만 확인" % lock_name]
        return out
    out["reasons"] = reasons
    if grade in ("S", "A"):
        out["actions"] = ["시세 검색 후보 — 시세 확인 후 판매/사용 판단"]
    elif grade == "B":
        out["actions"] = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    else:
        out["actions"] = ["패스 — 버림/상점행"]
    return out


# ---------------------------------------------------------------------------
# 경로석·서판 판정 (2026-12-20 설계)
# - 경로석: 등급 게이트(T14+ 상한 없음 · T11~13 A · T8~10 B · T7- C)
#   + 보상 점수(희귀도·수량·무리·마법/희귀·효율·경로석 출현 등 정규화)
#   - 위험 감점(최대 저항 감소 등 심각도별). 전용 컷 S80/A60/B35.
# - 서판: 잔여 횟수 게이트(10+ 상한 없음 · 7~9 A · 4~6 B · 1~3 C)
#   + 접두어 점수(지도 보상 정규화, 칸당 최대 45·합산 상한 55)
#   + 접미어 점수(콘텐츠 추가·기믹 강화, 칸당 최대 45·합산 상한 55).
# - 고유 경로석·서판은 등급 대신 고유 배지로 분리한다.
# 보상/위험 수치는 1.0 옵션 전형 최대치 기준 정규화 추정치다.
# ---------------------------------------------------------------------------
WAYSTONE_TABLET_CUTS = {"S": 80, "A": 60, "B": 35}

# (정규식, 표시명, 전형 최대치, 경로석 만점) — 값/최대치 비율로 정규화한다.
_WT_REWARD_PATTERNS = [
    (r"경로석.*(?:발견|출현)|(?:발견|출현).*경로석|waystones? found", "경로석 출현", 250.0, 16.0),
    (r"아이템.*희귀도|rarity of items", "아이템 희귀도", 18.0, 20.0),
    (r"아이템.*수량|quantity of items", "아이템 수량", 12.0, 20.0),
    (r"무리 규모|pack size", "무리 규모", 10.0, 20.0),
    (r"마법 및 희귀 몬스터|magic and rare monsters|희귀 몬스터.*(?:증폭|증가|속성)|rare monsters", "마법·희귀 몬스터", 28.0, 20.0),
    (r"몬스터.*효율|monster effectiveness", "몬스터 효율", 15.0, 18.0),
    (r"골드|gold found", "골드", 40.0, 10.0),
    (r"경험치|experience gain", "경험치", 25.0, 10.0),
]

# (정규식, 심각도 표시명, 감점) — 위에서부터 먼저 맞는 심각도를 쓴다.
_WT_DANGER_PATTERNS = [
    (r"최대.*저항.*(?:감소|-)|저항 최대치.*-|maximum.*resistances?.*(?:reduced|-)|반사|reflect",
     "치명 위험", 15.0),
    (r"추가.*(?:화염|냉기|번개|카오스).*피해|extra.*damage|damage as extra|치명타|critical|관통|penetrat|"
     r"몬스터.*피해.*(?:증가|증폭)|increased monster damage|플레이어.*저주|players? are cursed|저주에 걸림",
     "고위험", 9.0),
    (r"속도|speed|몬스터.*생명력.*(?:증폭|증가)|more monster life|원소 저항|elemental resistances|"
     r"상태 이상|ailment|지대|ground|에너지 보호막|energy shield|회복.*감소|less recovery|플라스크.*감소",
     "중위험", 6.0),
    (r"정확도|accuracy|기절|stun|장갑|armoured|회피하는|evasive|방어도 파괴|break armour|"
     r"출혈|중독|bleeding|poison",
     "저위험", 3.0),
]

# 서판 접미어: (정규식, 표시명, 고정 점수 or None, 정규화 최대치 or None)
_TABLET_SUFFIX_PATTERNS = [
    (r"무작위 속성|random modifiers?", "추가 무작위 속성", 45.0, None),
    (r"아즈메리|azmeri", "추가 아즈메리 정령", 40.0, None),
    (r"추가.*(?:정수|상자|성소)|additional (?:essence|strongbox|shrine)|정수.*포함|상자.*포함|성소.*포함",
     "추가 콘텐츠", 38.0, None),
    (r"보스.*(?:희귀도|수량|경험치|경로석)|boss.*(?:rarity|quantity|experience|waystone)",
     "보스 보상", None, 25.0),
    (r"유물|artifact|파편|splinter|공물|tribute|균열|breach|환영|delirium|의식|ritual|원정|expedition",
     "기믹 강화", None, 25.0),
    (r"추가|additional|포함|contain", "추가 콘텐츠", 30.0, None),
]

_WT_PROPERTY_PATTERNS = [
    r"경로석 등급|waystone tier|몬스터 레벨|monster level|부활 횟수|revives",
    r"잔여 횟수|uses remaining|사용 횟수",
    r"지도 장치|map device|개인 지도|선도자 탑|범위 내 지도|maps in range",
    r"^지도에 (?:균열|환영|원정|의식|조사|감독관) 추가$|^adds (?:a |an )?(?:breach|delirium|expedition|ritual|irradiated|overseer).* to a map$",
    r"^요구 레벨|^requires level",
]


def _waystone_tablet_kind(item):
    """('waystone'|'tablet'|None) — 클래스 우선, 베이스명 보조."""
    cls = normalize_text_ws(item.get("item_class") or "").lower()
    names = " ".join(str(x or "") for x in (
        item.get("base"), item.get("name")) + tuple(item.get("header_lines") or [])).lower()
    if "경로석" in cls or "waystone" in cls:
        return "waystone"
    if "서판" in cls or "tablet" in cls:
        return "tablet"
    if "경로석" in names or "waystone" in names:
        return "waystone"
    if "서판" in names or re.search(r"\btablet\b", names):
        return "tablet"
    return None


def _is_waystone_tablet_item(item):
    return _waystone_tablet_kind(item) is not None


def _wt_parse_tier(item, raw_text):
    """경로석 등급: 속성 줄 우선, 없으면 이름/베이스 표기."""
    text = raw_text or item.get("raw") or ""
    for rx in (r"(?:경로석\s*등급|Waystone\s*Tier|Tier)\s*:\s*(\d+)",
               r"(\d+)\s*등급\s*경로석", r"[Tt]ier\s*(\d+)\s*[Ww]aystone",
               r"경로석\s*\(?\s*(?:등급\s*)?(\d+)\s*\)?"):
        m = re.search(rx, text, re.I)
        if m:
            tier = int(m.group(1))
            if 1 <= tier <= 20:
                return tier
    return None


def _wt_parse_uses(item, raw_text):
    """서판 잔여 횟수: 고정 속성/속성 줄에서 읽는다."""
    text = raw_text or item.get("raw") or ""
    for rx in (r"잔여\s*횟수\s*:?\s*(\d+)", r"사용\s*횟수\s*:?\s*(\d+)",
               r"(\d+)\s*uses?\s*remaining", r"uses?\s*remaining\s*:?\s*(\d+)"):
        m = re.search(rx, text, re.I)
        if m:
            return int(m.group(1))
    return None


def _waystone_gate(tier):
    """등급 게이트: (등급 상한 or None, 표시명)."""
    if tier is None:
        return None, "등급 미확인"
    if tier >= 14:
        return None, "%d등급 경로석" % tier
    if tier >= 11:
        return "A", "%d등급 경로석" % tier
    if tier >= 8:
        return "B", "%d등급 경로석" % tier
    return "C", "%d등급 경로석" % tier


def _tablet_gate(uses):
    """잔여 횟수 게이트: (등급 상한 or None, 표시명)."""
    if uses is None:
        return None, "잔여 횟수 미확인"
    if uses >= 10:
        return None, "잔여 %d회" % uses
    if uses >= 7:
        return "A", "잔여 %d회" % uses
    if uses >= 4:
        return "B", "잔여 %d회" % uses
    return "C", "잔여 %d회" % uses


def _wt_entries(item):
    """옵션 항목: Ctrl+Alt+C 그룹 우선, 없으면 아이템 레벨 이후 전 섹션 줄.

    서판 접미어처럼 숫자 없는 옵션(추가 정수 등)도 Ctrl+C에서 잃지 않기 위해
    mod_lines가 아니라 섹션을 직접 읽는다.

    감사 26차(거짓 음성): 표준 클립보드 순서는 아이템 레벨 뒤에 인챈트·
    고정 속성 섹션이 먼저 오고 명시 옵션 섹션이 따로 붙는데, 기존 코드는
    아이템 레벨 다음 섹션 하나만 읽어 명시 옵션 전체를 버렸다(보상 5줄
    경로석이 인챈트 위험 줄만 채점돼 -3점 C, 고정 속성 섹션이 뒤에 온
    서판이 0점 C). Ctrl+Alt+C에서도 인챈트 그룹은 mod_groups에 없어
    보상 인챈트가 복사 방식에 따라 사라졌다. 아이템 레벨 이후 전 섹션을
    수집하고, 그룹 경로에서는 그룹 밖 인챈트·고정 속성·명시 줄을 함께
    넣어 복사 방식과 무관하게 같은 줄이 한 번씩만 채점되게 한다
    (중복은 _dedupe_special_entries가 제거, 속성 줄은 분류 단계에서 제외).
    """
    groups = item.get("mod_groups") or []
    if groups:
        entries = []
        for g in groups:
            for ln, ranges in zip(g.get("lines") or [], g.get("ranges") or []):
                entries.append({
                    "line": ln, "ranges": ranges,
                    "header_tier": g.get("tier"), "affix": g.get("affix"),
                    "tags": g.get("tags") or [],
                    "fractured": bool(g.get("fractured")),
                })
        # 인챈트·고정 속성 그룹은 mod_groups에 없고, 이름 없는 인챈트
        # 헤더 아래 줄은 mod_lines에만 남는다. 보상/위험 채점에 이미
        # 들어가는 줄이므로 하한이 아니라 여기서 한 번씩 수집한다.
        for ln in (
            list(item.get("enchant_lines") or [])
            + list(item.get("implicit_lines") or [])
            + list(item.get("mod_lines") or [])
        ):
            entries.append({
                "line": strip_inline_ranges(strip_annotation(str(ln))),
                "ranges": extract_inline_ranges(str(ln)),
                "header_tier": None, "affix": None, "tags": [],
                "fractured": False,
            })
        return _dedupe_special_entries(entries)
    sections = item.get("sections") or []
    ilvl_idx = next(
        (i for i, sec in enumerate(sections)
         if any(_FIELD_RE["item_level"].match(x) for x in sec)),
        None,
    )
    if ilvl_idx is not None and ilvl_idx + 1 < len(sections):
        cand_sections = sections[ilvl_idx + 1:]
    else:
        cand_sections = [
            sec for sec in sections
            if not any(_FIELD_RE["rarity"].match(x) or _FIELD_RE["item_class"].match(x)
                       for x in sec)
            and any(_DIGIT_RE.search(x) and ":" not in x for x in sec)
        ]
    entries = []
    for sec in cand_sections:
        for ln in sec:
            s = ln.strip()
            if not s or ":" in s or "：" in s:
                continue
            if s.lower() in ("corrupted", "타락함", "타락", "타락됨", "fractured",
                             "분열됨", "분열", "mirrored", "복제됨", "복제"):
                continue
            if parse_mod_header(s) is not None:
                continue
            entries.append({
                "line": strip_inline_ranges(strip_annotation(s)),
                "ranges": extract_inline_ranges(s),
                "header_tier": None, "affix": None, "tags": [], "fractured": False,
            })
    return _dedupe_special_entries(entries)


def _wt_first_value(text):
    # 부호를 살린다 — 음수 보상 줄이 절대값으로 양수 점수가 되면 안 된다(감사 10차).
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", text)
    if m:
        return float(m.group(1))
    m = re.search(r"([+-]?\d+(?:\.\d+)?)", text)
    return float(m.group(1)) if m else None


def _wt_pseudo_tier(ratio):
    if ratio >= 0.9:
        return 1
    if ratio >= 0.7:
        return 2
    if ratio >= 0.5:
        return 3
    return 4


def _wt_classify_waystone(line):
    """경로석 옵션 1줄 → 보상/위험 분류. 속성 줄이면 'property', 모르면 None."""
    text = _normalized_mod_line(line)
    low = text.lower()
    for rx in _WT_PROPERTY_PATTERNS:
        if re.search(rx, low, re.I):
            return "property"
    for rx, label, typical_max, max_points in _WT_REWARD_PATTERNS:
        if re.search(rx, low, re.I):
            value = _wt_first_value(text)
            ratio = min(1.15, (value or 0.0) / typical_max) if typical_max else 1.0
            return {"line": text, "label": label, "role": "reward",
                    "value": value, "ratio": ratio,
                    "points": round(ratio * max_points, 2),
                    "tier": _wt_pseudo_tier(ratio)}
    for rx, label, penalty in _WT_DANGER_PATTERNS:
        if re.search(rx, low, re.I):
            return {"line": text, "label": label, "role": "danger",
                    "value": _wt_first_value(text), "ratio": None,
                    "points": -float(penalty),
                    "tier": {15.0: 1, 9.0: 2, 6.0: 3, 3.0: 4}[penalty]}
    if re.search(r"몬스터|monster|플레이어|player", low) and re.search(
            r"증가|감소|증폭|increased|reduced|more|less", low):
        return {"line": text, "label": "기타 위험", "role": "danger",
                "value": _wt_first_value(text), "ratio": None,
                "points": -6.0, "tier": 3}
    return None


def _wt_classify_tablet(line, header_affix=None):
    """서판 옵션 1줄 → 접두/접미 분류. 속성 줄이면 'property', 모르면 None."""
    text = _normalized_mod_line(line)
    low = text.lower()
    for rx in _WT_PROPERTY_PATTERNS:
        if re.search(rx, low, re.I):
            return "property"
    # 접미어(보스·기믹·추가 콘텐츠)를 먼저 본다 — 보스 희귀도 같은 줄이
    # 접두어 보상 패턴에 먼저 걸리지 않게 한다.
    if header_affix != "prefix":
        for rx, label, flat, typical_max in _TABLET_SUFFIX_PATTERNS:
            if re.search(rx, low, re.I):
                value = _wt_first_value(text)
                if flat is not None:
                    points = flat
                    ratio = flat / 45.0
                else:
                    ratio = min(1.15, (value or 0.0) / typical_max)
                    points = round(ratio * 40.0, 2)
                return {"line": text, "label": label, "role": "suffix",
                        "affix": "suffix", "value": value, "ratio": ratio,
                        "points": points, "tier": _wt_pseudo_tier(ratio)}
    if header_affix != "suffix":
        tablet_max = {"아이템 희귀도": 15.0, "아이템 수량": 7.0, "무리 규모": 7.0,
                      "마법·희귀 몬스터": 25.0, "골드": 15.0, "경험치": 10.0}
        for rx, label, typical_max, _max_points in _WT_REWARD_PATTERNS:
            if re.search(rx, low, re.I):
                value = _wt_first_value(text)
                ratio = min(1.15, (value or 0.0) / tablet_max.get(label, typical_max))
                return {"line": text, "label": label, "role": "prefix",
                        "affix": "prefix", "value": value, "ratio": ratio,
                        "points": round(min(45.0, ratio * 45.0), 2),
                        "tier": _wt_pseudo_tier(ratio)}
    if header_affix in ("prefix", "suffix"):
        # 헤더로 칸은 알지만 패턴이 없는 옵션: 0점으로 버리지 않고 미해석으로 남긴다.
        return None
    return None


def _grade_waystone_tablet(item, out, raw_text):
    """경로석·서판 전용 판정. out 골격에 결과를 채워 반환한다."""
    kind = _waystone_tablet_kind(item)
    rarity = item.get("rarity")
    kind_ko = "경로석" if kind == "waystone" else "서판"
    out["canonical_class"] = "Waystones" if kind == "waystone" else "Tablets"
    out["variant"] = kind
    out["variant_ko"] = kind_ko
    tier = _wt_parse_tier(item, raw_text) if kind == "waystone" else None
    uses = _wt_parse_uses(item, raw_text) if kind == "tablet" else None
    if kind == "waystone":
        gate_cap, gate_label = _waystone_gate(tier)
    else:
        gate_cap, gate_label = _tablet_gate(uses)
    out["waystone_tablet"] = {
        "kind": kind, "tier": tier, "uses_remaining": uses,
        "gate_cap": gate_cap, "gate_label": gate_label,
        "cuts": dict(WAYSTONE_TABLET_CUTS),
    }
    badges = []
    if item.get("corrupted"):
        badges.append("타락")
    if item.get("fractured"):
        badges.append("분열")
    if item.get("sanctified"):
        badges.append("축성")
    if item.get("mirrored"):
        badges.append("복제")
    if rarity == "unique":
        badges.insert(0, "고유 %s" % kind_ko)
        out["grade"] = "고유"
        out["craft_badges"] = badges
        out["grade_label"] = "고유 아이템 · " + " / ".join(badges)
        out["reasons"] = ["고유 %s은(는) 등급 판정 대상이 아님 — 고유 창고에 넣고 시세만 확인" % kind_ko]
        out["actions"] = ["고유 창고 보관 / 시세 확인"]
        out["verdict_reason"] = _join_display_parts(
            ["고유 %s" % kind_ko, item.get("base")])
        return out
    if rarity not in ("normal", "magic", "rare"):
        out["grade"] = "-"
        for _b in _state_badges(item):
            if not any(_b.split("(")[0] == _x.split("(")[0] for _x in badges):
                badges.append(_b)
        out["grade_label"] = _label_with_badges("판정 대상 아님", badges)
        out["craft_badges"] = badges
        out["reasons"] = ["판정 대상이 아닌 희귀도: %s" % rarity_display_name(item.get("rarity_raw"), rarity)]
        out["verdict_reason"] = "판정 대상 아님 · 희귀도 %s" % (
            rarity_display_name(item.get("rarity_raw"), rarity))
        return out

    if rarity == "normal":
        # 제작 베이스 가치: 고등급 경로석/잔여 횟수 많은 서판만 보관 후보.
        if kind == "waystone":
            grade = "A" if (tier or 0) >= 16 else ("B" if (tier or 0) >= 13 else "C")
        else:
            grade = "B" if (uses or 0) >= 7 else "C"
        if gate_cap and GRADE_RANK.get(grade, 0) > GRADE_RANK.get(gate_cap, 0):
            grade = gate_cap
        indeterminate = []
        if (kind == "waystone" and tier is None) or (kind == "tablet" and uses is None):
            indeterminate.append(gate_label)
            if grade == "C":
                grade = "B"
        out["grade"] = grade
        out["total_score"] = 0
        out["craft_badges"] = badges
        out["indeterminate"] = bool(indeterminate)
        out["indeterminate_reasons"] = indeterminate
        base_grade_label = GRADE_LABELS_UI.get(grade, grade)
        out["grade_label"] = ("%s · %s" % (base_grade_label, " / ".join(badges))) if badges else base_grade_label
        out["reasons"] = [
            "일반 등급 %s(%s)%s" % (
                kind_ko, gate_label,
                " — 제작용 보관 가치" if grade in ("A", "B") else " — 패스 대상"),
        ]
        if gate_cap:
            out["reasons"].append("게이트: %s는 최대 %s등급" % (gate_label, gate_cap))
        out["actions"] = ["제작 베이스 보관"] if grade in ("A", "B") else ["패스 — 버림/상점행"]
        out["verdict_reason"] = "%s등급 · %s %s" % (grade, kind_ko, gate_label)
        out["score"] = {
            "applied": True, "display": False, "engine": kind, "total": 0,
            "tier": tier, "uses_remaining": uses, "gate_cap": gate_cap,
            "cuts": dict(WAYSTONE_TABLET_CUTS), "contributions": [],
        }
        return out

    classified = []
    unmatched = []
    for e in _wt_entries(item):
        if kind == "waystone":
            c = _wt_classify_waystone(e["line"])
        else:
            c = _wt_classify_tablet(e["line"], e.get("affix"))
        if c == "property":
            continue
        if c is None:
            unmatched.append(_normalized_mod_line(e["line"]))
            continue
        c.update({"tags": e.get("tags") or [], "header_tier": e.get("header_tier"),
                  "fractured": bool(e.get("fractured")),
                  "affix": c.get("affix") or e.get("affix")})
        if e.get("header_tier"):
            c["tier"] = min(8, max(1, int(e["header_tier"])))
        classified.append(c)
    out["unmatched_mods"] = unmatched
    out["matches"] = [
        {
            "family": c["label"], "tier": c["tier"], "ilvl": item.get("item_level"),
            "tier_text_kr": c["line"], "lines": [c["line"]],
            "affix": c.get("affix"), "header_tier": c.get("header_tier"),
            "tags": c.get("tags") or [], "fractured": c.get("fractured"),
            "uncertain": False, "role": "core" if c["points"] > 0 else "dead",
            "roll_percentile": (round(c["ratio"], 4) if c.get("ratio") is not None else None),
        }
        for c in classified
    ]

    contributions = []
    if kind == "waystone":
        reward_points = sum(c["points"] for c in classified if c["role"] == "reward")
        danger_penalty = -sum(c["points"] for c in classified if c["role"] == "danger")
        total_exact = reward_points - danger_penalty
        prefix_points = suffix_points = None
        for c in classified:
            contributions.append({
                **c, "family": c["label"], "wt_role": c["role"],
                "role": "core" if c["role"] == "reward" else "dead",
                "credited": c["points"], "lines": [c["line"]],
            })
        score_detail = {"reward_points": round(reward_points, 2),
                        "danger_penalty": round(danger_penalty, 2)}
        head_reason = (
            "경로석 전용 컷 S%d/A%d/B%d · 총점 %d점 — 보상 %s - 위험 감점 %s (%s)"
            % (WAYSTONE_TABLET_CUTS["S"], WAYSTONE_TABLET_CUTS["A"],
               WAYSTONE_TABLET_CUTS["B"], _round_half_up(total_exact),
               _fmt_pts(reward_points), _fmt_pts(danger_penalty), gate_label))
    else:
        # 접두/접미 각 합산 상한 55 — 희귀 서판(2+2)도 한쪽만으로 S를 만들지 않는다.
        # 옵션 칸 상한: 매직 각 1칸·희귀 각 2칸을 넘는 줄은 합산하지 않는다(감사 10차).
        side_limit = 1 if rarity == "magic" else 2
        for affix in ("prefix", "suffix"):
            same = sorted((c for c in classified if c["affix"] == affix),
                          key=lambda c: -c["points"])
            for c in same[side_limit:]:
                c["points"] = 0.0
                c["slot_excluded"] = True
        side_raw = {"prefix": 0.0, "suffix": 0.0}
        for c in classified:
            side_raw[c["affix"]] += c["points"]
        side_cap = 55.0
        prefix_points = min(side_cap, side_raw["prefix"])
        suffix_points = min(side_cap, side_raw["suffix"])
        reward_points = prefix_points + suffix_points
        danger_penalty = 0.0
        total_exact = reward_points
        for c in classified:
            credited = c["points"]
            if side_raw[c["affix"]] > side_cap and side_raw[c["affix"]] > 0:
                credited = round(c["points"] * side_cap / side_raw[c["affix"]], 2)
            contributions.append({
                **c, "family": c["label"], "wt_role": c["role"], "role": "core",
                "credited": credited, "lines": [c["line"]],
            })
        score_detail = {"prefix_points": round(prefix_points, 2),
                        "suffix_points": round(suffix_points, 2),
                        "prefix_raw": round(side_raw["prefix"], 2),
                        "suffix_raw": round(side_raw["suffix"], 2)}
        head_reason = (
            "서판 전용 컷 S%d/A%d/B%d · 총점 %d점 — 접두어 %s + 접미어 %s (%s)"
            % (WAYSTONE_TABLET_CUTS["S"], WAYSTONE_TABLET_CUTS["A"],
               WAYSTONE_TABLET_CUTS["B"], _round_half_up(total_exact),
               _fmt_pts(prefix_points), _fmt_pts(suffix_points), gate_label))

    total = _round_half_up(total_exact)
    grade = grade_from_total(total, WAYSTONE_TABLET_CUTS)
    reasons = [head_reason]
    role_ko = {"reward": "보상", "danger": "위험", "prefix": "접두어", "suffix": "접미어"}
    for c in contributions:
        if c.get("slot_excluded"):
            reasons.append("%s — 옵션 칸 초과라 합산 제외" % c["line"])
            continue
        sign = "+" if c["credited"] >= 0 else ""
        reasons.append("%s [%s·%s] %s%s" % (
            c["line"], role_ko.get(c.get("wt_role"), c.get("wt_role")), c["label"],
            sign, _fmt_pts(c["credited"])))
    if not classified:
        reasons.append("유효 옵션 없음")

    caps = []
    applied_caps = []
    if gate_cap:
        gate_name = "등급 게이트" if kind == "waystone" else "잔여 횟수 게이트"
        caps.append({"code": "%s_gate" % kind, "grade": gate_cap,
                     "label": "%s: %s는 최대 %s등급" % (gate_name, gate_label, gate_cap)})
        if GRADE_RANK.get(grade, 0) > GRADE_RANK.get(gate_cap, 0):
            grade = gate_cap
            applied_caps.append("%s_gate" % kind)
            reasons.append(caps[-1]["label"] + " — 상한 적용")

    indeterminate = []
    if unmatched:
        # 페널티 줄만 미해석인 경우는 판정 불가 사유가 아니다(감사 10차).
        if any(not _is_penalty_mod_line(u) for u in unmatched):
            indeterminate.append("미등록·미해석 옵션")
        reasons.append("미해석 옵션: " + " | ".join(unmatched))
    if (kind == "waystone" and tier is None) or (kind == "tablet" and uses is None):
        indeterminate.append(gate_label)
    out["indeterminate"] = bool(indeterminate)
    out["indeterminate_reasons"] = indeterminate
    if grade == "C" and indeterminate and gate_cap != "C":
        grade = "B"
        reasons.append("판정 불가(%s) — C(버림) 금지, B(시세 검색 후보)로 올림"
                       % ", ".join(indeterminate))

    key_opts = _dedicated_key_options(
        contributions
    ) if grade in ("S", "A", "B") else []
    out["key_options"] = key_opts
    out["key_summary"] = format_key_options(key_opts)
    out["total_score"] = total
    out["archetype_tag"] = kind_ko
    out["score_contributions"] = contributions
    out["score"] = {
        "applied": True,
        "display": True,
        "engine": kind,
        "total": total,
        "total_exact": round(total_exact, 2),
        "core": round(reward_points, 2),
        "support_raw": 0.0,
        "support_credit": 0.0,
        "tier": tier,
        "uses_remaining": uses,
        "gate_cap": gate_cap,
        "gate_label": gate_label,
        "base_grade": grade_from_total(total, WAYSTONE_TABLET_CUTS),
        "archetype": kind,
        "archetype_tag": kind_ko,
        "archetype_explicit": True,
        "required_families": [],
        "missing_required": [],
        "caps": caps,
        "applied_caps": applied_caps,
        "cuts": dict(WAYSTONE_TABLET_CUTS),
        "slot_cuts": {out["canonical_class"]: dict(WAYSTONE_TABLET_CUTS)},
        "contributions": contributions,
        "key_options": key_opts,
        "key_summary": out["key_summary"],
    }
    out["score"].update(score_detail)
    out["grade"] = grade
    out["craft_badges"] = badges
    base_grade_label = GRADE_LABELS_UI.get(grade, grade)
    out["grade_label"] = ("%s · %s" % (base_grade_label, " / ".join(badges))) if badges else base_grade_label
    out["verdict_reason"] = "%s등급 · 총점 %d점 · %s · %s" % (
        grade, total, gate_label, out["key_summary"] or "핵심 없음")
    out["reasons"] = reasons
    if grade in ("S", "A"):
        out["actions"] = ["시세 검색 후보 — 시세 확인 후 판매/사용 판단"]
    elif grade == "B":
        out["actions"] = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    else:
        out["actions"] = ["패스 — 버림/상점행"]
    return out


def _merge_duplicate_family_matches(matches, variant):
    """감사 31차: 같은 패밀리 두 줄(일반+하이브리드 등)은 수치가 합산된다.

    물리 피해% 일반 줄과 물리 피해%+정확도 하이브리드 줄처럼 같은
    패밀리가 두 줄로 붙으면 실제 총합은 합산값인데, 채점은 패밀리별
    최고 티어 1줄만 남겨 물리 피해 100%+80%(합 180%=T1)가 T5
    5점으로 C(버림)였다. 단일 수치 줄끼리 합산해 패밀리 티어 표로
    재티어링한 병합 레코드 1개로 바꾼다. 스킬 레벨(범위별 줄)과
    범위 수치(플랫 피해 20~35)·다줄 하이브리드 매치는 제외한다.
    """
    families = (variant or {}).get("families") or {}
    groups = {}
    order = []
    for m in matches or []:
        fam = m.get("family")
        if fam not in groups:
            groups[fam] = []
            order.append(fam)
        groups[fam].append(m)
    out = []
    for fam in order:
        ms = groups[fam]
        if len(ms) == 1 or fam == "IncreaseSocketedGemLevel":
            out.extend(ms)
            continue
        values = []
        range_values = []
        ok = True
        for m in ms:
            lines = m.get("lines") or []
            if len(lines) != 1:
                ok = False
                break
            nums = re.findall(r"\d+(?:\.\d+)?", lines[0])
            if "~" in lines[0] and len(nums) == 2:
                # 감사 32차: 플랫 피해 범위 줄(30~50)도 최소·최대를
                # 각각 합산해 평균으로 재티어링한다.
                range_values.append((float(nums[0]), float(nums[1])))
            elif len(nums) == 1:
                values.append(float(nums[0]))
            else:
                ok = False
                break
        if range_values and values:
            ok = False
        tiers = ((families.get(fam) or {}).get("tiers")) or []
        if not ok or not tiers:
            out.extend(ms)
            continue
        if range_values:
            total = (
                sum(v[0] for v in range_values)
                + sum(v[1] for v in range_values)
            ) / 2.0
            values = [round((v[0] + v[1]) / 2.0, 2) for v in range_values]
        else:
            total = sum(values)
        merged_tier = None
        for t in tiers:
            kr = t.get("kr") or ""
            rng2 = re.search(
                r"\((\d+(?:\.\d+)?)[—-](\d+(?:\.\d+)?)\)~"
                r"\((\d+(?:\.\d+)?)[—-](\d+(?:\.\d+)?)\)",
                kr,
            )
            if rng2:
                lo = (float(rng2.group(1)) + float(rng2.group(3))) / 2.0
                hi = (float(rng2.group(2)) + float(rng2.group(4))) / 2.0
            else:
                rng = re.search(
                    r"\((\d+(?:\.\d+)?)[—-](\d+(?:\.\d+)?)\)", kr
                )
                if not rng:
                    continue
                lo, hi = float(rng.group(1)), float(rng.group(2))
            if lo <= total <= hi:
                merged_tier = t
                break
            if total > hi and int(t.get("tier", 99)) == 1:
                merged_tier = t
                break
        best = min(ms, key=lambda m: int(m.get("tier", 99)))
        if merged_tier is None or int(merged_tier["tier"]) >= int(
            best.get("tier", 99)
        ):
            out.extend(ms)
            continue
        merged = dict(best)
        merged["tier"] = int(merged_tier["tier"])
        merged["ilvl"] = merged_tier.get("ilvl", best.get("ilvl"))
        merged["tier_text_kr"] = merged_tier.get("kr")
        merged["tier_text_en"] = merged_tier.get("en")
        merged["lines"] = [ln for m in ms for ln in (m.get("lines") or [])]
        merged["hybrid"] = True
        for flag in ("crafted", "desecrated", "fractured", "uncertain"):
            merged[flag] = any(bool(m.get(flag)) for m in ms)
        merged["merged_duplicate_family"] = {
            "values": values,
            "total": total,
            "count": len(ms),
        }
        out.append(merged)
    return out


def grade_item(raw_text, rules):
    """PoE2 아이템 텍스트 → 판정 결과 dict."""
    truncated = bool(raw_text) and len(raw_text) > MAX_ITEM_TEXT_CHARS
    if truncated:
        raw_text = raw_text[:MAX_ITEM_TEXT_CHARS]
    # 전용 판정(경로석 등급·서판 잔여 횟수)이 raw_text를 직접 읽으므로
    # 여기서도 정규화해 전각 콜론·BOM이 경로마다 다르게 동작하지 않게 한다.
    raw_text = _normalize_clipboard_text(raw_text)
    item = parse_item_text(raw_text)
    # 룬 줄이 없으면 룬 포함/제외 저항합이 같아 한 번만 계산한다(성능·메모리 재점검).
    _res_stack = compute_total_resistances(item, include_runes=False)
    _res_total = (
        dict(_res_stack) if not item.get("rune_lines")
        else compute_total_resistances(item)
    )
    out = {
        "grade": "?",
        "grade_label": "판정 불가",
        "blocked": False,
        "block_reason": None,
        "hold": False,
        "status": None,
        "reasons": [],
        "actions": [],
        "matches": [],
        "unmatched_mods": [],
        "rune_lines": list(item.get("rune_lines") or []),
        "enchant_lines": list(item.get("enchant_lines") or []),
        "implicit_lines": list(item.get("implicit_lines") or []),
        "display_lines": list(item.get("display_lines") or []),
        "total_resistances": _res_total,
        "resistance_stack_totals": _res_stack,
        "uncertain": False,
        "copy_mode": item.get("copy_mode"),
        "weapon_dps": compute_weapon_dps(raw_text),
        "defence_header": compute_defence_header(raw_text),
        "essence": None,
        "total_score": None,
        "archetype_tag": None,
        "evaluation_profile": None,
        "guide_valid_options": guide_valid_options_info(rules),
        "score": None,
        "score_contributions": None,
        "key_options": [],
        "key_summary": "",
        "craft_badges": [],
        "craft_base": None,
        "enchant_floor": None,
        "rune_floor": None,
        "socket_floor": None,
        "quality_floor": None,
        "implicit_floor": None,
        "weapon_dps_floor": None,
        "defence_floor": None,
        "base_floor": None,
        "item": {
            "item_class": item.get("item_class"),
            "rarity": item.get("rarity"),
            "rarity_raw": item.get("rarity_raw"),
            "item_level": item.get("item_level"),
            "corrupted": item.get("corrupted"),
            "fractured": item.get("fractured"),
            "sanctified": item.get("sanctified"),
            "mirrored": item.get("mirrored"),
            "unidentified": bool(item.get("unidentified")),
            "unidentified_tier": item.get("unidentified_tier"),
            "name": item.get("name"),
            "base": item.get("base"),
            "quality": item.get("quality"),
            "quality_type": item.get("quality_type"),
            "sockets": item.get("sockets"),
        },
        "canonical_class": None,
        "variant": None,
        "ilvl_cut": None,
        "slot_affix_gate": {
            "enabled": False,
            "slot": None,
            "excluded": [],
            "provisional_families": [],
        },
    }
    out["truncated"] = truncated
    if truncated:
        out["reasons"].append(
            "텍스트가 %d자를 넘어 앞부분만 판정했습니다" % MAX_ITEM_TEXT_CHARS
        )
    if not item.get("item_class") or not item.get("rarity"):
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges(out["grade_label"], out["craft_badges"])
        out["reasons"].append("PoE2 아이템 텍스트가 아닙니다 (Item Class / Rarity 없음)")
        out["verdict_reason"] = "판정 불가 · PoE2 아이템 텍스트가 아님"
        return out

    # 감사 13차(거짓 음성): 미식별 아이템은 명시 옵션이 클립보드에 아예
    # 없어서, 그대로 채점하면 전 부위·전용 판정(주얼 등) 모두 0점
    # C(버림)가 된다. 옵션 가치는 "없음"이 아니라 "아직 모름"이므로
    # 판정 불가로 분리해 B(보류) 하한을 적용하고 식별 후 재판정을 안내한다.
    # 매직/희귀인데 옵션 줄이 하나도 없는 경우(복사 누락)도 같은 취급이다.
    # 고유는 기존 고유 경로가 C로 내리지 않으므로 제외한다.
    _unidentified = bool(item.get("unidentified"))
    _no_mod_lines = item["rarity"] in ("magic", "rare") and not (
        item.get("mod_lines") or []
    )
    if (_unidentified and item["rarity"] != "unique") or _no_mod_lines:
        tier = item.get("unidentified_tier")
        tier_txt = " (미식별 등급 %s)" % tier if tier else ""
        why = (
            "미식별 아이템%s — 명시 옵션을 확인할 수 없어 점수 판정 불가" % tier_txt
            if _unidentified
            else "매직/희귀인데 옵션 줄이 없음 — 미식별이거나 복사 누락 가능, 점수 판정 불가"
        )
        out["grade"] = "B"
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges(
            "애매·보류 (B) · %s" % ("미식별" if _unidentified else "옵션 줄 없음"),
            out["craft_badges"],
        )
        out["indeterminate"] = True
        out["indeterminate_reasons"] = [
            "미식별" if _unidentified else "옵션 줄 없음"
        ]
        out["canonical_class"] = rules.canonical_class(item["item_class"])
        out["reasons"].append(why + " — C(버림) 금지, B(보류) 하한")
        out["actions"].append(
            "식별 후 다시 복사해 재판정 (미식별 상태로 팔 거면 시세 별도 확인)"
            if _unidentified
            else "아이템 전체를 다시 복사해 재판정 (옵션 줄 포함 확인)"
        )
        out["verdict_reason"] = "B등급 · 판정 불가: %s" % out["indeterminate_reasons"][0]
        return out

    # 덫(Traps)·부적(Talismans): 기준표 미비 신규 클래스 → C로 뭉개지 말고 '판정 보류' 별도 상태
    if is_hold_class(item["item_class"]):
        out["grade"] = HOLD_GRADE
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges(HOLD_LABEL, out["craft_badges"])
        out["hold"] = True
        out["status"] = "hold"
        out["hold_class"] = item["item_class"]
        out["reasons"].append(HOLD_LABEL)
        out["actions"].append("임시 보관 — 기준표 추가 후 재판정 (시세는 별도 확인)")
        out["verdict_reason"] = _join_display_parts(
            [HOLD_LABEL, item.get("item_class")])
        return out

    # 주얼은 전용 판정(전용 컷·의사 티어·아키타입 분리·오래된 잠정·고유/무궁한 배지).
    # 감사 18차: 전용 판정에도 분리 불가 가치(인챈트·룬·홈·퀄리티 20 초과) 하한을 통일한다.
    if _is_jewel_item(item):
        return _apply_dedicated_separable_floors(
            item, _grade_jewel(item, out, raw_text))

    # 플라스크·호신부는 전용 판정(전용 컷·접두/접미 코어·퀄리티 보정·베이스 게이트·고유 배지).
    if _is_flask_charm_item(item):
        return _apply_dedicated_separable_floors(
            item, _grade_flask_charm(item, out, raw_text))

    # 경로석·서판은 전용 판정(등급/잔여 횟수 게이트·보상-위험·접두/접미·고유 배지).
    # 인챈트는 보상 점수에 이미 들어가므로 하한에서 제외한다(이중 계산 방지).
    if _is_waystone_tablet_item(item):
        return _apply_dedicated_separable_floors(
            item, _grade_waystone_tablet(item, out, raw_text),
            include_enchant=False)

    # 고유/화폐/젬은 클래스 지원 여부와 무관하게 판정 대상 아님으로 먼저 가른다.
    # (고유 주얼·플라스크가 '지원하지 않는 종류 ?'로 뭉개지면 고유 창고행 안내를 놓친다. 감사 9차)
    if item["rarity"] == "unique":
        out["grade"] = "고유"
        out["canonical_class"] = rules.canonical_class(item["item_class"])
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges("고유 아이템", out["craft_badges"])
        out["reasons"].append("고유 아이템은 등급 판정 대상이 아님 — 고유 창고에 넣고 시세만 확인")
        out["actions"].append("고유 창고 보관 / 시세 확인")
        out["verdict_reason"] = _join_display_parts(
            ["고유 아이템", item.get("base") or item.get("name")])
        return out
    if item["rarity"] not in ("normal", "magic", "rare"):
        out["grade"] = "-"
        out["canonical_class"] = rules.canonical_class(item["item_class"])
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges("판정 대상 아님", out["craft_badges"])
        out["reasons"].append("판정 대상이 아닌 희귀도: %s" % rarity_display_name(item.get("rarity_raw"), item["rarity"]))
        out["verdict_reason"] = "판정 대상 아님 · 희귀도 %s" % (
            rarity_display_name(item.get("rarity_raw"), item["rarity"]))
        return out

    canonical = rules.canonical_class(item["item_class"])
    if not canonical:
        out["reasons"].append("지원하지 않는 아이템 종류: %s" % item["item_class"])
        out["grade"] = "?"
        out["craft_badges"] = _state_badges(item)
        out["grade_label"] = _label_with_badges(out["grade_label"], out["craft_badges"])
        out["verdict_reason"] = "판정 불가 · 지원하지 않는 종류 %s" % item["item_class"]
        return out

    cls = rules.classes[canonical]
    variant_slug, variant_explicit = rules.resolve_variant_info(canonical, item)
    variant = cls["variants"][variant_slug]
    out["canonical_class"] = canonical
    out["variant"] = variant_slug
    out["variant_ko"] = variant.get("name_kr") or variant_slug
    out["ilvl_cut"] = _sanitized_ilvl_cut(variant) or None
    rarity = item["rarity"]

    # 슬롯 게이트 — 파서·채점 앞단에서 슬롯상 붙을 수 없는 옵션·상한 초과 스킬 레벨만 걸러낸다.
    gate = slot_affix_gate(canonical, item["mod_lines"], item.get("mod_line_meta"))
    out["slot_affix_gate"] = {
        "enabled": gate["enabled"],
        "slot": gate["slot"],
        "excluded": gate["excluded"],
        "provisional_families": gate["provisional_families"],
    }
    gated_lines = gate["kept_lines"]
    gated_meta = gate["kept_meta"]
    gated_groups = item.get("mod_groups")
    if gate["excluded"]:
        excluded_lines = {ex.get("line") for ex in gate["excluded"]}
        gated_groups = [
            g
            for g in (gated_groups or [])
            if not any(ln in excluded_lines for ln in (g.get("lines") or []))
        ]
    matches, unmatched = match_mod_lines(
        rules,
        canonical,
        variant_slug,
        gated_lines,
        gated_groups,
        gated_meta,
    )
    # 감사 10차(표본 180건 대조): 방어구 변형(힘/민첩/지능)은 베이스명·요구
    # 능력치로 추정하는데, 둘 다 없거나 매핑에 없으면 첫 변형(힘)으로 떨어져
    # 회피%/ES%/민첩·지능 같은 변형 전용 문구가 전부 미해석이 된다(표본
    # 미해석 127줄 중 66줄). 미해석이 남으면 다른 변형으로 전체를 다시
    # 매칭해 해석된 줄이 더 많은 변형을 채택한다. 줄 단위 폴백이 아니라
    # 변형 전체를 바꾸므로 하이브리드(방어 flat+방어%) 이중 계산이 없다.
    out["variant_fallback"] = None
    if unmatched and not variant_explicit and len(cls.get("variants") or {}) > 1:
        def _covered(ms):
            return sum(len(m.get("lines") or []) for m in ms)

        # 감사 30차: 해석 줄 수가 동률이어도 매칭 품질이 다를 수 있다.
        # ES 투구에 힘 잡옵션이 붙으면 힘 변형(생명력+힘)과 지능 변형
        # (생명력+ES%)이 2줄씩 해석해 동률이라 폴백이 막히고 ES% T1이
        # 미해석으로 버려져 C가 됐다. 티어 점수 합이 더 높은 변형을
        # 동률 타이브레이크로 채택한다.
        _tier_pts = {1: 30, 2: 22, 3: 15, 4: 10, 5: 6, 6: 4, 7: 2, 8: 1}

        def _quality(ms):
            return sum(
                _tier_pts.get(int(m.get("tier") or 99), 0) for m in ms
            )

        covered = _covered(matches)
        quality = _quality(matches)
        best = None
        for slug in cls["variants"]:
            if slug == variant_slug:
                continue
            m2, u2 = match_mod_lines(
                rules, canonical, slug, gated_lines, gated_groups, gated_meta
            )
            cov2 = _covered(m2)
            qual2 = _quality(m2)
            if cov2 < covered or (cov2 == covered and qual2 <= quality):
                continue
            if best is None or (cov2, qual2) > (best[0], best[4]) or (
                (cov2, qual2) == (best[0], best[4]) and len(u2) < len(best[3])
            ):
                best = (cov2, slug, m2, u2, qual2)
        if best is not None:
            cov2, slug, matches, unmatched = best[0], best[1], best[2], best[3]
            out["variant_fallback"] = {
                "from": variant_slug,
                "to": slug,
                "covered_before": covered,
                "covered_after": cov2,
            }
            variant_slug = slug
            variant = cls["variants"][variant_slug]
            out["variant"] = variant_slug
            out["variant_ko"] = variant.get("name_kr") or variant_slug
            out["ilvl_cut"] = _sanitized_ilvl_cut(variant) or None
    matches = _merge_duplicate_family_matches(matches, variant)
    provisional = set(gate.get("provisional_families") or [])
    if provisional:
        for m in matches:
            if m.get("family") in provisional:
                # 옵션 자체는 인식·기록하되 확정 고득점(코어/서포트)과 단독 승격에서는 제외한다.
                m["slot_provisional"] = True
                m["high_score_excluded"] = True
    out["matches"] = matches
    out["unmatched_mods"] = unmatched
    # 하이브리드로 매칭되지 않고 남은 시야 반경 줄은 표시 전용으로 분리한다
    # (match_mod_lines 가 이미 미해석에서 제외했으므로 여기선 표시만 맡는다).
    _matched_lines = {ln for m in matches for ln in (m.get("lines") or [])}
    out["display_lines"] = [
        ln for ln in gated_lines
        if display_only_kind(ln) == "display" and ln not in _matched_lines
    ]
    out["uncertain"] = any(m.get("uncertain") for m in matches)

    core = set(_config_str_list(cls.get("core_families")))
    # 변형별 코어(힘 갑옷에 민첩 방어 패밀리처럼 변형에 없는 패밀리는 제외)
    if _config_str_list(variant.get("core_families")):
        core = set(_config_str_list(variant.get("core_families")))
    support = set(_config_str_list(cls.get("support_families")))
    dead = set(_config_str_list(cls.get("dead_families")))
    by_family = {}
    for m in matches:
        prev = by_family.get(m["family"])
        if prev is None or m["tier"] < prev["tier"]:
            by_family[m["family"]] = m

    ilvl = item.get("item_level")
    cut = _sanitized_ilvl_cut(variant)
    cut_t2 = cut.get("core_t2")
    ilvl = item.get("item_level")

    ilvl_below = ilvl is not None and cut_t2 is not None and ilvl < cut_t2

    # --- 연속식 60% 점수제: 아키타입 1개 → 코어 → 서포트 인정점 → (등급은 아래에서 상한과 함께 확정) ---
    cfg = merge_scoring_config(rules)
    score_state = None
    if rarity in ("rare", "magic"):
        score_state = score_item_matches(
            cls,
            variant,
            matches,
            rules,
            cfg,
            resistance_totals=out.get("resistance_stack_totals"),
            canonical=canonical,
            rarity=rarity,
            unmatched=unmatched,
            resistance_total=(out.get("resistance_stack_totals") or {}).get("total"),
        )
        excluded_lines = set(score_state["best"].get("slot_gate_excluded_lines") or [])
        for m in matches:
            if set(m.get("lines") or []) & excluded_lines:
                m["slot_gate_excluded"] = True
        out["slot_affix_gate"]["combo"] = score_state["best"].get("combo")
        out["slot_affix_gate"]["badges"] = score_state["best"].get("badges") or []
        out["slot_affix_gate"]["combo_excluded_families"] = (
            score_state["best"].get("slot_gate_excluded_families") or []
        )
        required_specs = required_specs_for(canonical, cls, variant)
        required_eval = evaluate_required_specs(
            required_specs,
            by_family,
            score_state["best"].get("contributions") or [],
        )
        score_state.update(required_eval)
        score_state["guide_valid_options"] = out["guide_valid_options"]
        score_state["caps"] = compute_caps(
            ilvl_below,
            ilvl,
            cut_t2,
            out["uncertain"],
            required_eval["missing_required"],
            required_eval["required_status"],
        )
        sb0 = score_state["best"]
        score_state["base_grade"], score_state["allowlist_promoted"] = grade_with_allowlist(
            sb0["total"], sb0.get("single_core_allowlist"), cuts_for_slot(cfg, canonical), sb0.get("paired_gate_block")
        )
        score_state["score_applied"] = bool(cfg.get("enabled") or score_state["explicit"])
    # 거짓 양성 감사 3차: 베이스 방어 수치가 상위 베이스 대비 크게 낮으면
    # 옵션 티어만으로 A/S에 오르지 못하게 한다(무기 DPS 상한과 같은 방식).
    # 헤더 방어 수치가 없는 샘플은 판정하지 않는다. 비율 임계값(0.4/0.65)은
    # 실거래 분포로 검증된 값이 아닌 보수적 추정이다.
    defence_ratio = defence_base_ratio(
        out.get("defence_header"), variant.get("top_bases") or []
    )
    if score_state is not None:
        score_state["defence_base_ratio"] = defence_ratio
    armour_classes = (cfg.get("armour_foundation") or {}).get("classes") or []
    if score_state is not None and defence_ratio is not None and canonical in armour_classes:
        if defence_ratio < 0.4:
            score_state["caps"].append({
                "code": "defence_base_low",
                "max_grade": "B",
                "label": "베이스 방어 수치 상위 베이스 대비 %s%% < 40%% → 최대 B 상한"
                % _fmt_pts(defence_ratio * 100),
            })
        elif defence_ratio < 0.65:
            score_state["caps"].append({
                "code": "defence_base_mid",
                "max_grade": "A",
                "label": "베이스 방어 수치 상위 베이스 대비 %s%% < 65%% → 최대 A 상한"
                % _fmt_pts(defence_ratio * 100),
            })

    # --- 타락/분열 상태 (X 등급 덮어쓰기 폐기 → 작은 배지로만 분리, 분열은 제작 가능) ---
    # 축성·복제도 타락처럼 제작이 잠긴다. 배지만 붙이고 제작 추천을 남기면
    # 엑잘/에센스를 권하는 거짓 안내가 된다(감사 9차).
    blocked = bool(item.get("corrupted") or item.get("sanctified") or item.get("mirrored"))
    block_reason = None
    craft_badges = []
    if item.get("corrupted"):
        block_reason = "타락(제작 불가): 제왕·에센스·엑잘 적용 불가 — 판매/경매장 가치만 확인"
        craft_badges.append("타락(제작 불가)")
    if item.get("fractured"):
        frac_lines = item.get("fractured_lines") or []
        # 타락+분열 동시에는 제작 불가 결론이 우선한다. 분열 배지에 '제작 가능'을 붙이지 않는다.
        craft_suffix = "" if blocked else " · 제작 가능"
        if frac_lines:
            first_frac = strip_annotation(frac_lines[0]).strip()
            if len(first_frac) > 28:
                first_frac = first_frac[:27] + "…"
            craft_badges.append("분열(%s 고정%s)" % (first_frac, craft_suffix))
        else:
            craft_badges.append("분열(고정%s)" % craft_suffix if blocked else "분열(제작 가능)")
    if item.get("sanctified"):
        craft_badges.append("축성")
        if not block_reason:
            block_reason = "축성(제작 불가): 대부분의 제작·수정 불가 — 판매/경매장 가치만 확인"
    if item.get("mirrored"):
        craft_badges.append("복제(제작 불가)")
        if not block_reason:
            block_reason = "복제(제작 불가): 제작 화폐 적용 불가 — 판매/경매장 가치만 확인"

    # --- 희귀도별 판정 ----------------------------------------------------
    grade = "C"
    reasons = []
    actions = []
    essence = None

    if rarity == "normal":
        bases = variant.get("top_bases") or []
        is_top = _is_top_base(item, bases)
        if is_top and ilvl_below:
            # 감사 8차: 상위 베이스라도 핵심 T2가 열리는 아이템 레벨 미만이면
            # 제작해도 상위 티어가 붙지 않아 보관 가치가 없다.
            grade = "C"
            reasons.append(
                "상위 베이스이나 ilvl %s < 핵심 T2 컷 iLvl %s — 제작용 보관 가치 없음"
                % (ilvl, cut_t2)
            )
            actions.append("패스 — 버림/상점행")
        elif is_top and blocked:
            grade = "B"
            reasons.append("상위 엔드게임 베이스(일반 등급·제작 잠김): 제작 불가 — 판매 가치만 확인")
            actions.append("제작 불가 — 판매/경매장 가치만 확인")
        elif is_top:
            grade = "B"
            reasons.append("상위 엔드게임 베이스(일반 등급): 에센스/매직 제작용 베이스로 보관 가치")
            actions.append("상위 베이스 보관(에센스/매직 제작용)")
        else:
            grade = "C"
            reasons.append("일반 등급·하위 베이스: 패스 대상")
            actions.append("패스 — 버림/상점행")
    elif rarity == "magic":
        grade, reasons, actions, essence = _grade_magic(
            cls, matches, by_family, core, support, dead, ilvl_below, cut
        )
    else:  # rare
        grade, reasons, actions = _grade_rare(cls, matches, by_family, core, support, dead, ilvl_below, cut, item, variant)

    if score_state is not None and score_state.get("score_applied"):
        # ①~④ 합의 순서: 점수(아키타입 1개·코어 감쇠·서포트 60%) → 상한(쓰레기칸·서포트경계·필수옵·iLvl·불확정) → 베이스 게이트
        sb = score_state["best"]
        cuts = score_state.get("cuts") or DEFAULT_SCORING["cuts"]
        s_cut = float(cuts.get("S", 70))
        a_cut = float(cuts.get("A", 55))
        b_cut = float(cuts.get("B", 30))
        # 쓰레기 칸 = 선택된 아키타입 기준 무효/목록 밖 옵션(role == "dead")
        trash_slots = sum(
            1 for c in (sb.get("contributions") or []) if c.get("role") == "dead" and not c.get("crafted")
        )
        if trash_slots >= 2:
            score_state["caps"].append({"code": "trash_slots_2plus", "max_grade": "B", "label": "쓰레기 칸 %d개 → 최대 B 상한" % trash_slots})
        elif trash_slots == 1:
            score_state["caps"].append({"code": "trash_slots_1", "max_grade": "A", "label": "쓰레기 칸 1개 → S 불가 (최대 A)"})
        # 풀옵션 희귀(5줄 이상)에서 유효 코어 칸 수가 4칸 미만이면 A/S 진입 차단 (서포트·저티어 거품 방지)
        valid_core_slots = sum(1 for c in (sb.get("contributions") or []) if c.get("role") == "core")
        if rarity == "rare" and len(matches) >= 5 and valid_core_slots < 4:
            score_state["caps"].append({"code": "min_core_slots_4", "max_grade": "B", "label": "풀옵션 희귀 유효 코어 %d칸 < 4칸 → 최대 B 상한" % valid_core_slots})
        # 방어 부위 기초 부족(생명력/ES/저항/standout 없음) 상한 — 빈 칸이 제작 여지가
        # 되려면 기존 옵션이 강해야 한다는 구분을 여기서 한다.
        score_state["caps"].extend(
            armour_foundation_caps(
                canonical,
                rarity,
                matches,
                unmatched,
                sb.get("contributions") or [],
                (out.get("resistance_stack_totals") or {}).get("total"),
                cfg,
            )
        )
        # 거짓 양성 감사(등급 인플레이션): 치명타 배율 옵션만으로 A/S에 오르는 것을 막는다.
        # 치명타 확률·피해 T1×2 = 60점 A인데, 피해 기초(물리%·플랫·주문%·젬 레벨·
        # 생명력·저항 등)가 하나도 없으면 배율이 곱해질 본체가 없다. B(시세 검색
        # 후보)까지는 남겨 제작 베이스 가치를 버리지 않는다.
        crit_families = {
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "SpellCriticalStrikeChanceIncrease",
        }
        credited_recs = [
            c for c in (sb.get("contributions") or [])
            if c.get("role") in ("core", "support") and float(c.get("credited") or 0) > 0
        ]
        if (
            len(credited_recs) >= 2
            and all(c.get("family") in crit_families for c in credited_recs)
        ):
            score_state["caps"].append({
                "code": "crit_only_no_foundation",
                "max_grade": "B",
                "label": "치명타 옵션만으로 구성(피해 기초 없음) → 최대 B 상한",
            })
        # 거짓 양성 감사: 물리 무기 총 DPS가 헤더에 있는데도 낮으면 옵션 티어만으로
        # A/S에 오르지 못하게 한다(치명타만 붙은 활은 베이스 DPS 그대로다).
        # 헤더가 없는 샘플/주문 무기는 판정하지 않는다. 퀄리티 0 기준이라
        # 경계값은 보수적으로 낮게 잡았다(총 DPS 120 미만 B, 200 미만 A).
        weapon_dps = out.get("weapon_dps") or {}
        if cls.get("category") == "weapon_phys" and weapon_dps.get("total") is not None:
            total_dps = float(weapon_dps["total"])
            if total_dps < 120:
                score_state["caps"].append({
                    "code": "weapon_dps_low",
                    "max_grade": "B",
                    "label": "무기 총 DPS %s < 120 → 최대 B 상한" % _fmt_pts(total_dps),
                })
            elif total_dps < 200:
                score_state["caps"].append({
                    "code": "weapon_dps_mid",
                    "max_grade": "A",
                    "label": "무기 총 DPS %s < 200 → 최대 A 상한" % _fmt_pts(total_dps),
                })
        # 서포트 단독 등급 경계 돌파 금지: 코어(+저항 스택 보너스) 점수가 해당 컷 미만이면 서포트 점수로 등급 경계를 넘지 못한다.
        core_pts = float(sb.get("core", 0.0))
        stack_info = sb.get("resistance_stack_bonus") or {}
        stack_bonus = float(stack_info.get("bonus") or 0.0)
        core_side_pts = float(_round_half_up(core_pts + stack_bonus))
        # 감사 12차(표본 180건·후보 비율 대조): B 경계만 절벽이 거짓 음성을
        # 만든다. 코어 29.5+서포트 총점 36(장갑 생명력 T1·저항·마나 흡수)이
        # C(버림)인데 코어 30 단독은 B다. 서포트 인정은 이미 코어×0.6 상한에
        # 묶여 있어 이중 처벌이다. 코어가 B컷 5점 이내로 근접하고 총점이
        # B컷+5 이상이면 B 후보로 남긴다(A/S 경계는 후보로 남으므로 유지).
        # 표본에서 이 예외로 상한이 풀리는 건 7/180건(C→B 5건), 최저가 구간은 0건이라
        # 후보 비율(최저가 B+ 6/46=13%)은 늘지 않는다.
        # 감사 46차: 코어 T2급(22점=B컷-8)에 서포트 T1이 붙은 조합도
        # 같은 절벽이다. 허리띠 생명력 T2(22)+플라스크 회복 속도
        # T1[서포트] 총점 35가 C(버림)인데, 플라스크 옵션은 허리띠
        # 가이드 유효 옵션이라 아키타입 분류만 서포트일 뿐이다.
        # 코어 T2급 이상 + 인정 서포트 T1~T2 + 총점 B컷+5 이상이면
        # B 후보로 남긴다. 표본 180건 재채점 분포 불변(해당 2건은
        # 방어 기초 상한이 따로 걸려 C 유지)이라 후보 폭증이 없다.
        # F3(셰리 판정): '코어 T2급'은 점수 합산이 아니라 실제 코어
        # 티어 T2 이하가 있어야 한다. 약한 코어 여러 줄 합산(예: 생명력
        # T3+저항 T4=25점)만으로 예외가 열리면 문구와 조건이 어긋난다.
        has_core_t2 = any(
            c.get("role") == "core"
            and float(c.get("credited") or 0) > 0
            and int(c.get("pseudo_tier") or c.get("tier") or 99) <= 2
            for c in (sb.get("contributions") or [])
        )
        strong_support = any(
            c.get("role") == "support"
            and float(c.get("credited") or 0) > 0
            and int(c.get("pseudo_tier") or c.get("tier") or 99) <= 2
            for c in (sb.get("contributions") or [])
        )
        support_near_miss_b = (
            float(sb.get("total") or 0) >= b_cut + 5
            and (
                core_side_pts >= b_cut - 5
                or (core_side_pts >= b_cut - 8 and strong_support and has_core_t2)
            )
        )
        score_state["support_near_miss_b"] = bool(
            support_near_miss_b and core_side_pts < b_cut
        )
        if core_side_pts < b_cut and not support_near_miss_b and not score_state.get("allowlist_promoted") and score_state["base_grade"] in ("S", "A", "B"):
            score_state["caps"].append({"code": "support_no_breakthrough_b", "max_grade": "C", "label": "서포트 단독 B 돌파 금지 (코어 %s < %d)" % (_fmt_pts(core_side_pts), int(b_cut))})
        elif core_side_pts < a_cut and score_state["base_grade"] in ("S", "A"):
            score_state["caps"].append({"code": "support_no_breakthrough_a", "max_grade": "B", "label": "서포트 단독 A 돌파 금지 (코어 %s < %d)" % (_fmt_pts(core_side_pts), int(a_cut))})
        elif core_side_pts < s_cut and score_state["base_grade"] == "S":
            score_state["caps"].append({"code": "support_no_breakthrough_s", "max_grade": "A", "label": "서포트 단독 S 돌파 금지 (코어 %s < %d)" % (_fmt_pts(core_side_pts), int(s_cut))})
        # 저항 스택 보너스 S 게이트(#259·#262): 보너스로 S가 되려면 저항 외 코어가 충분해야 한다
        # (보너스 제외 코어가 A컷 이상 = 저항 상한 30을 뺀 저항 외 코어 >= s_min_non_resistance_core).
        # 저항만으로 S로 새는 것을 막는다 — 약한 코어 + 저항 스택 보너스는 최대 A.
        if stack_bonus > 0:
            non_res_core = float(stack_info.get("non_resistance_core") or 0.0)
            min_non_res = float(stack_info.get("s_min_non_resistance_core") or 0.0)
            if min_non_res > 0 and _round_half_up(non_res_core) < min_non_res:
                score_state["caps"].append({
                    "code": "resistance_stack_s_gate",
                    "grade": "A",
                    "max_grade": "A",
                    "label": "저항 스택 단독 S 진입 금지: 저항 외 코어 %s < %s (보너스 제외 코어 %s < A컷 %d) → 최대 A"
                    % (_fmt_pts(non_res_core), _fmt_pts(min_non_res), _fmt_pts(core_pts), int(a_cut)),
                })

        grade, applied_caps = apply_grade_caps(
            score_state["base_grade"], score_state["caps"]
        )
        base_gate = False
        if grade == "S" and rarity in ("rare", "magic"):
            if not _is_top_base(item, variant.get("top_bases") or []):
                grade = "A"
                base_gate = True
        # 단독 핵심 옵션 안전장치(2026-12-20 실측): standalone_s 표에 있는 초저확률
        # T1 옵션(허리띠 플라스크 초당 충전 등)은 아키타입에서 서포트로 분류돼
        # 서포트 인정 상한(코어×0.6)에 묻히면 총점이 C 구간까지 떨어진다.
        # 실측 샘플 솔 버클(100엑잘, 플라스크 초당 충전 T1)이 C 8점으로 나온 사례.
        # C는 버림 판정이라 거짓 음성 비용이 크므로, 단독 핵심 옵션이 있으면
        # 점수는 그대로 두고 등급 하한만 B(시세 검색 후보)로 올린다. S로 띄우지는
        # 않는다 — 나머지 옵션이 쓰레기인 매물을 비싼 쓰레기로 배우지 않기 위해서다.
        standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
        score_state["standalone_floor"] = None
        if standalone_hit and grade == "C" and not sb.get("paired_gate_block"):
            grade = "B"
            score_state["standalone_floor"] = {
                "family": standalone_hit["family"],
                "tier": standalone_mod["tier"],
                "max_tier": int(standalone_hit.get("tier", 1)),
                "note": standalone_hit.get("note"),
            }
        # 슬롯 가중치 거짓 음성 안전장치(감사 6차): 전역으로는 풀점수(30점=B)인
        # 코어 T1이 슬롯 우선순위 할인만으로 B컷 아래로 떨어지면 C(버림)가 된다.
        # 예: 반지 화염 피해% T1 25.5점, 집중구 시전 속도 T1 25.5점,
        # 방패 최대 저항 T1 28.5점, 장갑 생명력 T1 24점. 슬롯 차이는 복수 옵션
        # 합산에서 반영하되, 단독 T1 제작 베이스까지 버리지는 않도록 점수는
        # 그대로 두고 B(시세 검색 후보) 하한만 적용한다. 전역 가중치 자체가
        # 낮은 방어 flat·재생류는 기존 정책대로 하한 대상이 아니다.
        score_state["slot_weight_floor"] = None
        if grade == "C" and float(sb.get("total") or 0) < b_cut and not sb.get("paired_gate_block"):
            slot_t1 = [
                c for c in (sb.get("contributions") or [])
                if c.get("role") == "core"
                and int(c.get("tier") or 99) == 1
                and c.get("weight_source") == "slot"
                and float(c.get("weight") or 1.0) < 1.0
                and float(c.get("global_weight") or 0.0) >= 1.0
                and float(c.get("credited") or 0.0) > 0.0
            ]
            if slot_t1:
                hit = max(slot_t1, key=lambda c: float(c.get("credited") or 0.0))
                grade = "B"
                score_state["slot_weight_floor"] = {
                    "family": hit.get("family"),
                    "tier": 1,
                    "weight": hit.get("weight"),
                    "credited": hit.get("credited"),
                }
        # 거짓 음성 안전장치(감사): 미해석 옵션·가치 있는 고정 속성은 점수에
        # 들어가지 않는다. C는 버림 판정이라, 파서가 못 읽은 옵션(신규/모독 등)이나
        # 추가 투사체·스킬 슬롯·호신부 3슬롯 같은 베이스 고정 가치가 있으면
        # 점수는 그대로 두고 B(시세 검색 후보) 하한만 적용한다.
        score_state["unmatched_floor"] = None
        score_state["implicit_floor"] = None
        score_state["provisional_floor"] = None
        valuable_unmatched = _valuable_unknown_lines(out.get("unmatched_mods") or unmatched)
        if grade == "C" and rarity in ("rare", "magic") and valuable_unmatched:
            grade = "B"
            score_state["unmatched_floor"] = valuable_unmatched
        # 감사 35차: 짝 조건 게이트는 명시 옵션 조합의 가치를 막는
        # 규칙이라, 베이스 고정 속성 가치까지 막으면 안 된다(강한
        # 고정 속성은 최종 하한에서 이미 게이트를 우회한다). 예:
        # 물리 피해% T2 단독(짝 없음) 창에 스킬 부여 고정 속성이
        # 붙어도 C(버림)였다.
        if grade == "C" and rarity in ("rare", "magic"):
            # 감사 8차: 고정 속성 저항은 키워드(모든 원소/카오스)만으로 걸면
            # 단일 저항 +25%·쌍저항 +16%×2·모든 저항 +10%가 C로 묻힌다.
            # 고정 속성만의 저항 총합이 20% 이상이면 같은 하한을 적용한다.
            # 막기 확률 고정 속성(육척봉·부적 베이스)도 같은 취급이다.
            implicit_res_total = compute_total_resistances(
                {"implicit_lines": item.get("implicit_lines") or []},
                include_runes=False,
            )["total"]
            strong_implicit = _strong_implicit_lines(
                item.get("implicit_lines") or [])
            # 감사 33~35차: 생명력 상위 롤과 상위 베이스 고정 속성
            # 개념은 _valuable_common_implicit_lines에 모아 기존 명시
            # 총점 15점 조건 하한 대상으로 인정한다. 감사 39차에서
            # 같은 개념의 영문 표기도 같은 조건으로 맞췄다.
            valuable_implicit = _valuable_common_implicit_lines(
                item.get("implicit_lines") or [], implicit_res_total)
            # 감사 19차: 호신부 슬롯 3개(최대 롤)는 명시 옵션 총점과
            # 무관하게 제작 베이스 가치가 남으므로 15점 조건을 면제한다.
            # 감사 20차: 추가 저주·스킬 레벨·최대 저항 등 강한 고정
            # 속성도 같은 이유로 15점 조건을 면제한다.
            if valuable_implicit and (
                sb["total"] >= 15
                or strong_implicit
            ):
                grade = "B"
                score_state["implicit_floor"] = valuable_implicit
        if grade == "C" and rarity in ("rare", "magic") and not sb.get("paired_gate_block"):
            # 감사 8차(화살통 추가 화살): 확정 고득점 제외 정책은 유지하되
            # (점수 0·A/S 승격 없음), 가이드 필수 옵션인 추가 화살 T1이
            # 단독이라는 이유로 C(버림)가 되지는 않게 B 하한만 적용한다.
            # 초과 확률 T2는 다른 코어 점수(15점 이상)가 받쳐줄 때만 하한이다.
            provisional_hits = [
                c for c in (sb.get("contributions") or [])
                if c.get("slot_provisional")
                and (
                    int(c.get("tier", 99)) == 1
                    or (int(c.get("tier", 99)) == 2 and sb["total"] >= 15)
                )
            ]
            if provisional_hits:
                grade = "B"
                score_state["provisional_floor"] = [
                    {"family": c.get("family"), "tier": int(c.get("tier", 0))}
                    for c in provisional_hits
                ]
        tagtxt = (" (%s)" % sb["tag"]) if sb.get("tag") else ""
        reasons = [
            "점수제 총점 %d점%s — 코어 %s + 서포트 인정 %s (서포트 합 %s, 상한 코어×%s) · 컷 S%d/A%d/B%d"
            % (
                sb["total"],
                tagtxt,
                _fmt_pts(sb["core"]),
                _fmt_pts(sb["support_credit"]),
                _fmt_pts(sb["support_raw"]),
                _fmt_pts(cfg.get("support_core_ratio", 0.6)),
                int(cuts.get("S", 70)),
                int(cuts.get("A", 55)),
                int(cuts.get("B", 30)),
            )
        ]
        for substitution in score_state.get("required_substitutions") or []:
            reasons.append(
                "필수옵 선택 조합 대체: %s 없음 — %s 인정점 합계 %s로 대체해 필수옵 상한 미적용"
                % (
                    family_display_name(substitution.get("family")),
                    ", ".join(
                        "%s T%d +%s"
                        % (
                            family_display_name(x.get("family")),
                            int(x.get("tier") or 0),
                            _fmt_pts(x.get("credited")),
                        )
                        for x in substitution.get("substitutes") or []
                    ),
                    _fmt_pts(substitution.get("substitute_points")),
                )
            )
        if score_state.get("allowlist_promoted"):
            al = sb.get("single_core_allowlist") or {}
            reasons.append(
                "단일 코어 B 예외 적용: %s T%d (허용 T%d 이하) — 총점 %d점 < B컷 %d이지만 B(시세 검색 후보)로 승격"
                % (
                    family_display_name(al.get("family")),
                    int(al.get("tier", 0)),
                    int(al.get("max_tier", 0)),
                    sb["total"],
                    int(cuts.get("B", 30)),
                )
            )
        if score_state.get("standalone_floor"):
            sf = score_state["standalone_floor"]
            reasons.append(
                "단독 핵심 옵션 하한 적용: %s T%d — 총점 %d점이지만 C(버림) 금지, B(시세 검색 후보)로 올림"
                % (family_display_name(sf.get("family")), int(sf.get("tier", 0)), sb["total"])
            )
        if score_state.get("slot_weight_floor"):
            sf = score_state["slot_weight_floor"]
            reasons.append(
                "슬롯 가중치 하한 적용: %s T1 (가중치 ×%s) — 총점 %d점이지만 슬롯 할인만으로 C(버림) 금지, B(시세 검색 후보)로 올림"
                % (family_display_name(sf.get("family")), "%g" % float(sf.get("weight") or 1.0), sb["total"])
            )
        if score_state.get("support_near_miss_b"):
            reasons.append(
                "서포트 근접 예외: 코어 %s(B컷 %d 근접·T2급 이상)+총점 %d점(B컷+5 이상) — 서포트 단독 돌파 금지로 C(버림) 처리하지 않고 B(시세 검색 후보) 유지"
                % (_fmt_pts(sb["core"]), int(cuts.get("B", 30)), sb["total"])
            )
        if score_state.get("unmatched_floor"):
            reasons.append(
                "미해석 옵션 하한 적용: %s — 점수에 안 들어간 옵션이 있어 C(버림) 금지, B(시세 검색 후보)로 올림"
                % " | ".join(score_state["unmatched_floor"])
            )
        if score_state.get("implicit_floor"):
            reasons.append(
                "고정 속성 하한 적용: %s — 베이스 고정 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
                % " | ".join(score_state["implicit_floor"])
            )
        if score_state.get("provisional_floor"):
            reasons.append(
                "미확정 옵션 하한 적용: %s — 확정 고득점에서는 제외하되 C(버림) 금지, B(시세 검색 후보)로 올림"
                % ", ".join(
                    "%s T%d" % (family_display_name(x["family"]), x["tier"])
                    for x in score_state["provisional_floor"]
                )
            )
        if sb.get("paired_gate_block"):
            gb = sb["paired_gate_block"]
            pairs_txt = ", ".join(family_display_name(p) for p in (gb.get("pairs") or [])) or "없음"
            reasons.append(
                "짝 조건 미충족: %s T%d — 짝(%s) + 합산 %d점(기준 %d점 이상) → 점수 판정 C (하한 적용 시 B 유지, paired_core_gates: %s)"
                % (
                    family_display_name(gb.get("family")),
                    int(gb.get("tier", 0)),
                    pairs_txt,
                    int(gb.get("total", 0)),
                    int(gb.get("min_score", 30)),
                    ", ".join(family_display_name(p) for p in (gb.get("requires_any") or [])),
                )
            )
        rc = sb.get("resistance_cap") or {}
        if rc.get("applied"):
            reasons.append(
                "원소 저항 상한 적용: 원소 저항 합산 %s → %s (상한 %s, 카오스 제외) — %s"
                % (
                    _fmt_pts(rc.get("raw")),
                    _fmt_pts(rc.get("total")),
                    _fmt_pts(rc.get("cap")),
                    ", ".join(
                        "%s T%d %s→%s"
                        % (family_display_name(x["family"]), x["tier"], _fmt_pts(x["raw"]), _fmt_pts(x["points_after"]))
                        for x in rc.get("capped", [])
                    ),
                )
            )
        dd = sb.get("defence_decay") or {}
        if dd.get("applied"):
            top_dd = dd.get("top") or {}
            reasons.append(
                "방어군 감쇠 적용: 최고 %s T%d +%s 유지 · 나머지 ×%s — %s"
                % (
                    family_display_name(top_dd.get("family")),
                    int(top_dd.get("tier", 0)),
                    _fmt_pts(top_dd.get("points", 0)),
                    _fmt_pts(dd.get("factor", 0.5)),
                    ", ".join(
                        "%s T%d %s→%s (×%s)"
                        % (
                            family_display_name(x["family"]),
                            x["tier"],
                            _fmt_pts(x["raw"]),
                            _fmt_pts(x["points_after"]),
                            _fmt_pts(x["factor"]),
                        )
                        for x in dd.get("rows", [])
                        if abs(float(x.get("factor", 1.0)) - 1.0) > 1e-9
                    ),
                )
            )
        dc = sb.get("defence_cap") or {}
        if dc.get("applied"):
            reasons.append(
                "방어군 상한 적용: 감쇠 후 합산 %s → %s (상한 %s) — %s"
                % (
                    _fmt_pts(dc.get("raw")),
                    _fmt_pts(dc.get("total")),
                    _fmt_pts(dc.get("cap")),
                    ", ".join(
                        "%s T%d %s→%s"
                        % (family_display_name(x["family"]), x["tier"], _fmt_pts(x["raw"]), _fmt_pts(x["points_after"]))
                        for x in dc.get("capped", [])
                    ),
                )
            )
        rsb = sb.get("resistance_stack_bonus") or {}
        if rsb.get("applied"):
            th = rsb.get("threshold") or {}
            el_ko = {"fire": "화염", "cold": "냉기", "lightning": "번개", "chaos": "카오스"}
            reasons.append(
                "저항 스택 보너스 +%d 적용 (%d단계): 룬 제외·고정 속성·인챈트 포함 원소 저항합 %s%% / 단일 최대 %s %s%% — 기준 원소합 %s%% 또는 단일 %s%%"
                % (
                    int(rsb.get("bonus", 0)),
                    int(rsb.get("tier", 0)),
                    _fmt_pts(rsb.get("total", 0)),
                    el_ko.get(rsb.get("max_element"), "?"),
                    _fmt_pts(rsb.get("max_single", 0)),
                    _fmt_pts(th.get("min_total", 0)),
                    _fmt_pts(th.get("min_single", 0)),
                )
            )
        if score_state.get("explicit") and len(score_state.get("archetypes") or []) > 1:
            reasons.append(
                "아키타입 %d개 중 최고 1개 채택: %s (%s)"
                % (
                    len(score_state["archetypes"]),
                    sb.get("tag") or sb.get("archetype"),
                    ", ".join(
                        "%s %d점" % ((a.get("tag") or a.get("name")), a["total"]) for a in score_state["archetypes"]
                    ),
                )
            )
            _profile = score_state.get("evaluation_profile") or {}
            if _profile:
                reasons.append(
                    "평가 프로필 최고점 채택: %s %d점 (%s) — 군별 점수 합산 안 함"
                    % (
                        _profile.get("group"),
                        _profile.get("total", 0),
                        ", ".join(
                            "%s %d점" % (a["group"], a["total"])
                            for a in _profile.get("alternatives") or []
                        ),
                    )
                )
        for c in sb["contributions"]:
            if c["role"] in ("core", "support") and (c["points"] > 0 or c["credited"] > 0):
                capnote = ""
                if c.get("weight") not in (None, 1, 1.0):
                    capnote += " (가치 가중치 ×%s)" % ("%g" % float(c.get("weight")))
                if c.get("defence_decay_factor") not in (None, 1, 1.0):
                    capnote += " (방어군 감쇠 ×%s: 원래 %s)" % (
                        _fmt_pts(c.get("defence_decay_factor")),
                        _fmt_pts(c.get("raw_points", 0)),
                    )
                if c.get("capped_by") == "resistance_cap":
                    capnote += " (원소 저항 상한 적용: 원래 %s)" % _fmt_pts(c.get("uncapped_points", 0))
                elif c.get("capped_by") == "defence_cap":
                    capnote += " (방어군 상한 적용: 감쇠 후 %s)" % _fmt_pts(c.get("uncapped_points", 0))
                if c.get("roll_percentile") is not None:
                    capnote += " (굴림 %d%%)" % _round_half_up(float(c["roll_percentile"]) * 100)
                if c["role"] == "support" and abs(c["credited"] - c["points"]) > 1e-9:
                    reasons.append(
                        "%s T%d [서포트] +%s → 인정 +%s%s"
                        % (family_display_name(c["family"]), c["tier"], _fmt_pts(c["points"]), _fmt_pts(c["credited"]), capnote)
                    )
                else:
                    reasons.append(
                        "%s T%d [%s] +%s%s"
                        % (
                            family_display_name(c["family"]),
                            c["tier"],
                            ROLE_KO.get(c["role"], c["role"]),
                            _fmt_pts(c["credited"]),
                            capnote,
                        )
                    )
        for cap in applied_caps:
            reasons.append("상한 적용: " + cap["label"])
        score_state["applied_caps"] = [c.get("code") for c in applied_caps]
        if ilvl_below and not any(c.get("code") == "ilvl_cut" for c in applied_caps):
            reasons.append("ilvl %s < 핵심 T2 컷 iLvl %s (상한 B — 원래 등급 유지)" % (ilvl, cut_t2))
        if base_gate:
            reasons.append("상위 엔드게임 베이스가 아니어서 S→A로 조정")
        for m in matches:
            if m.get("uncertain"):
                alts = ", ".join("%s T%d" % (family_display_name(a["family"]), a["tier"]) for a in (m.get("alternatives") or []))
                reasons.append(
                    "티어 겹침 불확정 — 보수적 T%d 채택%s"
                    % (m["tier"], (" (다른 후보: %s)" % alts) if alts else "")
                )
        actions = _score_actions(grade, rarity)
        if rarity == "magic" and len(by_family) <= 1 and grade in ("A", "B"):
            actions = ["확장(Augment) 후 재평가"]
            if essence:
                reasons.append("에센스 후보: %s (%s)" % ((essence.get("name_kr") or essence.get("family")), (essence.get("note") or "")))
    else:
        # 기존 등급 규칙(점수제 룰이 꺼진 동안의 호환 경로) — 새 상한은 내리기만 적용한다.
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

        if score_state is not None and not blocked:
            grade, applied_caps = apply_grade_caps(grade, score_state["caps"])
            for cap in applied_caps:
                reasons.append("상한 적용: " + cap["label"])
            for substitution in score_state.get("required_substitutions") or []:
                reasons.append(
                    "필수옵 선택 조합 대체: %s 없음 — 선택 옵션 인정점 합계 %s로 대체"
                    % (
                        family_display_name(substitution.get("family")),
                        _fmt_pts(substitution.get("substitute_points")),
                    )
                )
            score_state["applied_caps"] = [c.get("code") for c in applied_caps]

        if ilvl_below and not blocked:
            reasons.append("ilvl %s < 핵심 T2 컷 iLvl %s" % (ilvl, cut_t2))

        # 겹침 보수 판정 표시: 낙관 티어 대신 낮은 쪽(큰 번호)을 채택했음을 이유에 남긴다.
        for m in matches:
            if m.get("uncertain"):
                alts = ", ".join("%s T%d" % (family_display_name(a["family"]), a["tier"]) for a in (m.get("alternatives") or []))
                reasons.append(
                    "티어 겹침 불확정 — 보수적 T%d 채택%s"
                    % (m["tier"], (" (다른 후보: %s)" % alts) if alts else "")
                )

    if score_state is not None:
        # C(패스)는 시세 검색 힌트를 띄우지 않되, 희귀도 T1~T2만은 감사 예외로 단독 표시한다
        # (희귀도 때문에 C로 묻힌 거짓 음성 표본 수집용, 등급·점수 영향 없음).
        if grade in ("S", "A", "B"):
            key_opts = key_options(score_state["best"]["contributions"], resistance_totals=out.get("total_resistances"))
        elif grade == "C":
            key_opts = key_options(score_state["best"]["contributions"], resistance_totals=out.get("total_resistances"), rarity_only=True)
        else:
            key_opts = []
        out["score"] = _public_score_state(
            score_state, resistance_totals=out.get("total_resistances"), key_opts=key_opts
        )
        out["total_score"] = score_state["best"]["total"]
        out["archetype_tag"] = score_state["best"].get("tag")
        out["evaluation_profile"] = score_state.get("evaluation_profile")
        out["score_contributions"] = score_state["best"]["contributions"]
        out["key_options"] = key_opts
        out["key_summary"] = format_key_options(key_opts)

    total_res = out.get("total_resistances") or {}
    if total_res.get("total"):
        stack_res = out.get("resistance_stack_totals") or {}
        stack_max_val = 0
        stack_max_key = "fire"
        for k in ("fire", "cold", "lightning"):
            if float(stack_res.get(k) or 0.0) > stack_max_val:
                stack_max_val = float(stack_res.get(k) or 0.0)
                stack_max_key = k
        el_ko = {"fire": "화염", "cold": "냉기", "lightning": "번개", "chaos": "카오스"}
        reasons.append(
            "총 저항합 %s%% (화염 %s / 냉기 %s / 번개 %s / 카오스 %s; 고정 속성·인챈트·룬 포함) · 스택 기준 원소합(룬 제외·고정 속성·인챈트 포함·카오스 제외) %s%% (단일 최대 %s %s%%)"
            % (
                _fmt_pts(total_res.get("total")),
                _fmt_pts(total_res.get("fire")),
                _fmt_pts(total_res.get("cold")),
                _fmt_pts(total_res.get("lightning")),
                _fmt_pts(total_res.get("chaos")),
                _fmt_pts(stack_res.get("elemental_total") or 0),
                el_ko.get(stack_max_key),
                _fmt_pts(stack_max_val),
            )
        )

    # --- 슬롯 게이트 기록 (제외된 옵션 · 미확정 고득점 제외 옵션) ---
    for ex in (out.get("slot_affix_gate") or {}).get("excluded") or []:
        reasons.append("슬롯 게이트 제외: %s — %s" % (ex.get("line"), ex.get("label")))
    for m in matches:
        if m.get("slot_provisional"):
            reasons.append(
                "미확정 고득점 제외: %s T%d — 옵션은 인식되나 표본 대조 전 확정 고득점·단독 승격에서 제외"
                % (family_display_name(m.get("family")), int(m.get("tier", 0)))
            )

    # --- 제작 베이스 별도 표시 (등급·점수 불변, 배지·이유·행동에만 추가) ---
    craft_base = detect_craft_base(
        rarity,
        item,
        matches,
        unmatched,
        contributions=(score_state["best"].get("contributions") if score_state else None),
        core_families=core,
        ilvl_cut=out.get("ilvl_cut"),
    )
    out["craft_base"] = craft_base
    if craft_base and not blocked:
        _ilvl_note = ""
        if craft_base.get("ilvl_ok") is False:
            _ilvl_note = " · ilvl %s<%s 컷 미달이라 빈 칸 상위 티어 제작 불가, 보관 우선순위 낮음" % (
                craft_base.get("item_level"), craft_base.get("ilvl_cut"),
            )
        elif craft_base.get("ilvl_ok") is True:
            _ilvl_note = " · ilvl %s≥%s 컷 충족" % (
                craft_base.get("item_level"), craft_base.get("ilvl_cut"),
            )
        reasons.append(
            "제작 베이스: 핵심 유효 옵션 %d개(%s)뿐이고 빈 칸 %d개 — 등급과 별개로 제작 베이스 가치%s"
            % (
                craft_base["core_count"],
                ", ".join(
                    "%s T%d" % (family_display_name(c["family"]), c["tier"])
                    for c in craft_base["core_options"]
                ),
                craft_base["empty_slots"],
                _ilvl_note,
            )
        )
        if grade == "C" and craft_base.get("ilvl_ok") is False:
            actions = ["제작 베이스 후보이나 ilvl 컷 미달 — 시세 확인 후 패스(버림/상점행) 판단"]
        elif grade == "C":
            actions = ["제작 베이스로 보관 — 빈 칸 제작/시세 확인 (등급 C와 별개)"]
        elif craft_base.get("ilvl_ok") is not False and not any("제작" in a for a in actions):
            actions = actions + ["제작 베이스로 보관 — 빈 칸 제작 판단"]

    # 거짓 음성 최종 하한(감사): 추가 투사체/추가 화살 핵심 옵션이나 가치 있는
    # 미해석 옵션이 있으면 C(버림)로 내리지 않는다. 감사 16차: blocked
    # (제작 잠김)여도 판매 가치는 남으므로 하한을 빼지 않는다.
    if grade == "C":
        fams = {m.get("family") for m in matches}
        if canonical == "Bows" and fams & {"AdditionalArrows"}:
            grade = "B"
            reasons.append("거짓 음성 하한: 추가 투사체/가치 미해석 옵션 — 최대 C 금지, B 하한")
            actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    # 판정 불가 분리: 미등록/가치 미해석·티어 불확정은 C로 버리지 않고 별도 표시
    indeterminate = []
    if _valuable_unknown_lines(out.get("unmatched_mods") or unmatched):
        indeterminate.append("미등록·미해석 옵션")
    _contrib_fams = {c.get("family") for c in ((score_state or {}).get("best", {}).get("contributions") or []) if c.get("role") in ("core", "support") and float(c.get("credited") or 0) > 0}
    if any(m.get("uncertain") and m.get("family") in _contrib_fams for m in matches):
        indeterminate.append("티어 불확정")
    out["indeterminate"] = bool(indeterminate)
    out["indeterminate_reasons"] = indeterminate
    if indeterminate and grade == "C":
        grade = "B"
        reasons.append("판정 불가(%s) — C(버림) 금지, B(시세 검색 후보)로 올림" % ", ".join(indeterminate))
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    # 감사 14차(거짓 음성): 인챈트는 저항 스택·표시 외 점수에 안 들어가므로
    # 명시 옵션이 약하면 가격 결정 인챈트가 있어도 C(버림)가 됐다. 타락으로
    # 붙은 인챈트가 대표 사례라 blocked(제작 잠김)여도 하한을 적용한다
    # (행동 안내는 아래 blocked 분기가 판매 가치 확인으로 덮는다).
    valuable_enchant = _valuable_enchant_lines(item.get("enchant_lines") or [])
    out["enchant_floor"] = valuable_enchant if grade == "C" and valuable_enchant else None
    if out["enchant_floor"]:
        grade = "B"
        reasons.append(
            "인챈트 하한 적용: %s — 인챈트 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(valuable_enchant)
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["enchant_floor"] = out["enchant_floor"]
    # 감사 15차(거짓 음성): 영혼 핵(결속) 룬과 2홈 이상은 점수에 안 들어가는
    # 분리 불가 가치다. 룬은 교체 시 파괴되고 홈 추가는 장인 오브 비용이
    # 들어, 명시 옵션이 약하다는 이유로 C(버림)로 내리면 그 가치가 묻힌다.
    # 일반 룬·1홈은 흔해서 후보 폭증 방지 위해 제외한다(_valuable_rune_lines).
    # 타락으로 홈이 늘어난 경우도 대표 사례라 blocked여도 하한을 적용한다
    # (행동 안내는 아래 blocked 분기가 판매 가치 확인으로 덮는다).
    valuable_rune = _valuable_rune_lines(item.get("rune_lines") or [])
    out["rune_floor"] = valuable_rune if grade == "C" and valuable_rune else None
    if out["rune_floor"]:
        grade = "B"
        reasons.append(
            "룬 하한 적용: %s — 영혼 핵 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(valuable_rune)
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    # 감사 28차: 원래 홈이 없는 슬롯(반지·목걸이·허리띠·화살통)은
    # 홈 1개부터 하한 대상이다(_socket_floor_value 참조).
    sockets = _socket_floor_value(item, canonical)
    out["socket_floor"] = sockets if grade == "C" else None
    if out["socket_floor"]:
        grade = "B"
        reasons.append(
            "홈 하한 적용: 홈 %d개 — 홈 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % sockets
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["rune_floor"] = out["rune_floor"]
        out["score"]["socket_floor"] = out["socket_floor"]
    # 감사 17차(거짓 음성): 퀄리티 20 초과는 일반 화폐로 만들 수 없는
    # 분리 불가 가치다(최대 퀄리티 인챈트·축성 등). 명시 옵션이 약해도
    # 베이스 자체 가치가 있어 C(버림)로 내리지 않는다. 퀄리티 20 이하는
    # 흔해서 하한을 걸지 않는다(후보 폭증 방지).
    # 감사 28차: 촉매 퀄리티 20%(종류 표기 있음)도 하한 대상이다
    # (_quality_floor_value 참조). 일반 퀄리티 20%는 기존대로 제외.
    quality = _quality_floor_value(item)
    out["quality_floor"] = quality if grade == "C" else None
    if out["quality_floor"]:
        grade = "B"
        reasons.append(
            "퀄리티 하한 적용: 퀄리티 +%s%% — %s 퀄리티 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % (_fmt_pts(quality),
               "촉매" if item.get("quality_type") and quality <= 20 else "20 초과")
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["quality_floor"] = out["quality_floor"]
    # 감사 19차(거짓 음성): 호신부 슬롯 3개(최대 롤) 고정 속성은 일반
    # 등급 허리띠에는 고정 속성 하한 경로가 없어 C(버림)가 됐다. 매직·
    # 희귀는 위 점수 경로 하한이 처리하므로, 여기서는 일반 등급만 같은
    # 하한을 적용한다(제작 잠김 상태에서도 판매 가치는 남는다).
    # 감사 20차: 추가 저주·스킬 레벨·최대 저항 등 강한 고정 속성도
    # 일반 등급에서 같은 하한을 적용한다.
    # 감사 21차: 점수 경로 하한은 짝 조건(paired_gate_block)에 막히거나
    # 점수제가 꺼진 규칙 파일에서는 걸리지 않아, 강한 고정 속성이 있어도
    # 매직·희귀가 C로 남았다. 인챈트·룬 하한과 같은 최종 하한으로
    # 통일한다(점수 경로에서 이미 B가 됐으면 grade != C라 중복 없음).
    if grade == "C":
        strong_implicit = _strong_implicit_lines(
            item.get("implicit_lines") or [])
        if strong_implicit:
            grade = "B"
            out["implicit_floor"] = strong_implicit
            reasons.append(
                "고정 속성 하한 적용: %s — 베이스 고정 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
                % " | ".join(strong_implicit)
            )
            actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if score_state and score_state.get("implicit_floor"):
        out["implicit_floor"] = score_state["implicit_floor"]
    # 감사 29차(거짓 음성): 분열 코어/서포트 T1~T2는 나머지 옵션을
    # 다시 굴려도 남는 제작 베이스 가치인데, 현재 조합 점수만 보면
    # 나머지 옵션이 약할 때 C(버림)였다(활 물리% T2 분열 22점 등).
    # 짝 조건 게이트·기초 부족 상한에 막힌 경우도 최종 하한으로
    # 통일한다. 타락+분열처럼 제작이 잠긴 경우도 판매 가치는
    # 남으므로 하한을 적용한다(행동 안내는 아래 blocked 분기 유지).
    if score_state is not None:
        _fractured_contribs = score_state["best"].get("contributions") or []
    else:
        _fractured_contribs = [
            {
                **m,
                "role": (
                    "core" if m.get("family") in core
                    else "support" if m.get("family") in support
                    else "other" if m.get("family") not in dead
                    else "dead"
                ),
                "points": 1.0,
            }
            for m in matches
        ]
    fractured_floor = _fractured_floor_lines(item, _fractured_contribs)
    out["fractured_floor"] = fractured_floor if grade == "C" and fractured_floor else None
    if out["fractured_floor"]:
        grade = "B"
        reasons.append(
            "분열 하한 적용: %s — 분열 고정 옵션의 제작 베이스 가치가 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % " | ".join(fractured_floor)
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["fractured_floor"] = out["fractured_floor"]
    # 감사 40차(거짓 음성): 물리 무기 총 DPS 400 이상은 명시 옵션
    # 총점이 약해도 거래소 DPS 구간 가치가 있어 C(버림)로 내리지
    # 않는다(_weapon_dps_floor_value 참조). 타락 등 제작 잠김
    # 상태에서도 판매 가치는 남으므로 하한을 적용한다(행동 안내는
    # 아래 blocked 분기 유지).
    dps_floor = _weapon_dps_floor_value(
        out.get("weapon_dps"), cls.get("category"))
    out["weapon_dps_floor"] = dps_floor if grade == "C" else None
    if out["weapon_dps_floor"]:
        grade = "B"
        reasons.append(
            "무기 DPS 하한 적용: 총 DPS %s — DPS 구간 가치가 옵션 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % _fmt_pts(dps_floor)
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["weapon_dps_floor"] = out["weapon_dps_floor"]
    # 감사 45차(거짓 음성): 방어 헤더 수치가 상위 베이스의 2.5배
    # 이상이면 방어 구간 가치가 옵션 점수에 없어 C(버림)로 내리지
    # 않는다(_defence_floor_value 참조). 타락 등 제작 잠김 상태에서도
    # 판매 가치는 남으므로 하한을 적용한다.
    # F4(셰리 판정): 방어 하한이 sparse C 상한(armour_foundation_sparse)을
    # 덮는 것은 설계다. 기초 부족이어도 헤더 방어 구간 자체가 가격
    # 축이면 버림(C)으로 내리지 않는다. 비율은 스탯별 최대 기준이다.
    defence_floor = _defence_floor_value(
        defence_base_ratio_max(out.get("defence_header"), variant.get("top_bases") or []),
        canonical, armour_classes)
    out["defence_floor"] = defence_floor if grade == "C" else None
    if out["defence_floor"]:
        grade = "B"
        reasons.append(
            "방어 수치 하한 적용: 헤더 방어 수치가 상위 베이스의 %s배 — 방어 구간 가치가 옵션 점수에 없어 C(버림) 금지, B(시세 검색 후보)로 올림"
            % _fmt_pts(defence_floor)
        )
        actions = ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"]
    if isinstance(out.get("score"), dict):
        out["score"]["defence_floor"] = out["defence_floor"]
    # 최종 하한으로 C→B가 된 경우 핵심 옵션을 최종 등급 기준으로 다시 뽑는다.
    # (C일 때는 희귀도 감사 예외만 표시하므로 그대로 두면 B인데 핵심이 비거나
    # 희귀도만 남아 오버레이·판정 사유가 실제 판정과 어긋난다.)
    if score_state is not None:
        if grade in ("S", "A", "B"):
            key_opts = key_options(
                score_state["best"]["contributions"],
                resistance_totals=out.get("total_resistances"),
            )
        elif grade == "C":
            key_opts = key_options(
                score_state["best"]["contributions"],
                resistance_totals=out.get("total_resistances"),
                rarity_only=True,
            )
        else:
            key_opts = []
        out["key_options"] = key_opts
        out["key_summary"] = format_key_options(key_opts)
        if isinstance(out.get("score"), dict):
            out["score"]["key_options"] = key_opts
            out["score"]["key_summary"] = out["key_summary"]
    if (out.get("craft_base") and not blocked
            and out["craft_base"].get("ilvl_ok") is not False
            and not any("제작 베이스" in a for a in actions)):
        actions = actions + ["제작 베이스로 보관 — 빈 칸 제작/시세 확인 (등급과 별개)"]
    # 판정 사유 한 줄
    _core_txt = out.get("key_summary") or "핵심 없음"
    _why = []
    if indeterminate: _why.append("판정 불가: " + ", ".join(indeterminate))
    if score_state and score_state.get("required_substitutions"):
        _why.append("필수옵 선택 조합 대체")
    if score_state and score_state.get("standalone_floor"): _why.append("단독 핵심 하한")
    if out.get("enchant_floor"): _why.append("인챈트 하한")
    if out.get("rune_floor"): _why.append("룬 하한")
    if out.get("socket_floor"): _why.append("홈 하한")
    if out.get("quality_floor"): _why.append("퀄리티 하한")
    if out.get("implicit_floor"): _why.append("고정 속성 하한")
    if out.get("fractured_floor"): _why.append("분열 하한")
    if out.get("weapon_dps_floor"): _why.append("무기 DPS 하한")
    if out.get("defence_floor"): _why.append("방어 수치 하한")
    _profile = out.get("evaluation_profile") or {}
    if _profile.get("group") and _profile.get("group") != "기본":
        _why.append("평가 프로필 %s 최고점" % _profile["group"])
    if out.get("craft_base"):
        _why.append(
            "제작 베이스 후보(ilvl 컷 미달)"
            if out["craft_base"].get("ilvl_ok") is False else "제작 베이스"
        )
    _total_txt = ("총점 %s점" % out["total_score"]
                  if out.get("total_score") is not None else "일반 베이스")
    out["verdict_reason"] = "%s등급 · %s · %s%s" % (
        grade, _total_txt, _core_txt,
        (" · " + " / ".join(_why)) if _why else "")
    # --- 타락/분열 배지 분리 (X 등급 덮어쓰기 없음 — 등급은 아이템 자체 가치 유지) ---
    out["grade"] = grade
    _grading = rules.data.get("grading") if isinstance(rules.data, dict) else None
    _grades = _grading.get("grades") if isinstance(_grading, dict) else None
    _grade_meta = _grades.get(grade) if isinstance(_grades, dict) else None
    _fallback_label = _grade_meta.get("label", grade) if isinstance(_grade_meta, dict) else grade
    base_label = GRADE_LABELS_UI.get(grade, _fallback_label)
    out["craft_badges"] = craft_badges
    out["grade_label"] = ("%s · %s" % (base_label, " / ".join(craft_badges))) if craft_badges else base_label
    if blocked:
        out["blocked"] = True
        out["block_reason"] = block_reason
        out["reasons"] = [block_reason] + reasons
        lock_name = "타락" if item.get("corrupted") else ("축성" if item.get("sanctified") else "복제")
        out["actions"] = ["%s(제작 불가) — 판매/경매장 가치만 확인 (제왕·에센스·엑잘 추천 안 함)" % lock_name]
        return out

    out["reasons"] = reasons
    out["actions"] = actions
    out["essence"] = essence
    return out


def _is_top_base(item, top_bases):
    if not isinstance(top_bases, list) or not top_bases:
        return False
    texts = [
        normalize_text_ws(item.get("name") or ""),
        normalize_text_ws(item.get("base") or ""),
    ]
    texts += [
        normalize_text_ws(x)
        for x in (item.get("header_lines") or [])
        if isinstance(x, str)
    ]
    joined = " | ".join(texts).lower()
    for b in top_bases:
        if not isinstance(b, dict):
            continue
        slug = b.get("slug")
        for cand in (
            b.get("name_kr"),
            b.get("name_en"),
            slug.replace("_", " ") if isinstance(slug, str) else None,
        ):
            if isinstance(cand, str) and cand and normalize_text_ws(cand).lower() in joined:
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
            reasons.append("매직 1줄 코어 T1: %s (iLvl %s · %s)" % (family_display_name(m["family"]), m["ilvl"], m["tier_text_kr"]))
            essence = _find_essence_offer(cls, by_family)
            if essence:
                actions.append("확장(Augment) → 결과 보고 제왕/에센스")
                reasons.append("에센스 후보: %s (%s)" % ((essence.get("name_kr") or essence.get("family")), (essence.get("note") or "")))
            else:
                actions.append("확장(Augment) → 결과 보고 제왕/엑잘")
            return "A", reasons, actions, essence
        if m and m["tier"] == 2:
            reasons.append("매직 1줄 코어 T2: %s (iLvl %s · %s)" % (family_display_name(m["family"]), m["ilvl"], m["tier_text_kr"]))
            return "B", reasons, ["확장(Augment) 후 재평가"], None
        if core_mods:
            reasons.append("매직 1줄 코어 저티어(T%d): %s" % (core_mods[0]["tier"], core_mods[0]["tier_text_kr"]))
        else:
            reasons.append("매직 1줄이 코어 옵션이 아님")
        return "C", reasons, ["패스 — 버림/상점행"], None

    # 2줄 이상(매직은 보통 2줄): 코어 조합 → 단독 S → 코어 T1+보조 순
    combos = cls.get("combos") or []
    for combo in combos:
        got = _combo_ok(combo, by_family, 2)
        if got and any(g["tier"] == 1 for g in got):
            reasons.append("매직 2줄 코어 조합 성립: %s (%s)" % ((combo.get("name") or "조합"), ", ".join("%s T%d" % (family_display_name(g["family"]), g["tier"]) for g in got)))
            return "S", reasons, ["제왕(매직→희귀) 또는 에센스"], None
    # T2+T2 조합은 A(셰리 합의: T2+T2는 A)
    for combo in combos:
        got = _combo_ok(combo, by_family, 2)
        if got:
            reasons.append("매직 2줄 코어 조합 T2+T2: %s (%s)" % ((combo.get("name") or "조합"), ", ".join("%s T%d" % (family_display_name(g["family"]), g["tier"]) for g in got)))
            return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None

    standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
    if standalone_hit:
        reasons.append("단독 S급 옵션 적중: %s T%d" % (family_display_name(standalone_hit["family"]), standalone_mod["tier"]))
        return "S", reasons, ["시세 검색 후보 — 시세 확인 후 판매 / 제왕(매직→희귀) 판단"], None

    if core_mods and core_mods[0]["tier"] == 1:
        m = core_mods[0]
        reasons.append("매직 2줄: 코어 T1 + 추가 옵션 — %s (iLvl %s · %s)" % (family_display_name(m["family"]), m["ilvl"], m["tier_text_kr"]))
        live_others = [x for x in matches if x["family"] != m["family"] and (x["family"] in core or x["family"] in support)]
        dead_only = [x for x in matches if x["family"] != m["family"] and x["family"] in dead]
        if live_others and not dead_only:
            essence = _find_essence_offer(cls, by_family)
            if essence:
                reasons.append("에센스 후보: %s (%s)" % ((essence.get("name_kr") or essence.get("family")), (essence.get("note") or "")))
                return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], essence
            return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None
        if dead_only:
            reasons.append("2줄 중 나머지가 죽은 옵션(또는 저가치)")
            return "B", reasons, ["애매·보류 — 제왕 후 재평가, 시세 확인 후 판단"], None
        return "A", reasons, ["에센스(매직→희귀) 또는 제왕"], None

    if core_mods:
        reasons.append("매직 2줄: 코어는 있으나 상위 티어 아님 (최고 T%d)" % core_mods[0]["tier"])
        return "B", reasons, ["애매·보류 — 시세 확인 후 패스(버림/상점행) 판단"], None
    reasons.append("매직 2줄 모두 코어 옵션 아님")
    return "C", reasons, ["패스 — 버림/상점행"], None


def _grade_rare(cls, matches, by_family, core, support, dead, ilvl_below, cut, item, variant):
    reasons = []
    actions = []
    if not matches:
        return "C", ["희귀 옵션을 해석하지 못함(코어 없음)"], ["패스 — 버림/상점행"]

    core_mods = sorted([m for m in matches if m["family"] in core], key=lambda m: (m["tier"], m["family"]))
    combos = cls.get("combos") or []

    # S: 코어 조합 T1+T1 또는 T1+T2 (게이트: ilvl >= core_t2)
    if not ilvl_below:
        for combo in combos:
            got = _combo_ok(combo, by_family, 2)
            if got and any(g["tier"] == 1 for g in got):
                reasons.append("코어 조합 성립: %s (%s)" % ((combo.get("name") or "조합"), " + ".join("%s T%d" % (family_display_name(g["family"]), g["tier"]) for g in got)))
                actions.append("시세 검색 후보 — 시세 확인 후 판매 / 엑잘(빈 접두·접미) 제작 판단")
                return "S", reasons, actions
        # A: 코어 조합 T2+T2
        for combo in combos:
            got = _combo_ok(combo, by_family, 2)
            if got:
                reasons.append("코어 조합 T2+T2: %s (%s)" % ((combo.get("name") or "조합"), " + ".join("%s T%d" % (family_display_name(g["family"]), g["tier"]) for g in got)))
                reasons.append("T1이 하나도 없어 S 대신 A")
                actions.append("시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인")
                return "A", reasons, actions

        # 단독 S급(조합이 아니어도) — 게이트 통과 시
        standalone_hit, standalone_mod = _standalone_hit(cls.get("standalone_s"), by_family)
        if standalone_hit:
            reasons.append("단독 S급 옵션 적중: %s T%d (iLvl %s · %s)" % (family_display_name(standalone_hit["family"]), standalone_mod["tier"], standalone_mod["ilvl"], standalone_mod["tier_text_kr"]))
            actions.append("시세 검색 후보 — 시세 확인 후 판매 / 엑잘(빈 접두·접미) 제작 판단")
            return "S", reasons, actions

    # A: 코어 T1 1개 + 죽은 옵션 아닌 다른 옵션
    t1_cores = [m for m in core_mods if m["tier"] == 1]
    if t1_cores and not ilvl_below:
        m = t1_cores[0]
        others = [x for x in matches if x["family"] != m["family"]]
        live_others = [x for x in others if (x["family"] in core or x["family"] in support)]
        dead_others = [x for x in others if x["family"] in dead]
        reasons.append("코어 T1: %s (iLvl %s · %s)" % (family_display_name(m["family"]), m["ilvl"], m["tier_text_kr"]))
        if live_others and not dead_others:
            reasons.append("보조 옵션 살아있음: " + ", ".join("%s T%d" % (family_display_name(x["family"]), x["tier"]) for x in live_others[:3]))
            actions.append("시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인")
            return "A", reasons, actions
        if dead_others and not live_others:
            reasons.append("나머지가 죽은 옵션뿐 — 제왕/엑잘 추천 보류")
            actions.append("애매·보류 — 시세 확인 후 패스(버림/상점행) 판단")
            return "B", reasons, actions
        # 나머지가 해석 불가(미지의) 옵션만 있음 → 보류
        reasons.append("코어 T1 단독(보조 옵션 미확인)")
        actions.append("애매·보류 — 시세 확인 후 패스(버림/상점행) 판단")
        return "B", reasons, actions

    if core_mods:
        best = core_mods[0]
        reasons.append("코어는 있으나 상위 티어 아님: %s T%d (iLvl %s)" % (family_display_name(best["family"]), best["tier"], best["ilvl"]))
        if len(core_mods) >= 2:
            reasons.append("코어 옵션 %d개: %s" % (len(core_mods), ", ".join("%s T%d" % (family_display_name(m["family"]), m["tier"]) for m in core_mods[:4])))
        actions.append("애매·보류 — 시세 확인 후 패스(버림/상점행) 판단")
        return "B", reasons, actions

    reasons.append("코어 옵션 없음")
    actions.append("패스 — 버림/상점행")
    return "C", reasons, actions


# ---------------------------------------------------------------------------
# Tkinter GUI (Windows 클립보드 감시 + 우상단 툴팁, NOACTIVATE·클릭 통과)
# ---------------------------------------------------------------------------
WIN_GWL_EXSTYLE = -20
WIN_WS_EX_NOACTIVATE = 0x08000000
WIN_WS_EX_TRANSPARENT = 0x00000020
WIN_WS_EX_LAYERED = 0x00080000
WIN_WS_EX_OVERLAY_MASK = WIN_WS_EX_NOACTIVATE | WIN_WS_EX_TRANSPARENT | WIN_WS_EX_LAYERED


def apply_windows_overlay_styles(hwnd):
    """Windows 전용: 오버레이 창이 게임 포커스를 뺏지 않고 클릭을 통과하도록 확장 스타일을 적용한다.

    WS_EX_NOACTIVATE | WS_EX_TRANSPARENT | WS_EX_LAYERED.
    Windows(sys.platform == "win32")가 아니거나 실패하면 아무것도 하지 않고 False를 반환한다(안전 폴백).
    Linux 등 다른 OS 테스트 환경에는 영향을 주지 않는다.
    """
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        if hasattr(user32, "GetWindowLongPtrW"):
            get_long = user32.GetWindowLongPtrW
            set_long = user32.SetWindowLongPtrW
            long_ptr = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_long
        else:
            get_long = user32.GetWindowLongW
            set_long = user32.SetWindowLongW
            long_ptr = ctypes.c_long
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = long_ptr
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr]
        set_long.restype = long_ptr
        targets = [int(hwnd)]
        try:
            get_parent = user32.GetParent
            get_parent.argtypes = [wintypes.HWND]
            get_parent.restype = wintypes.HWND
            parent = int(get_parent(int(hwnd)) or 0)
            if parent and parent not in targets:
                targets.append(parent)
        except Exception:
            pass
        ok = False
        for t in targets:
            style = get_long(t, WIN_GWL_EXSTYLE)
            if style is None:
                continue
            set_long(t, WIN_GWL_EXSTYLE, int(style) | WIN_WS_EX_OVERLAY_MASK)
            try:
                # HWND_TOPMOST = -1, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE|SWP_SHOWWINDOW|SWP_FRAMECHANGED
                user32.SetWindowPos(t, wintypes.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0020 | 0x0040)
            except Exception:
                pass
            ok = True
        return ok
    except Exception:
        return False


def _send_ctrl_alt_c():
    """Windows 전용: Ctrl+Alt+C 키 입력을 전송해 PoE2 고급 아이템 설명을 클립보드에 복사한다."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        import time
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        INPUT_KEYBOARD = 1
        KEYEVENTF_KEYUP = 0x0002
        VK_CONTROL = 0x11
        VK_MENU = 0x12  # Alt
        VK_C = 0x43

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class _INPUT_UNION(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT)]

        class INPUT(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]

        def mk_key(vk, up=False):
            return INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP if up else 0, time=0, dwExtraInfo=None),
            )

        time.sleep(0.05)
        seq = (INPUT * 6)(
            mk_key(VK_CONTROL, False),
            mk_key(VK_MENU, False),
            mk_key(VK_C, False),
            mk_key(VK_C, True),
            mk_key(VK_MENU, True),
            mk_key(VK_CONTROL, True),
        )
        sent = user32.SendInput(6, seq, ctypes.sizeof(INPUT))
        return sent == 6
    except Exception:
        return False


def start_ctrl_d_hotkey_listener():
    """Windows 전용: 전역 Ctrl+D 단축키를 등록해 Ctrl+Alt+C 복사를 트리거한다."""
    if sys.platform != "win32":
        return None
    try:
        import threading
    except Exception as exc:  # noqa: BLE001
        print("[경고] Ctrl+D 리스너를 시작할 수 없습니다:", exc, flush=True)
        return None

    def _worker():
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            MOD_CONTROL = 0x0002
            MOD_NOREPEAT = 0x4000
            VK_D = 0x44
            WM_HOTKEY = 0x0312
            if not user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_NOREPEAT, VK_D):
                if not user32.RegisterHotKey(None, 1, MOD_CONTROL, VK_D):
                    print("[경고] Ctrl+D 단축키 등록 실패 (EE2 등 다른 프로그램이 Ctrl+D 사용 중일 수 있음) — Ctrl+Alt+C 감시는 정상 작동", flush=True)
                    return
            print("[안내] Ctrl+D 단축키 활성화됨 (Ctrl+Alt+C도 함께 사용 가능)", flush=True)
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == WM_HOTKEY and msg.wParam == 1:
                    _send_ctrl_alt_c()
        except Exception as exc:  # noqa: BLE001
            print("[경고] Ctrl+D 리스너 오류:", exc, flush=True)

    try:
        t = threading.Thread(target=_worker, daemon=True)
        t.start()
    except Exception as exc:  # noqa: BLE001
        # 단축키는 보조 기능이라 실패해도 클립보드 감시 GUI는 계속 뜬다.
        print("[경고] Ctrl+D 리스너를 시작할 수 없습니다:", exc, flush=True)
        return None
    return t


def _overlay_score_text(res):
    """오버레이 점수 줄 — 총점 구성(저항 스택·퀄리티·위험 감점)까지 맞춘다."""
    sc = (res or {}).get("score") or {}
    if not sc or sc.get("display") is False:
        return ""
    tag = (" (%s)" % sc["archetype_tag"]) if sc.get("archetype_tag") else ""
    prefix = "" if sc.get("applied", True) else "참고 "
    extras = ""
    rsb = sc.get("resistance_stack_bonus") or {}
    if rsb.get("applied"):
        extras += " + 저항 스택 +%s" % _fmt_pts(rsb.get("bonus", 0))
    if sc.get("quality_bonus"):
        extras += " + 퀄리티 보정 +%s" % _fmt_pts(sc.get("quality_bonus"))
    if sc.get("danger_penalty"):
        extras += " - 위험 감점 %s" % _fmt_pts(sc.get("danger_penalty"))
    lines = [
        "%s%d점%s  |  코어 %s + 서포트 인정 %s%s" % (
            prefix,
            sc.get("total", 0),
            tag,
            _fmt_pts(sc.get("core")),
            _fmt_pts(sc.get("support_credit")),
            extras,
        )
    ]
    if not sc.get("applied", True):
        lines[0] += " (점수제 미적용)"
    ranked = sorted(
        (c for c in (sc.get("contributions") or [])
         if isinstance(c, dict) and _config_number(c.get("credited"), 0) > 0),
        key=lambda c: -_config_number(c.get("credited"), 0),
    )[:4]
    if ranked:
        lines.append(" · ".join(
            "%s T%s +%s" % (
                family_display_name(c.get("family") or c.get("label")),
                c.get("pseudo_tier") or c.get("tier") or "?",
                _fmt_pts(c["credited"]),
            )
            for c in ranked
        ))
    return "\n".join(lines)


def _overlay_reason_lines(res, limit=5):
    """오버레이 이유 줄 — 등급을 바꾼 하한·상한·판정 불가를 먼저 보여준다."""
    reasons = []
    raw_reasons = (res or {}).get("reasons") if isinstance(res, dict) else None
    for r in raw_reasons if isinstance(raw_reasons, list) else ():
        if isinstance(r, str) and r and r not in reasons:
            reasons.append(r)
    priority = ("제작 불가", "하한", "상한 적용", "판정 불가", "게이트",
                "제작 베이스", "미해석")
    first = [r for r in reasons if any(k in r for k in priority)]
    rest = [r for r in reasons if r not in first]
    return (first + rest)[:limit]


# ---------------------------------------------------------------------------
# Ctrl+C 로컬 표본 로그 (주인님 확정 2026-12-21)
# 오버레이가 로컬 채점한 PoE 아이템만 문서 폴더 고정 경로 JSONL에 쌓는다.
# 가격 메모가 있으면 매물 표본, 없으면 드랍 표본. 비서 검토는 원문 전부가
# 아니라 --sample-summary 요약과 경계선 케이스만으로 해 토큰을 아낀다.
# ---------------------------------------------------------------------------
_PRICE_NOTE_RE = re.compile(
    r"^\s*(?:메모|Note)\s*:\s*~\s*(b/o|price|negotiate)?\s*"
    r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*([A-Za-z가-힣]+)\s*$",
    re.I,
)
_CURRENCY_ALIASES = {
    "divine": "divine", "div": "divine", "신성": "divine", "디바인": "divine",
    "exalted": "exalted", "exalt": "exalted", "exa": "exalted", "ex": "exalted",
    "엑잘티드": "exalted", "엑잘": "exalted",
    "chaos": "chaos", "카오스": "chaos",
    "mirror": "mirror", "미러": "mirror",
    "annulment": "annulment", "annul": "annulment",
    "regal": "regal", "vaal": "vaal", "alch": "alchemy", "alchemy": "alchemy",
}


def parse_price_note(text):
    """맨 아래 가격 메모(`메모: ~b/o 60 divine`)를 파싱한다. 없으면 None."""
    if not isinstance(text, str):
        return None
    for ln in reversed(_normalize_clipboard_text(text).splitlines()):
        m = _PRICE_NOTE_RE.match(ln.strip())
        if not m:
            continue
        amount_raw = m.group(2).replace(",", "")
        amount = float(amount_raw)
        if amount == int(amount):
            amount = int(amount)
        currency_raw = m.group(3).strip()
        currency = _CURRENCY_ALIASES.get(currency_raw.lower(), currency_raw.lower())
        return {
            "amount": amount,
            "currency": currency,
            "currency_raw": currency_raw,
            "kind": (m.group(1) or "price").lower(),
            "raw": ln.strip(),
        }
    return None


def _documents_dir():
    """사용자 문서 폴더. Windows에서는 OneDrive로 옮겨진 문서 경로도 따른다."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                personal, _ = winreg.QueryValueEx(key, "Personal")
            expanded = os.path.expandvars(str(personal))
            if expanded:
                return Path(expanded)
        except Exception:
            pass
    return Path.home() / "Documents"


def default_sample_log_path():
    """업데이트로 실행 폴더가 바뀌어도 남는 고정 로그 경로."""
    return _documents_dir() / "poe2-item-grader" / "sample-log.jsonl"


def sample_text_hash(text):
    """정규화 텍스트 해시 — 같은 아이템 중복 복사 제거용."""
    normalized = _normalize_clipboard_text(text or "")
    lines = [ln.rstrip() for ln in normalized.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    canonical = "\n".join(ln for ln in lines if ln.strip())
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_sample_record(text, res, logged_at=None):
    """채점 결과 → 표본 로그 레코드. PoE 아이템 형식이 아니면 None."""
    if not looks_like_item_text(text):
        return None
    item = parse_item_text(text)
    if not item.get("item_class") or not item.get("rarity"):
        return None
    res = res if isinstance(res, dict) else {}
    if res.get("grade") == "?" and any(
        "PoE2 아이템 텍스트가 아닙니다" in str(r) for r in (res.get("reasons") or [])
    ):
        return None
    price = parse_price_note(text)
    score = res.get("total_score")
    if score is None and isinstance(res.get("score"), dict):
        score = res["score"].get("total")
    profile = res.get("evaluation_profile")
    if isinstance(profile, dict):
        profile = profile.get("group") or profile.get("label") or profile.get("tag")
    if not profile:
        profile = res.get("archetype_tag")
    craft_base = res.get("craft_base") if isinstance(res.get("craft_base"), dict) else None
    when = logged_at or datetime.datetime.now().astimezone()
    if isinstance(when, datetime.datetime):
        when = when.isoformat(timespec="seconds")
    return {
        "schema_version": 1,
        "logged_at": str(when),
        "hash": sample_text_hash(text),
        "source": "listing" if price else "drop",
        "price": price,
        "grade": res.get("grade"),
        "grade_label": res.get("grade_label"),
        "score": score,
        "verdict_reason": res.get("verdict_reason"),
        "reasons": list(res.get("reasons") or []),
        "slot": res.get("canonical_class") or item.get("item_class"),
        "item_class": item.get("item_class"),
        "name": item.get("name"),
        "base": item.get("base"),
        "rarity": item.get("rarity"),
        "item_level": item.get("item_level"),
        "profile": profile,
        "craft_base": bool(craft_base),
        "craft_base_label": (craft_base or {}).get("label"),
        "indeterminate": bool(res.get("indeterminate")),
        "indeterminate_reasons": list(res.get("indeterminate_reasons") or []),
        "unmatched_mods": list(res.get("unmatched_mods") or []),
        "copy_mode": item.get("copy_mode"),
        "raw_text": _normalize_clipboard_text(text),
    }


class SampleLogger:
    """로컬 표본 로그 append + 세션 간 중복 제거."""

    def __init__(self, path=None, enabled=True):
        self.path = Path(path) if path else default_sample_log_path()
        self.enabled = bool(enabled)
        self._seen = None

    def _load_seen(self):
        if self._seen is not None:
            return self._seen
        seen = set()
        try:
            with open(self.path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(rec, dict) and rec.get("hash"):
                        seen.add(str(rec["hash"]))
        except OSError:
            pass
        self._seen = seen
        return seen

    def record(self, text, res):
        """기록하면 레코드, 중복/비PoE/꺼짐이면 None. 실패해도 채점은 막지 않는다."""
        if not self.enabled:
            return None
        record = build_sample_record(text, res)
        if record is None:
            return None
        seen = self._load_seen()
        if record["hash"] in seen:
            return None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        seen.add(record["hash"])
        return record


def load_sample_records(path=None):
    """표본 로그 JSONL을 읽는다. 깨진 줄은 건너뛴다."""
    log_path = Path(path) if path else default_sample_log_path()
    records = []
    try:
        with open(log_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    records.append(rec)
    except OSError:
        return []
    return records


# 가격 붙은 B의 '싼 것' 상한 (잠정값, 2026-12-21 셰리 승인).
# 상한 이상은 '비싼 것 — 거짓 음성 후보'로 분리한다. 화폐 환산은 하지 않는다.
_SAMPLE_CHEAP_B_CEILING = {"divine": 1}  # divine 1 이상이면 비싼 쪽
_SAMPLE_ALWAYS_EXPENSIVE = {"mirror"}  # mirror는 금액과 무관하게 전부 비싼 쪽


def _sample_slot_ko(rec):
    """슬롯 표시명. 저장값(영어)은 그대로 두고 표시 계층에서만 한국어로 바꾼다."""
    slot = rec.get("slot") or rec.get("item_class") or "?"
    return class_display_name(slot)


def _sample_brief(rec):
    price = rec.get("price") or {}
    price_txt = (
        "%s %s" % (price.get("amount"), price.get("currency")) if price else "가격 없음"
    )
    return "%s등급 %s점 · %s · %s · iLvl %s · %s%s" % (
        rec.get("grade") or "?",
        rec.get("score") if rec.get("score") is not None else "?",
        _sample_slot_ko(rec),
        rec.get("base") or rec.get("name") or "?",
        rec.get("item_level") if rec.get("item_level") is not None else "?",
        price_txt,
        " · 제작 베이스" if rec.get("craft_base") else "",
    )


def _sample_reason_txt(rec):
    """한 줄 사유. 신규 레코드의 판정 불가 사유·미해석 줄이 있으면 함께 붙인다.
    기존 로그에는 그 필드가 없으므로 verdict_reason/reasons로 대체한다."""
    parts = []
    verdict = rec.get("verdict_reason")
    if verdict:
        parts.append(str(verdict))
    indet = [str(r) for r in (rec.get("indeterminate_reasons") or []) if r]
    if indet and not any("판정 불가" in part for part in parts):
        parts.append("판정 불가: " + ", ".join(indet))
    unmatched = [str(r) for r in (rec.get("unmatched_mods") or []) if r]
    if unmatched:
        parts.append("미해석 옵션: " + " | ".join(unmatched))
    if not parts:
        reasons = [str(r) for r in (rec.get("reasons") or []) if r]
        if reasons:
            parts.append(reasons[0])
    return " · ".join(parts)


def _sample_detail_lines(rec):
    """상위 케이스용: 한 줄 요약 + 사유 + 원문 전체(기존 로그의 raw_text 포함)."""
    out = ["- " + _sample_brief(rec)]
    reason = _sample_reason_txt(rec)
    if reason:
        out.append("  사유: " + reason)
    raw = rec.get("raw_text")
    if raw:
        out.append("  원문:")
        out.extend("  | " + ln for ln in str(raw).splitlines())
    return out


def _sample_is_expensive_b(rec):
    price = rec.get("price") or {}
    currency = str(price.get("currency") or "")
    if currency in _SAMPLE_ALWAYS_EXPENSIVE:
        return True
    ceiling = _SAMPLE_CHEAP_B_CEILING.get(currency)
    if ceiling is None:
        return False
    try:
        return float(price.get("amount") or 0) >= ceiling
    except (TypeError, ValueError):
        return False


def _sample_score(rec):
    score = rec.get("score")
    return float(score) if isinstance(score, (int, float)) else 0.0


def _append_sample_section(lines, title, records, limit, detail_top=0):
    lines.append("")
    lines.append(title)
    if not records:
        lines.append("- 없음")
        return
    for idx, rec in enumerate(records[:limit]):
        if idx < detail_top:
            lines.extend(_sample_detail_lines(rec))
        else:
            reason = _sample_reason_txt(rec)
            lines.append("- " + _sample_brief(rec) + (" · 사유: " + reason if reason else ""))


def summarize_samples(records, limit=10):
    """세션 요약 텍스트. 화폐 환산 없이 화폐별로 나눠 정렬한다.

    판정 불가·가격 붙은 비싼 B·경계선 C는 가격/점수순 상위 3개에 사유와
    원문 전체를 붙이고, 나머지는 한 줄 표시에 사유를 붙인다(2026-12-21 승인).
    """
    records = [r for r in (records or []) if isinstance(r, dict)]
    lines = ["표본 %d개" % len(records)]
    if not records:
        lines.append("아직 쌓인 표본이 없습니다. 오버레이를 켜고 게임에서 Ctrl+C로 복사해 보세요.")
        return "\n".join(lines)

    counts = {}
    for rec in records:
        key = (
            str(rec.get("grade") or "?"),
            "매물" if rec.get("source") == "listing" else "드랍",
            _sample_slot_ko(rec),
        )
        counts[key] = counts.get(key, 0) + 1
    lines.append("")
    lines.append("[등급 × 매물/드랍 × 슬롯]")
    for (grade, source, slot), count in sorted(counts.items()):
        lines.append("- %s · %s · %s: %d" % (grade, source, slot, count))

    def priced(grade):
        out = {}
        for rec in records:
            price = rec.get("price") or {}
            if rec.get("grade") == grade and rec.get("source") == "listing" and price:
                out.setdefault(str(price.get("currency") or "?"), []).append(rec)
        return out

    lines.append("")
    lines.append("[가격 붙은 C 중 비싼 것 — 거짓 음성 후보, 화폐별]")
    by_currency = priced("C")
    if not by_currency:
        lines.append("- 없음")
    for currency in sorted(by_currency):
        top = sorted(
            by_currency[currency],
            key=lambda r: -float((r.get("price") or {}).get("amount") or 0),
        )[:limit]
        for rec in top:
            lines.append("- " + _sample_brief(rec))

    priced_b = [
        rec for rec in records
        if rec.get("grade") == "B" and rec.get("source") == "listing" and rec.get("price")
    ]
    expensive_b = [rec for rec in priced_b if _sample_is_expensive_b(rec)]
    # 비싼 쪽은 divine/mirror만이라 mirror를 앞에, 그다음 divine 금액순으로 본다.
    expensive_b.sort(key=lambda r: (
        0 if str((r.get("price") or {}).get("currency")) == "mirror" else 1,
        -float((r.get("price") or {}).get("amount") or 0),
    ))
    _append_sample_section(
        lines,
        "[가격 붙은 B 중 비싼 것 — 거짓 음성 후보 "
        "(잠정 상한: divine 1 이상·mirror 전부)]",
        expensive_b, limit, detail_top=3,
    )

    lines.append("")
    lines.append("[가격 붙은 B 중 싼 것 — 거짓 양성 후보, 화폐별 "
                 "(잠정 상한: divine 1 미만)]")
    cheap_by_currency = {}
    for rec in priced_b:
        if not _sample_is_expensive_b(rec):
            currency = str((rec.get("price") or {}).get("currency") or "?")
            cheap_by_currency.setdefault(currency, []).append(rec)
    if not cheap_by_currency:
        lines.append("- 없음")
    for currency in sorted(cheap_by_currency):
        top = sorted(
            cheap_by_currency[currency],
            key=lambda r: float((r.get("price") or {}).get("amount") or 0),
        )[:limit]
        for rec in top:
            lines.append("- " + _sample_brief(rec))

    indeterminate = [r for r in records if r.get("indeterminate") or r.get("grade") == "?"]
    # 가격 붙은 판정 불가를 앞에, 그다음 점수순. 화폐 환산은 하지 않는다.
    indeterminate.sort(key=lambda r: (0 if r.get("price") else 1, -_sample_score(r)))
    _append_sample_section(
        lines, "[판정 불가 %d개]" % len(indeterminate),
        indeterminate, limit, detail_top=3,
    )

    borderline = [
        r for r in records
        if r.get("grade") == "C"
        and (_sample_score(r) >= 20 and isinstance(r.get("score"), (int, float))
             or r.get("craft_base"))
    ]
    borderline.sort(key=lambda r: -_sample_score(r))
    _append_sample_section(
        lines,
        "[경계선 C %d개 — 점수 20 이상 또는 제작 베이스]" % len(borderline),
        borderline, limit, detail_top=3,
    )
    return "\n".join(lines)

class GraderOverlay:
    POLL_MS = 200
    SHOW_MS = 12000
    WIDTH = 540

    def __init__(self, rules, root=None, sample_logger=None):
        import tkinter as tk  # 지연 import (헤드리스 단위 테스트용)

        self.tk = tk
        self.rules = rules
        self.sample_logger = sample_logger if sample_logger is not None else SampleLogger()
        self.sample_log_status = None
        self.root = root or tk.Tk()
        self.last_text = None
        self.popup = None
        self.hide_job = None
        try:
            self.root.withdraw()
            self.root.title("poe2-item-grader")
            self.root.after(200, self.poll)
        except Exception:
            if root is None:
                try:
                    self.root.destroy()
                except Exception:
                    pass
            raise

    def poll(self):
        try:
            try:
                text = self.root.clipboard_get()
            except Exception:
                text = ""
            if isinstance(text, bytes):
                text = text.decode("utf-8-sig", errors="replace")
            if text and text != self.last_text and looks_like_item_text(text):
                self.last_text = text
                try:
                    res = grade_item(text, self.rules)
                    # 표본 로그는 로컬 기록만 한다. 실패해도 판정 표시는 막지 않는다.
                    self.sample_log_status = None
                    logger = getattr(self, "sample_logger", None)
                    if logger is not None and getattr(logger, "enabled", False):
                        try:
                            recorded = logger.record(text, res)
                            self.sample_log_status = (
                                "표본 로그 기록됨 (%s)" % (
                                    "매물" if recorded.get("source") == "listing" else "드랍"
                                )
                                if recorded else "표본 로그 중복이라 건너뜀"
                            )
                        except Exception as exc:  # noqa: BLE001
                            self.sample_log_status = "표본 로그 기록 실패: %s" % exc
                    it = res.get("item") or {}
                    try:
                        print("[%s] %s | %s" % (res.get("grade"), it.get("base") or it.get("name") or "?", (res.get("actions") or [""])[0]), flush=True)
                    except Exception:
                        pass  # 콘솔 출력 실패가 팝업 표시를 막으면 안 된다
                    self.show_result(res)
                except Exception as exc:  # noqa: BLE001
                    try:
                        print("판정 오류:", exc, file=sys.stderr)
                    except Exception:
                        pass
        finally:
            # 표시·판정에서 무슨 오류가 나도 감시 루프는 끊기지 않는다.
            try:
                self.root.after(self.POLL_MS, self.poll)
            except Exception:
                pass

    def show_result(self, res):
        try:
            self._show_result(res)
        except Exception:
            # 만들다 만 팝업이 화면에 남거나 다음 표시에서 추적을 잃지 않게 정리한다.
            if self.popup is not None:
                try:
                    self.popup.destroy()
                except Exception:
                    pass
                self.popup = None
            self.hide_job = None
            raise

    def _show_result(self, res):
        tk = self.tk
        if self.hide_job:
            try:
                self.root.after_cancel(self.hide_job)
            except Exception:
                pass
            self.hide_job = None
        if self.popup is not None:
            try:
                self.popup.destroy()
            except Exception:
                pass
            self.popup = None
        colors = {
            "S": ("#ffd700", "#2b1d00"),
            "A": ("#7CFC00", "#102400"),
            "B": ("#4fc3f7", "#001e2b"),
            "C": ("#9e9e9e", "#1e1e1e"),
            "X": ("#ff5252", "#2b0000"),
            "고유": ("#c084fc", "#1e0a2b"),
            HOLD_GRADE: ("#ffb74d", "#2b1a00"),
        }
        fg, bg = colors.get(res["grade"], ("#e0e0e0", "#202020"))
        top = tk.Toplevel(self.root)
        self.popup = top
        top.withdraw()
        top.overrideredirect(True)
        sw = top.winfo_screenwidth()
        outer = tk.Frame(top, bg=bg, highlightbackground=fg, highlightthickness=2)
        outer.pack(fill="both", expand=True)
        head = tk.Frame(outer, bg=bg)
        head.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(head, text=res["grade"], bg=bg, fg=fg, font=("Malgun Gothic", 38, "bold")).pack(side="left")
        title = res.get("grade_label") or ""
        item = res.get("item") or {}
        sc = res.get("score") or {}
        score_badge = ""
        if sc and sc.get("display") is not False:
            tag = (" (%s)" % sc["archetype_tag"]) if sc.get("archetype_tag") else ""
            score_badge = " · %s%d점%s" % (
                "" if sc.get("applied", True) else "참고 ", sc.get("total", 0), tag)
        sub = "%s · %s · iLvl %s%s" % (
            _item_display_name(res), _item_display_class(res),
            _item_display_ilvl(res), score_badge)
        tk.Label(head, text="%s\n%s" % (title, sub), bg=bg, fg="#ffffff", justify="left", font=("Malgun Gothic", 14, "bold")).pack(side="left", padx=(12, 0))
        body = tk.Frame(outer, bg=bg)
        body.pack(fill="x", padx=14, pady=(4, 12))
        dps = res.get("weapon_dps")
        if dps:
            dps_txt = "총 DPS %.1f  |  물리 %.1f  |  원소 %.1f" % (dps["total"], dps["pdps"], dps["edps"])
            if dps.get("cdps", 0) > 0:
                dps_txt += "  (카오스 %.1f)" % dps["cdps"]
            tk.Label(body, text=dps_txt, bg=bg, fg="#ffd54f", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 14, "bold")).pack(fill="x", pady=(0, 5))
        sc_txt = _overlay_score_text(res)
        if sc_txt:
            tk.Label(body, text=sc_txt, bg=bg, fg="#ffd54f", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 13, "bold")).pack(fill="x", pady=(0, 5))
        if res.get("key_summary"):
            tk.Label(body, text="핵심: " + res["key_summary"], bg=bg, fg="#ffecb3", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 14, "bold")).pack(fill="x", pady=(0, 5))
        if res.get("craft_base"):
            tk.Label(body, text=res["craft_base"].get("label", ""), bg=bg, fg="#80cbc4", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 14, "bold")).pack(fill="x", pady=(0, 5))
        total_res = res.get("total_resistances") or {}
        small_bits = []
        if getattr(self, "sample_log_status", None):
            small_bits.append(self.sample_log_status)
            logger = getattr(self, "sample_logger", None)
            if logger is not None:
                small_bits.append(str(logger.path))
        guide_info = res.get("guide_valid_options") or {}
        missing_badges = [
            b for b in (res.get("craft_badges") or []) if b not in title
        ]
        if missing_badges:
            small_bits.append("배지 " + " / ".join(missing_badges))
        if guide_info.get("label"):
            small_bits.append(guide_info["label"])
        if total_res.get("total"):
            small_bits.append("총 저항합 %s%%" % _fmt_pts(total_res.get("total")))
        if res.get("implicit_lines"):
            small_bits.append("고정 속성 " + " | ".join(res["implicit_lines"]))
        if res.get("display_lines"):
            small_bits.append("표시 전용 " + " | ".join(res["display_lines"]))
        if res.get("enchant_lines"):
            small_bits.append("인챈트 " + " | ".join(res["enchant_lines"]))
        if res.get("rune_lines"):
            small_bits.append("룬 " + " | ".join(res["rune_lines"]))
        if small_bits:
            tk.Label(body, text=" · ".join(small_bits), bg=bg, fg="#cfd8dc", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 11)).pack(fill="x", pady=(0, 5))
        if res.get("verdict_reason"):
            tk.Label(body, text="판정: " + res["verdict_reason"], bg=bg, fg="#ffffff", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 12, "bold")).pack(fill="x", pady=(2, 3))
        for r in _overlay_reason_lines(res):
            tk.Label(body, text="· " + r, bg=bg, fg="#f0f0f0", justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 13)).pack(fill="x", pady=(1, 1))
        for a in (res.get("actions") or [])[:2]:
            tk.Label(body, text="➜ " + a, bg=bg, fg=fg, justify="left", wraplength=self.WIDTH - 36, anchor="w", font=("Malgun Gothic", 15, "bold")).pack(fill="x", pady=(4, 0))
        top.update_idletasks()
        h = max(top.winfo_reqheight(), 90)
        top.geometry("%dx%d+%d+%d" % (self.WIDTH, h, sw - self.WIDTH - 12, 12))
        top.deiconify()
        top.attributes("-topmost", True)
        try:
            top.attributes("-alpha", 0.94)
        except Exception:
            pass
        top.update()
        # Windows: 게임 포커스를 뺏지 않는 NOACTIVATE + 클릭 통과(TRANSPARENT). 실패 시 안전 폴백.
        try:
            apply_windows_overlay_styles(top.winfo_id())
        except Exception:
            pass
        # 클릭 통과가 켜지는 Windows 에서는 자동 숨김으로 닫고, 다른 OS 에서는 클릭 닫기도 유지한다.
        try:
            top.bind("<Button-1>", lambda e: top.destroy())
        except Exception:
            pass
        try:
            self.hide_job = self.root.after(self.SHOW_MS, self._auto_hide)
        except Exception:
            # 자동 숨김 예약이 실패해도 팝업은 추적 중이라 다음 표시에서 닫힌다.
            self.hide_job = None

    def _auto_hide(self):
        self.hide_job = None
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
def _format_score_lines(res):
    sc = res.get("score")
    if not sc or sc.get("display") is False:
        return []
    lines = []
    tag = (" (%s)" % sc["archetype_tag"]) if sc.get("archetype_tag") else ""
    rsb_line = sc.get("resistance_stack_bonus") or {}
    bonus_txt = (" + 저항 스택 +%s" % _fmt_pts(rsb_line.get("bonus", 0))) if rsb_line.get("applied") else ""
    if sc.get("quality_bonus"):
        bonus_txt += " + 퀄리티 보정 +%s" % _fmt_pts(sc.get("quality_bonus"))
    if sc.get("danger_penalty"):
        bonus_txt += " - 위험 감점 %s" % _fmt_pts(sc.get("danger_penalty"))
    if sc.get("applied"):
        key_txt = (" · 핵심: " + res["key_summary"]) if res.get("key_summary") else ""
        lines.append(
            "점수: %d점 %s%s%s | 코어 %s + 서포트 인정 %s%s (서포트 합 %s, 상한 코어×%s)"
            % (
                sc.get("total", 0),
                res.get("grade"),
                tag,
                key_txt,
                _fmt_pts(sc.get("core")),
                _fmt_pts(sc.get("support_credit")),
                bonus_txt,
                _fmt_pts(sc.get("support_raw")),
                _fmt_pts(sc.get("support_ratio", 0.6)),
            )
        )
    else:
        lines.append(
            "점수(참고): %d점%s | 코어 %s + 서포트 인정 %s%s · 점수제 등급 %s (점수제 룰 미적용 — 기존 등급 기준)"
            % (
                sc.get("total", 0),
                tag,
                _fmt_pts(sc.get("core")),
                _fmt_pts(sc.get("support_credit")),
                bonus_txt,
                sc.get("base_grade") or "?",
            )
        )
    if sc.get("archetype_explicit") and len(sc.get("archetypes") or []) > 1:
        lines.append(
            "아키타입: "
            + ", ".join("%s %d점" % ((a.get("tag") or a.get("name")), a["total"]) for a in sc["archetypes"])
        )
    _profile = sc.get("evaluation_profile") or res.get("evaluation_profile") or {}
    if _profile.get("alternatives"):
        lines.append(
            "평가 프로필: %s %d점 채택 (%s)"
            % (
                _profile.get("group"),
                _profile.get("total", 0),
                ", ".join("%s %d점" % (a["group"], a["total"]) for a in _profile["alternatives"]),
            )
        )
    rc = sc.get("resistance_cap") or {}
    if rc.get("applied"):
        lines.append(
            "원소 저항 상한 적용: 합산 %s → %s (상한 %s, 카오스 제외)"
            % (_fmt_pts(rc.get("raw")), _fmt_pts(rc.get("total")), _fmt_pts(rc.get("cap")))
        )
    dd = sc.get("defence_decay") or {}
    if dd.get("applied"):
        top_dd = dd.get("top") or {}
        lines.append(
            "방어군 감쇠: 최고 %s T%d +%s 유지 · 나머지 ×%s — %s"
            % (
                family_display_name(top_dd.get("family")),
                int(top_dd.get("tier", 0)),
                _fmt_pts(top_dd.get("points", 0)),
                _fmt_pts(dd.get("factor", 0.5)),
                ", ".join(
                    "%s T%d %s→%s (×%s)"
                    % (
                        family_display_name(x["family"]),
                        x["tier"],
                        _fmt_pts(x["raw"]),
                        _fmt_pts(x["points_after"]),
                        _fmt_pts(x["factor"]),
                    )
                    for x in dd.get("rows", [])
                    if abs(float(x.get("factor", 1.0)) - 1.0) > 1e-9
                ),
            )
        )
    dc = sc.get("defence_cap") or {}
    if dc.get("applied"):
        lines.append(
            "방어군 상한 적용: 감쇠 후 합산 %s → %s (상한 %s)"
            % (_fmt_pts(dc.get("raw")), _fmt_pts(dc.get("total")), _fmt_pts(dc.get("cap")))
        )
    if rsb_line.get("applied"):
        th = rsb_line.get("threshold") or {}
        el_ko = {"fire": "화염", "cold": "냉기", "lightning": "번개", "chaos": "카오스"}
        lines.append(
            "저항 스택 보너스: +%d (%d단계 — 룬 제외·고정 속성·인챈트 포함 원소 저항합 %s%% / 단일 최대 %s %s%%; 기준 원소합 %s%% 또는 단일 %s%%)"
            % (
                int(rsb_line.get("bonus", 0)),
                int(rsb_line.get("tier", 0)),
                _fmt_pts(rsb_line.get("total", 0)),
                el_ko.get(rsb_line.get("max_element"), "?"),
                _fmt_pts(rsb_line.get("max_single", 0)),
                _fmt_pts(th.get("min_total", 0)),
                _fmt_pts(th.get("min_single", 0)),
            )
        )
    if sc.get("allowlist_promoted"):
        al = sc.get("single_core_allowlist") or {}
        lines.append(
            "단일 코어 B 예외: %s T%d (허용 T%d 이하) → B 승격"
            % (family_display_name(al.get("family")), int(al.get("tier", 0)), int(al.get("max_tier", 0)))
        )
    if sc.get("standalone_floor"):
        sf = sc["standalone_floor"]
        lines.append(
            "단독 핵심 옵션 하한: %s T%d → C 금지, B로 올림"
            % (family_display_name(sf.get("family")), int(sf.get("tier", 0)))
        )
    if sc.get("slot_weight_floor"):
        sf = sc["slot_weight_floor"]
        lines.append(
            "슬롯 가중치 하한: %s T1 → C 금지, B로 올림"
            % family_display_name(sf.get("family"))
        )
    if sc.get("paired_gate_block"):
        gb = sc["paired_gate_block"]
        lines.append(
            "짝 조건 미충족: %s T%d → 점수 판정 C (필수 짝: %s · 합산 %d점/%d점)"
            % (
                family_display_name(gb.get("family")),
                int(gb.get("tier", 0)),
                ", ".join(family_display_name(p) for p in (gb.get("requires_any") or [])),
                gb.get("total", 0),
                int(gb.get("min_score", 30)),
            )
        )
    for g in sc.get("paired_core_gates") or []:
        if g.get("passed"):
            lines.append(
                "짝 조건 통과: %s T%d + 짝(%s) → 합산 %d점대로 판정"
                % (family_display_name(g.get("family")), int(g.get("tier", 0)), ", ".join(family_display_name(p) for p in (g.get("pairs") or [])), g.get("total", 0))
            )
    contribs = sc.get("contributions") or []
    if contribs:
        lines.append("기여점수:")
        for c in contribs:
            role = ROLE_KO.get(c["role"], c["role"])
            hyb = " (하이브리드 1모드)" if c.get("hybrid") else ""
            capnote = ""
            if c.get("defence_decay_factor") not in (None, 1, 1.0):
                capnote += " (방어군 감쇠 ×%s: 원래 %s)" % (
                    _fmt_pts(c.get("defence_decay_factor")),
                    _fmt_pts(c.get("raw_points", 0)),
                )
            if c.get("capped_by") == "resistance_cap":
                capnote += " (원소 저항 상한: 원래 %s)" % _fmt_pts(c.get("uncapped_points", 0))
            elif c.get("capped_by") == "defence_cap":
                capnote += " (방어군 상한: 감쇠 후 %s)" % _fmt_pts(c.get("uncapped_points", 0))
            if c["role"] == "support":
                if abs(c["credited"] - c["points"]) > 1e-9 or capnote:
                    lines.append(
                        "  · %s T%d [%s] +%s → 인정 +%s%s%s"
                        % (
                            family_display_name(c["family"]),
                            c["tier"],
                            role,
                            _fmt_pts(c["points"]),
                            _fmt_pts(c["credited"]),
                            capnote,
                            hyb,
                        )
                    )
                else:
                    lines.append("  · %s T%d [%s] +%s%s" % (family_display_name(c["family"]), c["tier"], role, _fmt_pts(c["points"]), hyb))
            elif c["role"] == "core":
                lines.append(
                    "  · %s T%d [%s] +%s%s%s"
                    % (family_display_name(c["family"]), c["tier"], role, _fmt_pts(c["credited"]), capnote, hyb)
                )
            else:
                credited = float(c.get("credited") or 0)
                role_txt = "위험" if c.get("wt_role") == "danger" else role
                sign = "+" if credited >= 0 else ""
                lines.append(
                    "  · %s T%d [%s] %s%s%s" % (
                        family_display_name(c["family"]), c["tier"], role_txt,
                        sign, _fmt_pts(credited), hyb))
    caps = sc.get("caps") or []
    applied = set(sc.get("applied_caps") or [])
    shown = [c for c in caps if c.get("code") in applied] if applied else []
    if shown:
        lines.append("상한 적용: " + " | ".join(c.get("label", "") for c in shown))
    return lines


def format_result(res):
    lines = []
    grade_line = "등급: %s (%s)" % (res.get("grade"), res.get("grade_label"))
    if res.get("key_summary"):
        grade_line += " · 핵심: " + res["key_summary"]
    lines.append(grade_line)
    if res.get("verdict_reason"):
        lines.append("판정 사유: " + res["verdict_reason"])
    guide_info = res.get("guide_valid_options") or {}
    if guide_info.get("label"):
        lines.append(
            "%s · 출처 %s"
            % (guide_info["label"], guide_info.get("source") or "미지정")
        )
    if res.get("indeterminate"):
        lines.append("판정 불가: " + ", ".join(res.get("indeterminate_reasons") or []))
    missing_badges = [
        b for b in (res.get("craft_badges") or [])
        if b not in (res.get("grade_label") or "")
    ]
    if missing_badges:
        lines.append("배지: " + " / ".join(missing_badges))
    if res.get("craft_base"):
        _cb_label = res["craft_base"].get("label", "")
        lines.append(
            _cb_label if _cb_label.startswith("제작 베이스")
            else "제작 베이스: " + _cb_label
        )
    it = res.get("item", {})
    mode = "Ctrl+Alt+C 고급 복사" if res.get("copy_mode") == "ctrl_alt_c" else "Ctrl+C"
    lines.append(
        "아이템: %s | %s | iLvl %s | 타락 %s / 분열 %s | 입력 %s" % (
            _item_display_name(res), _item_display_class(res),
            _item_display_ilvl(res),
            "예" if it.get("corrupted") else "아니오",
            "예" if it.get("fractured") else "아니오", mode))
    dps = res.get("weapon_dps")
    if dps:
        lines.append("DPS: 총 %.1f | 물리 %.1f | 원소 %.1f | 카오스 %.1f (공속 %.2f)" % (dps["total"], dps["pdps"], dps["edps"], dps.get("cdps", 0.0), dps["aps"]))
    if res.get("variant"):
        lines.append("변형: %s" % (res.get("variant_ko") or res.get("variant")))
    if res.get("ilvl_cut"):
        lines.append("ilvl 컷: %s / %s" % (res["ilvl_cut"].get("core_t1"), res["ilvl_cut"].get("core_t2")))
    lines.extend(_format_score_lines(res))
    if res.get("key_summary"):
        lines.append("핵심 옵션 (EE2에서 먼저 켤 것): " + res["key_summary"])
    if res.get("matches"):
        lines.append("매칭 옵션:")
        for m in res["matches"]:
            flags = []
            if m.get("hybrid"):
                flags.append("하이브리드")
            if m.get("affix"):
                affix_ko = AFFIX_DISPLAY_NAMES_KO.get(m["affix"], m["affix"])
                tier_txt = m.get("header_tier") if m.get("header_tier") is not None else m["tier"]
                flags.append("%s 등급 %s%s" % (affix_ko, tier_txt, (" '%s'" % m["affix_name"]) if m.get("affix_name") else ""))
            if m.get("tags"):
                flags.append("태그: " + ", ".join(tag_display_name(t) for t in m["tags"]))
            if m.get("fractured"):
                flags.append("분열")
            if m.get("uncertain"):
                alts = ", ".join("%s T%d" % (family_display_name(a["family"]), a["tier"]) for a in (m.get("alternatives") or []))
                flags.append("불확정(보수 T%d%s)" % (m["tier"], (": " + alts) if alts else ""))
            suffix = (" [" + " | ".join(flags) + "]") if flags else ""
            lines.append("  - %s T%d (iLvl %s) : %s%s" % (family_display_name(m["family"]), m["tier"], m["ilvl"], m["tier_text_kr"], suffix))
    if res.get("unmatched_mods"):
        lines.append("미해석 옵션: " + " | ".join(res["unmatched_mods"]))
    gate = res.get("slot_affix_gate") or {}
    if gate.get("excluded"):
        lines.append(
            "슬롯 게이트 제외: "
            + " | ".join(
                "%s (%s)" % (x.get("line"), x.get("label")) for x in gate.get("excluded") or []
            )
        )
    total_res = res.get("total_resistances") or {}
    if total_res.get("total"):
        lines.append(
            "총 저항합: %s%% (화염 %s / 냉기 %s / 번개 %s / 카오스 %s; 고정 속성·인챈트·룬 포함)"
            % (
                _fmt_pts(total_res.get("total")),
                _fmt_pts(total_res.get("fire")),
                _fmt_pts(total_res.get("cold")),
                _fmt_pts(total_res.get("lightning")),
                _fmt_pts(total_res.get("chaos")),
            )
        )
        stack_res = res.get("resistance_stack_totals") or {}
        if stack_res.get("elemental_total") is not None and stack_res.get("total") != total_res.get("total"):
            lines.append(
                "스택 기준 원소 저항합(룬 제외·고정 속성·인챈트 포함·카오스 제외): %s%% (화염 %s / 냉기 %s / 번개 %s / 카오스 %s)"
                % (
                    _fmt_pts(stack_res.get("elemental_total")),
                    _fmt_pts(stack_res.get("fire")),
                    _fmt_pts(stack_res.get("cold")),
                    _fmt_pts(stack_res.get("lightning")),
                    _fmt_pts(stack_res.get("chaos")),
                )
            )
    if res.get("enchant_lines"):
        lines.append("인챈트: " + " | ".join(res["enchant_lines"]))
    if res.get("rune_lines"):
        lines.append("룬: " + " | ".join(res["rune_lines"]))
    if res.get("implicit_lines"):
        lines.append("고정 속성: " + " | ".join(res["implicit_lines"]))
    if res.get("display_lines"):
        lines.append("표시 전용: " + " | ".join(res["display_lines"]))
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
    ap = argparse.ArgumentParser(description="PoE2 1.0 아이템 1차 유효옵·티어 감별 오버레이 (프로토타입)")
    ap.add_argument("--rules", default=None, help="규칙 JSON 경로 (기본: rules-scoring.json 우선)")
    ap.add_argument("--stdin", action="store_true", help="표준입력의 아이템 텍스트를 판정해 출력")
    ap.add_argument("--text", default=None, help="이 문자열을 아이템 텍스트로 판정해 출력")
    ap.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")
    ap.add_argument("--gui", action="store_true", help="Tkinter 클립보드 감시 GUI 실행")
    ap.add_argument("--sample-log", default=None, help="표본 로그 JSONL 경로 (기본: 문서 폴더 poe2-item-grader/sample-log.jsonl)")
    ap.add_argument("--no-sample-log", action="store_true", help="Ctrl+C 표본 로그 기록 끄기")
    ap.add_argument(
        "--sample-summary", nargs="?", const="", default=None, metavar="PATH",
        help="표본 로그 요약 출력 (경로 생략 시 기본 로그)",
    )
    args = ap.parse_args(argv)
    # 윈도우 콘솔(cp949 등)에서 한국어·기호 출력이 인코딩 오류로 죽지 않게 한다.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if args.gui and (args.text is not None or args.stdin or args.json):
        ap.error("--gui 는 --text/--stdin/--json 과 함께 쓸 수 없습니다")
    if args.text is not None and args.stdin:
        ap.error("--text 와 --stdin 은 함께 쓸 수 없습니다")
    if args.json and args.text is None and not args.stdin and args.sample_summary is None:
        ap.error("--json 은 --text, --stdin 또는 --sample-summary 와 함께 써야 합니다")
    if args.rules is not None and not args.rules.strip():
        ap.error("--rules 경로가 비어 있습니다")
    if args.sample_log is not None and not args.sample_log.strip():
        ap.error("--sample-log 경로가 비어 있습니다")
    if args.sample_summary is not None and (args.gui or args.text is not None or args.stdin):
        ap.error("--sample-summary 는 --gui/--text/--stdin 과 함께 쓸 수 없습니다")
    if args.sample_summary is not None:
        summary_path = args.sample_summary or args.sample_log or default_sample_log_path()
        records = load_sample_records(summary_path)
        if args.json:
            print(json.dumps(records, ensure_ascii=False, indent=1))
        else:
            print("표본 로그: %s" % summary_path)
            print(summarize_samples(records))
        return 0

    rules_path = args.rules
    if rules_path is None:
        scoring_path = os.path.normpath(os.path.join(HERE, "..", "rules", "rules-scoring.json"))
        if os.path.exists(scoring_path):
            rules_path = scoring_path
    try:
        rules = Rules.load(rules_path)
    except RulesLoadError as exc:
        print("규칙 파일을 불러올 수 없습니다: %s" % exc, file=sys.stderr)
        return 2
    if args.text is not None or args.stdin:
        try:
            text = args.text if args.text is not None else sys.stdin.read()
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print("표준입력을 읽을 수 없습니다: %s" % exc, file=sys.stderr)
            return 2
        if isinstance(text, bytes):
            text = text.decode("utf-8-sig", errors="replace")
        try:
            res = grade_item(text, rules)
            output = (
                json.dumps(res, ensure_ascii=False, indent=1)
                if args.json
                else format_result(res)
            )
        except Exception as exc:  # noqa: BLE001
            print("판정할 수 없습니다: %s" % exc, file=sys.stderr)
            return 1
        try:
            print(output)
        except BrokenPipeError:
            return 0
        except (OSError, UnicodeEncodeError) as exc:
            print("결과를 출력할 수 없습니다: %s" % exc, file=sys.stderr)
            return 1
        return 0
    try:
        start_ctrl_d_hotkey_listener()
    except Exception as exc:  # noqa: BLE001
        # 단축키는 보조 기능이라 실패해도 클립보드 감시 GUI는 계속 연다.
        print("[경고] Ctrl+D 리스너를 시작할 수 없습니다: %s" % exc, file=sys.stderr)
    sample_logger = SampleLogger(
        path=args.sample_log, enabled=not args.no_sample_log
    )
    if sample_logger.enabled:
        print("[안내] 표본 로그: %s" % sample_logger.path, flush=True)
        print("[안내] 요약 보기: python overlay/poe2_grader.py --sample-summary", flush=True)
    else:
        print("[안내] 표본 로그 꺼짐 (--no-sample-log)", flush=True)
    try:
        overlay = GraderOverlay(rules, sample_logger=sample_logger)
        overlay.run()
    except Exception as exc:  # noqa: BLE001
        print("GUI를 열 수 없습니다: %s" % exc, file=sys.stderr)
        print("텍스트 판정은 --stdin 또는 --text 로 실행하세요.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
