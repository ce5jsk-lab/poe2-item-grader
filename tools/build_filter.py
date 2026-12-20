#!/usr/bin/env python3
"""Generate PoE2 1.0 all-classes item filters from rules/rules-draft.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "rules" / "rules-draft.json"
FILTERS_DIR = ROOT / "filters"


def _valid_base_name(base: dict) -> str | None:
    name_en = base.get("name_en", "").strip()
    if not name_en or not name_en.isascii():
        return None
    upper = name_en.upper()
    if any(tag in upper for tag in ("DNT", "UNUSED", "TEST", "DEBUG", "PLACEHOLDER", "DUMMY")):
        return None
    return name_en


def load_top_bases() -> tuple[list[str], list[str]]:
    """Return (weapon_armor_top_bases, accessory_top_bases) as sorted unique ASCII names."""
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    classes = data["classes"]
    gear_bases: set[str] = set()
    acc_bases: set[str] = set()
    acc_classes = {"Rings", "Amulets", "Belts"}

    for cname, cdata in classes.items():
        for vdata in cdata.get("variants", {}).values():
            for base in vdata.get("top_bases", []):
                name_en = _valid_base_name(base)
                if name_en is None:
                    continue
                if cname in acc_classes:
                    acc_bases.add(name_en)
                else:
                    gear_bases.add(name_en)

    return sorted(gear_bases), sorted(acc_bases)


def load_top_bases_by_cut() -> dict[int, list[str]]:
    """Top bases grouped by the grader's core-T2 ilvl cut (variant ilvl_cut).

    Audit: the grader keeps a Normal top base as B (crafting base) once
    ilvl reaches the variant's core_t2 cut (65-75 depending on class), but
    the filter only highlighted Normal/Magic top gear at ilvl 81+, dimming
    grader-B bases at ilvl 65-80. Grouping by cut lets the filter highlight
    exactly the ilvl range the grader keeps.
    """
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    groups: dict[int, set[str]] = {}
    for cdata in data["classes"].values():
        for vdata in cdata.get("variants", {}).values():
            cut = (vdata.get("ilvl_cut") or {}).get("core_t2")
            if not isinstance(cut, int):
                continue
            for base in vdata.get("top_bases", []):
                name_en = _valid_base_name(base)
                if name_en is not None:
                    groups.setdefault(cut, set()).add(name_en)
    return {cut: sorted(names) for cut, names in sorted(groups.items())}


def quote_list(names: list[str]) -> str:
    return " ".join(f'"{n}"' for n in names)


def build_filter(
    mode: str,
    gear_bases: list[str],
    acc_bases: list[str],
    cut_groups: dict[int, list[str]] | None = None,
) -> str:
    is_endgame = mode == "endgame"
    title = (
        "PoE2 1.0 ALL-CLASSES ENDGAME FILTER (v0.1)"
        if is_endgame
        else "PoE2 1.0 ALL-CLASSES TRANSITION FILTER (v0.1)"
    )
    subtitle = (
        "Endgame mapping: highlights all-class top bases, tiered unid rares, ilvl 81+ crafting bases; de-emphasizes low bases without hiding."
        if is_endgame
        else "Campaign / early maps: keeps all rares & good bases clearly visible while highlighting top bases & currency."
    )

    low_magic_font = 22 if is_endgame else 26
    low_normal_font = 20 if is_endgame else 24
    low_rare_font = 30 if is_endgame else 33

    gear_str = quote_list(gear_bases)
    acc_str = quote_list(acc_bases)
    if cut_groups is None:
        cut_groups = load_top_bases_by_cut()
    # Normal/Magic top bases at/above the grader's core-T2 ilvl cut are
    # grader-B crafting bases; highlight per cut group (ilvl 81+ block
    # above in the template stays the stronger tier).
    cut_blocks = "".join(
        "# Normal / Magic Top Bases at Grader Core-T2 ilvl Cut (%d)\n"
        "Show\n"
        "\tRarity Normal Magic\n"
        "\tItemLevel >= %d\n"
        "\tBaseType == %s\n"
        "\tSetFontSize 33\n"
        "\tSetTextColor 220 235 255 255\n"
        "\tSetBorderColor 100 180 235\n"
        "\tSetBackgroundColor 8 16 30 255\n"
        "\n" % (cut, cut, quote_list(names))
        for cut, names in sorted(cut_groups.items())
        if names
    )

    return f"""# =====================================================================================================
#  {title}
# -----------------------------------------------------------------------------------------------------
#  Scope        : All classes & archetypes (Attack, Spell, Minion, ES/EV/AR/Hybrid)
#  Design       : {subtitle}
#  Install      : %userprofile%\\Documents\\My Games\\Path of Exile 2\\
#  Encoding     : ASCII only
#  Note         : NEVER hides items. Low bases are dimmed/smaller, never hidden.
# =====================================================================================================


# -----------------------------------------------------------------------------------------------------
# [00] QUEST / INSTANCE ITEMS
# -----------------------------------------------------------------------------------------------------
Show
\tClass == "Instance Local Items" "Quest Items"
\tSetFontSize 45
\tSetTextColor 74 230 58 255
\tSetBorderColor 74 230 58
\tSetBackgroundColor 0 0 0 255
\tMinimapIcon 0 Green Pentagon
\tPlayEffect Green Temp


# -----------------------------------------------------------------------------------------------------
# [01] GOLD
# -----------------------------------------------------------------------------------------------------
Show
\tBaseType == "Gold"
\tStackSize >= 500
\tSetFontSize 34
\tSetTextColor 245 220 90 255
\tSetBorderColor 180 155 50

Show
\tBaseType == "Gold"
\tSetFontSize 26
\tSetTextColor 210 190 60 220
\tSetBorderColor 110 100 40


# -----------------------------------------------------------------------------------------------------
# [02] UNCUT GEMS (substring match: PoE2 BaseType includes level suffix)
# -----------------------------------------------------------------------------------------------------
Show
\tBaseType "Uncut Skill Gem" "Uncut Spirit Gem"
\tGemLevel >= 18
\tSetFontSize 45
\tSetTextColor 255 130 130 255
\tSetBorderColor 255 60 60
\tSetBackgroundColor 25 0 0 255
\tMinimapIcon 0 Red Star
\tPlayAlertSound 6 300
\tPlayEffect Red

Show
\tBaseType "Uncut Skill Gem" "Uncut Spirit Gem"
\tGemLevel >= 14
\tSetFontSize 42
\tSetTextColor 20 240 240 255
\tSetBorderColor 20 240 240
\tSetBackgroundColor 0 15 25 255
\tMinimapIcon 1 Cyan Triangle
\tPlayAlertSound 2 300
\tPlayEffect Cyan

Show
\tBaseType "Uncut Skill Gem" "Uncut Spirit Gem" "Uncut Support Gem"
\tSetFontSize 38
\tSetTextColor 20 240 240 255
\tSetBorderColor 20 210 210
\tSetBackgroundColor 0 15 25 255
\tMinimapIcon 1 Cyan Triangle
\tPlayAlertSound 2 300
\tPlayEffect Cyan Temp


# -----------------------------------------------------------------------------------------------------
# [03] CURRENCY - CHASE / HIGH / USEFUL / SMALL
# -----------------------------------------------------------------------------------------------------
Show
\tBaseType == "Mirror of Kalandra" "Divine Orb" "Fracturing Orb" "Hinekora's Lock" "Orb of Extraction" "Perfect Chaos Orb" "Perfect Exalted Orb" "Perfect Jeweller's Orb" "Vaal Cultivation Orb"
\tSetFontSize 45
\tSetTextColor 255 60 60 255
\tSetBorderColor 255 60 60
\tSetBackgroundColor 35 0 0 255
\tMinimapIcon 0 Red Star
\tPlayAlertSound 6 300
\tPlayEffect Red

Show
\tBaseType == "Exalted Orb" "Greater Exalted Orb" "Chaos Orb" "Greater Chaos Orb" "Orb of Annulment" "Orb of Chance" "Vaal Orb" "Greater Regal Orb" "Perfect Regal Orb" "Gemcutter's Prism" "Greater Jeweller's Orb"
\tSetFontSize 41
\tSetTextColor 255 220 130 255
\tSetBorderColor 255 180 60
\tSetBackgroundColor 25 15 0 255
\tMinimapIcon 1 Yellow Circle
\tPlayAlertSound 2 300
\tPlayEffect Yellow Temp

Show
\tBaseType == "Regal Orb" "Orb of Alchemy" "Glassblower's Bauble" "Artificer's Orb" "Lesser Jeweller's Orb" "Orb of Transmutation" "Greater Orb of Transmutation" "Perfect Orb of Transmutation" "Orb of Augmentation" "Greater Orb of Augmentation" "Perfect Orb of Augmentation"
\tSetFontSize 36
\tSetTextColor 230 230 230 255
\tSetBorderColor 170 170 170
\tSetBackgroundColor 0 0 0 255
\tMinimapIcon 2 White Circle

Show
\tBaseType == "Scroll of Wisdom" "Armourer's Scrap" "Blacksmith's Whetstone" "Transmutation Shard" "Regal Shard" "Artificer's Shard" "Alchemy Shard" "Chance Shard"
\tSetFontSize 25
\tSetTextColor 145 145 145 220
\tSetBorderColor 75 75 75


# -----------------------------------------------------------------------------------------------------
# [04] ESSENCES / FRAGMENTS / TABLETS / RUNES / OMENS / KEYS
# -----------------------------------------------------------------------------------------------------
Show
\tClass == "Stackable Currency"
\tBaseType "Essence of"
\tSetFontSize 37
\tSetTextColor 120 245 255 255
\tSetBorderColor 60 200 230
\tSetBackgroundColor 0 18 28 255
\tMinimapIcon 2 Cyan Diamond

Show
\tClass == "Map Fragments" "Tablet"
\tSetFontSize 38
\tSetTextColor 220 220 255 255
\tSetBorderColor 150 150 220
\tSetBackgroundColor 0 0 20 255
\tMinimapIcon 2 White Diamond

Show
\tClass == "Augment"
\tBaseType "Perfect " "Soul Core" "Idol" "Masterwork" "Amanamu's" "Breath of" "Carved " "Citaqualotl's" "Countess " "Emergent " "Farrul's" "Katla's" "Medved's"
\tSetFontSize 43
\tSetTextColor 140 255 180 255
\tSetBorderColor 80 255 140
\tSetBackgroundColor 0 35 15 255
\tMinimapIcon 1 Green Star
\tPlayAlertSound 2 300
\tPlayEffect Green

Show
\tClass == "Augment"
\tBaseType "Greater "
\tSetFontSize 40
\tSetTextColor 160 255 200 255
\tSetBorderColor 90 230 150
\tSetBackgroundColor 0 25 12 255
\tMinimapIcon 1 Green Square
\tPlayAlertSound 2 300
\tPlayEffect Green Temp

Show
\tClass == "Augment"
\tSetFontSize 36
\tSetTextColor 160 255 200 255
\tSetBorderColor 90 200 140
\tSetBackgroundColor 0 18 10 255
\tMinimapIcon 2 Green Square

Show
\tClass == "Omen" "Pinnacle Keys" "Vault Keys" "Expedition Logbook" "Incubators"
\tSetFontSize 38
\tSetTextColor 225 190 255 255
\tSetBorderColor 170 120 240
\tSetBackgroundColor 15 0 25 255
\tMinimapIcon 1 Purple Hexagon
\tPlayAlertSound 2 300


# -----------------------------------------------------------------------------------------------------
# [05] WAYSTONES / JEWELS / CUT GEMS / RELICS
# -----------------------------------------------------------------------------------------------------
Show
\tClass == "Waystones"
\tWaystoneTier >= 16
\tSetFontSize 43
\tSetTextColor 255 200 120 255
\tSetBorderColor 255 160 60
\tSetBackgroundColor 30 15 0 255
\tMinimapIcon 0 Orange Kite
\tPlayAlertSound 3 300
\tPlayEffect Orange

Show
\tClass == "Waystones"
\tWaystoneTier >= 13
\tSetFontSize 40
\tSetTextColor 255 225 140 255
\tSetBorderColor 240 180 60
\tSetBackgroundColor 25 18 0 255
\tMinimapIcon 1 Yellow Kite
\tPlayAlertSound 2 300
\tPlayEffect Yellow Temp

Show
\tClass == "Waystones"
\tSetFontSize 36
\tSetTextColor 235 220 180 255
\tSetBorderColor 190 170 110
\tSetBackgroundColor 18 15 5 255
\tMinimapIcon 2 White Kite
\tPlayEffect White Temp

Show
\tClass == "Jewels"
\tSetFontSize 40
\tSetTextColor 120 230 255 255
\tSetBorderColor 80 200 255
\tSetBackgroundColor 0 20 35 255
\tMinimapIcon 1 Blue Diamond
\tPlayAlertSound 2 300

# Flasks / Charms: grader has dedicated scoring (magic) and ilvl 81+ craft-base
# value only for Normal Ultimate flasks / Normal charms (lower flask bases at
# ilvl 81+ are grader-C, so do not highlight them as craft bases).
Show
\tClass == "Life Flasks" "Mana Flasks" "Charms"
\tRarity Magic
\tSetFontSize 38
\tSetTextColor 170 255 200 255
\tSetBorderColor 90 220 150
\tSetBackgroundColor 0 25 12 255
\tMinimapIcon 2 Green Diamond

Show
\tClass == "Life Flasks" "Mana Flasks"
\tBaseType "Ultimate"
\tItemLevel >= 81
\tSetFontSize 35
\tSetTextColor 200 240 220 255
\tSetBorderColor 110 190 150
\tSetBackgroundColor 0 18 10 255

Show
\tClass == "Charms"
\tItemLevel >= 81
\tSetFontSize 35
\tSetTextColor 200 240 220 255
\tSetBorderColor 110 190 150
\tSetBackgroundColor 0 18 10 255

Show
\tClass == "Relics"
\tSetFontSize 34
\tSetTextColor 200 220 255 255
\tSetBorderColor 120 150 200
\tSetBackgroundColor 0 10 25 255

Show
\tClass == "Skill Gems" "Support Gems"
\tSetFontSize 32
\tSetTextColor 150 220 220 255
\tSetBorderColor 90 150 150


# -----------------------------------------------------------------------------------------------------
# [06] UNIQUES - ALWAYS HIGHLIGHTED
# -----------------------------------------------------------------------------------------------------
Show
\tRarity Unique
\tSetFontSize 44
\tSetTextColor 255 140 50 255
\tSetBorderColor 255 120 20
\tSetBackgroundColor 35 12 0 255
\tMinimapIcon 1 Brown Star
\tPlayAlertSound 1 300
\tPlayEffect Brown


# -----------------------------------------------------------------------------------------------------
# [07] UNIDENTIFIED TIERED RARES (PoE2 Tier 3-5)
# -----------------------------------------------------------------------------------------------------
Show
\tRarity Rare
\tUnidentifiedItemTier >= 4
\tSetFontSize 42
\tSetTextColor 255 245 120 255
\tSetBorderColor 255 215 0
\tSetBackgroundColor 35 28 0 255
\tMinimapIcon 1 Yellow Star
\tPlayAlertSound 2 300
\tPlayEffect Yellow Temp

Show
\tRarity Rare
\tUnidentifiedItemTier >= 3
\tSetFontSize 38
\tSetTextColor 255 235 120 255
\tSetBorderColor 235 190 40
\tSetBackgroundColor 25 20 0 255
\tMinimapIcon 2 Yellow Triangle


# -----------------------------------------------------------------------------------------------------
# [08] ALL-CLASS TOP BASES (31 CLASSES FROM poe2db 1.0)
# -----------------------------------------------------------------------------------------------------
# Rare Accessories (Rings / Amulets / Belts)
Show
\tRarity Rare
\tClass == "Rings" "Amulets" "Belts"
\tSetFontSize 40
\tSetTextColor 255 235 110 255
\tSetBorderColor 255 200 40
\tSetBackgroundColor 30 24 0 255
\tMinimapIcon 1 Yellow Circle

# Rare Top Weapons / Armours / Offhands
Show
\tRarity Rare
\tBaseType == {gear_str}
\tSetFontSize 39
\tSetTextColor 255 235 110 255
\tSetBorderColor 240 195 50
\tSetBackgroundColor 26 20 0 255
\tMinimapIcon 2 Yellow Square

# Unidentified Magic / Rare below tier 3: grader holds these at B
# (indeterminate) instead of discarding, so never dim them as low bases.
Show
\tRarity Magic Rare
\tIdentified False
\tSetFontSize 36
\tSetTextColor 255 235 140 255
\tSetBorderColor 220 185 70
\tSetBackgroundColor 28 22 0 255
\tMinimapIcon 2 Yellow Triangle

# 1 Socket on Normally Socketless Slots: grader B floor (separable value),
# e.g. corrupted ring/amulet/belt/quiver with a socket.
Show
\tClass == "Rings" "Amulets" "Belts" "Quivers"
\tSockets >= 1
\tSetFontSize 38
\tSetTextColor 190 255 235 255
\tSetBorderColor 70 220 190
\tSetBackgroundColor 0 28 22 255
\tMinimapIcon 2 Green Circle

# Magic / Normal High-ilvl Crafting Top Bases (ilvl >= 81)
Show
\tRarity Normal Magic
\tItemLevel >= 81
\tBaseType == {gear_str}
\tSetFontSize 35
\tSetTextColor 245 245 255 255
\tSetBorderColor 120 210 255
\tSetBackgroundColor 10 20 35 255
\tMinimapIcon 2 Blue Triangle

{cut_blocks}# Magic / Normal Top Accessories (Rings / Amulets / Belts)
Show
\tRarity Normal Magic
\tBaseType == {acc_str}
\tSetFontSize 32
\tSetTextColor 200 225 255 255
\tSetBorderColor 100 165 230
\tSetBackgroundColor 8 15 28 255

# 2+ Socketed Gear (Salvage / Crafting)
Show
\tSockets >= 2
\tSetFontSize 35
\tSetTextColor 225 235 255 255
\tSetBorderColor 170 200 255
\tSetBackgroundColor 10 15 28 240
\tMinimapIcon 2 White Circle
\tPlayEffect White Temp

# Quality Gear (Salvage for Whetstone / Scrap / Etcher)
Show
\tQuality >= 15
\tSetFontSize 36
\tSetTextColor 220 240 255 255
\tSetBorderColor 180 220 255
\tSetBackgroundColor 10 20 35 245
\tMinimapIcon 2 White Square
\tPlayEffect White Temp

Show
\tQuality >= 5
\tSetFontSize 32
\tSetTextColor 195 220 245 245
\tSetBorderColor 130 165 200
\tSetBackgroundColor 8 14 24 230


# -----------------------------------------------------------------------------------------------------
# [09] FALLBACKS - NEVER HIDE, ONLY DE-EMPHASIZE LOW BASES
# -----------------------------------------------------------------------------------------------------
Show
\tRarity Rare
\tSetFontSize {low_rare_font}
\tSetTextColor 230 205 110 235
\tSetBorderColor 140 120 60
\tSetBackgroundColor 10 10 10 220

Show
\tRarity Magic
\tSetFontSize {low_magic_font}
\tSetTextColor 130 155 215 190
\tSetBorderColor 65 80 120 170
\tSetBackgroundColor 0 0 10 160

Show
\tRarity Normal
\tSetFontSize {low_normal_font}
\tSetTextColor 165 165 165 170
\tSetBorderColor 70 70 70 140
\tSetBackgroundColor 0 0 0 140
"""


def main() -> None:
    gear_bases, acc_bases = load_top_bases()
    print(f"Loaded {len(gear_bases)} gear top bases, {len(acc_bases)} accessory top bases")
    FILTERS_DIR.mkdir(parents=True, exist_ok=True)
    for mode, fname in [
        ("endgame", "poe2-all-classes-endgame.filter"),
        ("transition", "poe2-all-classes-transition.filter"),
    ]:
        out = FILTERS_DIR / fname
        text = build_filter(mode, gear_bases, acc_bases)
        assert text.isascii(), f"Non-ASCII character in {fname}"
        out.write_text(text, encoding="ascii")
        print(f"Wrote {out} ({len(text)} bytes)")


if __name__ == "__main__":
    main()
