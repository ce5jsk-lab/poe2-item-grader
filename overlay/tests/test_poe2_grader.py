# -*- coding: utf-8 -*-
"""poe2_grader 단위 테스트.

실행:
    cd poe2-item-grader && python3 -m unittest discover -s overlay/tests -v
"""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
OVERLAY = os.path.dirname(HERE)
ROOT = os.path.dirname(OVERLAY)
sys.path.insert(0, OVERLAY)

import poe2_grader as G  # noqa: E402


def realize(text, mode="mid"):
    """poe2db 티어 문구의 `(lo—hi)` 를 실제 굴림값처럼 바꿔 클립보드 문구를 만든다."""
    def fmt(v):
        return str(int(round(v))) if abs(v - round(v)) < 1e-9 else ("%.1f" % v)

    def repl(m):
        lo, hi = float(m.group(1)), float(m.group(2))
        v = {"mid": (lo + hi) / 2, "hi": hi, "lo": lo}[mode]
        return fmt(v)

    return re.sub(r"\(([0-9.]+)—([0-9.]+)\)", repl, text)


class GraderTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-draft.json"))

    # --- 도우미 ---------------------------------------------------------
    def tier_text(self, canonical, variant, family, tier, substr=None, mode="hi"):
        fr = self.rules.classes[canonical]["variants"][variant]["families"][family]
        cands = [t for t in fr["tiers"] if t["tier"] == tier]
        if substr:
            cands = [t for t in cands if substr in t["kr"]]
        self.assertTrue(cands, "no tier %s %s %s" % (canonical, family, tier))
        return realize(cands[0]["kr"], mode)

    def build_item(self, item_class, rarity, base, ilvl, mods, corrupted=False, fractured=False, requires="Level 76, 163 Dex", name="Doom Song", extra_before_mods=None):
        lines = ["Item Class: %s" % item_class, "Rarity: %s" % rarity, name, base]
        lines += ["--------", "Requires: %s" % requires, "--------"]
        if extra_before_mods:
            lines += extra_before_mods
        lines += ["Item Level: %d" % ilvl, "--------"]
        lines += mods
        if fractured:
            lines += ["--------", "Fractured"]
        if corrupted:
            lines += ["--------", "Corrupted"]
        return "\n".join(lines)


class ParseTests(GraderTestBase):
    def test_parse_korean_labels(self):
        text = "\n".join(
            [
                "아이템 종류: 활",
                "희귀도: 희귀",
                "파멸의 노래",
                "광신도 활",
                "--------",
                "요구 사항: 레벨 79, 163 민첩",
                "--------",
                "아이템 레벨: 82",
                "--------",
                "물리 피해: 120-260",
                "물리 피해 172% 증가",
                "물리 피해 30~50 추가",
                "타락함",
            ]
        )
        item = G.parse_item_text(text)
        self.assertEqual(item["item_class"], "활")
        self.assertEqual(item["rarity"], "rare")
        self.assertEqual(item["item_level"], 82)
        self.assertTrue(item["corrupted"])
        self.assertEqual(item["name"], "파멸의 노래")
        self.assertEqual(item["base"], "광신도 활")
        # 속성 줄(콜론 포함)은 제외되고 모드 줄만 남는다
        self.assertEqual(item["mod_lines"], ["물리 피해 172% 증가", "물리 피해 30~50 추가"])

    def test_parse_english_labels(self):
        text = self.build_item(
            "Bows",
            "Rare",
            "Fanatic Bow",
            82,
            ["175% increased Physical Damage", "32~51 to 66 added Physical Damage"],
            corrupted=True,
        )
        item = G.parse_item_text(text)
        self.assertEqual(item["item_class"], "Bows")
        self.assertEqual(item["rarity"], "rare")
        self.assertEqual(item["item_level"], 82)
        self.assertTrue(item["corrupted"])
        self.assertEqual(len(item["mod_lines"]), 2)

    def test_strip_annotations(self):
        self.assertEqual(G.strip_annotation("175% increased Physical Damage (augmented)"), "175% increased Physical Damage")
        self.assertEqual(G.strip_annotation("냉기 저항 +45% (implicit)"), "냉기 저항 +45%")
        # 숫자가 든 괄호는 주석이 아니므로 보존
        self.assertEqual(G.strip_annotation("물리 피해 (170—179)% 증가"), "물리 피해 (170—179)% 증가")

    def test_looks_like_item_text(self):
        good = self.build_item("Bows", "Rare", "Fanatic Bow", 82, ["물리 피해 172% 증가"])
        self.assertTrue(G.looks_like_item_text(good))
        self.assertFalse(G.looks_like_item_text("https://example.com"))
        self.assertFalse(G.looks_like_item_text("그냥 텍스트입니다"))

    def test_english_mod_lines_match(self):
        en = self.rules.classes["Bows"]["variants"]["Bows"]["families"]
        phys_en = realize(en["LocalPhysicalDamagePercent"]["tiers"][0]["en"], "hi")
        flat_en = realize(en["PhysicalDamage"]["tiers"][0]["en"], "hi")
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, [phys_en, flat_en])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        fams = {m["family"] for m in res["matches"]}
        self.assertIn("LocalPhysicalDamagePercent", fams)
        self.assertIn("PhysicalDamage", fams)

    def test_unsupported_class(self):
        text = self.build_item("Relics", "Rare", "Some Relic", 82, ["x 1"])  # 플라스크는 전용 판정 대상
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "?")


class CorruptedFracturedTests(GraderTestBase):
    def make_good_bow(self, corrupted=False, fractured=False):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 2),
        ]
        return self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods, corrupted=corrupted, fractured=fractured)

    def test_corrupted_blocks_crafting(self):
        res = G.grade_item(self.make_good_bow(corrupted=True), self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertTrue(res["blocked"])
        self.assertIn("타락(제작 불가)", res["craft_badges"])
        self.assertIn("타락(제작 불가)", res["reasons"][0])
        for a in res["actions"]:
            self.assertNotIn("후보", a)
        self.assertIn("추천 안 함", res["actions"][0])

    def test_fractured_keeps_grade_and_allows_crafting(self):
        res = G.grade_item(self.make_good_bow(fractured=True), self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertFalse(res.get("blocked", False))
        self.assertIn("분열(제작 가능)", res["craft_badges"])
        self.assertIn("분열(제작 가능)", res["grade_label"])

    def test_korean_타락함_and_타락_line(self):
        for tag in ("타락함", "타락"):
            text = self.make_good_bow().replace("Item Class: Bows", "아이템 종류: 활").replace("Rarity: Rare", "희귀도: 희귀")
            text += "\n--------\n" + tag
            res = G.grade_item(text, self.rules)
            self.assertEqual(res["grade"], "S")
            self.assertTrue(res["blocked"])
            self.assertIn("타락(제작 불가)", res["craft_badges"])

    def test_fractured_annotation_on_mod_line(self):
        # 모드 줄 끝에 (fractured) 주석이 붙는 형태도 분열 배지로 잡고, 등급·모드 매칭·제작 가능 유지
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1) + " (fractured)",
            self.tier_text("Bows", "Bows", "PhysicalDamage", 2, mode="lo"),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertFalse(res.get("blocked", False))
        self.assertTrue(any("분열(" in b and "고정" in b for b in res["craft_badges"]))
        self.assertIn("LocalPhysicalDamagePercent", [m["family"] for m in res["matches"]])


class MagicBranchTests(GraderTestBase):
    def test_magic_one_line_core_t1_augment(self):
        mods = [self.tier_text("Wands", "Wands", "IncreaseSocketedGemLevel", 1, substr="화염")]
        text = self.build_item("Wands", "Magic", "Runic Fork", 80, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertTrue(any("확장" in a for a in res["actions"]))
        self.assertIsNotNone(res["essence"])

    def test_magic_one_line_non_core_is_c(self):
        mods = [self.tier_text("Bows", "Bows", "Dexterity", 1)]
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIn("버림", res["actions"][0])

    def test_magic_two_line_combo_s(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            # PhysicalDamage T2는 T1(26—39)/(44—66)·T3(16—24)/(28—42)과 겹치므로 T2 전용 값 25~43 사용
            "물리 피해 25~43 추가",
        ]
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertTrue(any("제왕" in a and "에센스" in a for a in res["actions"]))

    def test_magic_two_line_t2_t2_a(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2, mode="lo"),
            "물리 피해 25~43 추가",
        ]
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertTrue(any("에센스" in a or "제왕" in a for a in res["actions"]))

    def test_magic_two_line_core_t1_plus_live_a(self):
        mods = [
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
            self.tier_text("Bows", "Bows", "Dexterity", 2),
        ]
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")

    def test_magic_two_line_dead_second_b(self):
        # LightRadiusAndAccuracy 는 클립보드에서 2줄(하이브리드)로 나온다
        lr = self.tier_text("Bows", "Bows", "LightRadiusAndAccuracy", 1).split(" / ")
        mods = [self.tier_text("Bows", "Bows", "PhysicalDamage", 1)] + lr
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(any(m["family"] == "LightRadiusAndAccuracy" for m in res["matches"]))


class RareGradeTests(GraderTestBase):
    def test_rare_s_physical_combo(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 2),
            self.tier_text("Bows", "Bows", "CriticalStrikeChanceIncrease", 1),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertTrue(any("엑잘" in a for a in res["actions"]))
        self.assertIn("코어 조합 성립", " ".join(res["reasons"]))

    def test_rare_t2_t2_combo_is_a(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2, mode="lo"),
            "물리 피해 25~43 추가",
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertIn("T2+T2", " ".join(res["reasons"]))

    def test_rare_a_t1_plus_live_support(self):
        mods = [
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 1),
            self.tier_text("Helmets", "Helmets_str", "Strength", 2),
        ]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")

    def test_rare_c_no_core(self):
        mods = [
            self.tier_text("Helmets", "Helmets_str", "LightRadiusAndAccuracy", 1),
            self.tier_text("Helmets", "Helmets_str", "ItemFoundRarityIncrease", 1),
        ]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIn("버림", res["actions"][0])

    def test_rare_b_core_low_tier(self):
        mods = [
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 4, mode="lo"),
            self.tier_text("Helmets", "Helmets_str", "FireResistance", 4, mode="lo"),
        ]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")

    def test_ilvl_below_gate_caps_to_b(self):
        mods = [
            self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2, mode="lo"),
            self.tier_text("Boots", "Boots_dex", "IncreasedLife", 1),
        ]
        text = self.build_item("Boots", "Rare", "Drakeskin Boots", 65, mods, requires="Level 80, 108 Dex")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(any("ilvl" in r for r in res["reasons"]))

    def test_hybrid_mod_matching(self):
        # 하이브리드: 물리 피해%+정확도 (한 접두) + 플랫 물리 T1 → 코어 조합 S
        mods = [
            self.tier_text("Bows", "Bows", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating", 1).split(" / ")[0],
            self.tier_text("Bows", "Bows", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating", 1).split(" / ")[1],
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        fams = [m["family"] for m in res["matches"]]
        self.assertEqual(fams.count("LocalIncreasedPhysicalDamagePercentAndAccuracyRating"), 1)
        self.assertTrue(res["matches"][0]["hybrid"])
        self.assertEqual(res["grade"], "S")

    def test_standalone_amulet_skill(self):
        mods = [
            self.tier_text("Amulets", "Amulets", "IncreaseSocketedGemLevel", 1, substr="모든 주문 스킬"),
            self.tier_text("Amulets", "Amulets", "FireResistance", 2, mode="lo"),
        ]
        text = self.build_item("Amulets", "Rare", "Stellar Amulet", 80, mods, requires="Level 25")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertIn("단독 S급", " ".join(res["reasons"]))

    def test_standalone_ring_cast_speed(self):
        mods = [
            self.tier_text("Rings", "Rings", "IncreasedCastSpeed", 1),
            self.tier_text("Rings", "Rings", "ManaRegeneration", 2, mode="lo"),
        ]
        text = self.build_item("Rings", "Rare", "Vitalic Ring", 75, mods, requires="Level 40")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertIn("단독 S급", " ".join(res["reasons"]))

    def test_standalone_boots_move_speed_t1(self):
        mods = [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 1)]
        text = self.build_item("Boots", "Rare", "Drakeskin Boots", 82, mods, requires="Level 80, 108 Dex")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertIn("단독 S급", " ".join(res["reasons"]))

    def test_non_top_base_downgrades_s_to_a(self):
        # 하위 베이스(요구 레벨 1) 활 + T1+T1 조합 → S→A 조정
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ]
        text = self.build_item("Bows", "Rare", "Crude Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertIn("상위 엔드게임 베이스가 아니어서", " ".join(res["reasons"]))


class RarityAndVariantTests(GraderTestBase):
    def test_normal_top_base_hold(self):
        text = self.build_item("Bows", "Normal", "Fanatic Bow", 82, [])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIn("보관", res["actions"][0])

    def test_normal_low_base_vendor(self):
        text = self.build_item("Bows", "Normal", "Crude Bow", 10, [])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")

    def test_unique_not_graded(self):
        text = self.build_item("Bows", "Unique", "Windripper", 82, ["some line 1"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "고유")

    def test_variant_resolution_korean_and_english(self):
        kr_text = self.build_item("Gloves", "Rare", "거대한 미트", 82, [self.tier_text("Gloves", "Gloves_str", "IncreasedLife", 1)], requires="Level 80, 101 힘")
        res = G.grade_item(kr_text, self.rules)
        self.assertEqual(res["variant"], "Gloves_str")
        int_text = self.build_item("Gloves", "Rare", "Sirenscale Gloves", 82, [self.tier_text("Gloves", "Gloves_int", "IncreasedLife", 1)], requires="Level 80, 101 Int")
        res = G.grade_item(int_text, self.rules)
        self.assertEqual(res["variant"], "Gloves_int")

    def test_variant_resolution_by_requires(self):
        # 베이스 이름을 모를 때 요구 능력치로 추정(민첩/지능 → dex_int)
        text = self.build_item("Gloves", "Rare", "Unknown Base", 82, [self.tier_text("Gloves", "Gloves_dex_int", "IncreasedLife", 1)], requires="Level 80, 55 Dex, 55 Int")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["variant"], "Gloves_dex_int")


class RulesIntegrityTests(GraderTestBase):
    def test_all_classes_present(self):
        idx = self.rules.class_index
        for name in ["Bows", "Crossbows", "Spears", "Quarterstaves", "One Hand Swords", "Two Hand Swords", "One Hand Axes", "Two Hand Axes", "One Hand Maces", "Two Hand Maces", "Claws", "Daggers", "Flails", "Wands", "Staves", "Sceptres", "Quivers", "Tower Shields", "Targes", "Bucklers", "Crest Shields", "Foci", "Gloves", "Boots", "Body Armours", "Helmets", "Amulets", "Rings", "Belts"]:
            self.assertIn(name, idx)
            cls = self.rules.classes[name]
            self.assertGreaterEqual(len(cls["variants"]), 1)
            for slug, v in cls["variants"].items():
                self.assertGreater(len(v["families"]), 0, name)
                self.assertTrue(v["top_bases"], name)
                self.assertIsNotNone(v["ilvl_cut"]["core_t1"], name)

    def test_core_and_combo_families_exist_somewhere(self):
        for name, cls in self.rules.classes.items():
            all_fams = set()
            for v in cls["variants"].values():
                all_fams |= set(v["families"].keys())
            for fam in cls["core_families"]:
                self.assertIn(fam, all_fams, "%s core %s" % (name, fam))
            for combo in cls["combos"]:
                for req in combo["families"]:
                    opts = req if isinstance(req, list) else [req]
                    self.assertTrue(any(o in all_fams for o in opts), "%s combo %s %s" % (name, combo["name"], opts))
            for s in cls["standalone_s"]:
                self.assertIn(s["family"], all_fams, "%s standalone %s" % (name, s["family"]))

    def test_no_core_family_missing_from_variant(self):
        """변형별 코어 패밀리(variant.core_families)는 그 변형의 패밀리에 모두 존재해야 한다."""
        for name, cls in self.rules.classes.items():
            for slug, v in cls["variants"].items():
                miss = set(v.get("core_families") or []) - set(v["families"].keys())
                self.assertFalse(miss, "%s/%s missing core: %s" % (name, slug, sorted(miss)))
                self.assertTrue(v.get("core_families"), name)

    def test_essential_tier_data_spot_checks(self):
        # poe2db 1.0 실측값: 활 물리% T1 170~179 iLvl82, T2 155~169 iLvl75
        fr = self.rules.classes["Bows"]["variants"]["Bows"]["families"]["LocalPhysicalDamagePercent"]
        self.assertEqual((fr["tiers"][0]["tier"], fr["tiers"][0]["ilvl"]), (1, 82))
        self.assertIn("(170—179)", fr["tiers"][0]["kr"])
        self.assertEqual((fr["tiers"][1]["tier"], fr["tiers"][1]["ilvl"]), (2, 75))
        self.assertIn("(155—169)", fr["tiers"][1]["kr"])
        # 장화 이속 T1 35% iLvl82, T2 30% iLvl65
        mv = self.rules.classes["Boots"]["variants"]["Boots_str"]["families"]["MovementVelocity"]
        self.assertEqual((mv["tiers"][0]["ilvl"], mv["tiers"][0]["kr"]), (82, "이동 속도 35% 증가"))
        self.assertEqual((mv["tiers"][1]["ilvl"], mv["tiers"][1]["kr"]), (65, "이동 속도 30% 증가"))
        # 원소 저항 T1 41~45 iLvl82
        fr = self.rules.classes["Helmets"]["variants"]["Helmets_str"]["families"]["FireResistance"]
        self.assertEqual((fr["tiers"][0]["ilvl"], fr["tiers"][0]["kr"]), (82, "화염 저항 +(41—45)%"))
        # 마법봉 +스킬: 원소 주문 +4 T1 @75, 모든 주문 +3 T2 @60
        gem = self.rules.classes["Wands"]["variants"]["Wands"]["families"]["IncreaseSocketedGemLevel"]
        t1_texts = [t["kr"] for t in gem["tiers"] if t["tier"] == 1]
        t2_texts = [t["kr"] for t in gem["tiers"] if t["tier"] == 2]
        self.assertTrue(any("+4" in x for x in t1_texts))
        self.assertIn("모든 주문 스킬 레벨 +3", t2_texts)
        # 목걸이 +스킬 T1 모두 +3 @75
        am = self.rules.classes["Amulets"]["variants"]["Amulets"]["families"]["IncreaseSocketedGemLevel"]
        self.assertTrue(all(t["ilvl"] == 75 for t in am["tiers"] if t["tier"] == 1))


class CliTests(unittest.TestCase):
    def test_cli_text_mode(self):
        rules_path = os.path.join(ROOT, "rules", "rules-draft.json")
        text = "\n".join(
            [
                "Item Class: Bows",
                "Rarity: Rare",
                "Doom Song",
                "Fanatic Bow",
                "--------",
                "Requires: Level 79, 163 Dex",
                "--------",
                "Item Level: 82",
                "--------",
                "물리 피해 175% 증가",
                "물리 피해 32~55 추가",
            ]
        )
        out = subprocess.run(
            [sys.executable, os.path.join(OVERLAY, "poe2_grader.py"), "--rules", rules_path, "--stdin"],
            input=text,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("등급: S", out.stdout)


class CtrlAltCParserTests(GraderTestBase):
    """Ctrl+Alt+C 고급 복사 포맷(헤더·정확 티어·태그·하이브리드·굴림 범위 표기)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sample_path = os.path.join(ROOT, "docs", "sample-ctrl-alt-c.txt")
        with open(cls.sample_path, encoding="utf-8") as f:
            cls.sample_text = f.read()

    def test_parse_mod_header(self):
        h = G.parse_mod_header('{ 접두어 속성 부여 "무상한" (등급: 4) — 회피, 에너지 보호막 }')
        self.assertIsNotNone(h)
        self.assertEqual(h["affix"], "prefix")
        self.assertEqual(h["name"], "무상한")
        self.assertEqual(h["tier"], 4)
        self.assertEqual(h["tags"], ["회피", "에너지 보호막"])
        h2 = G.parse_mod_header('{ 접미어 속성 부여 "- 실력" (등급: 2) }')
        self.assertEqual((h2["affix"], h2["name"], h2["tier"], h2["tags"]), ("suffix", "- 실력", 2, []))
        # 영문 클라이언트 등가 헤더
        h3 = G.parse_mod_header('{ Prefix Modifier "Radiant" (Tier: 4) — Evasion, Energy Shield }')
        self.assertEqual((h3["affix"], h3["tier"], h3["tags"]), ("prefix", 4, ["Evasion", "Energy Shield"]))
        # 일반 모드 줄은 헤더가 아니다
        self.assertIsNone(G.parse_mod_header("회피 및 에너지 보호막 78% 증가"))

    def test_inline_range_parsing(self):
        self.assertEqual(G.strip_inline_ranges("회피 및 에너지 보호막 78(68-79)% 증가"), "회피 및 에너지 보호막 78% 증가")
        self.assertEqual(G.strip_inline_ranges("생명력 최대치 +34(30-39)"), "생명력 최대치 +34")
        self.assertEqual(G.strip_inline_ranges("냉기 저항 +28(26-30)%"), "냉기 저항 +28%")
        r = G.extract_inline_ranges("회피 및 에너지 보호막 78(68-79)% 증가")
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["value"], r[0]["min"], r[0]["max"]), (78.0, 68.0, 79.0))
        r2 = G.extract_inline_ranges("생명력 최대치 +34(30-39)")
        self.assertEqual((r2[0]["value"], r2[0]["min"], r2[0]["max"]), (34.0, 30.0, 39.0))

    def test_parse_sample_blocks(self):
        item = G.parse_item_text(self.sample_text)
        self.assertEqual(item["copy_mode"], "ctrl_alt_c")
        self.assertEqual(item["item_class"], "갑옷")
        self.assertEqual(item["rarity"], "rare")
        self.assertEqual(item["item_level"], 57)
        self.assertEqual(item["name"], "망각 망토")
        self.assertEqual(item["base"], "은밀한 재킷")
        self.assertTrue(not item["corrupted"] and not item["fractured"])
        groups = item["mod_groups"]
        self.assertEqual(len(groups), 6)
        self.assertEqual([g["affix"] for g in groups], ["prefix", "prefix", "prefix", "suffix", "suffix", "suffix"])
        self.assertEqual([g["tier"] for g in groups], [4, 11, 6, 4, 5, 2])
        self.assertEqual(groups[0]["name"], "무상한")
        self.assertEqual(groups[0]["tags"], ["회피", "에너지 보호막"])
        self.assertEqual(groups[1]["name"], "혈액 과다의")
        self.assertEqual(groups[1]["tags"], ["생명력"])
        # 3번째 블록: 2줄 하이브리드 묶음
        self.assertEqual(groups[2]["name"], "실프의")
        self.assertEqual(groups[2]["tags"], ["회피", "에너지 보호막"])
        self.assertEqual(len(groups[2]["lines"]), 2)
        self.assertEqual(groups[3]["name"], "- 바다코끼리")
        self.assertEqual(groups[3]["tags"], ["원소", "냉기", "저항"])
        self.assertEqual(groups[5]["name"], "- 실력")
        self.assertEqual(groups[5]["tags"], [])
        # 굴림값과 범위 표기
        self.assertEqual(groups[0]["ranges"][0][0]["value"], 78.0)
        self.assertEqual((groups[0]["ranges"][0][0]["min"], groups[0]["ranges"][0][0]["max"]), (68.0, 79.0))
        self.assertEqual(groups[1]["ranges"][0][0]["min"], 30.0)
        self.assertEqual(groups[3]["ranges"][0][0]["max"], 30.0)
        # 매칭용 모드 줄은 범위 표기가 제거된 형태
        self.assertEqual(item["mod_lines"][0], "회피 및 에너지 보호막 78% 증가")
        self.assertEqual(item["mod_lines"][1], "생명력 최대치 +34")
        self.assertIn("능력치 요구사항 30% 감소", item["mod_lines"])

    def test_grade_sample_exact_tiers_and_hybrid(self):
        res = G.grade_item(self.sample_text, self.rules)
        self.assertEqual(res["copy_mode"], "ctrl_alt_c")
        self.assertEqual(res["canonical_class"], "Body Armours")
        self.assertEqual(res["variant"], "Body_Armours_dex_int")
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(len(res["matches"]), 6)
        expected = {
            "DefencesPercent": (4, False, "prefix", 1),
            "IncreasedLife": (11, False, "prefix", 1),
            "BaseLocalDefences": (6, True, "prefix", 2),
            "ColdResistance": (4, False, "suffix", 1),
            "FireResistance": (5, False, "suffix", 1),
            "LocalAttributeRequirements": (2, False, "suffix", 1),
        }
        got_fams = {}
        for m in res["matches"]:
            got_fams[m["family"]] = m
            tier, hybrid, affix, nlines = expected[m["family"]]
            self.assertEqual(m["tier"], tier)
            self.assertEqual(m["hybrid"], hybrid)
            self.assertEqual(m["affix"], affix)
            self.assertEqual(len(m["lines"]), nlines)
            self.assertEqual(m["tier_source"], "ctrl_alt_c")
            self.assertTrue(m["tier_exact"])
            self.assertEqual(m["header_tier"], tier)
            self.assertFalse(m["uncertain"])
            self.assertEqual(m["alternatives"], [])
        self.assertEqual(set(got_fams), set(expected))
        self.assertEqual(got_fams["BaseLocalDefences"]["lines"], ["회피 +43", "에너지 보호막 최대치 +21"])
        # iLvl 57 < T2 컷 75, 상위 티어 아님 → B(애매·보류)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["grade_label"], "애매·보류 (B)")
        self.assertFalse(res["uncertain"])

    def test_cli_sample_output_and_wording(self):
        rules_path = os.path.join(ROOT, "rules", "rules-draft.json")
        out = subprocess.run(
            [sys.executable, os.path.join(OVERLAY, "poe2_grader.py"), "--rules", rules_path, "--stdin"],
            input=self.sample_text,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("등급: B (애매·보류 (B))", out.stdout)
        self.assertIn("방어% T4", out.stdout)
        self.assertIn("기본 방어력 T6", out.stdout)
        self.assertIn("하이브리드", out.stdout)
        self.assertIn("등급 4 '무상한'", out.stdout)
        self.assertNotIn("1엑잘", out.stdout)


class ConservativeTierTests(GraderTestBase):
    """일반 Ctrl+C 구간 겹침 시 보수적(낮은 품질) 티어 채택 + 불확정 표시."""

    def test_overlapping_tier_picks_worse_tier_and_marks_uncertain(self):
        # PhysicalDamage T1 (26—39)/(44—66), T2 (21—31)/(36—53)
        # 26~44 는 T1·T2 구간에 모두 들어간다 → 낙관 T1 대신 보수적 T2
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, ["물리 피해 26~44 추가"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(len(res["matches"]), 1)
        m = res["matches"][0]
        self.assertEqual(m["family"], "PhysicalDamage")
        self.assertEqual(m["tier"], 2)
        self.assertTrue(m["uncertain"])
        self.assertIn({"family": "PhysicalDamage", "tier": 1}, m["alternatives"])
        # 매직 1줄 코어: T1이면 A지만 보수적 T2 판정이라 B
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["uncertain"])
        self.assertTrue(any("겹침 불확정" in r for r in res["reasons"]))
        out = G.format_result(res)
        self.assertIn("불확정", out)

    def test_unique_band_has_no_uncertainty(self):
        # 39~66 은 T1 전용 구간
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, ["물리 피해 39~66 추가"])
        res = G.grade_item(text, self.rules)
        m = res["matches"][0]
        self.assertEqual(m["tier"], 1)
        self.assertFalse(m["uncertain"])
        self.assertEqual(res["grade"], "A")

    def test_overlap_downgrades_optimistic_combo(self):
        # PhysicalDamage T2를 노린 21~36 은 T3 구간과도 겹친다 → 보수적 T3
        # 낙관 T2면 T2+T2 조합 A지만, 보수적 T3로는 T2+T3 조합 불성립 → B
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2, mode="lo"),
            "물리 피해 21~36 추가",
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        phys = [m for m in res["matches"] if m["family"] == "PhysicalDamage"][0]
        self.assertEqual(phys["tier"], 3)
        self.assertTrue(phys["uncertain"])
        self.assertEqual(res["grade"], "B")
        self.assertNotIn("T2+T2", " ".join(res["reasons"]))


class OutputWordingTests(GraderTestBase):
    """가격 단정 문구 제거 + S/A 시세 검색 후보 · B 애매·보류 · C 패스 문구."""

    def test_no_price_assertion_wording_in_outputs(self):
        # B(보류) 분기
        mods = [self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 4, mode="lo")]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["grade_label"], "애매·보류 (B)")
        out = G.format_result(res)
        self.assertNotIn("1엑잘", out)
        self.assertNotIn("1엑잘", json.dumps(res, ensure_ascii=False))
        self.assertIn("애매·보류", out)

    def test_s_a_label_is_market_search_candidate(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            "물리 피해 25~43 추가",
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["grade_label"], "시세 검색 후보 (S)")
        self.assertIn("시세 검색 후보", G.format_result(res))
        self.assertNotIn("1엑잘", G.format_result(res))

    def test_c_label_is_pass(self):
        mods = [self.tier_text("Helmets", "Helmets_str", "LightRadiusAndAccuracy", 1)]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertEqual(res["grade_label"], "패스 (C)")
        self.assertIn("패스", res["actions"][0])


class ScoreEngineTests(GraderTestBase):
    """연속식 60% 점수제 엔진 — 2026-12-19 셰리·투들스 합의 순서/검산/상한 회귀 고정."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(os.path.join(ROOT, "docs", "sample-ctrl-alt-c.txt"), encoding="utf-8") as f:
            cls.sample_text = f.read()
        # 실제 기본 룰셋(점수제 enabled + v0.2 예외 설정 포함)으로 통합 검증할 때 쓴다.
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def score_rules(self, mutate=None):
        """점수제 등급을 켠 rules 사본(기본 룰셋은 기존 52개 회귀 보호를 위해 점수제 룰 미적용)."""
        data = json.loads(json.dumps(self.rules.data))
        data.setdefault("grading", {})["scoring"] = {"enabled": True}
        if mutate:
            mutate(data)
        return G.Rules(data)

    # --- ③ 연속식 60% 상한 검산 ---------------------------------------
    def test_support_credit_continuous_60_percent_formula(self):
        # 코어 10 + 서포트 30 → 인정 6, 총 16 = C
        self.assertAlmostEqual(G.support_credit(10, 30), 6.0)
        self.assertEqual(G.grade_from_total(10 + G.support_credit(10, 30)), "C")
        # 코어 30 + 서포트 30 → 인정 18, 총 48 = B (서포트만으로 A가 되지 않는다)
        self.assertAlmostEqual(G.support_credit(30, 30), 18.0)
        self.assertEqual(G.grade_from_total(30 + G.support_credit(30, 30)), "B")
        # 코어 0점이면 서포트 인정 0점 → C 상한
        self.assertEqual(G.support_credit(0, 30), 0.0)
        self.assertEqual(G.grade_from_total(G.support_credit(0, 30)), "C")
        # 코어 19 vs 21 + 동일 서포트(30): 경계 점프 없음 — 총점 차이 4점 이하
        t19 = 19 + G.support_credit(19, 30)
        t21 = 21 + G.support_credit(21, 30)
        self.assertLessEqual(abs(t21 - t19), 4.0)
        self.assertLessEqual(abs(round(t21) - round(t19)), 4)

    def test_low_tier_decay_and_cap_never_beat_mid_tier(self):
        # 코어 T5 4줄 → 줄마다 감쇠 + 합산 상한 8점 (중티어 T4 1줄=10점을 이기지 못한다)
        low_matches = [{"family": "Low%d" % i, "tier": 5, "hybrid": False} for i in range(4)]
        low = G.compute_score(low_matches, {"Low%d" % i for i in range(4)}, [], cfg=G.DEFAULT_SCORING)
        self.assertLessEqual(low["core"], 8.0 + 1e-9)
        mid = G.compute_score([{"family": "Mid", "tier": 4, "hybrid": False}], {"Mid"}, [], cfg=G.DEFAULT_SCORING)
        self.assertEqual(mid["core"], 10.0)
        self.assertGreater(mid["core"], low["core"])
        # 감쇠 확인: 같은 T5 2줄은 2배가 아니라 1.5배(5 + 2.5)
        two = G.compute_score(
            [{"family": "A", "tier": 5, "hybrid": False}, {"family": "B", "tier": 5, "hybrid": False}],
            {"A", "B"},
            [],
            cfg=G.DEFAULT_SCORING,
        )
        self.assertAlmostEqual(two["core"], 7.5)

    # --- ① 아키타입 1개 확정 -------------------------------------------------
    def test_default_archetype_compat_uses_existing_core_support(self):
        R = self.score_rules()
        # 코어 T4(10) + 서포트 T1 2줄(15+15=30 → 인정 6) = 총 16점 = C
        mods_c = [
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 4),
            self.tier_text("Helmets", "Helmets_str", "Intelligence", 1),
            self.tier_text("Helmets", "Helmets_str", "IncreasedMana", 1),
        ]
        text_c = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods_c, requires="Level 80, 115 Str")
        res_c = G.grade_item(text_c, R)
        self.assertEqual(res_c["grade"], "C")
        self.assertEqual(res_c["total_score"], 16)
        self.assertEqual(res_c["score"]["core"], 10.0)
        self.assertEqual(res_c["score"]["support_raw"], 30.0)
        self.assertAlmostEqual(res_c["score"]["support_credit"], 6.0)
        # 감사 5차: 기본 아키타입도 빌드 태그를 비우지 않는다.
        self.assertEqual(res_c["archetype_tag"], "기본")
        self.assertIn("16점", G.format_result(res_c))
        self.assertIn("[코어] +10", G.format_result(res_c))
        self.assertIn("인정 +3", G.format_result(res_c))

        # 코어 T1(30) + 같은 서포트 30 → 인정 18, 총 48점 = B
        mods_b = [
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 1),
            self.tier_text("Helmets", "Helmets_str", "Intelligence", 1),
            self.tier_text("Helmets", "Helmets_str", "IncreasedMana", 1),
        ]
        text_b = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods_b, requires="Level 80, 115 Str")
        res_b = G.grade_item(text_b, R)
        self.assertEqual(res_b["grade"], "B")
        self.assertEqual(res_b["total_score"], 48)
        self.assertAlmostEqual(res_b["score"]["support_credit"], 18.0)
        self.assertEqual(res_b["score"]["base_grade"], "B")

    def test_support_only_is_capped_to_c(self):
        R = self.score_rules()
        mods = [
            self.tier_text("Helmets", "Helmets_str", "Strength", 1),
            self.tier_text("Helmets", "Helmets_str", "Intelligence", 1),
            self.tier_text("Helmets", "Helmets_str", "IncreasedMana", 1),
        ]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, R)
        self.assertEqual(res["score"]["core"], 0.0)
        self.assertEqual(res["score"]["support_credit"], 0.0)
        self.assertEqual(res["grade"], "C")

    def test_archetype_selection_picks_best_one_and_tags_result(self):
        def add_archetypes(data):
            data["classes"]["Gloves"]["archetypes"] = {
                "공격": {
                    "tag": "공격",
                    "core_families": ["IncreasedLife", "FireResistance", "ColdResistance", "LightningResistance", "IncreasedAttackSpeed"],
                    "support_families": ["Strength", "Dexterity", "Intelligence"],
                },
                "주문": {
                    "tag": "주문",
                    "core_families": ["IncreasedLife", "FireResistance", "ColdResistance", "LightningResistance", "IncreasedMana"],
                    "support_families": ["Strength", "Dexterity", "Intelligence"],
                },
            }

        R = self.score_rules(add_archetypes)
        mods = [
            self.tier_text("Gloves", "Gloves_int", "IncreasedAttackSpeed", 2),
            self.tier_text("Gloves", "Gloves_int", "FireResistance", 2),
            self.tier_text("Gloves", "Gloves_int", "ColdResistance", 2),
            self.tier_text("Gloves", "Gloves_int", "LightningResistance", 3),
        ]
        text = self.build_item("Gloves", "Rare", "Sirenscale Gloves", 82, mods, requires="Level 80, 101 Int")
        res = G.grade_item(text, R)
        self.assertEqual(res["archetype_tag"], "공격")
        # 저항 T2+T2+T3 = 22+22+15 = 59 → 저항군 상한 30으로 축소. 공격 22(공속)+30 = 52점 B, 주문 30점 B.
        self.assertEqual(res["total_score"], 52)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["score"]["resistance_cap"]["applied"])
        self.assertEqual(len(res["score"]["archetypes"]), 2)
        scores = {a["name"]: a["total"] for a in res["score"]["archetypes"]}
        self.assertEqual(scores, {"공격": 52, "주문": 30})
        # 최고 1개(공격)만 채택 → 공격 전용 옵션이 코어로 기여
        contribs = {c["family"]: c for c in res["score_contributions"]}
        self.assertEqual(contribs["IncreasedAttackSpeed"]["role"], "core")
        self.assertEqual(contribs["IncreasedAttackSpeed"]["credited"], 22.0)
        self.assertEqual(contribs["FireResistance"].get("capped_by"), "resistance_cap")
        out = G.format_result(res)
        self.assertIn("52점 B (공격)", out)
        self.assertIn("아키타입: 공격 52점, 주문 30점", out)
        self.assertIn("기여점수", out)
        self.assertIn("원소 저항 상한 적용", out)

    # --- 하이브리드 1개 모드 1회 계산 ------------------------------------
    def test_hybrid_two_lines_counted_once(self):
        R = self.score_rules()
        parts = self.tier_text(
            "Bows", "Bows", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating", 1
        ).split(" / ")
        self.assertEqual(len(parts), 2)
        mods = parts + [self.tier_text("Bows", "Bows", "PhysicalDamage", 1)]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, R)
        hyb = [m for m in res["matches"] if m["family"] == "LocalIncreasedPhysicalDamagePercentAndAccuracyRating"]
        self.assertEqual(len(hyb), 1)
        self.assertTrue(hyb[0]["hybrid"])
        self.assertEqual(len(hyb[0]["lines"]), 2)
        contribs = [c for c in res["score_contributions"] if c["family"] == "LocalIncreasedPhysicalDamagePercentAndAccuracyRating"]
        self.assertEqual(len(contribs), 1)
        self.assertTrue(contribs[0]["hybrid"])
        # T1(30) + T1(30) = 60 — 하이브리드 2줄이 두 번 계산됐다면 90이 된다
        self.assertEqual(res["score"]["core"], 60.0)
        self.assertEqual(res["score"]["total"], 60)
        self.assertEqual(sum(c["credited"] for c in res["score_contributions"]), 60.0)

        # Ctrl+Alt+C 2줄 하이브리드(BaseLocalDefences)도 1회만
        res2 = G.grade_item(self.sample_text, R)
        bd = [c for c in res2["score_contributions"] if c["family"] == "BaseLocalDefences"]
        self.assertEqual(len(bd), 1)
        self.assertTrue(bd[0]["hybrid"])
        self.assertAlmostEqual(
            sum(c["credited"] for c in res2["score_contributions"]), res2["score"]["total_exact"], places=2
        )

    # --- ④ 상한: 불확정 티어 → B -----------------------------------------
    def test_uncertain_tier_caps_final_grade_to_b(self):
        R = self.score_rules()
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            "물리 피해 26~44 추가",  # T1/T2 구간 겹침 → 보수적 T2 + uncertain
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 2),
            self.tier_text("Bows", "Bows", "CriticalStrikeChanceIncrease", 1),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, R)
        self.assertTrue(res["uncertain"])
        self.assertEqual(res["score"]["base_grade"], "S")  # 30+22+22+30 = 104
        self.assertEqual(res["total_score"], 104)
        self.assertIn("uncertain", res["score"]["applied_caps"])
        self.assertEqual(res["grade"], "A")
        self.assertTrue(any("불확정" in r for r in res["reasons"]))

    # --- ④ 상한: iLvl 컷 → A/S는 B로, C는 C 유지 ------------------------------
    def test_ilvl_cut_caps_a_s_to_b_but_keeps_c_as_c(self):
        R = self.score_rules()
        s_mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 2),
            self.tier_text("Bows", "Bows", "CriticalStrikeChanceIncrease", 1),
        ]
        res_s = G.grade_item(self.build_item("Bows", "Rare", "Fanatic Bow", 70, s_mods), R)
        self.assertFalse(res_s["uncertain"])
        self.assertEqual(res_s["score"]["base_grade"], "S")
        self.assertIn("ilvl_cut", res_s["score"]["applied_caps"])
        self.assertEqual(res_s["grade"], "B")

        a_mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ]
        res_a = G.grade_item(self.build_item("Bows", "Rare", "Fanatic Bow", 70, a_mods), R)
        self.assertEqual(res_a["score"]["base_grade"], "A")  # 60점
        self.assertIn("ilvl_cut", res_a["score"]["applied_caps"])
        self.assertEqual(res_a["grade"], "B")

        # 원래 C인 템은 iLvl 컷이 걸려도 B가 되지 않고 C 그대로
        c_mods = [
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 4),
            self.tier_text("Helmets", "Helmets_str", "Intelligence", 1),
            self.tier_text("Helmets", "Helmets_str", "IncreasedMana", 1),
        ]
        res_c = G.grade_item(
            self.build_item("Helmets", "Rare", "Imperial Greathelm", 60, c_mods, requires="Level 80, 115 Str"), R
        )
        self.assertEqual(res_c["score"]["base_grade"], "C")
        self.assertEqual(res_c["total_score"], 16)
        self.assertIn("ilvl_cut", [c["code"] for c in res_c["score"]["caps"]])
        self.assertNotIn("ilvl_cut", res_c["score"]["applied_caps"])
        self.assertEqual(res_c["grade"], "C")
        self.assertTrue(any("원래 등급 유지" in r for r in res_c["reasons"]))

    def test_required_option_missing_caps_to_b(self):
        R = self.score_rules()
        # 장화 이속(MovementVelocity) 누락 → 90점 S여도 최대 B
        # (저항 2줄은 저항군 상한 30에 걸리므로 비저항 코어 3줄로 90점 S를 만든다)
        mods = [
            self.tier_text("Boots", "Boots_dex", "IncreasedLife", 1),
            self.tier_text("Boots", "Boots_dex", "DefencesPercent", 1),
            self.tier_text("Boots", "Boots_dex", "BaseLocalDefences", 1),
            self.tier_text("Boots", "Boots_dex", "FireResistance", 1),
        ]
        text = self.build_item("Boots", "Rare", "Drakeskin Boots", 82, mods, requires="Level 80, 108 Dex")
        res = G.grade_item(text, R)
        self.assertEqual(res["variant"], "Boots_dex")
        self.assertEqual(res["score"]["base_grade"], "S")
        self.assertEqual(res["score"]["missing_required"], ["MovementVelocity"])
        self.assertIn("missing_required", res["score"]["applied_caps"])
        self.assertEqual(res["grade"], "B")

    # --- v0.2 ① 저항군 합산 상한 30 (저항 3줄만으로 A가 되지 않는다) ----------
    def test_resistance_cap_three_t1_lines_capped_to_30_and_stays_b(self):
        R = self.full_rules
        mods = [
            self.tier_text("Helmets", "Helmets_str", "FireResistance", 1),
            self.tier_text("Helmets", "Helmets_str", "ColdResistance", 1),
            self.tier_text("Helmets", "Helmets_str", "LightningResistance", 1),
        ]
        text = self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods, requires="Level 80, 115 Str")
        res = G.grade_item(text, R)
        self.assertEqual(res["total_score"], 30)
        self.assertEqual(res["score"]["base_grade"], "B")
        self.assertEqual(res["grade"], "B")
        # 일반 3저항(T1 45×3=135 < 140) → 저항 스택 보너스 0, 기존 점수·등급 불변
        rsb = res["score"]["resistance_stack_bonus"]
        self.assertFalse(rsb["applied"])
        self.assertEqual(rsb["bonus"], 0)
        self.assertEqual(rsb["total"], 135.0)
        self.assertEqual(rsb["max_single"], 45.0)
        rc = res["score"]["resistance_cap"]
        self.assertTrue(rc["applied"])
        self.assertEqual(rc["cap"], 30)
        self.assertEqual(rc["raw"], 90.0)
        self.assertEqual(rc["total"], 30.0)
        self.assertEqual({x["family"] for x in rc["capped"]}, {"FireResistance", "ColdResistance", "LightningResistance"})
        capped = {c["family"]: c for c in res["score_contributions"] if c.get("capped_by") == "resistance_cap"}
        self.assertEqual(len(capped), 3)
        for c in capped.values():
            self.assertAlmostEqual(c["credited"], 10.0, places=4)
            self.assertEqual(c["uncapped_points"], 30.0)
        out = G.format_result(res)
        self.assertIn("원소 저항 상한 적용: 합산 90 → 30 (상한 30, 카오스 제외)", out)
        self.assertIn("원소 저항 상한: 원래 30", out)
        self.assertTrue(any("원소 저항 상한 적용" in r for r in res["reasons"]))
        self.assertTrue(any("화염 저항 T1 [코어] +10" in r for r in res["reasons"]))

        # 생명력(코어 T1 30)이 함께 붙으면 저항 30 + 생명력 30 = 60 → A(55+)
        mods_life = mods + [self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 1)]
        res2 = G.grade_item(
            self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods_life, requires="Level 80, 115 Str"), R
        )
        self.assertTrue(res2["score"]["resistance_cap"]["applied"])
        self.assertEqual(res2["total_score"], 60)
        self.assertEqual(res2["grade"], "A")

        # 저항 1줄(T1 30)은 상한 이하 → 축소 없음
        res1 = G.grade_item(
            self.build_item("Helmets", "Rare", "Imperial Greathelm", 82, mods[:1], requires="Level 80, 115 Str"), R
        )
        self.assertFalse(res1["score"]["resistance_cap"]["applied"])
        self.assertEqual(res1["total_score"], 30)

    # --- v0.2 ② 단독 코어 B 예외표: MovementVelocity T1만 단독 예외, T2 단독은 짝 조건(C) ---
    def test_single_core_b_allowlist_t2_pass_t3_fail_other_family_fail(self):
        R = self.full_rules
        # 확정 기준(#177·#178): MovementVelocity 단독 예외는 T1만. T2 단독(22점)은 C.
        res_t2 = G.grade_item(
            self.build_item(
                "Boots", "Rare", "Drakeskin Boots", 82,
                [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2)],
                requires="Level 80, 108 Dex",
            ),
            R,
        )
        self.assertEqual(res_t2["total_score"], 22)
        self.assertEqual(res_t2["score"]["base_grade"], "C")
        self.assertIsNone(res_t2["score"]["single_core_allowlist"])
        self.assertFalse(res_t2["score"]["allowlist_promoted"])
        self.assertEqual(res_t2["grade"], "C")
        gb = res_t2["score"]["paired_gate_block"]
        self.assertIsNotNone(gb)
        self.assertEqual(gb["family"], "MovementVelocity")
        self.assertEqual(gb["tier"], 2)
        self.assertEqual(gb["pairs"], [])
        self.assertEqual(gb["min_score"], 30.0)
        self.assertFalse(gb["passed"])
        self.assertIn("IncreasedLife", gb["requires_any"])
        self.assertTrue(any("짝 조건 미충족" in r for r in res_t2["reasons"]))

        # T3=15점 → 예외표 조건 밖, C 유지
        res_t3 = G.grade_item(
            self.build_item(
                "Boots", "Rare", "Drakeskin Boots", 82,
                [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 3)],
                requires="Level 80, 108 Dex",
            ),
            R,
        )
        self.assertEqual(res_t3["total_score"], 15)
        self.assertEqual(res_t3["score"]["base_grade"], "C")
        self.assertIsNone(res_t3["score"]["single_core_allowlist"])
        self.assertFalse(res_t3["score"]["allowlist_promoted"])
        self.assertEqual(res_t3["grade"], "C")

        # allowlist 에 없는 패밀리의 단일 코어 T2 (Helmets DefencesPercent T2=22×가중치 0.85=18.7) → C 유지
        res_other = G.grade_item(
            self.build_item(
                "Helmets", "Rare", "Imperial Greathelm", 82,
                [self.tier_text("Helmets", "Helmets_str", "DefencesPercent", 2)],
                requires="Level 80, 115 Str",
            ),
            R,
        )
        self.assertEqual(res_other["total_score"], 19)
        self.assertEqual(res_other["score"]["base_grade"], "C")
        self.assertIsNone(res_other["score"]["single_core_allowlist"])
        self.assertEqual(res_other["grade"], "C")

        # MovementVelocity T1 단독: 단독 예외(허용 T1) — 30점 자연 B, 예외 후보에 max_tier 1 로 기록
        res_t1 = G.grade_item(
            self.build_item(
                "Boots", "Rare", "Drakeskin Boots", 82,
                [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 1)],
                requires="Level 80, 108 Dex",
            ),
            R,
        )
        self.assertEqual(res_t1["total_score"], 30)
        self.assertEqual(res_t1["grade"], "B")
        self.assertEqual(
            res_t1["score"]["single_core_allowlist"],
            {"family": "MovementVelocity", "tier": 1, "max_tier": 1},
        )
        self.assertFalse(res_t1["score"]["allowlist_promoted"])

    # --- 기존 룰셋(점수제 룰 미적용)에서도 점수는 계산·표시 -------------------
    def test_legacy_rules_attach_informational_score(self):
        res = G.grade_item(self.sample_text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"])
        self.assertFalse(res["score"]["applied"])
        self.assertIsNotNone(res["total_score"])
        out = G.format_result(res)
        self.assertIn("점수(참고)", out)
        self.assertIn("기여점수", out)
        json.dumps(res, ensure_ascii=False)  # 결과 객체는 JSON 직렬화 가능해야 한다


class NewClassRulesTests(GraderTestBase):
    """poe2db 1.0 신규 클래스(덫 Traps / 부적 Talismans) 추출 반영·파싱·채점 회귀."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))
        cls.legacy_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-draft.json"))

    def en_tier_text(self, canonical, variant, family, tier, mode="hi"):
        fr = self.rules.classes[canonical]["variants"][variant]["families"][family]
        cands = [t for t in fr["tiers"] if t["tier"] == tier and t.get("en")]
        self.assertTrue(cands, "no en tier %s %s" % (family, tier))
        return realize(cands[0]["en"], mode)

    def test_scoring_config_reflects_v0_2_doc(self):
        sc = self.rules.data["grading"]["scoring"]
        self.assertEqual(sc["cuts"], {"S": 70, "A": 55, "B": 30})
        self.assertEqual(sc["resistance_cap"], 30)
        self.assertEqual(
            set(sc["resistance_families"]),
            {"FireResistance", "ColdResistance", "LightningResistance", "ChaosResistance", "AllResistances"},
        )
        # 카오스 저항은 원소 저항 상한에서 분리(2026-12-19 주인님 승인)
        self.assertEqual(
            set(sc["resistance_cap_families"]),
            {"FireResistance", "ColdResistance", "LightningResistance", "AllResistances"},
        )
        self.assertEqual(
            sc["single_core_b_allowlist"],
            {
                "MovementVelocity": 1,
                "BaseSpirit": 1,
                "IncreaseSocketedGemLevel": 2,
            },
        )
        # 확정 기준: 단독 예외 vs 짝 조건 게이트 분리(7e2ea7e paired_core_gates 스키마)
        gates = sc["paired_core_gates"]
        self.assertEqual(
            set(gates),
            {
                "MovementVelocity",
                "LocalPhysicalDamagePercent",
                "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
                "WeaponCasterDamagePrefix",
                "SpellDamage",
                "LocalIncreasedSpiritPercent",
            },
        )
        for fam in (
            "MovementVelocity",
            "LocalPhysicalDamagePercent",
            "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
            "WeaponCasterDamagePrefix",
            "SpellDamage",
        ):
            self.assertEqual(gates[fam]["apply_from_tier"], 2, fam)
            self.assertEqual(gates[fam]["min_score"], 30, fam)
            self.assertTrue(gates[fam]["requires_any"], fam)
        self.assertIn("IncreasedLife", gates["MovementVelocity"]["requires_any"])
        self.assertIn("FireResistance", gates["MovementVelocity"]["requires_any"])
        self.assertIn("PhysicalDamage", gates["LocalPhysicalDamagePercent"]["requires_any"])
        self.assertEqual(
            gates["WeaponCasterDamagePrefix"]["requires_any"],
            gates["SpellDamage"]["requires_any"],
        )
        # LocalIncreasedSpiritPercent 는 T1부터 게이트 적용 — 짝 없으면 30점도 C, 짝이면 점수대로 B/A/S
        spirit = gates["LocalIncreasedSpiritPercent"]
        self.assertEqual(spirit["apply_from_tier"], 1)
        self.assertEqual(spirit["min_score"], 30)
        self.assertIn("BaseSpirit", spirit["requires_any"])
        self.assertIn("LocalIncreasedSpiritAndMana", spirit["requires_any"])
        self.assertNotIn("MinionLife", spirit["requires_any"])
        # 옛 등급 문구(T1+T1 = S 등)가 정본에 남아 있지 않다
        dumped = json.dumps(self.rules.data["grading"], ensure_ascii=False)
        for stale in ("T1+T1", "T1~T2 단독", "단일 코어 B 예외표"):
            self.assertNotIn(stale, dumped)

    def test_extracted_traps_and_talismans_present_in_rules(self):
        for name in ("Traps", "Talismans"):
            self.assertIn(name, self.rules.class_index)
            self.assertIn(name, self.legacy_rules.class_index)
        self.assertEqual(self.rules.canonical_class("덫"), "Traps")
        self.assertEqual(self.rules.canonical_class("Traps"), "Traps")
        self.assertEqual(self.rules.canonical_class("TrapTool"), "Traps")
        self.assertEqual(self.rules.canonical_class("부적"), "Talismans")
        self.assertEqual(self.rules.canonical_class("Talismans"), "Talismans")
        self.assertEqual(self.rules.canonical_class("Talisman"), "Talismans")

        traps = self.rules.classes["Traps"]["variants"]["Traps"]
        tal = self.rules.classes["Talismans"]["variants"]["Talismans"]
        self.assertEqual(len(traps["families"]), 23)
        self.assertEqual(len(tal["families"]), 27)
        tg = traps["families"]["TrapGlobalLimit"]
        self.assertEqual([t["tier"] for t in tg["tiers"]], [1, 2])
        self.assertEqual((tg["tiers"][0]["ilvl"], tg["tiers"][0]["kr"]), (70, "덫 제한 +2"))
        tgsl = traps["families"]["IncreaseSocketedGemLevel"]["tiers"]
        self.assertEqual((tgsl[0]["ilvl"], tgsl[0]["kr"]), (81, "모든 덫 스킬 레벨 +5"))
        self.assertEqual(tgsl[0]["en"], "+5 to Level of all Trap Skills")
        tcd = traps["families"]["TrapCooldownRecoveryWeapon"]["tiers"]
        self.assertEqual(len(tcd), 3)
        self.assertEqual((tal["families"]["IncreaseSocketedGemLevel"]["tiers"][0]["ilvl"], tal["families"]["IncreaseSocketedGemLevel"]["tiers"][0]["kr"]), (81, "모든 근접 스킬 레벨 +5"))
        self.assertEqual(len(tal["families"]["DruidShapeshiftEffect"]["tiers"]), 2)
        self.assertEqual(traps["ilvl_cut"]["core_t1"], 82)
        self.assertEqual(traps["ilvl_cut"]["core_t2"], 75)
        self.assertEqual(tal["ilvl_cut"]["core_t2"], 75)
        self.assertTrue(traps["top_bases"])
        self.assertTrue(tal["top_bases"])

    def test_hold_list_released_for_traps_and_talismans(self):
        for alias in ("덫", "Traps", "TrapTool", "Trap", "함정", "부적", "Talismans", "Talisman"):
            self.assertFalse(G.is_hold_class(alias), alias)

    def test_talismans_graded_not_held(self):
        mods = [
            self.tier_text("Talismans", "Talismans", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Talismans", "Talismans", "PhysicalDamage", 1),
        ]
        for ic, base in (("Talismans", "Maji Talisman"), ("부적", "마지 부적")):
            res = G.grade_item(
                self.build_item(ic, "Rare", base, 82, mods, requires="Level 80, 100 Str, 67 Int"), self.rules
            )
            self.assertFalse(res["hold"])
            self.assertEqual(res["canonical_class"], "Talismans")
            self.assertEqual(res["variant"], "Talismans")
            self.assertEqual(res["total_score"], 60)
            self.assertEqual(res["grade"], "A")
            self.assertEqual(
                {m["family"] for m in res["matches"]},
                {"LocalPhysicalDamagePercent", "PhysicalDamage"},
            )

        # 영문 클라이언트 문구(Talismans ModsView en)도 매칭
        en_mods = [
            self.en_tier_text("Talismans", "Talismans", "LocalPhysicalDamagePercent", 1),
            self.en_tier_text("Talismans", "Talismans", "PhysicalDamage", 1),
        ]
        res_en = G.grade_item(
            self.build_item("Talismans", "Rare", "Maji Talisman", 82, en_mods, requires="Level 80, 100 Str, 67 Int"),
            self.rules,
        )
        self.assertEqual(res_en["grade"], "A")
        self.assertEqual(res_en["total_score"], 60)

        # 기존 초안 룰셋(rules-draft, 점수제 꺼짐)에서도 지원 클래스로 해석된다
        res_legacy = G.grade_item(
            self.build_item("부적", "Rare", "마지 부적", 82, mods, requires="Level 80, 100 Str, 67 Int"),
            self.legacy_rules,
        )
        self.assertEqual(res_legacy["canonical_class"], "Talismans")
        self.assertIn(res_legacy["grade"], ("S", "A", "B", "C"))

    def test_traps_parsing_and_scoring(self):
        mods = [
            self.tier_text("Traps", "Traps", "IncreaseSocketedGemLevel", 1),
            self.tier_text("Traps", "Traps", "TrapCooldownRecoveryWeapon", 1),
            self.tier_text("Traps", "Traps", "TrapGlobalLimit", 1),
        ]
        for ic, base in (("Traps", "Voltaic Trap"), ("덫", "전도성 덫")):
            res = G.grade_item(
                self.build_item(ic, "Rare", base, 82, mods, requires="Level 80, 91 Dex, 91 Int"), self.rules
            )
            self.assertFalse(res["hold"])
            self.assertEqual(res["canonical_class"], "Traps")
            self.assertEqual(res["variant"], "Traps")
            self.assertEqual(res["total_score"], 90)
            self.assertEqual(res["grade"], "S")  # 상위 베이스(전도성 덫) 게이트 통과
            fams = {m["family"] for m in res["matches"]}
            self.assertTrue({"IncreaseSocketedGemLevel", "TrapCooldownRecoveryWeapon", "TrapGlobalLimit"} <= fams)

        # 단일 코어 B 예외표: 모든 덫 스킬 레벨 T2(+4 = 22점) → B 승격, T3(15점) → C
        res_t2 = G.grade_item(
            self.build_item(
                "Traps", "Rare", "전도성 덫", 82,
                [self.tier_text("Traps", "Traps", "IncreaseSocketedGemLevel", 2)],
                requires="Level 80, 91 Dex, 91 Int",
            ),
            self.rules,
        )
        self.assertEqual(res_t2["total_score"], 22)
        self.assertEqual(res_t2["score"]["base_grade"], "B")
        self.assertTrue(res_t2["score"]["allowlist_promoted"])
        self.assertEqual(res_t2["grade"], "B")
        self.assertEqual(res_t2["score"]["single_core_allowlist"]["family"], "IncreaseSocketedGemLevel")

        res_t3 = G.grade_item(
            self.build_item(
                "Traps", "Rare", "전도성 덫", 82,
                [self.tier_text("Traps", "Traps", "IncreaseSocketedGemLevel", 3)],
                requires="Level 80, 91 Dex, 91 Int",
            ),
            self.rules,
        )
        self.assertEqual(res_t3["total_score"], 15)
        self.assertEqual(res_t3["grade"], "C")
        self.assertIsNone(res_t3["score"]["single_core_allowlist"])


class ConfirmedCriteriaRegressionTests(GraderTestBase):
    """#177·#178 검수 확정 기준 회귀 — 단독 예외 vs 짝 조건 분리, LocalIncreasedSpiritPercent 단독 C,
    저항 상한 반올림 표시 합 일치, Traps/Talismans 아키타입 분류 커버리지.

    2026-12-19 셋톡 #171~#175 확정안:
    - 단독 예외(점수 무관 B): MovementVelocity T1 · BaseSpirit T1 · IncreaseSocketedGemLevel T2 이하
    - 짝 조건(합산 30점 이상일 때만 B): MovementVelocity T2 · 물리%/물리%+정확도/주문%무기/SpellDamage + 짝
    - LocalIncreasedSpiritPercent: 짝 없으면 T1(30점)이어도 C (짝 있고 합산 30+일 때만 B/A)
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def grade_rare(self, item_class, base, ilvl, mods, requires):
        text = self.build_item(item_class, "Rare", base, ilvl, mods, requires=requires)
        return G.grade_item(text, self.full_rules)

    # 1) MovementVelocity T1 단독 → B (단독 예외 T1만)
    def test_case1_movement_velocity_t1_solo_is_b(self):
        res = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 1)],
            "Level 80, 108 Dex",
        )
        self.assertEqual(res["total_score"], 30)
        self.assertEqual(res["score"]["base_grade"], "B")
        self.assertEqual(res["grade"], "B")
        self.assertEqual(
            res["score"]["single_core_allowlist"],
            {"family": "MovementVelocity", "tier": 1, "max_tier": 1},
        )

    # 2) MovementVelocity T2 단독 → C (기존 8종 일괄 T1~T2 단독 B 폐기)
    def test_case2_movement_velocity_t2_solo_is_c(self):
        res = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2)],
            "Level 80, 108 Dex",
        )
        self.assertEqual(res["total_score"], 22)
        self.assertEqual(res["score"]["base_grade"], "C")
        self.assertIsNone(res["score"]["single_core_allowlist"])
        self.assertFalse(res["score"]["allowlist_promoted"])
        self.assertEqual(res["grade"], "C")

    # 3) MovementVelocity T2 + 생명력/저항 짝(합산 30+) → B (짝만 흉내 낸 저티어 조합은 C)
    def test_case3_movement_velocity_t2_with_pair_is_b(self):
        res_life = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [
                self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2),
                self.tier_text("Boots", "Boots_dex", "IncreasedLife", 1),
            ],
            "Level 80, 108 Dex",
        )
        self.assertEqual(res_life["total_score"], 52)
        self.assertEqual(res_life["grade"], "B")

        res_res = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [
                self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2),
                self.tier_text("Boots", "Boots_dex", "FireResistance", 1),
            ],
            "Level 80, 108 Dex",
        )
        self.assertEqual(res_res["total_score"], 52)
        self.assertEqual(res_res["grade"], "B")

        # 짝 게이트만 통과하고 합산이 30점 미만(22+5=27)이면 B가 아니다
        res_low = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [
                self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2),
                self.tier_text("Boots", "Boots_dex", "Dexterity", 4),
            ],
            "Level 80, 108 Dex",
        )
        self.assertEqual(res_low["total_score"], 27)
        self.assertEqual(res_low["score"]["base_grade"], "C")
        self.assertEqual(res_low["grade"], "C")

    # 4) BaseSpirit T1 단독 → B / T2 단독 → C
    def test_case4_base_spirit_t1_solo_b_t2_solo_c(self):
        res_t1 = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [self.tier_text("Amulets", "Amulets", "BaseSpirit", 1)],
            "Level 25",
        )
        self.assertEqual(res_t1["total_score"], 30)
        self.assertEqual(res_t1["score"]["base_grade"], "B")
        self.assertEqual(res_t1["grade"], "B")

        res_t2 = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [self.tier_text("Amulets", "Amulets", "BaseSpirit", 2)],
            "Level 25",
        )
        self.assertEqual(res_t2["total_score"], 22)
        self.assertEqual(res_t2["score"]["base_grade"], "C")
        self.assertIsNone(res_t2["score"]["single_core_allowlist"])
        self.assertEqual(res_t2["grade"], "C")

    # 5) IncreaseSocketedGemLevel T2 단독 → B / T3 단독 → C (T2 이하 단독 예외 유지)
    def test_case5_socketed_gem_level_t2_b_t3_c(self):
        res_t2 = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [self.tier_text("Amulets", "Amulets", "IncreaseSocketedGemLevel", 2, substr="모든 주문 스킬")],
            "Level 25",
        )
        self.assertEqual(res_t2["total_score"], 22)
        self.assertEqual(res_t2["score"]["base_grade"], "B")
        self.assertTrue(res_t2["score"]["allowlist_promoted"])
        self.assertEqual(
            res_t2["score"]["single_core_allowlist"],
            {"family": "IncreaseSocketedGemLevel", "tier": 2, "max_tier": 2},
        )
        self.assertEqual(res_t2["grade"], "B")

        res_t3 = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [self.tier_text("Amulets", "Amulets", "IncreaseSocketedGemLevel", 3, substr="모든 주문 스킬")],
            "Level 25",
        )
        self.assertEqual(res_t3["total_score"], 15)
        self.assertEqual(res_t3["score"]["base_grade"], "C")
        self.assertIsNone(res_t3["score"]["single_core_allowlist"])
        self.assertEqual(res_t3["grade"], "C")

    # 6) LocalPhysicalDamagePercent · 하이브리드 · SpellDamage · WeaponCasterDamagePrefix 짝 없는 T2 단독 → C
    def test_case6_damage_family_t2_solo_is_c(self):
        res_phys = self.grade_rare(
            "Bows", "Fanatic Bow", 82,
            [self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2)],
            "Level 76, 163 Dex",
        )
        self.assertEqual(res_phys["total_score"], 22)
        self.assertEqual(res_phys["score"]["base_grade"], "C")
        self.assertIsNone(res_phys["score"]["single_core_allowlist"])
        self.assertEqual(res_phys["grade"], "C")

        parts = self.tier_text(
            "Bows", "Bows", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating", 2
        ).split(" / ")
        res_hyb = self.grade_rare("Bows", "Fanatic Bow", 82, parts, "Level 76, 163 Dex")
        self.assertEqual(res_hyb["total_score"], 22)
        self.assertEqual(res_hyb["score"]["base_grade"], "C")
        self.assertEqual(res_hyb["grade"], "C")

        res_spell = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [self.tier_text("Amulets", "Amulets", "SpellDamage", 2)],
            "Level 25",
        )
        self.assertEqual(res_spell["total_score"], 22)
        self.assertEqual(res_spell["score"]["base_grade"], "C")
        self.assertIsNone(res_spell["score"]["single_core_allowlist"])
        self.assertEqual(res_spell["grade"], "C")

        res_wand = self.grade_rare(
            "Wands", "Attuned Wand", 82,
            [self.tier_text("Wands", "Wands", "WeaponCasterDamagePrefix", 2)],
            "Level 70, 101 Int",
        )
        self.assertEqual(res_wand["total_score"], 22)
        self.assertEqual(res_wand["score"]["base_grade"], "C")
        self.assertIsNone(res_wand["score"]["single_core_allowlist"])
        self.assertEqual(res_wand["grade"], "C")

    # 7) LocalPhysicalDamagePercent / SpellDamage + 짝 합산 30+ → B
    def test_case7_damage_family_with_pair_is_b(self):
        res_phys = self.grade_rare(
            "Bows", "Fanatic Bow", 82,
            [
                self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2),
                self.tier_text("Bows", "Bows", "PhysicalDamage", 2),
            ],
            "Level 76, 163 Dex",
        )
        self.assertEqual(res_phys["total_score"], 44)
        self.assertEqual(res_phys["grade"], "B")

        res_spell = self.grade_rare(
            "Amulets", "Stellar Amulet", 82,
            [
                self.tier_text("Amulets", "Amulets", "SpellDamage", 2),
                self.tier_text("Amulets", "Amulets", "IncreasedCastSpeed", 2),
            ],
            "Level 25",
        )
        self.assertEqual(res_spell["total_score"], 44)
        self.assertEqual(res_spell["grade"], "B")

        # 짝이 저티어 서포트(정확도 T4 5점×가중치 0.6=3점)라 합산 30점 미만(22+3=25)이면 C
        res_low = self.grade_rare(
            "Bows", "Fanatic Bow", 82,
            [
                self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2),
                self.tier_text("Bows", "Bows", "IncreasedAccuracy", 4),
            ],
            "Level 76, 163 Dex",
        )
        self.assertEqual(res_low["total_score"], 25)
        self.assertEqual(res_low["score"]["base_grade"], "C")
        self.assertEqual(res_low["grade"], "C")

    # 8) LocalIncreasedSpiritPercent 짝 없는 T1 단독(30점) → C / 짝이 붙으면 30+로 B 이상
    def test_case8_local_increased_spirit_percent_solo_c_pair_b_or_higher(self):
        res_solo = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1)],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_solo["total_score"], 30)
        self.assertEqual(res_solo["score"]["base_grade"], "C")
        self.assertEqual(res_solo["grade"], "C")
        self.assertTrue(any("짝" in r for r in res_solo["reasons"]))
        self.assertIn("짝", G.format_result(res_solo))

        res_t2 = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 2)],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_t2["total_score"], 22)
        self.assertEqual(res_t2["grade"], "C")

        res_pair = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 1).replace(" / ", "\n"),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_pair["total_score"], 60)
        self.assertEqual(res_pair["grade"], "A")
        gate = res_pair["score"]["paired_core_gates"]
        self.assertEqual(len(gate), 1)
        self.assertTrue(gate[0]["passed"])
        self.assertIn("LocalIncreasedSpiritAndMana", gate[0]["pairs"])
        self.assertIn("짝 조건 통과", G.format_result(res_pair))

    # #186~#188 경계 1: WeaponCasterDamagePrefix 는 SpellDamage 와 같은 짝 조건 게이트에 포함
    def test_boundary_weapon_caster_damage_prefix_gate(self):
        gates = self.full_rules.data["grading"]["scoring"]["paired_core_gates"]
        self.assertIn("WeaponCasterDamagePrefix", gates)
        self.assertEqual(gates["WeaponCasterDamagePrefix"]["requires_any"], gates["SpellDamage"]["requires_any"])

        res_solo = self.grade_rare(
            "Wands", "Attuned Wand", 82,
            [self.tier_text("Wands", "Wands", "WeaponCasterDamagePrefix", 2)],
            "Level 70, 101 Int",
        )
        self.assertEqual(res_solo["total_score"], 22)
        self.assertEqual(res_solo["grade"], "C")
        self.assertIsNotNone(res_solo["score"]["paired_gate_block"])

        res_pair = self.grade_rare(
            "Wands", "Attuned Wand", 82,
            [
                self.tier_text("Wands", "Wands", "WeaponCasterDamagePrefix", 2),
                self.tier_text("Wands", "Wands", "IncreasedCastSpeed", 2),
            ],
            "Level 70, 101 Int",
        )
        self.assertEqual(res_pair["total_score"], 44)
        self.assertEqual(res_pair["grade"], "B")
        self.assertIsNone(res_pair["score"]["paired_gate_block"])
        self.assertTrue(res_pair["score"]["paired_core_gates"][0]["passed"])
        self.assertIn("IncreasedCastSpeed", res_pair["score"]["paired_core_gates"][0]["pairs"])

    # #186~#188 경계 2: 물리%·주문% T1 단독은 단독 예외가 아니라 점수 판정(30점=B)
    def test_boundary_damage_t1_solo_is_b_by_score_not_allowlist(self):
        cases = [
            ("Bows", "Fanatic Bow", "LocalPhysicalDamagePercent", "Level 76, 163 Dex"),
            ("Amulets", "Stellar Amulet", "SpellDamage", "Level 25"),
            ("Wands", "Attuned Wand", "WeaponCasterDamagePrefix", "Level 70, 101 Int"),
        ]
        for ic, base, fam, req in cases:
            res = self.grade_rare(ic, base, 82, [self.tier_text(ic, ic, fam, 1)], req)
            self.assertEqual(res["total_score"], 30, fam)
            self.assertEqual(res["score"]["base_grade"], "B", fam)
            self.assertEqual(res["grade"], "B", fam)
            # 단독 예외표에는 없고(승격 아님), T1 이라 짝 게이트 대상도 아니다
            self.assertIsNone(res["score"]["single_core_allowlist"], fam)
            self.assertFalse(res["score"]["allowlist_promoted"], fam)
            self.assertEqual(res["score"]["paired_core_gates"], [], fam)
            self.assertIsNone(res["score"]["paired_gate_block"], fam)

    # #186~#188 경계 3: LocalIncreasedSpiritPercent 는 정신력 직접 짝(BaseSpirit/LocalIncreasedSpiritAndMana)이 있으면 총점대로 B/A/S 까지 오른다
    def test_boundary_local_increased_spirit_percent_pair_scales_b_a_s(self):
        # B: 정신력% T2(22) + 정신력/마나 하이브리드 T2(22) = 44
        res_b = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 2),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 2).replace(" / ", "\n"),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_b["total_score"], 44)
        self.assertEqual(res_b["grade"], "B")
        self.assertTrue(res_b["score"]["paired_core_gates"][0]["passed"])

        # A: 정신력% T1(30) + 정신력/마나 하이브리드 T1(30) = 60
        res_a = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 1).replace(" / ", "\n"),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_a["total_score"], 60)
        self.assertEqual(res_a["grade"], "A")

        # S: 정신력% T1(30) + 정신력/마나 하이브리드 T1(30) + 모든 소환수 스킬 레벨 T2(22) = 82 (상위 베이스)
        res_s = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 1).replace(" / ", "\n"),
                self.tier_text("Sceptres", "Sceptres", "IncreaseSocketedGemLevel", 2),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res_s["total_score"], 82)
        self.assertEqual(res_s["grade"], "S")
        self.assertTrue(res_s["score"]["paired_core_gates"][0]["passed"])

    # #192/#194 ①: PresenceRadius 는 짝이 아니므로 합산 30점 초과해도 C
    def test_boundary_spirit_percent_with_presence_radius_is_c(self):
        res = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 2),
                self.tier_text("Sceptres", "Sceptres", "PresenceRadius", 1),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertGreaterEqual(res["total_score"], 30)
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res["score"]["paired_core_gates"][0]["passed"])

    # #192/#194 ②: 허용 짝(LocalIncreasedSpiritAndMana) 최하 티어(T7) + 합산 30점 초과 판정(현재 하한 없음=B, 30 미만이면 C)
    def test_boundary_spirit_percent_with_lowest_tier_allowed_pair(self):
        res_above = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 7).replace(" / ", "\n"),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertGreaterEqual(res_above["total_score"], 30)
        self.assertEqual(res_above["grade"], "B")
        self.assertTrue(res_above["score"]["paired_core_gates"][0]["passed"])

        res_below = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 2),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 7).replace(" / ", "\n"),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertLess(res_below["total_score"], 30)
        self.assertEqual(res_below["grade"], "C")

    # 4) 저항 상한(30) 적용 후 기여 레코드 표시 점수 합 == score.total == 상한 후 저항 합계
    def test_resistance_cap_displayed_contribution_sum_matches_total_and_cap(self):
        mods = [
            self.tier_text("Amulets", "Amulets", "FireResistance", 1),
            self.tier_text("Amulets", "Amulets", "ColdResistance", 2),
            self.tier_text("Amulets", "Amulets", "LightningResistance", 3),
            self.tier_text("Amulets", "Amulets", "ChaosResistance", 3),
            self.tier_text("Amulets", "Amulets", "AllResistances", 4),
        ]
        res = self.grade_rare("Amulets", "Stellar Amulet", 82, mods, "Level 25")
        rc = res["score"]["resistance_cap"]
        self.assertTrue(rc["applied"])
        # 카오스 분리 후: 원소 4줄만 상한 대상(30+22+15+10=77→30), 카오스 T3 15점은 상한 밖 풀점수.
        self.assertEqual(rc["raw"], 77.0)
        self.assertEqual(rc["total"], 30.0)
        self.assertEqual(rc["chaos_excluded_points"], 15.0)
        # 스택 총합은 원소만: 45+40+35+모든원소11×3=153%(>=140) → 1단계 +10.
        # 카오스 19%까지 넣던 구기준(172% 2단계 +20)과 달리 이중 보상을 막는다.
        # 총점 = 원소 상한 30 + 카오스 15 + 스택 10 = 55점 A (분리 전 50점 B).
        rsb = res["score"]["resistance_stack_bonus"]
        self.assertTrue(rsb["applied"])
        self.assertEqual(rsb["tier"], 1)
        self.assertEqual(rsb["bonus"], 10)
        self.assertEqual(rsb["total"], 153.0)
        self.assertEqual(rsb["grand_total"], 172.0)
        self.assertEqual(rsb["chaos"], 19.0)
        self.assertEqual(res["total_score"], 55)
        self.assertEqual(res["score"]["base_grade"], "A")
        self.assertEqual(res["grade"], "A")

        # compute_score 단계: 기여 credited 합과 _fmt_pts 표시 합이 모두 정확히 45 (원소 상한 30 + 카오스 15)
        # (resistance_totals 를 주지 않으면 스택 보너스는 0 — 상한 배분만 검증한다)
        score = G.compute_score(
            [
                {"family": "FireResistance", "tier": 1},
                {"family": "ColdResistance", "tier": 2},
                {"family": "LightningResistance", "tier": 3},
                {"family": "ChaosResistance", "tier": 3},
                {"family": "AllResistances", "tier": 4},
            ],
            set(self.full_rules.data["grading"]["scoring"]["resistance_families"]),
            [],
            cfg=G.merge_scoring_config(self.full_rules),
        )
        self.assertTrue(score["resistance_cap"]["applied"])
        self.assertEqual(score["resistance_cap"]["raw"], 77.0)
        self.assertEqual(score["resistance_cap"]["total"], 30.0)
        self.assertEqual(score["resistance_cap"]["chaos_excluded_points"], 15.0)
        self.assertEqual(score["total"], 45)
        self.assertFalse(score["resistance_stack_bonus"]["applied"])
        credited_sum = sum(
            c["credited"] for c in score["contributions"] if c["role"] in ("core", "support")
        )
        self.assertAlmostEqual(credited_sum, 45.0, places=6)
        shown_sum = sum(
            float(G._fmt_pts(c["credited"]))
            for c in score["contributions"]
            if c["role"] in ("core", "support")
        )
        self.assertEqual(shown_sum, 45.0)

        # format_result 단계: 기여점수 줄에 실제로 표시된 숫자들의 합 == 원소 상한 30 + 카오스 15 = 45,
        # 여기에 스택 보너스 10을 더하면 총점 55 == score.total
        out = G.format_result(res)
        lines = out.splitlines()
        self.assertIn("기여점수:", lines)
        start = lines.index("기여점수:")
        shown = []
        for ln in lines[start + 1 :]:
            if not ln.startswith("  · "):
                break
            if "[코어]" in ln or "[서포트]" in ln:
                m = re.search(r"→ 인정 \+([0-9]+(?:\.[0-9]+)?)", ln)
                if m is None:
                    m = re.search(r"\[(?:코어|서포트)\]\s+\+([0-9]+(?:\.[0-9]+)?)", ln)
                self.assertIsNotNone(m, ln)
                shown.append(float(m.group(1)))
        self.assertEqual(len(shown), 5)
        self.assertEqual(sum(shown), 45.0)
        self.assertEqual(sum(shown), float(rc["total"]) + float(rc["chaos_excluded_points"]))
        self.assertEqual(float(res["total_score"]) - sum(shown), 10.0)
        self.assertIn("저항 스택 보너스: +10 (1단계", out)

    # 5) Traps/Talismans 아키타입 분류 커버리지 — 공격 아키타입이 전 패밀리를 core/support/dead 로 빠짐없이 분류
    def test_traps_talismans_archetype_classification_coverage(self):
        expected = {
            "Traps": (13, 5, 5),
            "Talismans": (13, 8, 6),
        }
        common = self.full_rules.data["grading"]["scoring"]["archetype_common"]
        for cls_name, (n_core, n_sup, n_dead) in expected.items():
            cls = self.full_rules.classes[cls_name]
            variant = cls["variants"][cls_name]
            fams = set(variant["families"].keys())
            archs, explicit = G.resolve_archetypes(cls, variant, common=common)
            self.assertTrue(explicit)
            arch = next(a for a in archs if a["name"] == "공격")
            core = fams & set(arch["core_families"])
            sup = fams & set(arch["support_families"])
            dead = fams & set(arch["dead_families"])
            self.assertEqual((len(core), len(sup), len(dead)), (n_core, n_sup, n_dead), cls_name)
            self.assertEqual(core | sup | dead, fams, cls_name)
            self.assertFalse((core & sup) | (core & dead) | (sup & dead), cls_name)


class OverlayWindowsStyleTests(unittest.TestCase):
    def test_windows_style_flags(self):
        self.assertEqual(G.WIN_WS_EX_NOACTIVATE, 0x08000000)
        self.assertEqual(G.WIN_WS_EX_TRANSPARENT, 0x00000020)
        self.assertEqual(G.WIN_WS_EX_LAYERED, 0x00080000)
        self.assertEqual(G.WIN_WS_EX_OVERLAY_MASK, 0x08080020)

    def test_safe_fallback_outside_windows_and_empty_handle(self):
        if sys.platform != "win32":
            self.assertFalse(G.apply_windows_overlay_styles(12345))
        self.assertFalse(G.apply_windows_overlay_styles(0))
        self.assertFalse(G.apply_windows_overlay_styles(None))


class WeaponDpsTests(unittest.TestCase):
    def test_korean_bow_dps_calculation(self):
        sample = """아이템 종류: 활
아이템 희귀도: 희귀
파멸 안내
광신자 활
--------
물리 피해: 89-149 (augmented)
냉기 피해: 12-24 (augmented)
카오스 피해: 7-19 (augmented)
초당 공격 횟수: 1.33 (augmented)
--------
아이템 레벨: 55
"""
        dps = G.compute_weapon_dps(sample)
        self.assertIsNotNone(dps)
        self.assertEqual(dps["pdps"], 158.3)
        self.assertEqual(dps["edps"], 23.9)
        self.assertEqual(dps["cdps"], 17.3)
        self.assertEqual(dps["total"], 199.5)

    def test_non_weapon_returns_none(self):
        self.assertIsNone(G.compute_weapon_dps("아이템 종류: 갑옷\n회피: 447\n"))


class CliDefaultRulesTests(unittest.TestCase):
    def test_cli_default_uses_scoring_not_legacy_for_spirit_percent(self):
        import io
        from contextlib import redirect_stdout

        sample = (
            "아이템 종류: 셉터\n"
            "아이템 희귀도: 희귀\n"
            "신성한 셉터\n"
            "--------\n"
            "아이템 레벨: 82\n"
            "--------\n"
            "요구 사항:\n"
            "레벨: 80\n"
            "힘: 100\n"
            "지능: 67\n"
            "--------\n"
            "정신력 42% 증가\n"
            "소환수의 최대 생명력 45% 증가\n"
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = G.main(["--text", sample, "--json"])
        self.assertEqual(rc, 0)
        res = json.loads(buf.getvalue())
        self.assertNotEqual(res["grade"], "A")
        self.assertEqual(res["grade"], "C")


class RealWorldGloveFixturesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.normpath(os.path.join(HERE, "..", "..", "rules", "rules-scoring.json")))

    def test_glove1_1chaos_useless_support_zero_and_trash_cap(self):
        # #215 실측 장갑 (iLvl 82, ~b/o 1 chaos): 처치 시 생명력 무효 서포트 0점 + 쓰레기 칸
        txt = (
            "아이템 종류: 장갑\n"
            "아이템 희귀도: 희귀\n"
            "뒤를 쫓는 팔보호구\n"
            "--------\n"
            "아이템 레벨: 82\n"
            "--------\n"
            "회피 53% 증가\n"
            "공격 시 물리 피해 10~14 추가\n"
            "생명력 최대치 +159\n"
            "공격 속도 13% 증가\n"
            "민첩 +20\n"
            "처치한 적 하나당 생명력 69 획득\n"
        )
        res = G.grade_item(txt, self.rules)
        by_fam = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(by_fam["LifeGainedFromEnemyDeath"]["role"], "dead")
        self.assertEqual(by_fam["LifeGainedFromEnemyDeath"]["credited"], 0.0)
        # 감사 10차: 베이스·요구사항이 없는 텍스트라 힘 변형으로 떨어져
        # 회피 53%가 미해석이던 것이 민첩 변형으로 교정됐다. 생명력 T1 +
        # 공속 T2 조합이라 B가 아니라 A(쓰레기 칸 1개로 S 불가)가 맞다.
        self.assertEqual(res["variant"], "Gloves_dex")
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "A")
        self.assertTrue(any(c["code"] == "trash_slots_1" for c in res["score"]["caps"]))

    def test_glove2_corrupt_fractured_over_t1_life_and_no_x(self):
        # #217 실측 장갑 전체 옵션 (iLvl 82, ~b/o 1 chaos, 타락 + 분열 + 생명력 +181 > T1 상한 159)
        txt = """아이템 종류: 장갑
아이템 희귀도: 희귀
시신의 조임쇠
으스스한 장갑
--------
퀄리티: +20% (augmented)
에너지 보호막: 75 (augmented)
--------
요구 사항: 레벨 65, 80 지능
--------
홈: S
--------
아이템 레벨: 82
--------
지정사수 속성 부여 가능 (rune)
결속됨: 투사체 피해 20% 증가 (rune)
--------
공격 속도 16% 증가 (fractured)
에너지 보호막 39% 증가
공격 시 물리 피해 8~17 추가
생명력 최대치 +181
치명타 확률 12% 증가
냉기 저항 +34%
--------
타락
--------
분열된 아이템
--------
메모: ~b/o 1 chaos"""
        res = G.grade_item(txt, self.rules)
        self.assertNotEqual(res["grade"], "X")
        # 슬롯별 가중치(2026-12-20 가이드 표): 장갑은 공격 옵션이 우선이라
        # 생명력·저항 0.8, 방어% 0.7, 치명타 0.85로 낮아져 92→82점. 등급 A는 유지.
        self.assertEqual(res["grade"], "A")
        self.assertEqual(res["total_score"], 82)
        self.assertTrue(res["item"]["corrupted"])
        self.assertTrue(res["item"]["fractured"])
        self.assertIn("타락(제작 불가)", res["craft_badges"])
        fractured_badges = [b for b in res["craft_badges"] if b.startswith("분열(")]
        self.assertTrue(fractured_badges)
        self.assertTrue(all("제작 가능" not in b for b in fractured_badges))
        self.assertEqual(
            res["rune_lines"],
            ["지정사수 속성 부여 가능 (rune)", "결속됨: 투사체 피해 20% 증가 (rune)"],
        )
        self.assertEqual(res["unmatched_mods"], [])
        by_fam = {m["family"]: m for m in res["matches"]}
        self.assertIn("IncreasedLife", by_fam)
        self.assertEqual(by_fam["IncreasedLife"]["tier"], 1)

    def test_ctrl_alt_c_group_fixed_value_over_t1_and_special_groups(self):
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
진노의 행진
단검발 신발
--------
요구 사항: 레벨 80, 59 민첩, 59 지능
--------
아이템 레벨: 82
--------
{ 인챈트 속성 부여 "냉기" (등급: 1) — 냉기, 저항 }
냉기 저항 +69%
{ 각인 속성 부여 "속도" (등급: 1) — 속도 }
이동 속도 5% 증가
{ 접두어 속성 부여 "종마의" (등급: 1) — 속도 }
이동 속도 43% 증가
{ 접두어 속성 부여 "심령의" (등급: 1) — 회피, 에너지 보호막 }
회피 및 에너지 보호막 50% 증가
기절 한계치 +150"""
        item = G.parse_item_text(txt)
        self.assertEqual(item["enchant_lines"], ["냉기 저항 +69%"])
        self.assertEqual(item["rune_lines"], ["이동 속도 5% 증가"])
        res = G.grade_item(txt, self.rules)
        by_fam = {m["family"]: m for m in res["matches"]}
        self.assertEqual(by_fam["MovementVelocity"]["tier"], 1)
        self.assertEqual(by_fam["DefencesPercentAndStunThreshold"]["tier"], 1)
        self.assertTrue(by_fam["DefencesPercentAndStunThreshold"]["hybrid"])
        self.assertEqual(res["unmatched_mods"], [])

    def test_total_resistances_all_and_maximum_excluded(self):
        item = {
            "mod_lines": ["모든 원소 저항 +10%", "최대 화염 저항 +5%", "카오스 저항 +7%"],
            "enchant_lines": ["모든 저항 +3% (enchant)"],
            "rune_lines": ["결속됨: 냉기 저항 +2% (rune)"],
        }
        self.assertEqual(
            G.compute_total_resistances(item),
            {"fire": 13, "cold": 15, "lightning": 13, "chaos": 10, "elemental_total": 41, "total": 51},
        )


class RealWorldBootsFixturesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.normpath(os.path.join(HERE, "..", "..", "rules", "rules-scoring.json")))

    def test_boots_120divine_sanctified_over_t1_move_speed_is_s(self):
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
진노의 행진
단검발 신발
--------
회피: 398 (augmented)
에너지 보호막: 122 (augmented)
--------
요구 사항: 레벨 80, 59 민첩, 59 지능
--------
홈: S S
--------
아이템 레벨: 82
--------
이동 속도 5% 증가 (rune)
인내 충전 획득 시 15% 확률로 인내 충전 1개 추가 획득 (rune)
결속됨: 인내 충전 최대치 +1 (rune)
결속됨: 재사용 대기시간 회복 속도 10% 증가 (rune)
--------
회피 및 에너지 보호막 96% 증가 (fractured)
회피 +63
에너지 보호막 최대치 +19
화염 저항 +51%
번개 저항 +33%
발견하는 아이템 희귀도 13% 증가 (crafted)
이동 속도 43% 증가 (desecrated)
--------
축성
--------
분열된 아이템"""
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "S")
        # 방어 이중 계산 축소 + 가치 가중치: DefencesPercent T1 30×0.85=25.5,
        # BaseLocalDefences T2 22×0.5=11 → 감쇠 후 25.5+5.5=31. 총 91점 S 유지.
        self.assertEqual(res["total_score"], 91)
        self.assertTrue(res["item"]["sanctified"])
        self.assertIn("축성", res["craft_badges"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(len(res["rune_lines"]), 4)
        by_fam = {m["family"]: m for m in res["matches"]}
        self.assertEqual(by_fam["MovementVelocity"]["tier"], 1)
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["ItemFoundRarityIncrease"]["role"], "dead")
        self.assertEqual(contrib["ItemFoundRarityIncrease"]["credited"], 0.0)
        self.assertTrue(contrib["ItemFoundRarityIncrease"]["crafted"])
        self.assertFalse(any(c["code"].startswith("trash_slots") for c in res["score"]["caps"]))
        dd = res["score"]["defence_decay"]
        self.assertTrue(dd["applied"])
        self.assertEqual(dd["top"]["family"], "DefencesPercent")
        self.assertEqual(dd["before"], 36.5)
        self.assertEqual(dd["after"], 31.0)
        self.assertEqual(contrib["DefencesPercent"]["credited"], 25.5)
        self.assertEqual(contrib["BaseLocalDefences"]["credited"], 5.5)
        self.assertEqual(contrib["BaseLocalDefences"]["defence_decay_factor"], 0.5)
        self.assertFalse(res["score"]["defence_cap"]["applied"])
        self.assertFalse(res["score"]["resistance_stack_bonus"]["applied"])
        self.assertIn("룬:", G.format_result(res))
        self.assertIn("방어군 감쇠: 최고 방어% T1 +25.5 유지", G.format_result(res))

    def test_boots_199divine_enchant_total_resistance_displayed(self):
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
영혼 질주
마법사 레깅스
--------
퀄리티: +20% (augmented)
방어도: 212 (augmented)
에너지 보호막: 59 (augmented)
--------
요구 사항: 레벨 75, 56 힘, 56 지능
--------
홈: S
--------
아이템 레벨: 86
--------
냉기 저항 +69% (enchant)
--------
냉기 저항 +18% (rune)
결속됨: 생명력 최대치 +20 (rune)
결속됨: 마나 최대치 +20 (rune)
--------
이동 속도 30% 증가
방어도 및 에너지 보호막 32% 증가
화염 저항 +29%
냉기 저항 +39%
번개 저항 +31%
기절 한계치 +44
--------
타락
--------
메모: ~b/o 199 divine"""
        res = G.grade_item(txt, self.rules)
        # 저항 스택 보너스(2026-12-19 셋톡 #253~#263): 룬 제외·인챈트 포함 총 저항합 168%/냉기 108% → 2단계 +20.
        # 보너스 포함 76점 S (저항 외 코어 25.4 = MovementVelocity T2 22 + DefencesPercent T6 4×0.85, 게이트 통과).
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["total_score"], 76)
        self.assertEqual(res["score"]["base_grade"], "S")
        self.assertEqual(res["score"]["applied_caps"], [])
        self.assertEqual(res["enchant_lines"], ["냉기 저항 +69% (enchant)"])
        self.assertEqual(len(res["rune_lines"]), 3)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(
            res["total_resistances"],
            {"fire": 29, "cold": 126, "lightning": 31, "chaos": 0, "elemental_total": 186, "total": 186},
        )
        # 스택 임계치 계산용은 룬 제외·인챈트 포함으로 분리: 냉기 69(인챈트)+39=108, 총합 168 (룬 +18 제외)
        self.assertEqual(
            res["resistance_stack_totals"],
            {"fire": 29, "cold": 108, "lightning": 31, "chaos": 0, "elemental_total": 168, "total": 168},
        )
        rsb = res["score"]["resistance_stack_bonus"]
        self.assertTrue(rsb["applied"])
        self.assertEqual(rsb["tier"], 2)
        self.assertEqual(rsb["bonus"], 20)
        self.assertEqual(rsb["total"], 168.0)
        self.assertEqual(rsb["max_single"], 108.0)
        self.assertEqual(rsb["max_element"], "cold")
        self.assertEqual(rsb["non_resistance_core"], 25.4)
        self.assertEqual(rsb["basis"], "rune_excluded_enchant_included_elemental_only")
        self.assertTrue(any("저항 스택 보너스 +20 적용 (2단계)" in r for r in res["reasons"]))
        formatted = G.format_result(res)
        self.assertIn("총 저항합: 186%", formatted)
        self.assertIn("인챈트: 냉기 저항 +69% (enchant)", formatted)
        self.assertIn("스택 기준 원소 저항합(룬 제외·고정 속성·인챈트 포함·카오스 제외): 168%", formatted)
        self.assertIn("저항 스택 보너스: +20 (2단계", formatted)
        self.assertIn("76점 S", formatted)

    def test_boots_60divine_es_triple_resistance_stays_s(self):
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
부패하는 발굽
모래맹세 샌들
--------
퀄리티: +20% (augmented)
에너지 보호막: 301 (augmented)
--------
요구 사항: 레벨 75, 101 지능
--------
홈: S
--------
아이템 레벨: 84
--------
냉기 저항 +22% (rune)
결속됨: 생명력 최대치 +20 (rune)
결속됨: 마나 최대치 +20 (rune)
--------
에너지 보호막 최대치 +52 (fractured)
에너지 보호막 93% 증가
화염 저항 +43%
냉기 저항 +43%
번개 저항 +44%
이동 속도 30% 증가 (desecrated)
--------
분열된 아이템
--------
메모: ~b/o 60 divine"""
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "S")
        # 방어 이중 계산 축소 + 가치 가중치: DefencesPercent T1 25.5 + BaseLocalDefences T1 15
        # → 감쇠 후 25.5+7.5=33. 총 85점 S 유지 (저항 스택 기준 130% < 140 → 보너스 0).
        self.assertEqual(res["score"]["base_grade"], "S")
        self.assertEqual(res["total_score"], 85)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(len(res["rune_lines"]), 3)
        self.assertEqual(res["total_resistances"]["total"], 152)
        self.assertEqual(res["resistance_stack_totals"]["total"], 130)
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["BaseLocalDefences"]["credited"], 7.5)
        self.assertEqual(contrib["DefencesPercent"]["credited"], 25.5)
        self.assertEqual(contrib["BaseLocalDefences"]["defence_decay_factor"], 0.5)
        self.assertEqual(contrib["BaseLocalDefences"]["raw_points"], 15.0)
        dd = res["score"]["defence_decay"]
        self.assertTrue(dd["applied"])
        self.assertEqual(dd["before"], 40.5)
        self.assertEqual(dd["after"], 33.0)
        self.assertEqual(dd["top"]["family"], "DefencesPercent")
        self.assertFalse(res["score"]["defence_cap"]["applied"])
        self.assertEqual(res["score"]["defence_cap"]["raw"], 33.0)
        rsb = res["score"]["resistance_stack_bonus"]
        self.assertFalse(rsb["applied"])
        self.assertEqual(rsb["bonus"], 0)
        self.assertEqual(rsb["total"], 130.0)
        out = G.format_result(res)
        self.assertIn("85점 S", out)
        self.assertIn("방어군 감쇠: 최고 방어% T1 +25.5 유지", out)
        self.assertIn("기본 방어력 T1 [코어] +7.5 (가치 가중치 ×0.5) (방어군 감쇠 ×0.5: 원래 15)", out)
        self.assertIn("방어% T1 [코어] +25.5 (가치 가중치 ×0.85)", "\n".join(res["reasons"]))


class DefenceDecayAndResistanceStackTests(unittest.TestCase):
    """2026-12-19 셋톡 #253~#263 확정: 방어군 0.5x 감쇠 + 상한 45 / 저항 스택 2단계(+10/+20, 룬 제외·인챈트 포함)."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.normpath(os.path.join(HERE, "..", "..", "rules", "rules-scoring.json")))

    def test_defence_three_lines_decayed_and_capped_to_45(self):
        # 방어 3줄 고티어 도배 + 가치 가중치: DefencesPercent 25.5 + AndDefencePercent 22.5×0.5
        # + BaseLocalDefences 15×0.5 = 44.25 (상한 45 아래) + 생명력 T1 30 = 74점 S.
        txt = """아이템 종류: 갑옷
아이템 희귀도: 희귀
심연의 갑주
전쟁군주 흉갑
--------
방어도: 1200 (augmented)
--------
요구 사항: 레벨 80, 180 힘
--------
아이템 레벨: 86
--------
방어도 110% 증가
방어도 +310
방어도 +95
방어도 42% 증가
생명력 최대치 +250
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        sc = res["score"]
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["total_score"], 74)
        dd = sc["defence_decay"]
        self.assertTrue(dd["applied"])
        self.assertEqual(dd["factor"], 0.5)
        self.assertEqual(dd["before"], 63.0)
        self.assertEqual(dd["after"], 44.25)
        dc = sc["defence_cap"]
        self.assertFalse(dc["applied"])
        self.assertEqual(dc["cap"], 45)
        self.assertEqual(dc["raw"], 44.25)
        self.assertEqual(dc["total"], 44.25)
        self.assertEqual(len(dc["capped"]), 0)
        contrib = {c["family"]: c for c in sc["contributions"]}
        self.assertEqual(contrib["BaseLocalDefences"]["credited"], 7.5)
        self.assertEqual(contrib["BaseLocalDefencesAndDefencePercent"]["credited"], 11.25)
        self.assertEqual(contrib["DefencesPercent"]["credited"], 25.5)
        self.assertEqual(contrib["IncreasedLife"]["credited"], 30.0)
        defence_sum = sum(
            c["credited"] for c in sc["contributions"] if c["family"] in G.DEFAULT_SCORING["defence_families"]
        )
        self.assertEqual(defence_sum, 44.25)
        out = G.format_result(res)
        self.assertIn("방어군 감쇠: 최고 방어% T1 +25.5 유지", out)
        self.assertNotIn("방어군 상한 적용", out)

    def test_normal_three_res_high_roll_141_with_core_tier1_bonus_a_to_s(self):
        # 일반 3저항 고롤 47×3=141% + 코어 충분(생명력 T1 30): 보너스 전 60점 A → +10 → 70점 S.
        txt = """아이템 종류: 투구
아이템 희귀도: 희귀
제국의 투구
제국의 대헬름
--------
요구 사항: 레벨 80, 115 힘
--------
아이템 레벨: 82
--------
화염 저항 +47%
냉기 저항 +47%
번개 저항 +47%
생명력 최대치 +179
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        sc = res["score"]
        self.assertEqual(res["unmatched_mods"], [])
        rsb = sc["resistance_stack_bonus"]
        self.assertTrue(rsb["applied"])
        self.assertEqual(rsb["tier"], 1)
        self.assertEqual(rsb["bonus"], 10)
        self.assertEqual(rsb["total"], 141.0)
        self.assertEqual(rsb["max_single"], 47.0)
        self.assertEqual(rsb["non_resistance_core"], 30.0)
        # 보너스 전 60점 A → 보너스 후 70점 S
        self.assertEqual(sc["core"], 60.0)
        self.assertEqual(res["total_score"], 70)
        self.assertEqual(sc["base_grade"], "S")
        self.assertEqual(sc["applied_caps"], [])
        self.assertEqual(res["grade"], "S")
        out = G.format_result(res)
        self.assertIn("70점 S", out)
        self.assertIn("저항 스택 보너스: +10 (1단계", out)
        self.assertIn("저항 스택 보너스 +10 적용 (1단계)", "\n".join(res["reasons"]))

    def test_resistance_stack_bonus_weak_non_resistance_core_capped_to_a(self):
        # 저항 스택 2단계(+20)가 붙어도 저항 외 코어가 약하면(비저항 코어 22 < 25) S 불가 — 최대 A 상한.
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
진노의 행진
단검발 신발
--------
요구 사항: 레벨 80, 59 민첩, 59 지능
--------
아이템 레벨: 82
--------
냉기 저항 +69% (enchant)
--------
화염 저항 +47%
냉기 저항 +47%
번개 저항 +47%
이동 속도 30% 증가
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        sc = res["score"]
        self.assertEqual(res["unmatched_mods"], [])
        rsb = sc["resistance_stack_bonus"]
        self.assertTrue(rsb["applied"])
        self.assertEqual(rsb["tier"], 2)
        self.assertEqual(rsb["bonus"], 20)
        self.assertEqual(rsb["total"], 210.0)
        self.assertEqual(rsb["non_resistance_core"], 22.0)
        self.assertEqual(sc["core"], 52.0)
        self.assertEqual(res["total_score"], 72)
        self.assertEqual(sc["base_grade"], "S")
        self.assertIn("resistance_stack_s_gate", sc["applied_caps"])
        self.assertEqual(res["grade"], "A")
        self.assertTrue(any("저항 스택 단독 S 진입 금지" in r for r in res["reasons"]))

        # 보너스 없이 저항 3줄만(47×3=141 → +10, 저항 외 코어 0)이면 30+10=40점 B — S로 새지 않는다.
        only_res = """아이템 종류: 투구
아이템 희귀도: 희귀
제국의 투구
제국의 대헬름
--------
요구 사항: 레벨 80, 115 힘
--------
아이템 레벨: 82
--------
화염 저항 +47%
냉기 저항 +47%
번개 저항 +47%
--------
메모: test"""
        res2 = G.grade_item(only_res, self.rules)
        sc2 = res2["score"]
        self.assertTrue(sc2["resistance_stack_bonus"]["applied"])
        self.assertEqual(sc2["resistance_stack_bonus"]["bonus"], 10)
        self.assertEqual(sc2["resistance_stack_bonus"]["non_resistance_core"], 0.0)
        self.assertEqual(res2["total_score"], 40)
        self.assertEqual(sc2["base_grade"], "B")
        self.assertEqual(res2["grade"], "B")
        self.assertNotIn("resistance_stack_s_gate", sc2["applied_caps"])

    def test_resistance_stack_excludes_runes_includes_enchant(self):
        # 룬 제외·인챈트 포함 분리: 룬 포함 표시 총합은 142%지만 룬 제외 기준 120% < 140 → 보너스 0.
        txt = """아이템 종류: 투구
아이템 희귀도: 희귀
제국의 투구
제국의 대헬름
--------
요구 사항: 레벨 80, 115 힘
--------
아이템 레벨: 82
--------
결속됨: 냉기 저항 +22% (rune)
--------
화염 저항 +40%
냉기 저항 +40%
번개 저항 +40%
생명력 최대치 +179
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        sc = res["score"]
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["total_resistances"]["total"], 142)
        self.assertEqual(res["resistance_stack_totals"]["total"], 120)
        self.assertEqual(res["resistance_stack_totals"]["cold"], 40)
        rsb = sc["resistance_stack_bonus"]
        self.assertFalse(rsb["applied"])
        self.assertEqual(rsb["bonus"], 0)
        self.assertEqual(rsb["total"], 120.0)
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["grade"], "A")
        out = G.format_result(res)
        self.assertIn("총 저항합: 142%", out)
        self.assertIn("스택 기준 원소 저항합(룬 제외·고정 속성·인챈트 포함·카오스 제외): 120%", out)
        # 같은 저항에 인챈트 20%를 더하면(룬 제외 140%) 1단계 +10 → 70점 S
        txt_ench = txt.replace("결속됨: 냉기 저항 +22% (rune)", "냉기 저항 +20% (enchant)")
        res2 = G.grade_item(txt_ench, self.rules)
        self.assertEqual(res2["resistance_stack_totals"]["total"], 140)
        self.assertTrue(res2["score"]["resistance_stack_bonus"]["applied"])
        self.assertEqual(res2["score"]["resistance_stack_bonus"]["tier"], 1)
        self.assertEqual(res2["score"]["resistance_stack_bonus"]["bonus"], 10)
        self.assertEqual(res2["total_score"], 70)
        self.assertEqual(res2["grade"], "S")

    def test_defence_decay_and_cap_unit(self):
        # compute_score 단위(가중치 반영): 방어% T1 25.5 + 방어 flat T1 15×0.5 = 33.
        # 방어%·생명력 하이브리드까지 3줄이면 감쇠 후 47.25 → 상한 45.
        cfg = G.merge_scoring_config(self.rules)
        self.assertEqual(cfg["defence_decay"], 0.5)
        self.assertEqual(cfg["defence_cap"], 45)
        two = G.compute_score(
            [
                {"family": "BaseLocalDefences", "tier": 1},
                {"family": "DefencesPercent", "tier": 1},
            ],
            {"BaseLocalDefences", "DefencesPercent"},
            [],
            cfg=cfg,
        )
        self.assertTrue(two["defence_decay"]["applied"])
        self.assertEqual(two["core"], 33.0)
        self.assertEqual(two["defence_cap"]["applied"], False)
        three = G.compute_score(
            [
                {"family": "BaseLocalDefences", "tier": 1},
                {"family": "DefencesPercent", "tier": 1},
                {"family": "BaseLocalDefencesAndLife", "tier": 1},
            ],
            {"BaseLocalDefences", "DefencesPercent", "BaseLocalDefencesAndLife"},
            [],
            cfg=cfg,
        )
        self.assertTrue(three["defence_cap"]["applied"])
        self.assertEqual(three["core"], 45.0)
        self.assertEqual(sum(c["credited"] for c in three["contributions"]), 45.0)

    def test_defence_families_cover_es_evasion_armour_and_hybrids(self):
        cfg = G.merge_scoring_config(self.rules)
        fams = set(cfg["defence_families"])
        self.assertIn("BaseLocalDefences", fams)
        self.assertIn("DefencesPercent", fams)
        self.assertIn("BaseLocalDefencesAndLife", fams)
        self.assertIn("BaseLocalDefencesAndDefencePercent", fams)
        self.assertIn("BaseLocalDefencesAndMana", fams)
        self.assertIn("IncreasedEnergyShield", fams)
        self.assertIn("EnergyShieldPercent", fams)
        self.assertIn("IncreasedEvasionRating", fams)
        self.assertIn("EvasionRatingPercent", fams)
        self.assertIn("IncreasedPhysicalDamageReductionRating", fams)
        self.assertIn("IncreasedPhysicalDamageReductionRatingPercent", fams)
        self.assertIn("DefencesPercentAndStunThreshold", fams)
        # 설정된 방어 패밀리 이름이 실제 룰셋 패밀리와 일치하는지 확인
        all_fams = set()
        for cdata in self.rules.classes.values():
            for vdata in cdata["variants"].values():
                all_fams |= set(vdata.get("families", {}).keys())
        self.assertTrue(fams <= all_fams, fams - all_fams)


class BowLiveIssueImplicitFracturedTests(GraderTestBase):
    """실측 활 버그 2건 회귀 고정 — 고정 속성(implicit) 분리 + Ctrl+Alt+C 분열 헤더/배지·fractured 플래그."""

    def make_ctrl_c_bow_with_implicit(self):
        mods = [
            "징표 스킬 제한 +1 (implicit)",
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 2),
        ]
        return self.build_item("Bows", "Rare", "Heavy Bow", 64, mods, name="진노의 파멸")

    def test_ctrl_c_implicit_line_is_separated_from_unmatched(self):
        text = self.make_ctrl_c_bow_with_implicit()
        item = G.parse_item_text(text)
        self.assertEqual(item["implicit_lines"], ["징표 스킬 제한 +1 (implicit)"])
        self.assertNotIn("징표 스킬 제한 +1", item["mod_lines"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["implicit_lines"], ["징표 스킬 제한 +1 (implicit)"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertNotIn("징표 스킬 제한 +1", " ".join(res["unmatched_mods"]))
        self.assertFalse(any(m.get("family") == "징표 스킬 제한 +1" for m in res["matches"]))
        self.assertEqual(len(res["matches"]), 1)
        self.assertEqual(res["matches"][0]["family"], "IncreasedAttackSpeed")
        out = G.format_result(res)
        self.assertIn("고정 속성: 징표 스킬 제한 +1 (implicit)", out)
        self.assertNotIn("미해석 옵션", out)

    def test_ctrl_alt_c_implicit_header_is_separated(self):
        # 실제 클라이언트 고정 속성 헤더: `{ 고정 속성 부여 — 태그 }` (이름·등급 없음)
        txt = """아이템 종류: 활
아이템 희귀도: 희귀
진노의 파멸
무거운 활
--------
요구 사항: 레벨 61, 108 민첩
--------
아이템 레벨: 64
--------
{ 고정 속성 부여 — 공격 }
징표 스킬 제한 +1
{ 접두어 속성 부여 "신속한" (등급: 2) — 속도 }
공격 속도 15% 증가"""
        h = G.parse_mod_header("{ 고정 속성 부여 — 공격 }")
        self.assertEqual((h["affix"], h["tier"], h["tags"]), ("implicit", None, ["공격"]))
        item = G.parse_item_text(txt)
        self.assertEqual(item["implicit_lines"], ["징표 스킬 제한 +1"])
        self.assertNotIn("징표 스킬 제한 +1", item["mod_lines"])
        self.assertEqual([g["affix"] for g in item["mod_groups"]], ["prefix"])
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["implicit_lines"], ["징표 스킬 제한 +1"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual([m["family"] for m in res["matches"]], ["IncreasedAttackSpeed"])
        # 이름·등급이 적힌 헤더나 종류만 적힌 헤더({ 고정 속성 })도 같은 취급
        for alt_header in ('{ 고정 속성 부여 "징표의" (등급: 1) }', "{ 고정 속성 }"):
            alt = txt.replace("{ 고정 속성 부여 — 공격 }", alt_header)
            res_alt = G.grade_item(alt, self.rules)
            self.assertEqual(res_alt["implicit_lines"], ["징표 스킬 제한 +1"])
            self.assertEqual(res_alt["unmatched_mods"], [])

    def test_ctrl_alt_c_fractured_header_sets_flag_and_badge_uses_mod_line(self):
        txt = """아이템 종류: 활
아이템 희귀도: 희귀
진노의 파멸
무거운 활
--------
요구 사항: 레벨 61, 108 민첩
--------
아이템 레벨: 64
--------
{ 고정 속성 부여 — 공격 }
징표 스킬 제한 +1
{ 분열된 접두어 속성 부여 "차디찬" (등급: 7) — 피해, 원소, 냉기, 공격 }
냉기 피해 12(11-15)~24(17-24) 추가
{ 접두어 속성 부여 "신속한" (등급: 2) — 속도 }
공격 속도 15% 증가
--------
분열된 아이템"""
        h = G.parse_mod_header('{ 분열된 접두어 속성 부여 "차디찬" (등급: 7) — 피해, 원소, 냉기, 공격 }')
        self.assertIsNotNone(h)
        self.assertEqual((h["affix"], h["name"], h["tier"]), ("prefix", "차디찬", 7))
        self.assertTrue(h["fractured"])
        h2 = G.parse_mod_header('{ 분열된 접미어 속성 부여 "고드름의" (등급: 3) — 냉기, 저항 }')
        self.assertEqual((h2["affix"], h2["fractured"]), ("suffix", True))
        h3 = G.parse_mod_header('{ Fractured Prefix Modifier "Frigid" (Tier: 7) — Damage, Cold }')
        self.assertEqual((h3["affix"], h3["fractured"], h3["tier"]), ("prefix", True, 7))

        item = G.parse_item_text(txt)
        self.assertTrue(item["fractured"])
        self.assertEqual(item["fractured_lines"], ["냉기 피해 12~24 추가"])
        self.assertFalse(any("분열된 접두어" in x or x.startswith("{") for x in item["fractured_lines"]))
        self.assertEqual(item["implicit_lines"], ["징표 스킬 제한 +1"])
        self.assertNotIn("징표 스킬 제한 +1", item["mod_lines"])

        res = G.grade_item(txt, self.rules)
        self.assertTrue(res["item"]["fractured"])
        self.assertEqual(res["unmatched_mods"], [])
        by_fam = {m["family"]: m for m in res["matches"]}
        self.assertIn("ColdDamage", by_fam)
        self.assertTrue(by_fam["ColdDamage"]["fractured"])
        self.assertEqual(by_fam["ColdDamage"]["affix"], "prefix")
        self.assertEqual(by_fam["ColdDamage"]["affix_name"], "차디찬")
        self.assertEqual(by_fam["ColdDamage"]["tier"], 7)
        self.assertFalse(by_fam["IncreasedAttackSpeed"]["fractured"])
        contrib = {c["family"]: c for c in (res.get("score_contributions") or [])}
        if contrib:
            self.assertTrue(contrib["ColdDamage"]["fractured"])
            self.assertFalse(contrib["IncreasedAttackSpeed"]["fractured"])
        frac_badges = [b for b in res["craft_badges"] if b.startswith("분열(")]
        self.assertEqual(len(frac_badges), 1)
        self.assertEqual(frac_badges[0], "분열(냉기 피해 12~24 추가 고정 · 제작 가능)")
        badge = frac_badges[0]
        self.assertNotIn("분열된", badge)
        self.assertNotIn("{", badge)
        self.assertNotIn("속성 부여", badge)
        self.assertNotIn("등급", badge)
        out = G.format_result(res)
        self.assertIn("고정 속성: 징표 스킬 제한 +1", out)
        self.assertIn("분열(냉기 피해 12~24 추가 고정", out)
        self.assertIn("분열]", out)

    def test_ctrl_c_fractured_annotation_sets_match_flag(self):
        mods = ["냉기 피해 12~24 추가 (fractured)"]
        text = self.build_item("Bows", "Rare", "Heavy Bow", 64, mods, name="진노의 파멸")
        res = G.grade_item(text, self.rules)
        self.assertTrue(res["item"]["fractured"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(len(res["matches"]), 1)
        self.assertEqual(res["matches"][0]["family"], "ColdDamage")
        self.assertTrue(res["matches"][0]["fractured"])
        self.assertEqual(
            [b for b in res["craft_badges"] if b.startswith("분열(")],
            ["분열(냉기 피해 12~24 추가 고정 · 제작 가능)"],
        )


class ChaosResistanceSeparationTests(unittest.TestCase):
    """2026-12-19 주인님 승인: 카오스 저항을 원소 저항 상한(30)에서 분리.

    카오스 1티어는 24~27%로 원소 1티어(41~45%)보다 수치가 낮고 붙을 확률이 1/4이라 희귀한데,
    상한에 같이 묶이면 원소 저항에 묻혀 깎였다(창고 정리 중 주인님 발견).
    카오스는 티어 점수 그대로 기여하고, 저항 스택 보너스 총합은 원소만으로 계산한다
    (카오스까지 넣으면 같은 줄이 풀점수+스택 임계치로 이중 보상받는다).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.normpath(os.path.join(HERE, "..", "..", "rules", "rules-scoring.json")))

    def test_boots_ms_life_two_elemental_chaos_t1_chaos_full_points(self):
        # 이동30(T2 22)+생명력T1 30+화염45/냉기45(원소 상한 30)+카오스27(T1 30 풀점수) = 112점 S.
        # 분리 전에는 저항 3줄이 상한 30에 묶여 카오스가 10점으로 깎여 82점 S였다.
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
시험 장화
단검발 신발
--------
요구 사항: 레벨 80, 59 민첩, 59 지능
--------
아이템 레벨: 82
--------
이동 속도 30% 증가
생명력 최대치 +159
화염 저항 +45%
냉기 저항 +45%
카오스 저항 +27%
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["total_score"], 112)
        rc = res["score"]["resistance_cap"]
        self.assertTrue(rc["applied"])
        self.assertEqual(rc["raw"], 60.0)  # 원소 2줄만
        self.assertEqual(rc["total"], 30.0)
        self.assertEqual(rc["chaos_excluded_points"], 30.0)
        self.assertEqual({x["family"] for x in rc["capped"]}, {"FireResistance", "ColdResistance"})
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["ChaosResistance"]["credited"], 30.0)
        self.assertNotIn("capped_by", contrib["ChaosResistance"])
        # 원소합 90% < 140 → 스택 보너스 없음 (카오스 포함 117%여도 마찬가지)
        self.assertFalse(res["score"]["resistance_stack_bonus"]["applied"])

    def test_plain_low_chaos_boots_do_not_jump(self):
        # 평범한 장화(이동20+화염26/냉기26+카오스11 T5)는 분리해도 B에 머문다 — 과탐 방지.
        txt = """아이템 종류: 장화
아이템 희귀도: 희귀
시험 장화
단검발 신발
--------
요구 사항: 레벨 80, 59 민첩, 59 지능
--------
아이템 레벨: 82
--------
이동 속도 20% 증가
화염 저항 +26%
냉기 저항 +26%
카오스 저항 +11%
기절 한계치 +44
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["total_score"], 36)  # 기절 한계치 서포트 강등·가중치 0.4 반영
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["ChaosResistance"]["credited"], 5.0)

    def test_stack_bonus_total_excludes_chaos(self):
        # 원소합 120% + 카오스 27% = 총합 147%여도 스택 보너스는 원소만 보므로 0.
        # 카오스 T1은 상한 밖 풀점수 30으로 이미 보상받는다(이중 보상 방지).
        txt = """아이템 종류: 투구
아이템 희귀도: 희귀
제국의 투구
제국의 대헬름
--------
요구 사항: 레벨 80, 115 힘
--------
아이템 레벨: 82
--------
화염 저항 +40%
냉기 저항 +40%
번개 저항 +40%
카오스 저항 +27%
생명력 최대치 +179
--------
메모: test"""
        res = G.grade_item(txt, self.rules)
        rsb = res["score"]["resistance_stack_bonus"]
        self.assertFalse(rsb["applied"])
        self.assertEqual(rsb["bonus"], 0)
        self.assertEqual(rsb["total"], 120.0)
        self.assertEqual(rsb["grand_total"], 147.0)
        self.assertEqual(rsb["chaos"], 27.0)
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["ChaosResistance"]["credited"], 30.0)
        self.assertEqual(res["total_score"], 90)
        self.assertEqual(res["grade"], "S")

    def test_chaos_counts_as_resistance_core_for_s_gate(self):
        # S 게이트의 "저항 외 코어"에서는 카오스도 저항으로 센다 — 카오스 풀점수로
        # 저항 외 코어를 부풀려 스택 보너스 S 게이트를 우회하지 못한다.
        cfg = G.merge_scoring_config(self.rules)
        score = G.compute_score(
            [
                {"family": "FireResistance", "tier": 1},
                {"family": "ColdResistance", "tier": 1},
                {"family": "LightningResistance", "tier": 1},
                {"family": "ChaosResistance", "tier": 1},
                {"family": "MovementVelocity", "tier": 2},
            ],
            {"FireResistance", "ColdResistance", "LightningResistance", "ChaosResistance", "MovementVelocity"},
            [],
            cfg=cfg,
            resistance_totals={"fire": 47, "cold": 47, "lightning": 47, "chaos": 27, "total": 168},
        )
        rsb = score["resistance_stack_bonus"]
        self.assertEqual(rsb["total"], 141.0)  # 원소만
        self.assertEqual(rsb["bonus"], 10)
        self.assertEqual(rsb["non_resistance_core"], 22.0)  # 이동 T2만 (카오스 30 제외)



class KeyOptionsTests(GraderTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def grade_rare(self, item_class, base, ilvl, mods, requires):
        text = self.build_item(item_class, "Rare", base, ilvl, mods, requires=requires)
        return G.grade_item(text, self.full_rules)

    def test_gem_level_wins_tie_and_label_keeps_actual_value(self):
        # 소환수 젬 +3 사례: 생명력 T1과 동점(30)이어도 가격 핵심인 젬 레벨을 먼저 띄운다.
        opts = G.key_options([
            {"family": "IncreasedLife", "tier": 1, "role": "core", "credited": 30.0,
             "lines": ["생명력 최대치 +179"]},
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "role": "core", "credited": 30.0,
             "lines": ["모든 소환수 스킬 젬 레벨 +3"]},
            {"family": "FireResistance", "tier": 2, "role": "core", "credited": 22.0,
             "lines": ["화염 저항 +36%"]},
            {"family": "ItemFoundRarity", "tier": 1, "role": "dead", "credited": 0.0,
             "lines": ["아이템 희귀도 20% 증가"]},
        ])
        self.assertEqual([o["family"] for o in opts],
                         ["IncreaseSocketedGemLevel", "IncreasedLife"])
        self.assertIn("+3", G.format_key_options(opts))

    def test_grade_item_exposes_key_options_in_result_and_format(self):
        res = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritPercent", 1),
                self.tier_text("Sceptres", "Sceptres", "LocalIncreasedSpiritAndMana", 1).replace(" / ", "\n"),
                self.tier_text("Sceptres", "Sceptres", "IncreaseSocketedGemLevel", 2),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertTrue(res["key_options"])
        self.assertEqual(res["score"]["key_options"], res["key_options"])
        self.assertIn("핵심 옵션 (EE2에서 먼저 켤 것):", G.format_result(res))

    def test_summon_gem_plus3_b_item_grade_line_has_key_summary(self):
        # 실제 사례: B 등급 소환수 젬 +3 아이템 → 등급 줄에 `B · 핵심: 소환수 젬 +3`
        res = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [self.tier_text("Sceptres", "Sceptres", "IncreaseSocketedGemLevel", 2, substr="소환수")],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["key_summary"], "소환수 젬 +3")
        self.assertEqual([o["family"] for o in res["key_options"]], ["IncreaseSocketedGemLevel"])
        out = G.format_result(res)
        self.assertIn("B (애매·보류 (B)) · 핵심: 소환수 젬 +3", out)
        self.assertNotIn("1엑잘", out)
        self.assertNotIn("1엑잘", json.dumps(res, ensure_ascii=False))
        # JSON으로도 key_summary/key_options가 그대로 실린다
        round_trip = json.loads(json.dumps(res, ensure_ascii=False))
        self.assertEqual(round_trip["key_summary"], "소환수 젬 +3")

    def test_summon_gem_plus3_with_second_core_option_shows_two_keys(self):
        res = self.grade_rare(
            "Sceptres", "Hallowed Sceptre", 82,
            [
                self.tier_text("Sceptres", "Sceptres", "IncreaseSocketedGemLevel", 2, substr="소환수"),
                self.tier_text("Sceptres", "Sceptres", "MinionLife", 2),
            ],
            "Level 80, 100 Str, 67 Int",
        )
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["key_summary"].startswith("소환수 젬 +3, "))
        self.assertIn("소환수 생명력", res["key_summary"])
        self.assertIn("· 핵심: " + res["key_summary"], G.format_result(res))

    def test_gem_level_concise_labels_cover_minion_projectile_spell(self):
        for line, expected in (
            ("모든 소환수 스킬 레벨 +3", "소환수 젬 +3"),
            ("모든 투사체 스킬 레벨 +2", "투사체 젬 +2"),
            ("모든 주문 스킬 레벨 +3", "모든 주문 젬 +3"),
            ("+3 to Level of all Minion Skills", "소환수 젬 +3"),
            ("+2 to Level of all Projectile Skills", "투사체 젬 +2"),
        ):
            opts = G.key_options([
                {"family": "IncreaseSocketedGemLevel", "tier": 2, "role": "core", "credited": 22.0, "lines": [line]},
            ])
            self.assertEqual([o["label"] for o in opts], [expected], line)
            self.assertEqual(G.format_key_options(opts), expected)

    def test_boots_move_speed_and_elemental_resistance_summary(self):
        res = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [
                self.tier_text("Boots", "Boots_dex", "MovementVelocity", 1),
                self.tier_text("Boots", "Boots_dex", "FireResistance", 1),
                self.tier_text("Boots", "Boots_dex", "ColdResistance", 1),
                self.tier_text("Boots", "Boots_dex", "IncreasedLife", 2),
            ],
            "Level 80, 108 Dex",
        )
        self.assertIn(res["grade"], ("S", "A", "B"))
        # 원소 저항 2줄은 합산해 하나로: 45 + 45 = 90%
        self.assertEqual(res["key_summary"], "이속 +35%, 원소저항 +90%")
        self.assertIn("· 핵심: 이속 +35%, 원소저항 +90%", G.format_result(res))
        self.assertEqual(res["key_options"][0]["family"], "MovementVelocity")
        self.assertEqual(res["key_options"][1]["family"], "ElementalResistance")

    def test_boots_chaos_resistance_is_shown_as_key_option(self):
        res = self.grade_rare(
            "Boots", "Drakeskin Boots", 82,
            [
                self.tier_text("Boots", "Boots_dex", "ChaosResistance", 1),
                self.tier_text("Boots", "Boots_dex", "IncreasedLife", 2),
                self.tier_text("Boots", "Boots_dex", "MovementVelocity", 2),
            ],
            "Level 80, 108 Dex",
        )
        self.assertIn("카오스저항 +27%", res["key_summary"])
        self.assertIn("이속 +30%", res["key_summary"])
        self.assertIn("· 핵심: 카오스저항 +27%, 이속 +30%", G.format_result(res))

    def test_dead_or_c_item_has_no_key_option_display(self):
        # 무효 옵션만 있는 C 아이템: 다른 핵심은 숨기되 희귀도 T1~T2만 감사 예외로 단독 표시
        res = self.grade_rare(
            "Helmets", "Imperial Greathelm", 82,
            [
                self.tier_text("Helmets", "Helmets_str", "LightRadiusAndAccuracy", 1),
                self.tier_text("Helmets", "Helmets_str", "ItemFoundRarityIncrease", 1),
            ],
            "Level 80, 115 Str",
        )
        self.assertEqual(res["grade"], "C")
        self.assertEqual([o["family"] for o in res["key_options"]], ["ItemFoundRarityIncrease"])
        self.assertTrue(res["key_options"][0].get("display_only"))
        self.assertTrue(res["key_summary"].startswith("아이템 희귀도"))
        self.assertIn("핵심: " + res["key_summary"], G.format_result(res))
        # 저티어 코어 한 줄로 C가 되는 아이템도 검색 힌트를 띄우지 않는다
        low = self.grade_rare(
            "Helmets", "Imperial Greathelm", 82,
            [self.tier_text("Helmets", "Helmets_str", "FireResistance", 4, mode="lo")],
            "Level 80, 115 Str",
        )
        self.assertEqual(low["grade"], "C")
        self.assertEqual(low["key_summary"], "")
        self.assertNotIn("핵심:", G.format_result(low))

    def test_second_key_requires_meaningful_core_and_groups_elemental_res(self):
        opts = G.key_options([
            {"family": "IncreaseSocketedGemLevel", "tier": 2, "role": "core", "credited": 22.0,
             "lines": ["모든 소환수 스킬 레벨 +3"]},
            {"family": "FireResistance", "tier": 1, "role": "core", "credited": 15.0,
             "lines": ["화염 저항 +45%"]},
            {"family": "ColdResistance", "tier": 1, "role": "core", "credited": 15.0,
             "lines": ["냉기 저항 +45%"]},
            {"family": "IncreasedLife", "tier": 4, "role": "core", "credited": 10.0,
             "lines": ["생명력 최대치 +105"]},
        ])
        self.assertEqual([o["label"] for o in opts], ["소환수 젬 +3", "원소저항 +90%"])
        self.assertEqual(opts[1]["family"], "ElementalResistance")
        self.assertEqual(set(opts[1]["families"]), {"FireResistance", "ColdResistance"})
        # 2위가 코어 T4(10점)처럼 약하면 1개만 표시
        only = G.key_options([
            {"family": "IncreaseSocketedGemLevel", "tier": 2, "role": "core", "credited": 22.0,
             "lines": ["모든 소환수 스킬 레벨 +3"]},
            {"family": "FireResistance", "tier": 4, "role": "core", "credited": 10.0,
             "lines": ["화염 저항 +20%"]},
        ])
        self.assertEqual([o["label"] for o in only], ["소환수 젬 +3"])
        self.assertEqual(G.format_key_options(only), "소환수 젬 +3")

    def test_high_tier_rarity_is_display_only_second_key(self):
        # 희귀도 T1~T2는 점수 없이 빈 2번째 자리에만 표시 전용으로 얹힌다
        opts = G.key_options([
            {"family": "IncreasedLife", "tier": 1, "role": "core", "credited": 30.0,
             "lines": ["생명력 최대치 +179"]},
            {"family": "ItemFoundRarityIncrease", "tier": 1, "role": "dead", "credited": 0.0,
             "lines": ["발견하는 아이템 희귀도 25% 증가"]},
        ])
        self.assertEqual([o["label"] for o in opts], ["생명력 +179", "아이템 희귀도 +25%"])
        self.assertTrue(opts[1].get("display_only"))
        # 저티어 희귀도는 노이즈라 표시하지 않는다
        low = G.key_options([
            {"family": "IncreasedLife", "tier": 1, "role": "core", "credited": 30.0,
             "lines": ["생명력 최대치 +179"]},
            {"family": "ItemFoundRarityIncrease", "tier": 4, "role": "dead", "credited": 0.0,
             "lines": ["발견하는 아이템 희귀도 8% 증가"]},
        ])
        self.assertEqual([o["label"] for o in low], ["생명력 +179"])
        # 코어 2줄이 이미 차 있으면 희귀도가 밀어내지 않는다
        full = G.key_options([
            {"family": "IncreasedLife", "tier": 1, "role": "core", "credited": 30.0,
             "lines": ["생명력 최대치 +179"]},
            {"family": "FireResistance", "tier": 1, "role": "core", "credited": 22.0,
             "lines": ["화염 저항 +45%"]},
            {"family": "ItemFoundRarityIncrease", "tier": 1, "role": "dead", "credited": 0.0,
             "lines": ["발견하는 아이템 희귀도 25% 증가"]},
        ])
        self.assertEqual(len(full), 2)
        self.assertNotIn("ItemFoundRarityIncrease", [o["family"] for o in full])


class TradeSampleRegressionTests(GraderTestBase):
    """2026-12-20 경매장 샘플 5개 회귀 테스트.

    거래소 표기(명중 시 추가피해·정신력 최대치·치명타 확률)와 룰셋에 없던
    패밀리(추가 화살·소환수 피해), 고정 속성(스킬 슬롯)·인챈트성 옵션
    (최대 퀄리티·투사체 사거리 감소)이 미해석으로 남지 않아야 한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def sample(self, item_class, name, base, ilvl, requires, mods):
        return self.build_item(item_class, "Rare", base, ilvl, mods, requires=requires, name=name)

    def test_alias_variants(self):
        self.assertIn(
            "명중 시 화염 피해 (20~24)~(33~36) 추가",
            G._kr_alias_variants("공격 시 화염 피해 (20~24)~(33~36) 추가"),
        )
        self.assertIn(
            "명중 시 화염 피해 (88~101)~(133~154) 추가",
            G._kr_alias_variants("화염 피해 (88~101)~(133~154) 추가"),
        )
        self.assertIn("정신력 최대치 +(47~50)", G._kr_alias_variants("정신력 +(47~50)"))
        self.assertIn(
            "치명타 확률 (35~38)% 증가",
            G._kr_alias_variants("공격 치명타 명중 확률 (35~38)% 증가"),
        )

    def test_trade_samples_no_unmatched(self):
        samples = [
            self.sample("Bows", "강풍의 연발 사격", "연발 사격 대궁", 67, "Level 58, 67 Dex",
                        ["최대 퀄리티 +20%", "투사체 사거리 50% 감소", "물리 피해 21~31 추가",
                         "모든 투사체 스킬 레벨 +2", "물리 공격 피해의 6.41%를 생명력으로 흡수",
                         "처치한 적 하나당 생명력 20 획득"]),
            self.sample("Amulets", "시신의 묵주", "혈석 목걸이", 82, "Level 56",
                        ["생명력 최대치 +39", "정신력 최대치 +41", "생명력 최대치 +91", "지능 +14",
                         "모든 원소 저항 +7%", "카오스 저항 +28%", "소환수가 주는 피해 34% 증가"]),
            self.sample("Quivers", "명예의 바늘", "맹독성 화살통", 74, "Level 52",
                        ["활 공격 시 화살 1개 추가 발사", "공격 속도 9% 증가",
                         "명중 시 화염 피해 8~12 추가", "명중 시 냉기 피해 9~13 추가",
                         "명중 시 번개 피해 1~36 추가", "정확도 +234", "치명타 확률 20% 증가"]),
            self.sample("Body Armours", "솔 장막", "그늘진 의복", 81, "Level 67, 67 Dex, 67 Int",
                        ["지능과 동일한 정확도 획득", "회피 및 에너지 보호막 42% 증가",
                         "생명력 최대치 +247", "화염 저항 +38%", "기절 한계치 +215",
                         "플레이어에게 적용되는 점화 지속시간 57% 감소"]),
            self.sample("Rings", "역병 손아귀", "무보석 반지", 80, "Level 60",
                        ["스킬 슬롯 1개 추가", "물리 피해 9~13 추가", "명중 시 화염 피해 5~9 추가",
                         "명중 시 번개 피해 1~56 추가", "생명력 최대치 +99", "힘 +19", "민첩 +18"]),
        ]
        for text in samples:
            res = G.grade_item(text, self.rules)
            self.assertEqual(res["unmatched_mods"], [], text)

    def test_quiver_additional_arrow_escapes_c(self):
        text = self.sample("Quivers", "명예의 바늘", "맹독성 화살통", 74, "Level 52",
                           ["활 공격 시 화살 1개 추가 발사", "공격 속도 9% 증가",
                            "명중 시 화염 피해 8~12 추가", "명중 시 냉기 피해 9~13 추가",
                            "명중 시 번개 피해 1~36 추가", "정확도 +234", "치명타 확률 20% 증가"])
        res = G.grade_item(text, self.rules)
        self.assertNotEqual(res["grade"], "C")
        fams = {m["family"] for m in res["matches"]}
        self.assertTrue(
            {"AdditionalArrowFlat", "FireDamage", "ColdDamage", "LightningDamage",
             "CriticalStrikeChanceIncrease"} <= fams
        )

    def test_amulet_spirit_and_minion_damage_matched(self):
        text = self.sample("Amulets", "시신의 묵주", "혈석 목걸이", 82, "Level 56",
                           ["생명력 최대치 +39", "정신력 최대치 +41", "생명력 최대치 +91", "지능 +14",
                            "모든 원소 저항 +7%", "카오스 저항 +28%", "소환수가 주는 피해 34% 증가"])
        res = G.grade_item(text, self.rules)
        fams = {m["family"] for m in res["matches"]}
        self.assertIn("BaseSpirit", fams)
        self.assertIn("MinionDamageIncrease", fams)
        self.assertEqual(res["unmatched_mods"], [])

    def test_ring_skill_slot_is_display_only_implicit(self):
        text = self.sample("Rings", "역병 손아귀", "무보석 반지", 80, "Level 60",
                           ["스킬 슬롯 1개 추가", "물리 피해 9~13 추가", "명중 시 화염 피해 5~9 추가",
                            "명중 시 번개 피해 1~56 추가", "생명력 최대치 +99", "힘 +19", "민첩 +18"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["implicit_lines"], ["스킬 슬롯 1개 추가"])
        self.assertEqual(res["unmatched_mods"], [])
        fams = {m["family"] for m in res["matches"]}
        self.assertTrue({"PhysicalDamage", "FireDamage", "LightningDamage"} <= fams)

    def test_belt_flask_implicits_are_display_only(self):
        # 허리띠 베이스 고정 속성(생가죽/리넨/유틸리티·호신부 슬롯)은 거래소
        # 표본에서 명시 옵션과 섞여 들어온다. 미해석으로 남기지 않고 고정
        # 속성으로 분리하되, 명시 접두어(회복 속도)는 계속 채점돼야 한다.
        text = self.sample("Belts", "솔 버클", "생가죽 허리띠", 80, "Level 1",
                           ["호신부 슬롯 1개 보유", "플라스크로 회복하는 생명력 34% 증가",
                            "플라스크로 얻는 마나 회복 39% 증가",
                            "플라스크 회복량의 20%를 즉시 회복",
                            "플라스크로 얻는 생명력 회복 속도 35% 증가",
                            "번개 저항 +22%", "플라스크가 1초마다 충전 0.57 획득"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(
            res["implicit_lines"],
            ["호신부 슬롯 1개 보유", "플라스크로 회복하는 생명력 34% 증가",
             "플라스크로 얻는 마나 회복 39% 증가", "플라스크 회복량의 20%를 즉시 회복"],
        )
        fams = {m["family"] for m in res["matches"]}
        self.assertIn("BeltFlaskRecoveryRate", fams)
        self.assertIn("FlaskChargeGeneration", fams)

    def test_trade_sample_scores_after_family_weights(self):
        # 가치 가중치 반영 후 점수 고정(2026-12-20): 등급은 유지되고 점수만 소폭 조정된다.
        # 감사 31차: 목걸이 생명력 39+91 합산 재티어링으로 S77→S89.
        # 활 B35→B33(흡수 서포트 가중치), 갑옷 B66→B59(기절 한계치 서포트 강등·가중치 + 방어% 가중치).
        # 화살통은 슬롯 게이트 승인 조건("추가 화살 계열은 확정 고득점에서 제외") 반영으로
        # `활 공격 시 화살 1개 추가 발사`(AdditionalArrowFlat)가 코어 30점·단독 승격에서 빠져
        # S80 → B50, 화살통 원소 플랫·치명타 슬롯 가중치 반영 후 B43이 된다(옵션 자체는 matches에 남고 role "other"·기여 0).
        cases = [
            ("Bows", "강풍의 연발 사격", "연발 사격 대궁", 67, "Level 58, 67 Dex",
             ["최대 퀄리티 +20%", "투사체 사거리 50% 감소", "물리 피해 21~31 추가",
              "모든 투사체 스킬 레벨 +2", "물리 공격 피해의 6.41%를 생명력으로 흡수",
              "처치한 적 하나당 생명력 20 획득"], "B", 33),
            ("Amulets", "시신의 묵주", "혈석 목걸이", 82, "Level 56",
             ["생명력 최대치 +39", "정신력 최대치 +41", "생명력 최대치 +91", "지능 +14",
              "모든 원소 저항 +7%", "카오스 저항 +28%", "소환수가 주는 피해 34% 증가"], "S", 89),
            ("Quivers", "명예의 바늘", "맹독성 화살통", 74, "Level 52",
             ["활 공격 시 화살 1개 추가 발사", "공격 속도 9% 증가",
              "명중 시 화염 피해 8~12 추가", "명중 시 냉기 피해 9~13 추가",
              "명중 시 번개 피해 1~36 추가", "정확도 +234", "치명타 확률 20% 증가"], "B", 43),
            ("Body Armours", "솔 장막", "그늘진 의복", 81, "Level 67, 67 Dex, 67 Int",
             ["지능과 동일한 정확도 획득", "회피 및 에너지 보호막 42% 증가",
              "생명력 최대치 +247", "화염 저항 +38%", "기절 한계치 +215",
              "플레이어에게 적용되는 점화 지속시간 57% 감소"], "B", 59),
            ("Rings", "역병 손아귀", "무보석 반지", 80, "Level 60",
             ["스킬 슬롯 1개 추가", "물리 피해 9~13 추가", "명중 시 화염 피해 5~9 추가",
              "명중 시 번개 피해 1~56 추가", "생명력 최대치 +99", "힘 +19", "민첩 +18"], "B", 54),
        ]
        for item_class, name, base, ilvl, requires, mods, grade, score in cases:
            res = G.grade_item(self.sample(item_class, name, base, ilvl, requires, mods), self.rules)
            self.assertEqual((res["grade"], res["total_score"]), (grade, score), name)

    def test_bow_enchant_like_lines_are_display_only(self):
        text = self.sample("Bows", "강풍의 연발 사격", "연발 사격 대궁", 67, "Level 58, 67 Dex",
                           ["최대 퀄리티 +20%", "투사체 사거리 50% 감소", "물리 피해 21~31 추가",
                            "모든 투사체 스킬 레벨 +2", "물리 공격 피해의 6.41%를 생명력으로 흡수",
                            "처치한 적 하나당 생명력 20 획득"])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["enchant_lines"], ["최대 퀄리티 +20%", "투사체 사거리 50% 감소"])
        self.assertEqual(res["unmatched_mods"], [])


class FamilyWeightAndFoundationTests(unittest.TestCase):
    """2026-12-20 주인님 지적: T1 일률 배점 금지 — 패밀리별 가치 가중치 + 방어 부위 기초 상한."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_defence_flat_t1_is_not_full_core_points(self):
        cfg = G.merge_scoring_config(self.rules)
        res = G.compute_score(
            [
                {"family": "BaseLocalDefences", "tier": 1},
                {"family": "LifeRegeneration", "tier": 1},
                {"family": "ArmourAppliesToElementalDamage", "tier": 4},
            ],
            {"BaseLocalDefences", "LifeRegeneration", "ArmourAppliesToElementalDamage"},
            [],
            cfg=cfg,
        )
        contrib = {c["family"]: c for c in res["contributions"]}
        # 방어 flat T1: 30 × 0.5 = 15 (코어 만점 아님)
        self.assertEqual(contrib["BaseLocalDefences"]["credited"], 15.0)
        self.assertEqual(contrib["BaseLocalDefences"]["weight"], 0.5)
        # 생명력 재생·방어도 원소 적용은 코어에서 서포트로 강등 + 가중치
        self.assertEqual(contrib["LifeRegeneration"]["role"], "support")
        self.assertEqual(contrib["LifeRegeneration"]["points"], 6.0)  # 15 × 0.4
        self.assertEqual(contrib["ArmourAppliesToElementalDamage"]["role"], "support")
        self.assertEqual(contrib["ArmourAppliesToElementalDamage"]["points"], 2.5)  # 5 × 0.5

    def test_user_helmet_case_is_c(self):
        # 주인님 사례: 생명력 없는 4옵션 투구(방어 T1·재생 T1·번개저항 T3·원소적용 T4, iLvl 65).
        # 변경 전 70점 S구간→iLvl 상한 B. 변경 후 39점 + 기초 부족·빈 칸 상한으로 C(버림).
        txt = """아이템 종류: 투구
아이템 희귀도: 희귀
고통의 문양
아낌없는 왕관
--------
방어도: 243 (augmented)
에너지 보호막: 71 (augmented)
--------
요구 사항: 레벨 54, 42 (unmet) 힘, 42 지능
--------
아이템 레벨: 65
--------
{ 접두어 속성 부여 "시복받은" (등급: 1) — 방어도, 에너지 보호막 }
방어도 +92(86-102)
에너지 보호막 최대치 +28(26-29)
{ 접미어 속성 부여 "- 칼집" (등급: 4) — 방어도, 원소 }
방어도의 +24(20-25)%가 원소 피해에도 적용
{ 접미어 속성 부여 "- 회생" (등급: 1) — 생명력 }
1초마다 생명력 21.2(18.1-23) 재생
{ 접미어 속성 부여 "- 큰 소용돌이" (등급: 3) — 원소, 번개, 저항 }
번개 저항 +34(31-35)%"""
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertEqual(res["total_score"], 39)
        self.assertIn("armour_foundation_sparse", res["score"]["applied_caps"])
        contrib = {c["family"]: c for c in res["score"]["contributions"]}
        self.assertEqual(contrib["BaseLocalDefences"]["credited"], 15.0)
        self.assertEqual(contrib["LifeRegeneration"]["role"], "support")
        self.assertEqual(contrib["ArmourAppliesToElementalDamage"]["role"], "support")

    def test_foundation_cap_exemptions(self):
        cfg = G.merge_scoring_config(self.rules)
        weak_matches = [{"family": "BaseLocalDefences", "tier": 1}, {"family": "LightningResistance", "tier": 3}]
        weak_contrib = [
            {"family": "BaseLocalDefences", "role": "core", "points": 15.0, "credited": 15.0},
            {"family": "LightningResistance", "role": "core", "points": 15.0, "credited": 15.0},
        ]
        caps = G.armour_foundation_caps("Helmets", "rare", weak_matches, [], weak_contrib, 34, cfg)
        self.assertEqual([c["code"] for c in caps], ["armour_foundation_sparse"])
        self.assertEqual(caps[0]["grade"], "C")
        # 생명력 / 강한 ES / 저항 스택 / standout 코어 중 하나라도 있으면 상한 없음
        # (ES 전용 빌드와 빈 칸 엑잘 제작 여지를 죽이지 않는다)
        for matches, contrib, resist in (
            (weak_matches + [{"family": "IncreasedLife", "tier": 2}], weak_contrib, 34),
            (weak_matches + [{"family": "EnergyShieldPercent", "tier": 1}], weak_contrib, 34),
            (weak_matches, weak_contrib, 70),
            (
                weak_matches,
                weak_contrib + [{"family": "MovementVelocity", "role": "core", "points": 22.0, "credited": 22.0}],
                34,
            ),
        ):
            self.assertEqual(
                G.armour_foundation_caps("Helmets", "rare", matches, [], contrib, resist, cfg), []
            )
        # 칸이 차 있어도(6옵션) 기초가 약하면 최대 B
        full_matches = weak_matches + [{"family": "F%d" % i, "tier": 5} for i in range(4)]
        caps = G.armour_foundation_caps("Helmets", "rare", full_matches, [], weak_contrib, 34, cfg)
        self.assertEqual([c["code"] for c in caps], ["armour_foundation_weak"])
        self.assertEqual(caps[0]["grade"], "B")
        # 방어 부위가 아니거나 희귀가 아니면 적용 안 함
        self.assertEqual(
            G.armour_foundation_caps("Rings", "rare", weak_matches, [], weak_contrib, 34, cfg), []
        )
        self.assertEqual(
            G.armour_foundation_caps("Helmets", "magic", weak_matches, [], weak_contrib, 34, cfg), []
        )

    def test_slot_family_weights_differ_by_slot(self):
        # 가이드 표: 생명력·저항은 투구 필수(1.0)지만 장갑은 공격 옵션이 우선이라 0.8.
        cfg = G.merge_scoring_config(self.rules)
        matches = [{"family": "IncreasedLife", "tier": 1}, {"family": "FireResistance", "tier": 1}]
        core = {"IncreasedLife", "FireResistance"}
        helmet = G.compute_score(matches, core, [], cfg=cfg, canonical="Helmets")
        gloves = G.compute_score(matches, core, [], cfg=cfg, canonical="Gloves")
        h = {c["family"]: c for c in helmet["contributions"]}
        g = {c["family"]: c for c in gloves["contributions"]}
        self.assertEqual(h["IncreasedLife"]["weight"], 1.0)
        self.assertEqual(g["IncreasedLife"]["weight"], 0.8)
        self.assertEqual(g["FireResistance"]["weight"], 0.8)
        self.assertEqual(g["IncreasedLife"]["weight_source"], "slot")
        self.assertLess(gloves["total"], helmet["total"])
        # 슬롯 미지정(구 호출)은 전역 가중치로 폴백한다.
        plain = G.compute_score(matches, core, [], cfg=cfg)
        self.assertEqual(plain["total"], helmet["total"])

    def test_slot_family_weights_rules_match_code_defaults(self):
        # rules 표와 코드 기본값이 어긋나면 어느 쪽이 정본인지 알 수 없게 된다.
        cfg = G.merge_scoring_config(self.rules)
        self.assertEqual(cfg["slot_family_weights"], G.SLOT_FAMILY_WEIGHTS)

    def test_slot_cuts_differ_by_slot(self):
        # 주인님 확정: 활 S와 반지 S는 기준이 다르다. B컷 30은 전 슬롯 유지.
        cfg = G.merge_scoring_config(self.rules)
        self.assertEqual(G.cuts_for_slot(cfg, "Bows"), {"S": 80, "A": 60, "B": 30})
        self.assertEqual(G.cuts_for_slot(cfg, "Rings"), {"S": 65, "A": 55, "B": 30})
        self.assertEqual(G.cuts_for_slot(cfg, "Helmets"), {"S": 70, "A": 55, "B": 30})
        self.assertEqual(G.cuts_for_slot(cfg, None), {"S": 70, "A": 55, "B": 30})
        # 같은 70점이라도 활은 A, 반지는 S, 투구는 S다.
        self.assertEqual(G.grade_from_total(70, G.cuts_for_slot(cfg, "Bows")), "A")
        self.assertEqual(G.grade_from_total(70, G.cuts_for_slot(cfg, "Rings")), "S")
        self.assertEqual(G.grade_from_total(70, G.cuts_for_slot(cfg, "Helmets")), "S")
        for slot, cuts in G.SLOT_CUTS.items():
            if slot == "Jewels":
                continue  # 주얼 전용 컷 S80/A60/B35
            self.assertEqual(cuts["B"], 30)
        self.assertEqual(G.cuts_for_slot(cfg, "Jewels"), {"S": 80, "A": 60, "B": 35})

    def test_slot_cuts_rules_match_code_defaults(self):
        cfg = G.merge_scoring_config(self.rules)
        self.assertEqual(cfg["slot_cuts"], G.SLOT_CUTS)


class StandaloneFloorTests(unittest.TestCase):
    """단독 핵심 옵션(standalone_s)은 점수가 낮아도 C(버림)로 떨어지지 않는다.

    2026-12-20 실측 샘플: 솔 버클(100엑잘) — 플라스크 초당 충전 T1(weight 1)이
    서포트 분류 + 인정 상한에 묻혀 C 8점이 됐다. C는 버림 판정이라 거짓 음성
    비용이 크므로 등급 하한 B를 적용한다(점수는 그대로, S로 띄우지 않음).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_belt_flask_charge_generation_t1_not_c(self):
        text = "\n".join(
            [
                "아이템 종류: 허리띠",
                "아이템 희귀도: 희귀",
                "솔 버클",
                "섬세한 허리띠",
                "--------",
                "아이템 레벨: 80",
                "--------",
                "플라스크로 회복하는 생명력 34% 증가",
                "번개 저항 +22%",
                "1초마다 생명력 8.5 재생",
                "플라스크 충전량 33% 증가",
                "플라스크가 1초마다 충전 0.57 획득",
            ]
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertLess(res["total_score"], 30)
        floor = res["score"].get("standalone_floor")
        self.assertIsNotNone(floor)
        self.assertEqual(floor["family"], "FlaskChargeGeneration")
        self.assertEqual(floor["tier"], 1)
        self.assertIn("단독 핵심 옵션 하한", G.format_result(res))


class FamilyDisplayNameTests(unittest.TestCase):
    """옵션명은 내부 키가 아니라 한국어 명칭으로 표시한다(표시 계층만 매핑)."""

    def test_known_families_are_korean(self):
        self.assertEqual(G.family_display_name("CriticalStrikeMultiplier"), "치명타 피해 배율")
        self.assertEqual(G.family_display_name("BaseLocalDefences"), "기본 방어력")
        self.assertEqual(G.family_display_name("IncreasedMana"), "최대 마나")
        self.assertEqual(G.family_display_name("LightningResistance"), "번개 저항")
        self.assertEqual(G.family_display_name("MovementVelocity"), "이동 속도")

    def test_unknown_family_falls_back_to_original(self):
        self.assertEqual(G.family_display_name("SomeFutureFamily"), "SomeFutureFamily")
        self.assertIsNone(G.family_display_name(None))

    def test_all_rules_families_have_korean_display_name(self):
        # rules 데이터에 등장하는 모든 패밀리가 한글 매핑을 갖는지 확인한다.
        fams = set()
        for fn in ("rules-scoring.json", "rules-draft.json"):
            with open(os.path.join(ROOT, "rules", fn), encoding="utf-8") as fh:
                data = json.load(fh)
            for cls in data["classes"].values():
                for var in (cls.get("variants") or {}).values():
                    fams.update((var.get("families") or {}).keys())
        missing = sorted(f for f in fams if f not in G.FAMILY_DISPLAY_NAMES_KO)
        self.assertEqual(missing, [])

    def test_code_only_families_and_class_names_have_korean_display(self):
        # 감사 14차: 룰셋 밖 코드 상수에만 있는 패밀리(카오스 추가 피해)와
        # 화면에 함께 나가는 클래스명·접두/접미 종류·영문 태그까지 전수 확인.
        self.assertEqual(G.family_display_name("ChaosDamage"), "카오스 추가 피해")
        self.assertEqual(G.ADDED_DAMAGE_KEY_NAMES["ChaosDamage"], "카오스 추가피해")
        for fn in ("rules-scoring.json", "rules-draft.json"):
            with open(os.path.join(ROOT, "rules", fn), encoding="utf-8") as fh:
                data = json.load(fh)
            for cls in data["classes"]:
                self.assertIn(cls, G.CLASS_DISPLAY_NAMES_KO, cls)
        for cls in ("Jewels", "Charms", "Life Flasks", "Mana Flasks",
                    "Waystones", "Tablets"):
            self.assertIn(cls, G.CLASS_DISPLAY_NAMES_KO, cls)
        self.assertEqual(G.class_display_name("Foci"), "집중구")
        self.assertEqual(G.AFFIX_DISPLAY_NAMES_KO["implicit"], "고정 속성")
        self.assertEqual(G.tag_display_name("Energy Shield"), "에너지 보호막")
        self.assertEqual(G.tag_display_name("공격"), "공격")

    def test_all_display_families_have_key_option_label(self):
        # 한국어 매핑 재점검: 핵심 옵션 라벨 표에 없는 패밀리는 원문 줄을 잘라
        # 표시해 영문 입력 시 핵심 요약이 영문으로 샜다. 전 패밀리가
        # 한국어 핵심 라벨 경로(전용 표·저항·추가피해·특수)를 갖는지 확인.
        covered = (
            set(G.KEY_OPTION_NAMES) | set(G.RESISTANCE_KEY_NAMES)
            | set(G.ADDED_DAMAGE_KEY_NAMES)
            | {"IncreaseSocketedGemLevel", "MovementVelocity", "BaseSpirit"}
        )
        missing = sorted(set(G.FAMILY_DISPLAY_NAMES_KO) - covered)
        self.assertEqual(missing, [])
        # 영문 원문으로도 한국어 라벨이 나온다.
        self.assertEqual(
            G._concise_key_label("FreezeDamageIncrease", ["75% increased Freeze Buildup"]),
            "동결 축적 +75%",
        )
        self.assertEqual(
            G._concise_key_label("IncreasedChaosDamage", ["37% increased Chaos Damage"]),
            "카오스 피해% +37%",
        )
        self.assertEqual(
            G._concise_key_label("Thorns", ["126 to 186 Physical Thorns damage"]),
            "물리 가시 피해 126~186",
        )

    def test_dedicated_english_key_label_is_korean(self):
        # 한국어 매핑 재점검: 전용 판정(주얼 등) 라벨은 표에 없어도 영문 원문 대신
        # 한국어 표시명 + 수치로 요약하고, 한국어 원문은 기존대로 유지한다.
        self.assertEqual(
            G._concise_key_label("속성 피해", ["18% increased Fire Damage"]),
            "속성 피해 +18%",
        )
        self.assertEqual(
            G._concise_key_label("투사체 피해", ["투사체 피해 8% 증가"]),
            "투사체 피해 8% 증가",
        )

    def test_tag_affix_rarity_display_names(self):
        # 한국어 매핑 재점검: 영문 헤더 태그(힘 등)·주석 종류·희귀도 표시 매핑.
        self.assertEqual(G.tag_display_name("Strength"), "힘")
        self.assertEqual(G.tag_display_name("Dexterity"), "민첩")
        self.assertEqual(G.tag_display_name("Intelligence"), "지능")
        self.assertEqual(G.AFFIX_DISPLAY_NAMES_KO["augmented"], "증폭")
        self.assertEqual(G.rarity_display_name("Currency", "currency"), "화폐")
        self.assertEqual(G.rarity_display_name("Gem", "gem"), "젬")
        self.assertEqual(G.rarity_display_name("희귀", "rare"), "희귀")

    def test_format_result_has_no_english_family_names(self):
        # 스크린샷 사례(집중구: 치명타 피해 배율/기본 방어력/최대 마나/번개 저항)와 같은
        # 기여점수·이유 표시에서 영어 패밀리 키가 나오지 않아야 한다.
        res = {
            "grade": "B",
            "grade_label": "애매·보류 (B)",
            "key_summary": "치명타 피해 +29%",
            "item": {"base": "룬 각인 집중구", "item_level": 67},
            "canonical_class": "Foci",
            "score": {
                "applied": True,
                "total": 30,
                "core": 28.5,
                "support_credit": 2,
                "support_raw": 2,
                "support_ratio": 0.6,
                "contributions": [
                    {"family": "CriticalStrikeMultiplier", "tier": 2, "role": "core",
                     "points": 22.0, "credited": 22.0},
                    {"family": "BaseLocalDefences", "tier": 5, "role": "core",
                     "points": 5.0, "credited": 5.0},
                    {"family": "IncreasedMana", "tier": 5, "role": "support",
                     "points": 2.0, "credited": 2.0},
                    {"family": "LightningResistance", "tier": 7, "role": "support",
                     "points": 1.5, "credited": 1.5},
                ],
            },
            "reasons": ["치명타 피해 배율 T2 [코어] +22"],
            "actions": [],
        }
        out = G.format_result(res)
        for ko in ("치명타 피해 배율 T2", "기본 방어력 T5", "최대 마나 T5", "번개 저항 T7"):
            self.assertIn(ko, out)
        for en in ("CriticalStrikeMultiplier", "BaseLocalDefences", "IncreasedMana", "LightningResistance"):
            self.assertNotIn(en, out)


# ---------------------------------------------------------------------------
# 슬롯 게이트(slot_affix_gate) — 2026-12-20 셰리·투들스 승인
# ---------------------------------------------------------------------------
class SlotAffixGateBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def make_item(self, item_class, base, mods, ilvl=82, requires="Level 76, 163 Int", rarity="Rare"):
        lines = [
            "Item Class: %s" % item_class,
            "Rarity: %s" % rarity,
            "슬롯 게이트 시험",
            base,
            "--------",
            "Requires: %s" % requires,
            "--------",
            "Item Level: %d" % ilvl,
            "--------",
        ]
        lines += list(mods)
        return "\n".join(lines)

    def grade(self, item_class, base, mods, **kw):
        return G.grade_item(self.make_item(item_class, base, mods, **kw), self.rules)

    @staticmethod
    def excluded_by_line(res):
        return {e["line"]: e for e in (res.get("slot_affix_gate") or {}).get("excluded") or []}

    @staticmethod
    def contrib(res):
        return {c["family"]: c for c in (res.get("score_contributions") or [])}

    @staticmethod
    def matched_families(res):
        return {m["family"] for m in (res.get("matches") or [])}


class SlotAffixGateTests(SlotAffixGateBase):
    """파서·채점 앞단 슬롯 게이트 — 실제 통과 assertion 테스트(대표 케이스 2·3 포함)."""

    def test_slot_gate_policy_config_matches_approval(self):
        rules = G.SLOT_AFFIX_GATE_RULES
        self.assertEqual(rules["Foci"]["skill_level_caps"], {"all_spell": 1, "minion": 1})
        self.assertTrue(rules["Foci"]["exclude_other_skill_level_scopes"])
        self.assertEqual(rules["Wands"]["skill_level_caps"], {"all_spell": 3, "attribute_spell": 4})
        self.assertEqual(rules["Staves"]["skill_level_caps"], {"all_spell": 4, "attribute_spell": 5})
        self.assertEqual(rules["Quivers"]["skill_level_caps"], {"projectile": 1})
        self.assertEqual(
            set(rules["Quivers"]["provisional_families"]), {"AdditionalArrows", "AdditionalArrowFlat"}
        )

    def test_slot_gate_direct_api_aliases_and_english(self):
        # 한국어 슬롯명 별칭도 같은 게이트로 연결된다
        gate = G.slot_affix_gate(
            "집중구",
            ["모든 화염 주문 스킬 레벨 +1", "모든 주문 스킬 레벨 +1", "시전 속도 26% 증가"],
        )
        self.assertTrue(gate["enabled"])
        self.assertEqual(gate["slot"], "Foci")
        self.assertEqual([e["line"] for e in gate["excluded"]], ["모든 화염 주문 스킬 레벨 +1"])
        self.assertEqual(gate["kept_lines"], ["모든 주문 스킬 레벨 +1", "시전 속도 26% 증가"])
        self.assertEqual(len(gate["kept_meta"]), 0)
        # 슬롯 게이트 대상이 아닌 클래스는 줄을 그대로 통과시킨다
        plain = G.slot_affix_gate("Bows", ["모든 투사체 스킬 레벨 +2"])
        self.assertFalse(plain["enabled"])
        self.assertEqual(plain["kept_lines"], ["모든 투사체 스킬 레벨 +2"])
        self.assertEqual(plain["excluded"], [])
        # 영문 표기도 같은 스코프로 해석한다
        self.assertEqual(G.parse_skill_level_option("+1 to Level of all Spell Skills")["scope"], "all_spell")
        self.assertEqual(G.parse_skill_level_option("+4 to Level of all Fire Spell Skills")["scope"], "attribute_spell")
        self.assertEqual(G.parse_skill_level_option("+1 to Level of all Minion Skills")["scope"], "minion")
        self.assertEqual(G.parse_skill_level_option("+1 to Level of all Projectile Skills")["scope"], "projectile")
        # 메타(desecrated 등)도 제외되지 않고 유지된다
        meta = [{"desecrated": False}, {"desecrated": True}, {"desecrated": False}]
        gate2 = G.slot_affix_gate(
            "Foci", ["모든 화염 주문 스킬 레벨 +1", "모든 소환수 스킬 레벨 +1", "시전 속도 26% 증가"], meta
        )
        self.assertEqual(gate2["kept_meta"], [{"desecrated": True}, {"desecrated": False}])

    def test_foci_attribute_spell_level_excluded_and_other_options_kept(self):
        """대표 케이스 2(게이트 부분): 집중구 속성별 주문 레벨은 그 줄만 제외, 나머지 유효 옵션 보존."""
        mods = [
            "모든 화염 주문 스킬 레벨 +1",
            "시전 속도 26% 증가",
            "에너지 보호막 최대치 +85",
            "번개 저항 +38%",
        ]
        res = self.grade("Foci", "Tasalian Focus", mods)
        excluded = self.excluded_by_line(res)
        ex = excluded["모든 화염 주문 스킬 레벨 +1"]
        self.assertEqual(ex["reason"], "slot_incompatible")
        self.assertEqual(ex["scope"], "attribute_spell")
        self.assertEqual(ex["level"], 1)
        self.assertIsNone(ex["cap"])
        self.assertNotIn("모든 화염 주문 스킬 레벨 +1", res["unmatched_mods"])
        self.assertNotIn("IncreaseSocketedGemLevel", self.matched_families(res))
        # 나머지 유효 옵션은 통째로 버리지 않고 정상 채점한다
        c = self.contrib(res)
        for fam in ("IncreasedCastSpeed", "BaseLocalDefences", "LightningResistance"):
            self.assertIn(fam, c)
            self.assertGreater(c[fam]["credited"], 0)
        self.assertNotEqual(res["grade"], "C")
        self.assertIn("슬롯 게이트 제외", G.format_result(res))
        # 무효 줄만 뺀 것과 점수·등급이 같아야 한다(그 옵션만 제외, 나머지 보존)
        base = self.grade("Foci", "Tasalian Focus", mods[1:])
        self.assertEqual(res["total_score"], base["total_score"])
        self.assertEqual(res["grade"], base["grade"])

    def test_foci_attribute_spell_level_all_attributes_excluded(self):
        lines = ["모든 %s 주문 스킬 레벨 +1" % el for el in ("화염", "냉기", "번개", "카오스", "물리")]
        gate = G.slot_affix_gate("Foci", lines)
        self.assertEqual(len(gate["excluded"]), 5)
        self.assertTrue(all(e["reason"] == "slot_incompatible" for e in gate["excluded"]))
        self.assertEqual(gate["kept_lines"], [])
        # 상위 수치여도 속성별이면 집중구에서는 무효(상한 게이트 이전에 슬롯 무효)
        gate_hi = G.slot_affix_gate("Foci", ["모든 카오스 주문 스킬 레벨 +4"])
        self.assertEqual(gate_hi["excluded"][0]["reason"], "slot_incompatible")

    def test_foci_all_spell_and_minion_plus_one_allowed_cap_one(self):
        """대표 케이스 2(허용 부분): 모든 주문 +1 / 아마나무 모든 소환수 +1만 허용, +2는 상한 초과."""
        other = ["시전 속도 26% 증가", "에너지 보호막 최대치 +85", "번개 저항 +38%"]
        for line, expect_key in (
            ("모든 주문 스킬 레벨 +1", "모든 주문 젬 +1"),
            ("모든 소환수 스킬 레벨 +1", "소환수 젬 +1"),
        ):
            res = self.grade("Foci", "Tasalian Focus", [line] + other)
            self.assertEqual(res["slot_affix_gate"]["excluded"], [])
            self.assertNotIn(line, res["unmatched_mods"])
            self.assertIn("IncreaseSocketedGemLevel", self.matched_families(res))
            c = self.contrib(res)["IncreaseSocketedGemLevel"]
            self.assertEqual(c["tier"], 1)
            self.assertEqual(c["role"], "core")
            self.assertGreater(c["credited"], 0)
            self.assertIn(expect_key, res["key_summary"])
            self.assertIn(res["grade"], ("S", "A"))
        # +1 초과 표기는 상한 게이트에서 제외되고 나머지 옵션은 보존된다
        for line in ("모든 주문 스킬 레벨 +2", "모든 소환수 스킬 레벨 +2"):
            res = self.grade("Foci", "Tasalian Focus", [line] + other)
            ex = self.excluded_by_line(res)[line]
            self.assertEqual(ex["reason"], "slot_cap_exceeded")
            self.assertEqual(ex["cap"], 1)
            self.assertEqual(ex["level"], 2)
            self.assertNotIn("IncreaseSocketedGemLevel", self.matched_families(res))
            c = self.contrib(res)
            for fam in ("IncreasedCastSpeed", "BaseLocalDefences", "LightningResistance"):
                self.assertIn(fam, c)
                self.assertGreater(c[fam]["credited"], 0)

    def test_wands_skill_level_caps_and_below_cap_normal(self):
        other = ["시전 속도 28% 증가", "주문 치명타 명중 확률 60% 증가", "주문 피해 50% 증폭"]
        # 상한 이하: 모든 주문 +3 (T2), 특정 속성 +4 (T1), 미달 +1/+2도 정상 티어·채점
        for line, expect_tier in (
            ("모든 주문 스킬 레벨 +3", 2),
            ("모든 화염 주문 스킬 레벨 +4", 1),
            ("모든 주문 스킬 레벨 +1", 6),
            ("모든 주문 스킬 레벨 +2", 4),
            ("모든 냉기 주문 스킬 레벨 +2", 5),
        ):
            res = self.grade("Wands", "Attuned Wand", [line] + other)
            self.assertEqual(res["slot_affix_gate"]["excluded"], [], line)
            self.assertIn("IncreaseSocketedGemLevel", self.matched_families(res), line)
            c = self.contrib(res)["IncreaseSocketedGemLevel"]
            self.assertEqual(c["tier"], expect_tier, line)
            self.assertGreater(c["credited"], 0, line)
        # 상한 초과: 모든 주문 +4(상한 3), 특정 속성 +5(상한 4) → 그 줄만 제외
        for line, cap, level in (
            ("모든 주문 스킬 레벨 +4", 3, 4),
            ("모든 화염 주문 스킬 레벨 +5", 4, 5),
        ):
            res = self.grade("Wands", "Attuned Wand", [line] + other)
            ex = self.excluded_by_line(res)[line]
            self.assertEqual(ex["reason"], "slot_cap_exceeded")
            self.assertEqual((ex["cap"], ex["level"]), (cap, level))
            self.assertNotIn("IncreaseSocketedGemLevel", self.matched_families(res))
            self.assertNotIn(line, res["unmatched_mods"])
            c = self.contrib(res)
            for fam in ("IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease", "WeaponCasterDamagePrefix"):
                self.assertIn(fam, c)
                self.assertGreater(c[fam]["credited"], 0)
            base = self.grade("Wands", "Attuned Wand", other)
            self.assertEqual(res["total_score"], base["total_score"])

    def test_staves_skill_level_caps(self):
        other = ["시전 속도 43% 증가", "주문 치명타 명중 확률 90% 증가", "주문 피해 88% 증폭"]
        # 상한 이하 허용: 모든 주문 +4, 특정 속성 +5, 미달 +2/+3도 정상
        for line, expect_tier in (
            ("모든 주문 스킬 레벨 +4", 1),
            ("모든 번개 주문 스킬 레벨 +5", 1),
            ("모든 주문 스킬 레벨 +2", 4),
            ("모든 냉기 주문 스킬 레벨 +3", 3),
        ):
            res = self.grade("Staves", "Primitive Staff", [line] + other)
            self.assertEqual(res["slot_affix_gate"]["excluded"], [], line)
            self.assertIn("IncreaseSocketedGemLevel", self.matched_families(res), line)
            c = self.contrib(res)["IncreaseSocketedGemLevel"]
            self.assertEqual(c["tier"], expect_tier, line)
            self.assertGreater(c["credited"], 0, line)
        # 상한 초과: 모든 주문 +5(상한 4), 특정 속성 +6(상한 5)
        for line, cap, level in (
            ("모든 주문 스킬 레벨 +5", 4, 5),
            ("모든 화염 주문 스킬 레벨 +6", 5, 6),
        ):
            res = self.grade("Staves", "Primitive Staff", [line] + other)
            ex = self.excluded_by_line(res)[line]
            self.assertEqual(ex["reason"], "slot_cap_exceeded")
            self.assertEqual((ex["cap"], ex["level"]), (cap, level))
            self.assertNotIn("IncreaseSocketedGemLevel", self.matched_families(res))
            c = self.contrib(res)
            for fam in ("IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease", "WeaponCasterDamagePrefix"):
                self.assertIn(fam, c)
                self.assertGreater(c[fam]["credited"], 0)
            base = self.grade("Staves", "Primitive Staff", other)
            self.assertEqual(res["total_score"], base["total_score"])

    def test_quivers_projectile_level_cap_one_and_additional_arrows_non_high_score(self):
        """대표 케이스 3: 투사체 +1 허용 / +2 차단 · 추가 투사체 초과 확률은 확정 고득점 제외."""
        other = [
            "활 스킬로 주는 피해 43% 증가",
            "활 공격 시 추가 투사체를 발사할 초과 확률 +55%",
            "공격 속도 15% 증가",
        ]
        # +1 허용: 매칭·코어 기여 유지, 추가 투사체 초과 확률은 인식하되 기여 0
        res = self.grade("Quivers", "Blunt Arrow Quiver", ["모든 투사체 스킬 레벨 +1"] + other)
        self.assertEqual(res["slot_affix_gate"]["excluded"], [])
        self.assertEqual(res["slot_affix_gate"]["slot"], "Quivers")
        self.assertIn("IncreaseSocketedGemLevel", self.matched_families(res))
        c = self.contrib(res)
        self.assertEqual(c["IncreaseSocketedGemLevel"]["tier"], 1)
        self.assertGreater(c["IncreaseSocketedGemLevel"]["credited"], 0)
        self.assertGreater(c["DamageWithWeaponTypeSkill"]["credited"], 0)
        # 추가 투사체 초과 확률: 옵션 자체는 존재(matches)하되 고득점 가중치·단독 승격 없음
        self.assertIn("AdditionalArrows", self.matched_families(res))
        arrow = c["AdditionalArrows"]
        self.assertEqual(arrow["role"], "other")
        self.assertEqual(arrow["credited"], 0)
        self.assertEqual(arrow["score_excluded_reason"], "slot_provisional_high_score_excluded")
        # 감사 8차: 점수 제외는 유지하되 EE2 검색 힌트로 핵심 표시에는 얹는다.
        self.assertIn("AdditionalArrows", [o["family"] for o in res["key_options"]])
        self.assertIn("추가 투사체 초과 확률 +55%", res["key_summary"])
        self.assertTrue(any("미확정 고득점 제외" in r for r in res["reasons"]))

        # +2 차단: 상한 1 초과 → 그 줄만 제외, 나머지 유효 옵션 보존
        res2 = self.grade("Quivers", "Blunt Arrow Quiver", ["모든 투사체 스킬 레벨 +2"] + other)
        ex = self.excluded_by_line(res2)["모든 투사체 스킬 레벨 +2"]
        self.assertEqual(ex["reason"], "slot_cap_exceeded")
        self.assertEqual((ex["cap"], ex["level"]), (1, 2))
        self.assertNotIn("IncreaseSocketedGemLevel", self.matched_families(res2))
        self.assertNotIn("모든 투사체 스킬 레벨 +2", res2["unmatched_mods"])
        c2 = self.contrib(res2)
        self.assertGreater(c2["DamageWithWeaponTypeSkill"]["credited"], 0)
        self.assertGreater(c2["IncreasedAttackSpeed"]["credited"], 0)
        base = self.grade("Quivers", "Blunt Arrow Quiver", other)
        self.assertEqual(res2["total_score"], base["total_score"])

    def test_quiver_additional_arrows_alone_cannot_promote(self):
        # 추가 투사체 초과 확률 T1 단독: 매칭은 되지만 코어 30점·standalone_s 승격은 없다
        for line, fam in (
            ("활 공격 시 추가 투사체를 발사할 초과 확률 +55%", "AdditionalArrows"),
            ("활 공격 시 화살 1개 추가 발사", "AdditionalArrowFlat"),
        ):
            res = self.grade("Quivers", "Blunt Arrow Quiver", [line], requires="Level 52")
            self.assertIn(fam, self.matched_families(res))
            contrib = self.contrib(res)[fam]
            self.assertTrue(contrib.get("slot_provisional"))
            self.assertEqual(contrib["role"], "other")
            self.assertEqual(contrib["credited"], 0)
            self.assertEqual(res["total_score"], 0)
            # 감사 8차: 확정 고득점·단독 S/A 승격은 없지만, 가이드 필수 옵션인
            # 추가 화살 T1 단독을 C(버림)로 두지 않고 B 하한만 적용한다.
            self.assertEqual(res["grade"], "B")
            self.assertIsNone((res.get("score") or {}).get("standalone_floor"))
            self.assertIsNotNone((res.get("score") or {}).get("provisional_floor"))
            self.assertEqual([o["family"] for o in res["key_options"]], [fam])


# 대표 케이스 6건 (2026-12-20 투들스 정리 · 셰리 확정)
# kind="gate"는 슬롯 게이트로 직접 갈려 실제 assertion 테스트가 있는 케이스,
# kind="spec"은 군×속성×방어 단계 조합 분리·합산 금지처럼 아직 전체 조합 채점 구조가 없는
# 명세 케이스다. 점수·감점 수치는 표본 대조 전 미확정이므로 spec 케이스에 숫자를 지어내지 않는다.
SLOT_GATE_REPRESENTATIVE_CASES = [
    {
        "id": 1,
        "kind": "gate",
        "name": "근접 물리 무기 + 원소 추가 피해",
        "rule": "근접×물리 조합에서는 물리 축만 보고 원소 추가 피해를 근접 공통 고득점으로 합산하지 않는다.",
        "slots": ["근접 무기"],
        "verified_by": ["RepresentativeCaseSpecTests.test_c1_melee_physical_ignores_elemental_added_damage_for_high_score"],
    },
    {
        "id": 2,
        "kind": "gate",
        "name": "집중구 속성별 주문 스킬 레벨 제외 · 모든 주문 +1 / 아마나무 모든 소환수 +1",
        "rule": "집중구는 속성별 주문 스킬 레벨을 슬롯 게이트에서 먼저 제외하고, 모든 주문 스킬 레벨 +1은 마법 조합, 아마나무의 모든 소환수 스킬 레벨 +1은 소환수 조합으로 분리한다.",
        "slots": ["집중구"],
        "verified_by": [
            "SlotAffixGateTests.test_foci_attribute_spell_level_excluded_and_other_options_kept",
            "SlotAffixGateTests.test_foci_attribute_spell_level_all_attributes_excluded",
            "SlotAffixGateTests.test_foci_all_spell_and_minion_plus_one_allowed_cap_one",
        ],
        "spec_pending": "",
    },
    {
        "id": 3,
        "kind": "gate",
        "name": "화살통 투사체 +1 허용 / +2 차단 · 추가 투사체 초과 확률 확정 고득점 제외",
        "rule": "모든 투사체 스킬 레벨 +1은 정상 채점하고 +2 이상은 슬롯 게이트에서 제외한다. 활 공격 시 추가 투사체를 발사할 초과 확률 등 추가 화살 계열은 존재하되 확정 고득점·단독 승격에서 제외한다.",
        "slots": ["화살통"],
        "verified_by": [
            "SlotAffixGateTests.test_quivers_projectile_level_cap_one_and_additional_arrows_non_high_score",
            "SlotAffixGateTests.test_quiver_additional_arrows_alone_cannot_promote",
        ],
        "spec_pending": "",
    },
    {
        "id": 4,
        "kind": "gate",
        "name": "생명력 + 에너지 보호막 마법 장비 — 최고 1조합만 선택",
        "rule": "얼음 폭발의 생명력+에너지 보호막 조합과 정수 흡수+전염의 카오스·에너지 보호막 조합 중 최고 한 조합만 등급에 쓰고, 카오스 면역 단계에서 무효인 생명력을 다른 조합 점수와 합산하지 않는다.",
        "slots": ["마법 장비"],
        "verified_by": ["RepresentativeCaseSpecTests.test_c4_life_and_es_magic_gear_uses_best_single_combination_only"],
    },
    {
        "id": 5,
        "kind": "gate",
        "name": "방패의 벽 장비 — 방패 방어도 배지 · 몸통 무효 · 무기 물리 DPS 비필수",
        "rule": "방패 방어도는 베이스 배지/전용 축으로 분리하고, 몸통 옵션은 무효로 두며 무기 물리 DPS를 필수로 걸지 않는다.",
        "slots": ["방패", "몸통", "무기"],
        "verified_by": ["RepresentativeCaseSpecTests.test_c5_shield_wall_shield_armour_badge_body_invalid_weapon_dps_not_required"],
    },
    {
        "id": 6,
        "kind": "gate",
        "name": "소이 사격 석궁 + 냉기·번개 추가 피해 무효",
        "rule": "소이 사격(물리·화염) 조합에서 냉기·번개 추가 피해는 무효로 두고 합산하지 않는다.",
        "slots": ["석궁"],
        "verified_by": ["RepresentativeCaseSpecTests.test_c6_incendiary_shot_crossbow_ignores_cold_lightning_added_damage"],
    },
]


class RepresentativeCaseSpecTests(SlotAffixGateBase):
    """대표 케이스 6건 — 전부 실제 채점 assertion으로 검증한다."""

    def test_six_representative_cases_registered(self):
        cases = SLOT_GATE_REPRESENTATIVE_CASES
        self.assertEqual([c["id"] for c in cases], [1, 2, 3, 4, 5, 6])
        self.assertEqual({c["id"]: c["kind"] for c in cases}, {i: "gate" for i in range(1, 7)})
        for c in cases:
            self.assertTrue(c["name"] and c["rule"] and c["slots"])
            self.assertTrue(c["verified_by"], c["id"])
            for ref in c["verified_by"]:
                cls_name, method = ref.split(".", 1)
                owner = globals().get(cls_name)
                self.assertIsNotNone(owner, ref)
                self.assertTrue(hasattr(owner, method), ref)

    def test_spec_cases_do_not_invent_scores(self):
        forbidden = {"score", "total", "points", "weight", "penalty", "deficit", "bonus"}
        for c in SLOT_GATE_REPRESENTATIVE_CASES:
            self.assertEqual(forbidden & set(c.keys()), set(), c["id"])

    def test_c1_melee_physical_ignores_elemental_added_damage_for_high_score(self):
        mods = ["물리 피해 150% 증가", "물리 피해 30~50 추가", "화염 피해 40~70 추가",
                "냉기 피해 40~70 추가", "공격 속도 20% 증가"]
        res = self.grade("One Hand Swords", "Legion Sword", mods)
        combos = {a["combo"]: a["total"] for a in res["score"]["archetypes"] if a.get("combo")}
        self.assertIn("근접×물리", combos)
        # 화염·냉기를 동시에 합산한 총점은 어떤 조합에도 없어야 한다
        self.assertLess(max(combos.values()), 90)
        excluded = [c for c in res["score_contributions"] if c.get("slot_gate_excluded")]
        self.assertTrue(excluded)
        self.assertTrue(all(c["credited"] == 0 and c["role"] == "other" for c in excluded))

    def test_c2_foci_spell_and_minion_levels_not_summed(self):
        mods = ["모든 주문 스킬 레벨 +1", "모든 소환수 스킬 레벨 +1",
                "시전 속도 26% 증가", "에너지 보호막 최대치 +85"]
        res = self.grade("Foci", "Tasalian Focus", mods)
        gem = [c for c in res["score_contributions"] if c["family"] == "IncreaseSocketedGemLevel"]
        self.assertEqual(sorted(c["credited"] for c in gem), [0, 30])

    def test_c4_life_and_es_magic_gear_uses_best_single_combination_only(self):
        mods = ["생명력 최대치 +120", "에너지 보호막 최대치 +85", "카오스 저항 +27%", "번개 저항 +38%"]
        res = self.grade("Amulets", "Solar Amulet", mods)
        combos = {a["combo"]: a for a in res["score"]["archetypes"] if a.get("combo")}
        self.assertIn("생명력+에너지 보호막 조합", combos)
        self.assertIn("카오스·에너지 보호막 조합", combos)
        self.assertEqual(combos["카오스·에너지 보호막 조합"]["slot_gate_excluded_families"], ["IncreasedLife"])
        self.assertLess(combos["카오스·에너지 보호막 조합"]["total"],
                        combos["생명력+에너지 보호막 조합"]["total"])
        self.assertEqual(res["slot_affix_gate"]["combo"], "생명력+에너지 보호막 조합")

    def test_c5_shield_wall_shield_armour_badge_body_invalid_weapon_dps_not_required(self):
        mods = ["방어도 +300", "생명력 최대치 +120", "정신력 최대치 +50",
                "이동 속도 30% 증가", "화염 저항 +40%"]
        res = self.grade("Tower Shields", "Colossal Tower Shield", mods)
        self.assertEqual(res["slot_affix_gate"]["combo"], "방패의 벽 조합")
        self.assertIn("shield_armour_base", res["slot_affix_gate"]["badges"])
        fams = {c["family"]: c for c in res["score_contributions"]}
        for fam in ("BaseSpirit", "MovementVelocity"):
            if fam in fams:
                self.assertEqual(fams[fam]["credited"], 0)
        self.assertNotIn("required", str(res["score"].get("missing_required")).lower())
        self.assertEqual(res["score"].get("missing_required"), [])

    def test_c6_incendiary_shot_crossbow_ignores_cold_lightning_added_damage(self):
        mods = ["물리 피해 150% 증가", "화염 피해 40~70 추가", "냉기 피해 40~70 추가",
                "번개 피해 10~80 추가", "공격 속도 20% 증가"]
        res = self.grade("Crossbows", "Siege Crossbow", mods)
        combos = {a["combo"]: a for a in res["score"]["archetypes"] if a.get("combo")}
        self.assertIn("소이 사격(물리·화염)", combos)
        self.assertEqual(
            set(combos["소이 사격(물리·화염)"]["slot_gate_excluded_families"]),
            {"ColdDamage", "LightningDamage"},
        )
        excluded = {c["family"]: c for c in res["score_contributions"] if c.get("slot_gate_excluded")}
        self.assertTrue(all(c["credited"] == 0 for c in excluded.values()))


class FalseNegativeAuditTests(SlotAffixGateBase):
    """감사: 짝 게이트가 독립 가치 있는 아이템을 C로 버리지 않고,
    미해석·고정 속성 가치는 B 하한으로 검색 후보에 남긴다."""

    def test_paired_gate_does_not_nuke_independently_valuable_bow(self):
        res = self.grade("Bows", "Fanatic Bow", [
            "물리 피해 169% 증가", "화염 피해 101~154 추가",
            "냉기 피해 81~123 추가", "번개 피해 10~180 추가",
        ])
        self.assertGreaterEqual(res["total_score"], 70)
        self.assertNotEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["paired_gate_block"])


    def test_boots_move30_with_es_is_pair(self):
        res = self.grade("Boots", "Sandals", ["이동 속도 30% 증가", "에너지 보호막 최대치 +190"])
        self.assertEqual(res["grade"], "B")

    def test_unmatched_mod_rare_not_discarded_as_c(self):
        res = self.grade("Rings", "Gold Ring", ["생명력 최대치 +119", "모든 스킬 레벨 +1"])
        self.assertEqual(res["grade"], "B")
        self.assertIn("미해석 옵션 하한", G.format_result(res))

    def test_valuable_implicit_not_discarded_as_c(self):
        text = self.make_item("Bows", "Gemini Bow", ["물리 피해 24~42 추가"])
        text = text.replace("Item Level: 82", "활 공격 시 추가 투사체를 발사할 초과 확률 +50% (implicit)\n--------\nItem Level: 82")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIn("고정 속성 하한", G.format_result(res))


class FalsePositiveAuditTests(SlotAffixGateBase):
    """감사 2차: 희소 2~3줄 A/S 인플레이션 중 기초 없는 경우만 상한으로 막는다.
    희소 자체(제작 베이스)는 의도된 정책이라 건드리지 않는다."""

    def test_crit_only_bow_t1x2_capped_to_b(self):
        res = self.grade("Bows", "Fanatic Bow", [
            "치명타 확률 66% 증가", "치명타 피해 보너스 +25%",
        ])
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["grade"], "B")
        self.assertIn("crit_only_no_foundation", res["score"]["applied_caps"])

    def test_crit_only_amulet_t1x2_capped_to_b(self):
        res = self.grade("Amulets", "Stellar Amulet", [
            "치명타 확률 40% 증가", "치명타 피해 보너스 39% 증가",
        ])
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["grade"], "B")
        self.assertIn("crit_only_no_foundation", res["score"]["applied_caps"])

    def test_crit_with_damage_foundation_not_capped(self):
        res = self.grade("Bows", "Fanatic Bow", [
            "물리 피해 179% 증가", "치명타 확률 66% 증가",
            "치명타 피해 보너스 +25%",
        ])
        self.assertEqual(res["grade"], "S")
        self.assertNotIn("crit_only_no_foundation", res["score"]["applied_caps"])

    def test_low_weapon_dps_caps_grade(self):
        text = self.make_item("Bows", "Fanatic Bow", [
            "화염 피해 101~154 추가", "냉기 피해 81~123 추가",
            "번개 피해 12~234 추가",
        ])
        text = text.replace(
            "Item Level: 82",
            "물리 피해: 5-10\n초당 공격 횟수: 1.00\n--------\nItem Level: 82",
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["total_score"], 90)
        self.assertEqual(res["grade"], "B")
        self.assertIn("weapon_dps_low", res["score"]["applied_caps"])

    def test_high_weapon_dps_elemental_flat_stays_s(self):
        text = self.make_item("Bows", "Fanatic Bow", [
            "화염 피해 101~154 추가", "냉기 피해 81~123 추가",
            "번개 피해 12~234 추가",
        ])
        text = text.replace(
            "Item Level: 82",
            "물리 피해: 45-75\n화염 피해: 101-154 (augmented)\n"
            "냉기 피해: 81-123 (augmented)\n번개 피해: 12-234 (augmented)\n"
            "초당 공격 횟수: 1.20\n--------\nItem Level: 82",
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertNotIn("weapon_dps_low", res["score"]["applied_caps"])
        self.assertNotIn("weapon_dps_mid", res["score"]["applied_caps"])

    def test_quality_and_sockets_parsed_and_exposed(self):
        text = self.make_item("Bows", "Fanatic Bow", ["물리 피해 179% 증가"])
        text = text.replace(
            "Item Level: 82",
            "퀄리티: +20% (augmented)\n홈: S S\n--------\nItem Level: 82",
        )
        item = G.parse_item_text(text)
        self.assertEqual(item["quality"], 20.0)
        self.assertEqual(item["sockets"], 2)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["item"]["quality"], 20.0)
        self.assertEqual(res["item"]["sockets"], 2)


class RollAndBaseDefenceAuditTests(SlotAffixGateBase):
    """감사 3차: 티어 굴림값 노출 + 베이스 방어 수치 상한."""

    def test_roll_percentile_distinguishes_tier_low_and_high(self):
        low = self.grade("Bows", "Fanatic Bow", ["물리 피해 170% 증가"])
        high = self.grade("Bows", "Fanatic Bow", ["물리 피해 179% 증가"])
        def pct(res):
            return [c["roll_percentile"] for c in res["score_contributions"]
                    if c["family"] == "LocalPhysicalDamagePercent"][0]
        self.assertEqual(pct(low), 0.0)
        self.assertEqual(pct(high), 1.0)
        # 확정 경계(T1 단독 30점)는 굴림값으로 흔들지 않는다
        self.assertEqual(low["total_score"], high["total_score"])

    def test_low_base_defence_caps_grade(self):
        mods = ["생명력 최대치 +150", "화염 저항 +45%",
                "냉기 저항 +45%", "번개 저항 +45%"]
        text = self.make_item("Body Armours", "Rusted Cuirass", mods, requires="Level 76, 163 Str")
        text = text.replace("Item Level: 82",
                            "방어도: 80 (augmented)\n--------\nItem Level: 82")
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["defence_header"], {"armour": 80.0})
        self.assertEqual(res["grade"], "B")
        self.assertIn("defence_base_low", [c["code"] for c in res["score"]["caps"]])

    def test_high_base_defence_not_capped(self):
        mods = ["생명력 최대치 +150", "화염 저항 +45%",
                "냉기 저항 +45%", "번개 저항 +45%"]
        text = self.make_item("Body Armours", "Rusted Cuirass", mods, requires="Level 76, 163 Str")
        text = text.replace("Item Level: 82",
                            "방어도: 1200 (augmented)\n--------\nItem Level: 82")
        res = G.grade_item(text, self.rules)
        self.assertNotIn("defence_base_low", res["score"]["applied_caps"])
        self.assertNotIn("defence_base_mid", res["score"]["applied_caps"])


class GuideComboAuditTests(SlotAffixGateBase):
    """감사 4차: 가이드 15개 빌드 조합표와 코드의 어긋남.

    로컬 물리%+원소 추가 피해 무기군은 근접·석궁만 조합 분리가 있었고
    활(얼음 화살)·부적(십자 베기)·덫(인필트레이터)은 물리+원소 3종을
    전부 합산했다. 집중구 단일 범위 태그와 생명력+ES 트리거도 함께 고정한다.
    """

    def test_bow_physical_and_tri_elemental_not_summed(self):
        res = self.grade("Bows", "Fanatic Bow", [
            "물리 피해 179% 증가", "화염 피해 101~154 추가",
            "냉기 피해 81~123 추가", "번개 피해 12~234 추가",
            "공격 속도 25% 증가",
        ])
        # 합산이면 150점. 최고 한 조합(활×원소 90 + 공속 30)만 채택한다.
        self.assertEqual(res["total_score"], 120)
        self.assertEqual(res["slot_affix_gate"]["combo"], "활×원소")
        phys = [c for c in res["score_contributions"]
                if c["family"] == "LocalPhysicalDamagePercent"][0]
        self.assertEqual(phys["credited"], 0)

    def test_talisman_and_trap_physical_elemental_split(self):
        tal = self.grade("Talismans", "Wolf Talisman", [
            "물리 피해 179% 증가", "화염 피해 101~154 추가",
            "냉기 피해 81~123 추가", "번개 피해 12~234 추가",
        ])
        self.assertTrue(tal["slot_affix_gate"]["combo"].startswith("부적×"))
        self.assertLess(tal["total_score"], 96)
        trap = self.grade("Traps", "Fire Trap", [
            "물리 피해 179% 증가", "화염 피해 187~216 추가",
            "냉기 피해 154~173 추가", "번개 피해 18~328 추가",
            "모든 덫 스킬 레벨 +5",
        ])
        self.assertTrue(trap["slot_affix_gate"]["combo"].startswith("덫×"))
        self.assertLess(trap["total_score"], 150)

    def test_crossbow_non_fire_combo_not_labelled_incendiary(self):
        res = self.grade("Crossbows", "Siege Crossbow", [
            "냉기 피해 81~123 추가", "번개 피해 12~234 추가",
            "공격 속도 25% 증가",
        ])
        self.assertEqual(res["slot_affix_gate"]["combo"], "석궁×원소")

    def test_foci_single_scope_combo_tag(self):
        minion = self.grade("Foci", "Tasalian Focus", [
            "모든 소환수 스킬 레벨 +1", "에너지 보호막 최대치 +90",
        ])
        self.assertEqual(minion["slot_affix_gate"]["combo"], "소환수 조합")
        spell = self.grade("Foci", "Tasalian Focus", [
            "모든 주문 스킬 레벨 +1", "에너지 보호막 최대치 +90",
        ])
        self.assertEqual(spell["slot_affix_gate"]["combo"], "마법(주문) 조합")

    def test_armour_flat_is_not_es_combo(self):
        res = self.grade("Body Armours", "Rusted Cuirass", [
            "생명력 최대치 +199", "방어도 +400", "카오스 저항 +27%",
        ], requires="Level 76, 163 Str")
        self.assertIsNone(res["slot_affix_gate"]["combo"])

    def test_life_es_combo_without_chaos_resistance(self):
        res = self.grade("Amulets", "Solar Amulet", [
            "생명력 최대치 +150", "에너지 보호막 최대치 +89",
            "화염 저항 +45%",
        ])
        combos = {a["combo"] for a in res["score"]["archetypes"] if a.get("combo")}
        self.assertIn("생명력+에너지 보호막 조합", combos)
        self.assertIn("에너지 보호막 조합", combos)


class RingSkillTagAuditTests(SlotAffixGateBase):
    """감사 5차: 반지 속성 피해% 합산, 스킬 레벨 복수 줄, 빌드 태그 부재."""

    def test_ring_tri_element_percent_not_summed(self):
        res = self.grade("Rings", "Vitalic Ring", [
            "화염 피해 40% 증가", "냉기 피해 40% 증가", "번개 피해 40% 증가",
        ])
        # 서로 다른 속성 축이라 최고 한 속성만 채택한다(합산 방지).
        # 반지 속성 피해%는 슬롯 가중치 0.85라 25.5→26점이지만,
        # 슬롯 할인만으로 C(버림)가 되지 않도록 B 하한이 적용된다.
        self.assertEqual(res["total_score"], 30)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["archetype_tag"].startswith("주문×"))
        credited = sorted(c["credited"] for c in res["score_contributions"])
        self.assertEqual(credited, [0, 0, 30.0])

    def test_ring_single_element_percent_gets_build_tag(self):
        res = self.grade("Rings", "Vitalic Ring", [
            "화염 피해 40% 증가", "생명력 최대치 +119",
        ])
        # 화염 피해% T1 25.5(슬롯 가중치 0.85) + 생명력 T2 22 = 48점.
        self.assertEqual(res["total_score"], 52)
        self.assertEqual(res["archetype_tag"], "주문×화염")

    def test_wand_all_and_attribute_spell_levels_stack(self):
        res = self.grade("Wands", "Runic Fork", [
            "모든 주문 스킬 레벨 +3", "모든 화염 주문 스킬 레벨 +4",
        ])
        # 같은 화염 주문 스킬에 겹치는 두 줄이라 둘 다 기여한다(T2 22 + T1 30).
        self.assertEqual(res["total_score"], 52)
        self.assertEqual(res["archetype_tag"], "주문×화염")
        gem = [c for c in res["score_contributions"]
               if c["family"] == "IncreaseSocketedGemLevel"]
        self.assertEqual(sorted(c["credited"] for c in gem), [22, 30])
        self.assertIn("화염 주문 젬 +4", res["key_summary"])
        self.assertIn("모든 주문 젬 +3", res["key_summary"])

    def test_wand_two_attribute_spell_levels_not_summed(self):
        res = self.grade("Wands", "Runic Fork", [
            "모든 화염 주문 스킬 레벨 +4", "모든 냉기 주문 스킬 레벨 +4",
        ])
        self.assertEqual(res["total_score"], 30)
        gem = [c for c in res["score_contributions"]
               if c["family"] == "IncreaseSocketedGemLevel"]
        self.assertEqual(sorted(c["credited"] for c in gem), [0, 30])

    def test_staff_all_and_attribute_spell_levels_stack(self):
        res = self.grade("Staves", "Permafrost Staff", [
            "모든 주문 스킬 레벨 +4", "모든 화염 주문 스킬 레벨 +5",
        ])
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["grade"], "A")
        self.assertEqual(res["archetype_tag"], "주문×화염")

    def test_amulet_spell_and_projectile_levels_stack(self):
        res = self.grade("Amulets", "Stellar Amulet", [
            "모든 주문 스킬 레벨 +3", "모든 투사체 스킬 레벨 +3",
        ])
        # 투사체 주문 스킬에는 두 줄이 겹친다.
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["archetype_tag"], "주문×투사체")

    def test_amulet_spell_and_minion_levels_not_summed(self):
        res = self.grade("Amulets", "Stellar Amulet", [
            "모든 주문 스킬 레벨 +3", "모든 소환수 스킬 레벨 +3",
        ])
        self.assertEqual(res["total_score"], 30)
        self.assertEqual(res["archetype_tag"], "주문")
        gem = [c for c in res["score_contributions"]
               if c["family"] == "IncreaseSocketedGemLevel"]
        self.assertEqual(sorted(c["credited"] for c in gem), [0, 30])

    def test_amulet_projectile_level_tag_is_attack(self):
        res = self.grade("Amulets", "Stellar Amulet", [
            "모든 투사체 스킬 레벨 +3",
        ])
        self.assertEqual(res["archetype_tag"], "공격×투사체")

    def test_common_only_item_tag_is_common_not_attack(self):
        res = self.grade("Rings", "Vitalic Ring", ["생명력 최대치 +119"])
        self.assertEqual(res["archetype_tag"], "공통")

    def test_combo_dimensions_cross_product(self):
        # 스킬 축 차원과 생명력+ES 차원이 함께 있어도 한쪽 변형에서
        # 다른 쪽 합산(주문+소환수)이 되살아나지 않는다.
        res = self.grade("Amulets", "Solar Amulet", [
            "모든 주문 스킬 레벨 +3", "모든 소환수 스킬 레벨 +3",
            "생명력 최대치 +150", "에너지 보호막 최대치 +89",
        ])
        self.assertIn("주문", res["slot_affix_gate"]["combo"])
        self.assertIn("생명력+에너지 보호막 조합", res["slot_affix_gate"]["combo"])
        gem = [c for c in res["score_contributions"]
               if c["family"] == "IncreaseSocketedGemLevel"]
        self.assertEqual(sorted(c["credited"] for c in gem), [0, 30])


class CraftBaseTests(GraderTestBase):
    """제작 베이스 별도 표시: 핵심 1~3개 + 빈 칸 많음. 등급·점수는 불변."""

    def bow(self, mods, rarity="Rare", corrupted=False):
        text = self.build_item("Bows", rarity, "Fanatic Bow", 82, mods, corrupted=corrupted)
        return G.grade_item(text, self.rules)

    def test_two_core_bow_is_craft_base(self):
        res = self.bow([
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ])
        self.assertIsNotNone(res["craft_base"])
        self.assertEqual(res["craft_base"]["core_count"], 2)
        self.assertEqual(res["craft_base"]["empty_slots"], 4)
        # 등급 라벨/타락·분열 배지와 섞지 않고 별도 필드로 표시한다
        self.assertFalse(any(b.startswith("제작 베이스") for b in res["craft_badges"]))
        self.assertNotIn("제작 베이스", res["grade_label"])
        self.assertIn("제작 베이스", G.format_result(res))

    def test_single_t1_core_is_craft_base_but_t2_is_not(self):
        t1 = self.bow([self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1)])
        self.assertIsNotNone(t1["craft_base"])
        t2 = self.bow([self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2)])
        self.assertIsNone(t2["craft_base"])

    def test_full_item_is_not_craft_base(self):
        res = self.bow([
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
            self.tier_text("Bows", "Bows", "IncreasedAttackSpeed", 1),
            self.tier_text("Bows", "Bows", "CriticalStrikeChanceIncrease", 1),
            self.tier_text("Bows", "Bows", "CriticalStrikeMultiplier", 1),
        ])
        self.assertIsNone(res["craft_base"])

    def test_corrupted_is_not_craft_base(self):
        res = self.bow([
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ], corrupted=True)
        self.assertIsNone(res["craft_base"])
        self.assertFalse(any(b.startswith("제작 베이스") for b in res["craft_badges"]))

    def test_craft_base_does_not_change_grade_or_score(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ]
        res = self.bow(mods)
        # 표시만 추가되고 등급/점수는 점수제 결과 그대로다
        self.assertEqual(res["total_score"], res["score"]["total"])
        self.assertIn(res["grade"], ("S", "A", "B", "C"))
class EvaluationProfileCraftIlvlTests(GraderTestBase):
    """4군 평가 프로필 최고점 표시 + 제작 베이스 ilvl 컷 분리."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def bow(self, ilvl):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", ilvl, mods)
        return G.grade_item(text, self.full_rules)

    def test_bow_profile_is_ranged_best_not_summed(self):
        res = self.bow(82)
        profile = res["evaluation_profile"]
        self.assertEqual(profile["group"], "원거리")
        self.assertEqual(profile["total"], res["total_score"])
        groups = {a["group"]: a["total"] for a in profile["alternatives"]}
        self.assertEqual(groups["원거리"], res["total_score"])
        self.assertIn("마법", groups)
        self.assertIn("소환수", groups)
        self.assertLess(groups["마법"], groups["원거리"])
        self.assertEqual(res["score"]["evaluation_profile"], profile)
        self.assertIn("평가 프로필 원거리 최고점", res["verdict_reason"])
        self.assertIn("평가 프로필: 원거리", G.format_result(res))

    def test_craft_base_ilvl_cut_ready_vs_below(self):
        ready = self.bow(82)
        self.assertEqual(ready["craft_base"]["status"], "ready")
        self.assertTrue(ready["craft_base"]["ilvl_ok"])
        self.assertEqual(ready["craft_base"]["ilvl_cut"], 75)
        self.assertIn("컷 충족", ready["craft_base"]["label"])

        below = self.bow(70)
        # 컷 미달이어도 표시를 지워 버림으로 단정하지 않고 후보로 분리한다.
        self.assertIsNotNone(below["craft_base"])
        self.assertEqual(below["craft_base"]["status"], "ilvl_below")
        self.assertFalse(below["craft_base"]["ilvl_ok"])
        self.assertIn("ilvl 70<75 컷 미달", below["craft_base"]["label"])
        self.assertIn("제작 베이스 후보(ilvl 컷 미달)", below["verdict_reason"])
        self.assertFalse(any(a.startswith("제작 베이스로 보관") for a in below["actions"]))


class SlotWeightAuditTests(SlotAffixGateBase):
    """감사 6차: 슬롯 가중치 반영 후 거짓 음성/양성 경계."""

    def test_slot_discounted_core_t1_not_discarded(self):
        cases = [
            ("Foci", "Tasalian Focus", ["시전 속도 27% 증가"]),
            ("Tower Shields", "Tower Shield", ["화염 저항 최대치 +3%"]),
            ("Gloves", "Sorcerer Gloves", ["생명력 최대치 +159"]),
            ("Sceptres", "Sceptre", ["소환수 최대 생명력 50% 증가"]),
        ]
        for item_class, base, mods in cases:
            with self.subTest(item_class=item_class, mods=mods):
                res = self.grade(item_class, base, mods)
                self.assertLess(res["total_score"], 30)
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["score"]["slot_weight_floor"])

    def test_global_discounted_defence_t1_still_c(self):
        # 방어 flat은 전역 가중치부터 낮춘 기존 정책이라 슬롯 하한 대상이 아니다.
        res = self.grade("Helmets", "Helmet", ["방어도 +400"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["slot_weight_floor"])

    def test_slot_discounted_core_t2_no_floor(self):
        res = self.grade("Rings", "Vitalic Ring", ["화염 피해 32% 증가"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["slot_weight_floor"])

    def test_weight_values_are_clamped(self):
        cfg = G.merge_scoring_config(self.rules)
        cfg["slot_family_weights"]["Rings"]["FireDamagePercentage"] = 8.5
        cfg["family_weights"]["IncreasedLife"] = -2
        ring = G.compute_score(
            [{"family": "FireDamagePercentage", "tier": 1}],
            {"FireDamagePercentage"}, [], cfg=cfg, canonical="Rings",
        )
        life = G.compute_score(
            [{"family": "IncreasedLife", "tier": 1}],
            {"IncreasedLife"}, [], cfg=cfg,
        )
        self.assertEqual(ring["total"], 30)
        self.assertEqual(life["total"], 0)


class QuiverInflationTests(GraderTestBase):
    def test_quiver_elemental_flat_discounted(self):
        cfg = G.merge_scoring_config(self.rules)
        self.assertEqual(cfg["slot_family_weights"]["Quivers"]["FireDamage"], 0.75)
        self.assertEqual(cfg["slot_family_weights"]["Quivers"]["PhysicalDamage"], 1.0)
class Audit7Tests(SlotAffixGateBase):
    """감사 7차: 상한 후 조합 선택·긴 하이브리드·숫자 없는 미해석 옵션."""

    def test_combo_rank_uses_grade_after_caps(self):
        # 활×원소 77점은 유효 코어 3칸 상한으로 B가 되지만,
        # 활×물리·번개 75점은 상한 없이 A다. 상한 전 총점만으로 고르면 B로 묻힌다.
        res = self.grade("Bows", "Fanatic Bow", [
            "번개 피해 12~234 추가",
            "물리 피해 20~35 추가",
            "격분 충전 획득 시 50% 확률로 격분 충전 1개 추가 획득",
            "모든 투사체 스킬 레벨 +1",
            "물리 피해 134% 증가",
            "화염 피해 85~129 추가",
        ])
        self.assertEqual(res["grade"], "A")
        self.assertEqual(res["total_score"], 75)
        self.assertIn("활×물리·번개", res["slot_affix_gate"]["combo"])
        by_combo = {
            a["combo"]: a for a in res["score"]["archetypes"]
            if a["name"] == "공격" and a.get("combo")
        }
        self.assertEqual(by_combo["활×원소 · 공격×투사체"]["rank_grade"], "B")
        self.assertEqual(by_combo["활×물리·번개 · 공격×투사체"]["rank_grade"], "A")

    def test_three_line_defence_hybrid_not_swallowed_by_two_line(self):
        res = self.grade(
            "Body Armours", "Base",
            ["방어도 +52", "회피 +50", "방어도 및 회피 42% 증가"],
            requires="Level 76, 50 Str, 50 Dex",
        )
        self.assertEqual(
            [(m["family"], m["tier"]) for m in res["matches"]],
            [("BaseLocalDefencesAndDefencePercent", 1)],
        )
        # 감사 16차: 총점 22.5는 0.5 올림으로 23 표시·판정
        self.assertEqual(res["total_score"], 23)
        self.assertEqual(res["unmatched_mods"], [])

    def test_magic_valuable_unmatched_not_discarded_as_c(self):
        res = self.grade(
            "Wands", "Runic Fork", ["모든 스킬 레벨 +2"], rarity="Magic",
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["score"]["unmatched_floor"], ["모든 스킬 레벨 +2"])

    def test_no_digit_valuable_mod_line_is_kept(self):
        res = self.grade("Rings", "Gold Ring", ["추가 저주 적용 가능"])
        self.assertEqual(res["unmatched_mods"], ["추가 저주 적용 가능"])
        self.assertEqual(res["grade"], "B")
        self.assertIn("미해석 옵션 하한", G.format_result(res))

    def test_reduced_valuable_keyword_line_no_floor(self):
        res = self.grade("Boots", "Iron Greaves", ["이동 속도 35% 감소"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["unmatched_floor"])

    def test_flavour_keyword_line_is_not_a_mod(self):
        res = self.grade("Rings", "Gold Ring", [
            "생명력 최대치 +20", "--------", "저주의 속삭임이 들린다",
        ])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "C")


class Audit8Tests(SlotAffixGateBase):
    """감사 8차: 정책 판단 보류 항목 5종.

    고정 속성 저항 / 스킬 레벨 두 줄 / 일반 상위 베이스 /
    화살통 추가 화살 / 방패 막기.
    """

    def _with_implicit(self, item_class, base, mods, implicit):
        text = self.make_item(item_class, base, mods)
        return text.replace(
            "Item Level: 82", "%s (implicit)\n--------\nItem Level: 82" % implicit
        )

    # --- 고정 속성 저항 -------------------------------------------------
    def test_dual_resistance_implicit_counts_both_elements(self):
        # 쌍보석 반지 `화염 및 냉기 저항 +16%`는 앞 속성(화염)이 누락됐었다.
        totals = G.compute_total_resistances(
            {"implicit_lines": ["화염 및 냉기 저항 +16% (implicit)"]}
        )
        self.assertEqual(
            (totals["fire"], totals["cold"], totals["elemental_total"]),
            (16, 16, 32),
        )
        en = G.compute_total_resistances(
            {"implicit_lines": ["+16% to Fire and Cold Resistances (implicit)"]}
        )
        self.assertEqual((en["fire"], en["cold"]), (16, 16))

    def test_implicit_resistance_floor_covers_single_and_dual(self):
        for implicit in (
            "화염 저항 +25%",
            "화염 및 냉기 저항 +16%",
            "모든 저항 +10%",
        ):
            with self.subTest(implicit=implicit):
                text = self._with_implicit(
                    "Rings", "Prismatic Ring", ["생명력 최대치 +99"], implicit
                )
                res = G.grade_item(text, self.rules)
                self.assertEqual(res["total_score"], 15)
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_small_implicit_resistance_no_floor(self):
        # 고정 저항 총합 20% 미만은 기존 정책대로 하한 대상이 아니다.
        text = self._with_implicit(
            "Rings", "Prismatic Ring", ["생명력 최대치 +99"], "화염 저항 +10%"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["implicit_floor"])

    # --- 스킬 레벨 두 줄 -------------------------------------------------
    def test_skill_level_two_lines_craft_base_core_count(self):
        res = self.grade("Wands", "Runic Fork", [
            "모든 주문 스킬 레벨 +3", "모든 화염 주문 스킬 레벨 +4",
        ])
        self.assertEqual(res["total_score"], 52)
        self.assertIsNotNone(res["craft_base"])
        # 같은 패밀리라도 옵션 칸 2개를 차지하는 핵심 2개다.
        self.assertEqual(res["craft_base"]["core_count"], 2)
        self.assertEqual(res["craft_base"]["empty_slots"], 4)

    # --- 일반 상위 베이스 -------------------------------------------------
    def _normal(self, base, ilvl, extra_mods=None):
        lines = [
            "Item Class: Bows", "Rarity: Normal", base, "--------",
            "Requires: Level 76", "--------", "Item Level: %d" % ilvl,
        ]
        if extra_mods:
            lines += ["--------"] + list(extra_mods)
        return G.grade_item("\n".join(lines), self.rules)

    def test_normal_top_base_low_ilvl_not_held(self):
        # 상위 베이스라도 핵심 T2 컷(iLvl 75) 미만이면 제작 가치가 없다.
        low = self._normal("Fanatic Bow", 40)
        self.assertEqual(low["grade"], "C")
        high = self._normal("Fanatic Bow", 82)
        self.assertEqual(high["grade"], "B")

    def test_normal_top_base_corrupted_no_craft_claim(self):
        res = self._normal("Fanatic Bow", 82, ["Corrupted"])
        self.assertTrue(res["blocked"])
        self.assertNotIn("에센스/매직 제작용 베이스로 보관", " ".join(res["reasons"]))

    # --- 화살통 추가 화살 -------------------------------------------------
    def test_quiver_additional_arrow_t1_floor_not_high_score(self):
        for mods, key in (
            (["활 공격 시 화살 1개 추가 발사"], "추가 화살 +1"),
            (["활 공격 시 추가 투사체를 발사할 초과 확률 +60%"], "추가 투사체 초과 확률 +60%"),
        ):
            with self.subTest(mods=mods):
                res = self.grade("Quivers", "Visceral Quiver", mods)
                # 확정 고득점 제외 유지: 점수 0, A/S 승격 없음. C(버림)만 막는다.
                self.assertEqual(res["total_score"], 0)
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["score"]["provisional_floor"])
                self.assertEqual(res["key_summary"], key)

    def test_quiver_additional_arrow_t2_alone_still_c(self):
        res = self.grade("Quivers", "Visceral Quiver", [
            "활 공격 시 추가 투사체를 발사할 초과 확률 +40%",
        ])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["score"]["provisional_floor"])

    def test_quiver_additional_arrow_key_option_with_gem(self):
        res = self.grade("Quivers", "Visceral Quiver", [
            "활 공격 시 화살 1개 추가 발사", "모든 투사체 스킬 레벨 +1",
        ])
        self.assertEqual(res["key_summary"], "투사체 젬 +1, 추가 화살 +1")

    # --- 방패 막기 ---------------------------------------------------------
    def test_shield_block_english_case_insensitive(self):
        # 영문 클립보드 `Block Chance` vs 룰셋 `Block chance` 대소문자 차이.
        res = self.grade("Tower Shields", "Tawhoan Tower Shield", [
            "30% increased Block Chance",
        ])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["total_score"], 30)

    def test_shield_block_header_exposed_not_in_base_ratio(self):
        text = self.make_item("Tower Shields", "Tawhoan Tower Shield", [
            "생명력 최대치 +199", "막기 확률 30% 증가",
        ])
        text = text.replace(
            "Item Level: 82",
            "막기 확률: 26%\n방어도: 80\n--------\nItem Level: 82",
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["defence_header"]["block_chance"], 26.0)
        # 막기 확률 비율(26/26=1)이 섞이면 방어도 비율이 희석돼 상한이 풀린다.
        self.assertIn("defence_base_low", res["score"]["applied_caps"])
        self.assertEqual(res["grade"], "B")

    def test_implicit_block_chance_floor(self):
        text = self._with_implicit(
            "Tower Shields", "Tawhoan Tower Shield",
            ["생명력 최대치 +159"], "막기 확률 +18%",
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

class ClaudeFeedbackTests(SlotAffixGateBase):
    def test_standalone_tier_floor_clamped_to_t2(self):
        hit, mod = G._standalone_hit([{"family": "X", "tier": 7}], {"X": {"tier": 3}})
        self.assertIsNone(hit)
        hit, mod = G._standalone_hit([{"family": "X", "tier": 7}], {"X": {"tier": 2}})
        self.assertIsNotNone(hit)
    def test_indeterminate_and_verdict_reason(self):
        res = self.grade("Rings", "Gold Ring", ["추가 저주 적용 가능"])
        self.assertTrue(res["indeterminate"])
        self.assertEqual(res["grade"], "B")
        self.assertIn("판정 사유:", G.format_result(res))
        self.assertIn("판정 불가", res["verdict_reason"])


class Audit9EdgeTests(GraderTestBase):
    """감사 9차: 빈 입력·영문·타락/복제/축성·주얼/고유 엣지."""

    RING = (
        "아이템 종류: 반지\n희귀도: 희귀\n파멸의 고리\n자수정 반지\n"
        "--------\n아이템 레벨: 82\n--------\n"
        "생명력 최대치 +119\n화염 저항 +40%\n"
    )

    def test_empty_and_garbage(self):
        for txt in ("", "   \n\n", "hello world", "--------\n--------"):
            res = G.grade_item(txt, self.rules)
            self.assertEqual(res["grade"], "?")

    def test_mirrored_blocks_crafting_kr_en(self):
        for tag in ("복제됨", "Mirrored"):
            res = G.grade_item(self.RING + "--------\n" + tag, self.rules)
            self.assertTrue(res["item"]["mirrored"])
            self.assertTrue(res["blocked"])
            self.assertIn("복제(제작 불가)", res["craft_badges"])
            self.assertIsNone(res["craft_base"])
            self.assertNotIn("엑잘/완벽한 에센스 제작 판단", " ".join(res["actions"]))

    def test_sanctified_blocks_crafting(self):
        res = G.grade_item(self.RING + "--------\n축성", self.rules)
        self.assertTrue(res["blocked"])
        self.assertIn("축성", res["craft_badges"])
        self.assertIsNone(res["craft_base"])
        self.assertNotIn("엑잘/완벽한 에센스 제작 판단", " ".join(res["actions"]))

    def test_unique_unsupported_class_still_unique(self):
        txt = (
            "아이템 종류: 주얼\n희귀도: 고유\n빛나는 보석\n루비\n"
            "--------\n아이템 레벨: 82\n--------\n화염 피해 15% 증가\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "고유")

    def test_rare_jewel_unsupported_not_discarded(self):
        txt = (
            "아이템 종류: 주얼\n희귀도: 희귀\n고통의 눈\n루비\n"
            "--------\n아이템 레벨: 82\n--------\n화염 피해 12% 증가\n공격 피해 12% 증가\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "A")  # 주얼 전용 판정으로 등급이 나옴

    def test_english_rare_ring(self):
        txt = (
            "Item Class: Rings\nRarity: Rare\nDoom Loop\nAmethyst Ring\n"
            "--------\nItem Level: 82\n--------\n"
            "+119 to maximum Life\n+40% to Fire Resistance\n+40% to Cold Resistance\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "A")
        self.assertEqual(res["unmatched_mods"], [])


class JewelGradingTests(GraderTestBase):
    """주얼 판정: 전용 컷·의사 티어·아키타입 분리·서포트 상한·오래된 잠정·배지."""

    def jewel(self, base, mods, rarity="희귀", name="고통의 눈"):
        return G.grade_item(
            "아이템 종류: 주얼\n희귀도: %s\n%s\n%s\n--------\n아이템 레벨: 82\n--------\n%s\n"
            % (rarity, name, base, "\n".join(mods)),
            self.rules,
        )

    def test_jewel_cuts_and_same_archetype_s(self):
        res = self.jewel("루비", [
            "화염 피해 12% 증가", "공격 피해 12% 증가",
            "근접 피해 12% 증가", "치명타 피해 보너스 9% 증가",
        ])
        self.assertEqual(res["canonical_class"], "Jewels")
        self.assertEqual(res["score"]["cuts"], {"S": 80, "A": 60, "B": 35})
        self.assertEqual(res["total_score"], 120)
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["archetype_tag"], "주얼·공격")

    def test_jewel_mixed_archetypes_not_summed(self):
        res = self.jewel("다이아몬드", [
            "공격 피해 12% 증가", "근접 피해 12% 증가",
            "주문 피해 12% 증가", "시전 속도 2% 증가",
        ])
        # 공격 60 / 주문 60 — 합치면 120(S)이지만 같은 아키타입만 합산해 A.
        self.assertEqual(res["total_score"], 60)
        self.assertEqual(res["grade"], "A")
        self.assertIn("다른 아키타입이라 합산 제외", " ".join(res["reasons"]))

    def test_jewel_support_capped_at_core_60pct(self):
        res = self.jewel("에메랄드", [
            "공격 피해 12% 증가", "투사체 속도 8% 증가",
            "일반 정확도 9% 증가", "격노 최대치 +2",
        ])
        self.assertEqual(res["score"]["core"], 30)
        self.assertGreater(res["score"]["support_raw"], 18)
        self.assertEqual(res["score"]["support_credit"], 18)
        self.assertEqual(res["total_score"], 48)
        self.assertEqual(res["grade"], "B")

    def test_jewel_roll_position_pseudo_tier(self):
        high = self.jewel("루비", ["화염 피해 12% 증가", "공격 피해 12% 증가"])
        low = self.jewel("루비", ["화염 피해 8% 증가", "공격 피해 8% 증가"])
        self.assertEqual([m["pseudo_tier"] for m in high["matches"]], [1, 1])
        self.assertEqual([m["pseudo_tier"] for m in low["matches"]], [4, 4])
        self.assertEqual(high["grade"], "A")
        self.assertLess(low["total_score"], 35)
        self.assertEqual(low["grade"], "C")

    def test_jewel_ctrl_alt_c_inline_range_roll(self):
        txt = (
            "아이템 종류: 주얼\n희귀도: 희귀\n고통의 눈\n루비\n--------\n"
            "아이템 레벨: 82\n--------\n"
            "{ 접두어 속성 부여 \"불타는\" (등급: 1) — 피해, 화염 }\n"
            "화염 피해 12(8-12)% 증가\n"
            "{ 접두어 속성 부여 \"맹렬한\" (등급: 1) — 피해, 공격 }\n"
            "공격 피해 8(8-12)% 증가\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual([m["pseudo_tier"] for m in res["matches"]], [1, 4])
        self.assertEqual(res["total_score"], 40)
        self.assertEqual(res["grade"], "B")

    def test_time_lost_jewel_provisional_badge(self):
        res = self.jewel("오래된 루비", [
            "반경 내 주요 패시브 스킬 효과 24% 증가",
            "반경이 중형으로 업그레이드",
            "공격 피해 12% 증가",
        ])
        self.assertTrue(res["provisional"])
        self.assertTrue(res["jewel"]["provisional"])
        self.assertIn("오래된 주얼(범위·잠정)", res["craft_badges"])
        self.assertIn("잠정 판정", " ".join(res["reasons"]))
        self.assertIn("오래된 주얼(범위·잠정)", G.format_result(res))

    def test_unique_and_timeless_jewel_badges(self):
        res = self.jewel("무궁한 주얼", ["역사적인 순간"], rarity="고유", name="영웅적인 비극")
        self.assertEqual(res["grade"], "고유")
        self.assertEqual(res["craft_badges"], ["고유 주얼", "무궁한 주얼"])
        res2 = self.jewel("루비", ["화염 피해 15% 증가"], rarity="고유", name="빛나는 보석")
        self.assertEqual(res2["grade"], "고유")
        self.assertEqual(res2["craft_badges"], ["고유 주얼"])

    def test_jewel_b_cut_35_and_magic(self):
        res = self.jewel("사파이어", ["주문 피해 12% 증가"], rarity="매직")
        self.assertEqual(res["total_score"], 30)
        # 감사 42차: 코어 T1 30점은 B컷 35 미만이어도 하한으로 B.
        self.assertEqual(res["grade"], "B")
        res2 = self.jewel("사파이어", ["주문 피해 12% 증가", "시전 속도 2% 증가"], rarity="매직")
        self.assertEqual(res2["grade"], "A")

    def test_jewel_unknown_mod_not_discarded(self):
        res = self.jewel("루비", ["알 수 없는 신규 옵션 7% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["indeterminate"])
        self.assertEqual(res["unmatched_mods"], ["알 수 없는 신규 옵션 7% 증가"])

    def test_jewel_normal_base(self):
        self.assertEqual(self.jewel("다이아몬드", [], rarity="일반", name="다이아몬드")["grade"], "B")
        self.assertEqual(self.jewel("루비", [], rarity="일반", name="루비")["grade"], "C")


class FlaskCharmGradingTests(GraderTestBase):
    """플라스크·호신부 판정: 전용 컷·접두/접미 코어·퀄리티 보정·베이스 게이트·고유 배지."""

    def flask(self, base="궁극의 생명력 플라스크", mods=(), rarity="매직",
              quality=None, ilvl=83, item_class="생명력 플라스크", name=None):
        lines = ["아이템 종류: %s" % item_class, "희귀도: %s" % rarity]
        if name:
            lines.append(name)
        lines.append(base)
        lines.append("--------")
        if quality is not None:
            lines.append("퀄리티: +%s%%" % quality)
        lines += ["사용 시 충전 10/75 소모", "3초 동안 생명력 920 회복",
                  "--------", "요구 레벨: 60", "--------",
                  "아이템 레벨: %s" % ilvl, "--------"]
        lines += list(mods)
        return G.grade_item("\n".join(lines) + "\n", self.rules)

    def charm(self, base="해동 호신부", mods=(), rarity="매직",
              quality=None, ilvl=83, name=None):
        lines = ["아이템 종류: 호신부", "희귀도: %s" % rarity]
        if name:
            lines.append(name)
        lines.append(base)
        lines.append("--------")
        if quality is not None:
            lines.append("퀄리티: +%s%%" % quality)
        lines += ["지속시간 3초", "사용 시 충전 40/40 소모",
                  "동결될 때 사용", "--------", "요구 레벨: 12", "--------",
                  "아이템 레벨: %s" % ilvl, "--------"]
        lines += list(mods)
        return G.grade_item("\n".join(lines) + "\n", self.rules)

    def test_flask_t1_prefix_suffix_s_and_cuts(self):
        res = self.flask(mods=["회복량 78% 증가", "사용 시 충전 소모량 31% 감소"])
        self.assertEqual(res["canonical_class"], "Life Flasks")
        self.assertEqual(res["score"]["cuts"], {"S": 80, "A": 60, "B": 35})
        self.assertEqual(res["score"]["prefix_points"], 45)
        self.assertEqual(res["score"]["suffix_points"], 45)
        self.assertEqual(res["total_score"], 90)
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["unmatched_mods"], [])

    def test_tier_points_t2_t3_and_b_cut(self):
        # T2(36) + T3(27) = 63 → A, T3 단독 27 → C(B컷 35 미만), T1 단독 45 → B
        res = self.flask(mods=["회복량 73% 증가", "충전 소모량 25% 감소"])
        self.assertEqual([m["tier"] for m in res["matches"]], [2, 3])
        self.assertEqual(res["total_score"], 63)
        self.assertEqual(res["grade"], "A")
        self.assertEqual(self.flask(mods=["회복량 68% 증가"])["grade"], "C")
        self.assertEqual(self.flask(mods=["회복량 78% 증가"])["grade"], "B")

    def test_quality_correction(self):
        # T2+T3=63(A) + 퀄리티 20 보정 10 = 73, T1+T2=81 + 10 = 91
        res = self.flask(mods=["회복량 73% 증가", "충전 소모량 25% 감소"], quality=20)
        self.assertEqual(res["score"]["quality_bonus"], 10)
        self.assertEqual(res["total_score"], 73)
        # 퀄리티 보정이 컷을 넘는 경우: T2+T2=72 + 10 = 82 → S
        res2 = self.flask(mods=["회복량 73% 증가", "충전 소모량 28% 감소"], quality=20)
        self.assertEqual(res2["total_score"], 82)
        self.assertEqual(res2["grade"], "S")
        # 퀄리티 20 초과분은 보정 상한 10점에 걸린다.
        res3 = self.flask(mods=["회복량 78% 증가"], quality=30)
        self.assertEqual(res3["score"]["quality_bonus"], 10)

    def test_base_gate_caps(self):
        mods = ["회복량 78% 증가", "충전 소모량 31% 감소"]
        self.assertEqual(self.flask(base="초월 생명력 플라스크", mods=mods)["grade"], "A")
        garg = self.flask(base="초대형 생명력 플라스크", mods=mods)
        self.assertEqual(garg["grade"], "B")
        self.assertEqual(garg["score"]["applied_caps"], ["flask_base_gate"])
        self.assertIn("베이스 게이트", " ".join(garg["reasons"]))
        self.assertEqual(self.flask(base="거인 생명력 플라스크", mods=mods)["grade"], "C")
        # 궁극 베이스는 상한 없음
        self.assertIsNone(self.flask(mods=mods)["score"]["base_cap"])

    def test_charm_prefix_suffix_and_english(self):
        res = self.charm(mods=["사용 시 생명력 320 회복", "충전 소모량 31% 감소"], quality=20)
        self.assertEqual(res["canonical_class"], "Charms")
        self.assertEqual(res["total_score"], 100)
        self.assertEqual(res["grade"], "S")
        txt = (
            "Item Class: Charms\nRarity: Magic\n"
            "Evergreen Thawing Charm of the Chemist\n--------\n"
            "Quality: +20%\nLasts 3 Seconds\nConsumes 40 of 40 Charges on use\n"
            "Used when you become Frozen\n--------\nRequires Level 12\n--------\n"
            "Item Level: 83\n--------\n"
            "Recover 320 Life when Used\n31% reduced Charges per use\n"
        )
        res2 = G.grade_item(txt, self.rules)
        self.assertEqual(res2["grade"], "S")
        self.assertEqual(res2["unmatched_mods"], [])

    def test_charm_duration_and_charge_suffixes(self):
        res = self.charm(base="돌 호신부", mods=["지속시간 38% 증가", "초당 충전 0.25 획득"])
        self.assertEqual([m["tier"] for m in res["matches"]], [1, 1])
        self.assertEqual(res["grade"], "S")
        res2 = self.charm(base="은 호신부", mods=["가호 400 부여", "충전량 65% 증가"])
        self.assertEqual(res2["grade"], "S")

    def test_unique_flask_charm_badges(self):
        res = self.flask(rarity="고유", name="올로스의 결의",
                         mods=["즉시 회복", "충전 소모량 31% 감소"])
        self.assertEqual(res["grade"], "고유")
        self.assertEqual(res["craft_badges"], ["고유 플라스크"])
        res2 = self.charm(rarity="고유", name="빛나는 희망", mods=["동결 면역"])
        self.assertEqual(res2["grade"], "고유")
        self.assertEqual(res2["craft_badges"], ["고유 호신부"])
        self.assertIn("고유 호신부", G.format_result(res2))

    def test_normal_craft_base(self):
        self.assertEqual(self.flask(rarity="일반", ilvl=83)["grade"], "B")
        self.assertEqual(self.flask(rarity="일반", ilvl=60)["grade"], "C")
        self.assertEqual(self.flask(rarity="일반", ilvl=60, quality=20)["grade"], "B")
        self.assertEqual(self.charm(rarity="일반", ilvl=83)["grade"], "B")
        self.assertEqual(self.charm(rarity="일반", ilvl=40)["grade"], "C")
        # 하위 베이스 일반 등급은 제작 베이스로 보지 않는다.
        self.assertEqual(
            self.flask(base="거인 생명력 플라스크", rarity="일반", ilvl=83)["grade"], "C")

    def test_unknown_mod_not_discarded(self):
        res = self.flask(mods=["알 수 없는 신규 옵션 7% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["indeterminate"])
        self.assertEqual(res["unmatched_mods"], ["알 수 없는 신규 옵션 7% 증가"])

    def test_ctrl_alt_c_header_tier(self):
        txt = (
            "아이템 종류: 생명력 플라스크\n희귀도: 매직\n"
            "포화된 궁극의 생명력 플라스크\n--------\n"
            "퀄리티: +20%\n사용 시 충전 10/75 소모\n3초 동안 생명력 920 회복\n"
            "--------\n아이템 레벨: 83\n--------\n"
            "{ 접두어 속성 부여 \"포화된\" (등급: 1) }\n"
            "회복량 78(76-80)% 증가\n"
            "{ 접미어 속성 부여 \"화학자의\" (등급: 1) }\n"
            "충전 소모량 31(30-32)% 감소\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual([m["tier"] for m in res["matches"]], [1, 1])
        self.assertEqual(res["total_score"], 100)
        self.assertEqual(res["grade"], "S")

    def test_same_affix_only_best_counts(self):
        # 접두어 2줄이 들어와도 최고 1칸만 채점한다(매직 구조).
        res = self.flask(mods=[
            "회복량 78% 증가", "회복 속도 68% 증가", "충전 소모량 31% 감소"])
        self.assertEqual(res["score"]["prefix_points"], 45)
        self.assertEqual(res["total_score"], 90)
        self.assertIn("칸 초과", " ".join(res["reasons"]))

    def test_mana_flask_variant(self):
        res = self.flask(base="궁극의 마나 플라스크", item_class="마나 플라스크",
                         mods=["회복량 78% 증가", "충전량 65% 증가"])
        self.assertEqual(res["canonical_class"], "Mana Flasks")
        self.assertEqual(res["variant"], "mana")
        self.assertEqual(res["grade"], "S")


class RequiredSubstitutionGuideVersionCommonOverlayTests(GraderTestBase):
    """soft 필수옵 선택 조합 대체 + 유효옵 버전 표시 + 공통/군별 오버레이."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def helmet(self, mods):
        text = self.build_item(
            "Helmets", "Rare", "Imperial Greathelm", 82, mods,
            requires="Level 80, 115 Str",
        )
        return G.grade_item(text, self.full_rules)

    def test_soft_life_required_substituted_by_optional_combo(self):
        mods = [
            self.tier_text("Helmets", "Helmets_str", "DefencesPercent", 1),
            self.tier_text("Helmets", "Helmets_str", "FireResistance", 1),
            self.tier_text("Helmets", "Helmets_str", "ColdResistance", 1),
            self.tier_text("Helmets", "Helmets_str", "IncreaseSocketedGemLevel", 1),
        ]
        res = self.helmet(mods)
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["score"]["missing_required"], [])
        self.assertEqual(len(res["score"]["required_substitutions"]), 1)
        substitution = res["score"]["required_substitutions"][0]
        self.assertEqual(substitution["family"], "IncreasedLife")
        self.assertGreaterEqual(len(substitution["substitutes"]), 2)
        self.assertGreaterEqual(substitution["substitute_points"], 30)
        self.assertNotIn("missing_required", res["score"]["applied_caps"])
        self.assertIn("필수옵 선택 조합 대체", res["verdict_reason"])
        self.assertTrue(any("필수옵 선택 조합 대체" in r for r in res["reasons"]))

    def test_soft_required_weak_combo_still_caps_and_hard_boots_unchanged(self):
        # 대체 근거가 1개뿐이면 soft 필수옵 상한이 남는다.
        specs = G.required_specs_for("Helmets", {}, {})
        evaluated = G.evaluate_required_specs(
            specs,
            {},
            [{
                "family": "FireResistance", "tier": 1, "role": "core",
                "credited": 30.0,
            }],
        )
        self.assertEqual(evaluated["missing_required"], ["IncreasedLife"])
        caps = G.compute_caps(
            False, 82, 75, False,
            evaluated["missing_required"], evaluated["required_status"],
        )
        self.assertEqual(caps[0]["grade"], "A")
        self.assertIn("선택 조합 대체 미충족", caps[0]["label"])

        # 장화 이동 속도는 hard 필수옵이라 강한 선택 조합으로도 대체되지 않는다.
        boot_specs = G.required_specs_for("Boots", {}, {})
        boot_eval = G.evaluate_required_specs(
            boot_specs,
            {},
            [
                {"family": "IncreasedLife", "tier": 1, "role": "core", "credited": 30.0},
                {"family": "FireResistance", "tier": 1, "role": "core", "credited": 30.0},
            ],
        )
        self.assertEqual(boot_eval["missing_required"], ["MovementVelocity"])
        self.assertTrue(boot_eval["required_status"][0]["hard"])

    def test_guide_valid_options_version_displayed_and_stale_flagged(self):
        res = self.helmet([
            self.tier_text("Helmets", "Helmets_str", "IncreasedLife", 1),
        ])
        info = res["guide_valid_options"]
        self.assertEqual(info["version"], "2026-12-20")
        self.assertEqual(info["date"], "2026-12-20")
        self.assertEqual(info["source"], "docs/guide-valid-options.md")
        self.assertEqual(res["score"]["guide_valid_options"], info)
        self.assertIn("유효옵 데이터 2026-12-20", G.format_result(res))

        stale = G.guide_valid_options_info(
            self.full_rules, today=G.datetime.date(2027, 3, 1)
        )
        self.assertTrue(stale["stale"])
        self.assertIn("갱신 필요", stale["label"])

    def test_common_overlay_resolved_once_and_production_rules_migrated(self):
        common = self.full_rules.data["grading"]["scoring"]["archetype_common"]
        self.assertEqual(len(common["core_families"]), 25)
        self.assertEqual(len(common["support_families"]), 24)
        self.assertEqual(len(common["dead_families"]), 12)
        bow_cls = self.full_rules.classes["Bows"]
        # 생산 rules의 군별 표에는 공통 생명력·저항을 반복하지 않는다.
        for spec in bow_cls["archetypes"].values():
            self.assertNotIn("IncreasedLife", spec["core_families"])
            self.assertNotIn("FireResistance", spec["core_families"])
            self.assertNotIn("Strength", spec["support_families"])
        archs, explicit = G.resolve_archetypes(
            bow_cls, bow_cls["variants"]["Bows"], common=common
        )
        self.assertTrue(explicit)
        self.assertEqual(len(archs), 3)
        for arch in archs:
            self.assertIn("IncreasedLife", arch["core_families"])
            self.assertIn("FireResistance", arch["core_families"])
            self.assertIn("Strength", arch["support_families"])
        attack = next(a for a in archs if a["name"] == "공격")
        spell = next(a for a in archs if a["name"] == "주문")
        self.assertIn("PhysicalDamage", attack["core_families"])
        self.assertNotIn("PhysicalDamage", spell["core_families"])
        self.assertIn("SpellDamage", spell["core_families"])

        res = G.grade_item(
            self.build_item(
                "Bows", "Rare", "Fanatic Bow", 82,
                [
                    self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1),
                    self.tier_text("Bows", "Bows", "PhysicalDamage", 1),
                ],
            ),
            self.full_rules,
        )
        self.assertEqual(
            res["score"]["archetype_common"]["core_families"],
            common["core_families"],
        )

class WaystoneTabletGradingTests(GraderTestBase):
    """경로석·서판 판정: 등급/잔여 횟수 게이트·보상-위험·접두/접미·고유 배지."""

    def waystone(self, tier=15, mods=(), rarity="희귀", name="불타는 경로석",
                 corrupted=False):
        lines = ["아이템 종류: 경로석", "희귀도: %s" % rarity, name, "--------",
                 "경로석 등급: %s" % tier, "몬스터 레벨: %s" % (64 + tier),
                 "부활 횟수: 1", "--------",
                 "아이템 레벨: %s" % (64 + tier), "--------"]
        lines += list(mods)
        if corrupted:
            lines += ["--------", "타락함"]
        return G.grade_item("\n".join(lines) + "\n", self.rules)

    def tablet(self, uses=10, mods=(), rarity="매직", base="균열 선구자 서판",
               name=None):
        lines = ["아이템 종류: 서판", "희귀도: %s" % rarity]
        if name:
            lines.append(name)
        lines += [base, "--------", "지도에 균열 추가",
                  "잔여 횟수 %s회" % uses, "--------",
                  "아이템 레벨: 79", "--------"]
        lines += list(mods)
        return G.grade_item("\n".join(lines) + "\n", self.rules)

    GOOD_WAYSTONE_MODS = [
        "몬스터가 화염 피해 24%를 추가 화염 피해로 줌",
        "이 지역에서 발견하는 아이템의 희귀도 18% 증폭",
        "몬스터의 공격, 시전, 이동 속도 10% 증가",
        "무리 규모 10% 증폭",
        "몬스터의 정확도 40% 증가",
        "마법 및 희귀 몬스터 28% 증폭",
        "몬스터의 기절 축적 100% 증가",
        "몬스터의 효율 15% 증폭",
        "몬스터가 장갑을 착용함",
        "지역에서 발견하는 경로석 250% 증폭",
        "몬스터의 원소 저항 +35%",
        "이 지역에서 발견하는 아이템의 수량 12% 증폭",
    ]

    def test_waystone_reward_minus_danger_s(self):
        res = self.waystone(mods=self.GOOD_WAYSTONE_MODS)
        self.assertEqual(res["canonical_class"], "Waystones")
        self.assertEqual(res["score"]["cuts"], {"S": 80, "A": 60, "B": 35})
        self.assertEqual(res["score"]["tier"], 15)
        self.assertIsNone(res["score"]["gate_cap"])
        self.assertGreater(res["score"]["reward_points"], 100)
        self.assertGreater(res["score"]["danger_penalty"], 0)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(res["grade"], "S")

    def test_waystone_danger_penalty_lethal(self):
        mods = [
            "플레이어의 최대 원소 저항 10% 감소",
            "이 지역에서 발견하는 아이템의 희귀도 18% 증폭",
            "무리 규모 10% 증폭",
        ]
        res = self.waystone(mods=mods)
        self.assertEqual(res["score"]["danger_penalty"], 15)
        self.assertIn("치명 위험", " ".join(res["reasons"]))

    def test_waystone_tier_gate_caps(self):
        self.assertEqual(self.waystone(tier=13, mods=self.GOOD_WAYSTONE_MODS)["grade"], "A")
        self.assertEqual(self.waystone(tier=10, mods=self.GOOD_WAYSTONE_MODS)["grade"], "B")
        low = self.waystone(tier=5, mods=self.GOOD_WAYSTONE_MODS)
        self.assertEqual(low["grade"], "C")
        self.assertEqual(low["score"]["applied_caps"], ["waystone_gate"])
        self.assertIn("등급 게이트", " ".join(low["reasons"]))
        self.assertIsNone(self.waystone(tier=14, mods=self.GOOD_WAYSTONE_MODS)["score"]["gate_cap"])

    def test_waystone_normal_craft_base_and_corrupted_t16(self):
        self.assertEqual(self.waystone(tier=16, rarity="일반", corrupted=True)["grade"], "A")
        self.assertEqual(self.waystone(tier=15, rarity="일반")["grade"], "B")
        self.assertEqual(self.waystone(tier=5, rarity="일반")["grade"], "C")

    def test_waystone_english(self):
        txt = (
            "Item Class: Waystones\nRarity: Rare\nBurning Waystone\n--------\n"
            "Waystone Tier: 15\nMonster Level: 79\nRevives Available: 1\n--------\n"
            "Item Level: 79\n--------\n"
            "Monsters deal 24% of Damage as Extra Fire\n"
            "18% more Rarity of Items found in this Area\n"
            "10% more Pack Size\n"
            "28% more Magic and Rare Monsters\n"
            "250% more Waystones found in Area\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["canonical_class"], "Waystones")
        self.assertEqual(res["score"]["tier"], 15)
        self.assertEqual(res["unmatched_mods"], [])
        self.assertIn(res["grade"], ("A", "S"))

    def test_tablet_prefix_suffix_s(self):
        res = self.tablet(mods=[
            "지도에서 발견하는 아이템의 희귀도 15% 증가",
            "지도에 무작위 속성 2개 추가",
        ])
        self.assertEqual(res["canonical_class"], "Tablets")
        self.assertEqual(res["score"]["uses_remaining"], 10)
        self.assertEqual(res["score"]["prefix_points"], 45)
        self.assertEqual(res["score"]["suffix_points"], 45)
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["unmatched_mods"], [])

    def test_tablet_numericless_suffix_kept(self):
        # 숫자 없는 접미어(추가 정수)도 Ctrl+C에서 잃지 않는다.
        res = self.tablet(mods=[
            "지도에서 발견하는 아이템의 희귀도 14% 증가",
            "지도에 추가 정수 포함",
        ])
        self.assertEqual(res["score"]["suffix_points"], 38)
        self.assertEqual(res["grade"], "S")

    def test_tablet_uses_gate_caps(self):
        mods = ["지도에서 발견하는 아이템의 희귀도 15% 증가",
                "지도에 무작위 속성 2개 추가"]
        self.assertEqual(self.tablet(uses=8, mods=mods)["grade"], "A")
        self.assertEqual(self.tablet(uses=5, mods=mods)["grade"], "B")
        low = self.tablet(uses=2, mods=mods)
        self.assertEqual(low["grade"], "C")
        self.assertEqual(low["score"]["applied_caps"], ["tablet_gate"])
        self.assertIn("잔여 횟수 게이트", " ".join(low["reasons"]))

    def test_tablet_normal_and_rare_side_cap(self):
        self.assertEqual(self.tablet(uses=10, rarity="일반")["grade"], "B")
        self.assertEqual(self.tablet(uses=2, rarity="일반")["grade"], "C")
        # 희귀 서판 2+2: 접두/접미 각 합산 상한 55
        res = self.tablet(rarity="희귀", mods=[
            "지도에서 발견하는 아이템의 희귀도 15% 증가",
            "지도에서 발견하는 아이템의 수량 7% 증가",
            "지도에 무작위 속성 2개 추가",
            "지도에 추가 아즈메리 정령 포함",
        ])
        self.assertEqual(res["score"]["prefix_points"], 55)
        self.assertEqual(res["score"]["suffix_points"], 55)
        self.assertEqual(res["grade"], "S")

    def test_unique_waystone_tablet_badges(self):
        res = self.waystone(rarity="고유", name="특별한 경로석",
                            mods=["무리 규모 10% 증폭"])
        self.assertEqual(res["grade"], "고유")
        self.assertIn("고유 경로석", res["craft_badges"])
        res2 = self.tablet(rarity="고유", name="잊힌 시간", uses=5,
                           mods=["지도에 추가 정수 포함"])
        self.assertEqual(res2["grade"], "고유")
        self.assertIn("고유 서판", res2["craft_badges"])
        self.assertIn("고유 서판", G.format_result(res2))

    def test_unknown_mod_not_discarded(self):
        res = self.waystone(mods=["알 수 없는 신규 옵션 7% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["indeterminate"])
        res2 = self.tablet(mods=["알 수 없는 신규 옵션 7% 증가"])
        self.assertEqual(res2["grade"], "B")
        self.assertTrue(res2["indeterminate"])

    def test_ctrl_alt_c_header_affix(self):
        txt = (
            "아이템 종류: 서판\n희귀도: 매직\n균열 선구자 서판\n--------\n"
            "지도에 균열 추가\n잔여 횟수 10회\n--------\n"
            "아이템 레벨: 79\n--------\n"
            "{ 접두어 속성 부여 \"빛나는\" (등급: 1) }\n"
            "지도에서 발견하는 아이템의 희귀도 15(10-15)% 증가\n"
            "{ 접미어 속성 부여 \"정수의\" (등급: 1) }\n"
            "지도에 추가 정수 포함\n"
        )
        res = G.grade_item(txt, self.rules)
        self.assertEqual([m["affix"] for m in res["matches"]], ["prefix", "suffix"])
        self.assertEqual(res["grade"], "S")


class Audit10VariantFallbackTests(GraderTestBase):
    """감사 10차: 표본 180건 대조 — 방어구 변형 추정 실패 시 미해석 폭증 방지.

    베이스명·요구 능력치가 없으면 변형이 힘(str)으로 떨어져 회피%/ES%/
    민첩·지능 문구가 전부 미해석이 됐다(표본 미해석 127줄 중 66줄).
    변형이 확정되지 않은 경우에만 다른 변형으로 전체 재매칭해 해석 줄이
    더 많은 변형을 채택한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def item(self, item_class, name, mods, base="알 수 없는 베이스", requires="Level 76"):
        return self.build_item(item_class, "Rare", base, 82, mods, requires=requires, name=name)

    def test_dex_helmet_without_base_or_requires(self):
        # 표본 키메라의 앞챙(5신성): 회피 flat T1 + 회피% T1 + 민첩 T1인데
        # 변형 추정 실패로 C 3점이던 케이스.
        res = G.grade_item(
            self.item("Helmets", "키메라의 앞챙",
                      ["회피 +199", "회피 134% 증가", "생명력 최대치 +40", "민첩 +32"]),
            self.rules,
        )
        self.assertEqual(res["variant"], "Helmets_dex")
        self.assertEqual(res["variant_fallback"]["from"], "Helmets_str")
        self.assertEqual(res["unmatched_mods"], [])
        self.assertNotEqual(res["grade"], "C")

    def test_body_armour_hybrid_not_double_counted(self):
        # 표본 상형 문자의 구원: 방어도/회피 flat 2줄은 하이브리드 1개 모드다.
        # 줄 단위 폴백이면 flat+%로 이중 계산되므로 변형 전체를 바꿔야 한다.
        res = G.grade_item(
            self.item("Body Armours", "상형 문자의 구원",
                      ["방어도 +171", "회피 +157", "방어도 및 회피 28% 증가",
                       "힘 +29", "냉기 저항 +34%",
                       "회피의 22%와 동일한 튕겨내기 평점 획득", "76~116 물리 가시 피해"]),
            self.rules,
        )
        self.assertEqual(res["variant"], "Body_Armours_str_dex")
        self.assertEqual(res["unmatched_mods"], [])
        flat = [m for m in res["matches"] if m["family"] == "BaseLocalDefences"]
        self.assertEqual(len(flat), 1)
        self.assertEqual(len(flat[0]["lines"]), 2)

    def test_explicit_variant_is_not_overridden(self):
        # 요구 능력치로 변형이 확정되면 모드 문구로 바꾸지 않는다.
        res = G.grade_item(
            self.item("Helmets", "시험 투구",
                      ["회피 134% 증가", "생명력 최대치 +40"],
                      requires="Level 76, 100 힘"),
            self.rules,
        )
        self.assertEqual(res["variant"], "Helmets_str")
        self.assertIsNone(res["variant_fallback"])
        self.assertEqual(res["unmatched_mods"], ["회피 134% 증가"])

    def test_quiver_arrow_speed_is_display_only_implicit(self):
        # 기민한 화살통 베이스 고정 속성 — 미해석으로 남기지 않는다.
        res = G.grade_item(
            self.item("Quivers", "야수의 막대",
                      ["화살 속도 21% 증가", "활 스킬로 주는 피해 30% 증가",
                       "투사체 속도 10% 증가", "민첩 +29",
                       "대상을 관통할 초과 확률 +15%"],
                      base="기민한 화살통"),
            self.rules,
        )
        self.assertEqual(res["implicit_lines"], ["화살 속도 21% 증가"])
        self.assertEqual(res["unmatched_mods"], [])

    def test_affix_count_lines_floor_to_b(self):
        # 표본 명예의 띠(5신성): 접두/접미 개수 변경은 제작 베이스 가치라
        # 룰셋 패밀리가 없어도 C로 버리지 않는다.
        res = G.grade_item(
            self.item("Rings", "명예의 띠",
                      ["접두어 속성 부여의 최대 개수 -1개",
                       "접미어 속성 부여의 최대 개수 +1개",
                       "정확도 +204", "발견하는 아이템 희귀도 12% 증가",
                       "힘 +26", "번개 저항 +18%"],
                      base="무보석 반지"),
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["score"]["unmatched_floor"])

    def test_mark_limit_line_floors_to_b(self):
        res = G.grade_item(
            self.item("Bows", "시험 활",
                      ["징표 스킬 제한 +1", "물리 피해 45% 증가"],
                      base="광신도 활"),
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["score"]["unmatched_floor"], ["징표 스킬 제한 +1"])
class Audit10IntegrationTests(GraderTestBase):
    """감사 10차: 전 판정 경로 통합 — 중복 줄·음수 옵션·옵션 칸 초과."""

    def grade(self, txt):
        return G.grade_item(txt, self.rules)

    def test_jewel_duplicate_lines_not_stacked(self):
        txt = ("아이템 종류: 주얼\n희귀도: 희귀\n시험\n에메랄드\n--------\n"
               "아이템 레벨: 82\n--------\n투사체 피해 12% 증가\n공격 속도 4% 증가\n"
               + "\n".join(["생명력 최대치 +999999"] * 20) + "\n")
        res = self.grade(txt)
        self.assertLess(res["total_score"], 80)

    def test_jewel_penalty_lines_zero(self):
        for mod in ("투사체 피해 -12% 증가", "투사체 피해 12% 감소",
                    "12% reduced Projectile Damage"):
            txt = ("아이템 종류: 주얼\n희귀도: 희귀\n시험\n에메랄드\n--------\n"
                   "아이템 레벨: 82\n--------\n%s\n" % mod)
            res = self.grade(txt)
            self.assertEqual(res["total_score"], 0, mod)
            self.assertEqual(res["grade"], "C", mod)

    def test_jewel_magic_slot_limit(self):
        txt = ("아이템 종류: 주얼\n희귀도: 매직\n시험\n에메랄드\n--------\n"
               "아이템 레벨: 82\n--------\n투사체 피해 12% 증가\n활 피해 12% 증가\n"
               "공격 속도 4% 증가\n치명타 피해 보너스 18% 증가\n")
        res = self.grade(txt)
        self.assertLessEqual(res["total_score"], 60)

    def test_waystone_duplicate_and_negative_reward(self):
        base = ("아이템 종류: 경로석\n희귀도: 희귀\n시험\n--------\n"
                "경로석 등급: 15\n--------\n아이템 레벨: 79\n--------\n")
        dup = self.grade(base + "\n".join(["몬스터의 효율 15% 증폭"] * 6) + "\n")
        self.assertEqual(dup["total_score"], 18)
        neg = self.grade(base + "몬스터의 효율 -15% 증폭\n")
        self.assertLess(neg["total_score"], 0)
        # 감사 43차: 15등급 베이스 가치가 남아 B 하한(점수는 음수 유지).
        self.assertEqual(neg["grade"], "B")
        self.assertEqual(neg["base_floor"], "15등급 경로석 베이스")

    def test_tablet_negative_prefix_and_magic_slot_limit(self):
        base = ("아이템 종류: 서판\n희귀도: 매직\n균열 선구자 서판\n--------\n"
                "잔여 횟수 10회\n--------\n아이템 레벨: 79\n--------\n")
        neg = self.grade(base + "지도에서 발견하는 아이템의 희귀도 -15% 증가\n"
                                "지도에 추가 정수 포함\n")
        self.assertLess(neg["total_score"], 35)
        over = self.grade(base + "지도에서 발견하는 아이템의 희귀도 15% 증가\n"
                                 "지도에서 발견하는 아이템의 수량 7% 증가\n"
                                 "지도에 무작위 속성 2개 추가\n지도에 추가 정수 포함\n")
        self.assertLessEqual(over["total_score"], 90)
        self.assertIn("옵션 칸 초과", " ".join(over["reasons"]))

    def test_flask_penalty_only_not_b_floor(self):
        txt = ("아이템 종류: 생명력 플라스크\n희귀도: 매직\n시험\n"
               "궁극 생명력 플라스크\n--------\n아이템 레벨: 82\n--------\n"
               "회복량 -80% 증가\n")
        res = self.grade(txt)
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res["indeterminate"])


class Audit11ImplicitCleanupTests(GraderTestBase):
    """감사 11차: 표본 180건 재대조 — 베이스 고정 속성 미해석 정리.

    미해석 53줄 중 20줄이 룰셋 top_bases 에 있는 베이스 고정 속성
    (헤비 허리띠 기절 한계치 24% 등)과 시야 반경 하이브리드 조각이었다.
    표시 전용으로 분리해 미해석·판정 불가로 남기지 않되, 명시 옵션
    수치대(정신력 +30 이상, 플라스크 충전 0.30 이상)는 삼키지 않는다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def item(self, item_class, name, mods, base="알 수 없는 베이스"):
        return self.build_item(item_class, "Rare", base, 82, mods,
                               requires="Level 76", name=name)

    def test_belt_stun_threshold_percent_is_implicit(self):
        # 표본 망각 채찍(5신성): 기절 한계치 24%는 헤비 허리띠 고정
        # 속성(20—30%)이다. 명시 기절 한계치는 flat이라 %는 고정뿐.
        res = G.grade_item(
            self.item("Belts", "망각 채찍",
                      ["호신부 슬롯 2개 보유", "기절 한계치 24% 증가",
                       "방어도 +348", "플라스크로 얻는 생명력 회복 속도 35% 증가",
                       "화염 저항 +41%", "번개 저항 +39%",
                       "1초마다 생명력 19.8 재생"],
                      base="헤비 허리띠"),
            self.rules,
        )
        self.assertIn("기절 한계치 24% 증가", res["implicit_lines"])
        self.assertEqual(res["unmatched_mods"], [])

    def test_bow_and_quiver_base_implicits(self):
        res = G.grade_item(
            self.item("Bows", "시험 활",
                      ["활 비 스킬이 발사하는 투사체 개수 50% 증가",
                       "투사체 공격 시 29% 확률로 연쇄",
                       "대상이 동시에 영향을 받을 수 있는 플레이어의 중독 효과 개수 +1",
                       "물리 피해 45% 증가"],
                      base="절멸자 활"),
            self.rules,
        )
        self.assertEqual(res["unmatched_mods"], [])
        self.assertEqual(len(res["implicit_lines"]), 3)
        res2 = G.grade_item(
            self.item("Quivers", "시험 화살통",
                      ["공격 명중 시 15%의 확률로 힘줄 절단",
                       "플레이어가 유발하는 중독의 강도 20% 증가",
                       "활 스킬로 주는 피해 30% 증가"],
                      base="톱니 화살통"),
            self.rules,
        )
        self.assertEqual(res2["unmatched_mods"], [])
        self.assertEqual(len(res2["implicit_lines"]), 2)

    def test_light_radius_is_display_only_not_unmatched(self):
        # 시야 반경은 하이브리드 둘째 줄 — 고정 속성이 아니므로
        # display_lines 로 분리하고 미해석/B 하한 사유가 되지 않는다.
        res = G.grade_item(
            self.item("Bows", "시험 활",
                      ["시야 반경 15% 증가", "물리 피해 45% 증가"],
                      base="광신도 활"),
            self.rules,
        )
        self.assertEqual(res["display_lines"], ["시야 반경 15% 증가"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertIn("표시 전용: 시야 반경 15% 증가", G.format_result(res))

    def test_low_spirit_implicit_but_explicit_spirit_still_matched(self):
        # 태양의 목걸이 고정 정신력 +(10—15). 명시 최소 +30은 그대로 매칭.
        res = G.grade_item(
            self.item("Amulets", "시험 목걸이",
                      ["정신력 +14", "정신력 +44", "생명력 최대치 +100"],
                      base="태양의 목걸이"),
            self.rules,
        )
        self.assertEqual(res["implicit_lines"], ["정신력 +14"])
        self.assertEqual(res["unmatched_mods"], [])
        self.assertIn("BaseSpirit", [m["family"] for m in res["matches"]])

    def test_flask_charge_below_explicit_minimum_is_implicit(self):
        # 정교한 허리띠 고정 (0.25—0.33) 중 명시 최소 0.30 미만만 분리.
        res = G.grade_item(
            self.item("Belts", "침략 고삐",
                      ["플라스크가 1초마다 충전 0.27 획득", "생명력 최대치 +107"],
                      base="정교한 허리띠"),
            self.rules,
        )
        self.assertEqual(res["implicit_lines"],
                         ["플라스크가 1초마다 충전 0.27 획득"])
        res2 = G.grade_item(
            self.item("Belts", "시험 허리띠",
                      ["플라스크가 1초마다 충전 0.6 획득", "생명력 최대치 +107"],
                      base="정교한 허리띠"),
            self.rules,
        )
        self.assertEqual(res2["implicit_lines"], [])
        self.assertIn("FlaskChargeGeneration",
                      [m["family"] for m in res2["matches"]])

    def test_body_armour_life_regen_percent_is_implicit(self):
        res = G.grade_item(
            self.item("Body Armours", "시험 갑옷",
                      ["1초마다 생명력의 1.52% 재생", "생명력 최대치 +150",
                       "화염 저항 +40%"],
                      base="화려한 판금 갑옷"),
            self.rules,
        )
        self.assertEqual(res["implicit_lines"], ["1초마다 생명력의 1.52% 재생"])
        self.assertEqual(res["unmatched_mods"], [])


class Audit12SupportNearMissTests(GraderTestBase):
    """감사 12차: 서포트 단독 B 돌파 금지의 절벽 거짓 음성 완화.

    표본 180건 대조에서 코어 29.5+총점 36 장갑이 C(버림)였다. 코어가
    B컷 5점 이내이고 총점이 B컷+5 이상이면 B 후보로 남기되, 총점이
    경계에 붙은 경우(코어 29+총점 32 장화)는 기존대로 C다. 최저가
    구간 후보 비율은 6/46(13%)으로 불변임을 표본으로 확인했다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def item(self, item_class, name, mods):
        return self.build_item(item_class, "Rare", "알 수 없는 베이스", 82,
                               mods, requires="Level 76", name=name)

    def test_near_miss_core_total_well_above_b_cut_stays_b(self):
        # 표본 침울한 발(10엑잘 장갑): 생명력 T1(슬롯 가중치로 24점)+
        # 냉기 저항+번개 플랫 코어 29.5, 마나 흡수 서포트 포함 총점 36.
        res = G.grade_item(
            self.item("Gloves", "침울한 발",
                      ["공격 시 번개 피해 1~16 추가", "생명력 최대치 +143",
                       "냉기 저항 +23%",
                       "물리 공격 피해의 7.75%를 마나로 흡수"]),
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        # 감사 16차: 코어 29.5는 표시 반올림(30)과 같은 기준으로 B컷에
        # 닿으므로 근접 예외 없이도 B다.
        self.assertFalse(res["score"]["support_near_miss_b"])
        self.assertNotIn("support_no_breakthrough_b",
                         [c["code"] for c in res["score"]["caps"]])

    def test_total_just_above_b_cut_still_c(self):
        # 표본 마음의 몰이 막대(10엑잘 장화): 코어 29로 근접하지만
        # 총점 32(B컷+5 미만)라 서포트 거품으로 보고 기존대로 C다.
        res = G.grade_item(
            self.item("Boots", "마음의 몰이 막대",
                      ["이동 속도 30% 증가", "생명력 최대치 +72",
                       "마나 최대치 +57", "번개 저항 +20%",
                       "기절 한계치 +131",
                       "플레이어에게 적용되는 감전 지속시간 59% 감소"]),
            self.rules,
        )
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res["score"]["support_near_miss_b"])
        self.assertIn("support_no_breakthrough_b",
                      [c["code"] for c in res["score"]["caps"]])


class Audit13UnidentifiedTests(GraderTestBase):
    """감사 13차: 미식별·옵션 줄 없음 거짓 음성.

    미식별 아이템은 명시 옵션이 클립보드에 없어 그대로 채점하면
    0점 C(버림)가 됐다(활·주얼 등 전 부위). 옵션 가치는 없음이
    아니라 아직 모름이므로 판정 불가로 분리해 B 하한을 적용한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_unidentified_rare_bow_not_c(self):
        text = (
            "아이템 종류: 활\n희귀도: 희귀\n광신도 활\n--------\n"
            "아이템 레벨: 82\n--------\n미식별"
        )
        item = G.parse_item_text(text)
        self.assertTrue(item["unidentified"])
        self.assertEqual(item["mod_lines"], [])
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["indeterminate"])
        self.assertEqual(res["indeterminate_reasons"], ["미식별"])
        self.assertIsNone(res["total_score"])
        self.assertTrue(any("식별 후" in a for a in res["actions"]))
        self.assertNotIn("버림/상점행", res["actions"][0])
        self.assertIn("미식별", G.format_result(res))

    def test_unidentified_tier_parsed_and_not_a_mod_line(self):
        # `미식별 (등급 5)`의 숫자가 옵션 줄로 새면 미해석으로 묻힌다.
        for line, tier in (("미식별 (등급 5)", 5), ("Unidentified (Tier 4)", 4)):
            text = (
                "아이템 종류: 활\n희귀도: 희귀\n광신도 활\n--------\n"
                "아이템 레벨: 82\n--------\n" + line
            )
            item = G.parse_item_text(text)
            self.assertTrue(item["unidentified"], line)
            self.assertEqual(item["unidentified_tier"], tier, line)
            self.assertEqual(item["mod_lines"], [], line)
            res = G.grade_item(text, self.rules)
            self.assertEqual(res["grade"], "B", line)
            self.assertEqual(res["item"]["unidentified_tier"], tier, line)
            self.assertTrue(
                any("미식별 등급 %d" % tier in r for r in res["reasons"]), line
            )

    def test_unidentified_magic_and_dedicated_jewel_not_c(self):
        # 전용 판정(주얼) 경로로 새서 C가 되지 않아야 한다.
        for text in (
            "Item Class: Bows\nRarity: Magic\nFanatic Bow\n--------\n"
            "Item Level: 82\n--------\nUnidentified",
            "아이템 종류: 주얼\n희귀도: 희귀\n루비 주얼\n--------\n"
            "아이템 레벨: 82\n--------\n미식별",
        ):
            res = G.grade_item(text, self.rules)
            self.assertEqual(res["grade"], "B", text)
            self.assertTrue(res["indeterminate"], text)

    def test_rare_without_mod_lines_not_c(self):
        # 미식별 표기가 없어도 매직/희귀에 옵션 줄이 없으면 복사 누락
        # 가능성이 있어 0점 C로 버리지 않는다.
        text = (
            "아이템 종류: 활\n희귀도: 희귀\n시험 활\n광신도 활\n--------\n"
            "아이템 레벨: 82"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["indeterminate_reasons"], ["옵션 줄 없음"])
        self.assertTrue(any("다시 복사" in a for a in res["actions"]))

    def test_identified_rare_still_graded_normally(self):
        # 옵션 줄이 있는 식별 완료 아이템은 기존 채점을 그대로 탄다.
        text = self.build_item(
            "Bows", "Rare", "Fanatic Bow", 82, ["민첩 +5"]
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res.get("indeterminate"))

    def test_unidentified_unique_keeps_unique_path(self):
        text = (
            "아이템 종류: 주얼\n희귀도: 고유\n루비 주얼\n--------\n"
            "아이템 레벨: 82\n--------\n미식별"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "고유")


class Audit14EnchantFloorTests(GraderTestBase):
    """감사 14차: 인챈트 가치는 점수에 안 들어가므로 명시 옵션이 약해도
    C(버림)로 내리지 않는다. 타락 인챈트가 대표 사례라 blocked여도 하한."""

    AMULET = (
        "아이템 종류: 목걸이\n희귀도: 희귀\n시험 목걸이\n태양의 목걸이\n"
        "--------\n아이템 레벨: 82\n--------\n"
        "모든 스킬 젬 레벨 +1 (인챈트)\n--------\n민첩 +5"
    )

    def test_skill_level_enchant_not_discarded_as_c(self):
        res = G.grade_item(self.AMULET, self.rules)
        self.assertEqual(res["total_score"], 0)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["enchant_floor"], ["모든 스킬 젬 레벨 +1 (인챈트)"])
        self.assertEqual(res["score"]["enchant_floor"], res["enchant_floor"])
        self.assertIn("인챈트 하한", res["verdict_reason"])
        self.assertIn("인챈트 하한 적용", G.format_result(res))

    def test_corrupted_enchant_floor_keeps_sale_only_action(self):
        # 타락 인챈트: 등급 하한은 적용하되 제작 추천은 하지 않는다.
        res = G.grade_item(self.AMULET + "\n--------\n타락함", self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["blocked"])
        self.assertTrue(any("판매/경매장 가치만 확인" in a for a in res["actions"]))

    def test_big_resistance_enchant_not_discarded_as_c(self):
        text = (
            "아이템 종류: 장화\n희귀도: 희귀\n시험 장화\n모래맹세 샌들\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "냉기 저항 +69% (enchant)\n--------\n민첩 +5"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["enchant_floor"], ["냉기 저항 +69% (enchant)"])

    def test_small_resistance_enchant_no_floor(self):
        # 총합 20% 미만 저항 전용 인챈트는 후보 폭증 방지 위해 기존대로 C.
        text = (
            "아이템 종류: 장화\n희귀도: 희귀\n시험 장화\n모래맹세 샌들\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "냉기 저항 +10% (enchant)\n--------\n민첩 +5"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["enchant_floor"])

    def test_display_only_enchant_no_floor(self):
        # 최대 퀄리티·투사체 사거리 감소는 표시 전용 정책 유지.
        text = (
            "아이템 종류: 활\n희귀도: 희귀\n시험 활\n광신도 활\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "최대 퀄리티 +20%\n투사체 사거리 50% 감소\n--------\n민첩 +5"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["enchant_floor"])

    def test_magic_and_normal_enchant_floor(self):
        magic = (
            "아이템 종류: 목걸이\n희귀도: 매직\n태양의 목걸이\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "모든 스킬 젬 레벨 +1 (인챈트)\n--------\n민첩 +5"
        )
        self.assertEqual(G.grade_item(magic, self.rules)["grade"], "B")
        normal = (
            "아이템 종류: 목걸이\n희귀도: 일반\n조잡한 목걸이\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "모든 스킬 젬 레벨 +1 (인챈트)"
        )
        res = G.grade_item(normal, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["enchant_floor"])


class Audit15RuneSocketFloorTests(GraderTestBase):
    """감사 15차: 영혼 핵(결속) 룬·2홈 이상은 점수에 안 들어가는 분리 불가
    가치라 명시 옵션이 약해도 C(버림)로 내리지 않는다. 일반 룬·1홈은 제외."""

    GLOVES = (
        "아이템 종류: 장갑\n희귀도: 희귀\n시험 장갑\n으스스한 장갑\n"
        "--------\n홈: S\n--------\n아이템 레벨: 82\n--------\n"
        "%s--------\n발견하는 아이템 희귀도 5%% 증가\n명중 시 생명력 2 획득"
    )
    ARMOUR = (
        "아이템 종류: 갑옷\n희귀도: 희귀\n시험 갑옷\n화려한 판금 갑옷\n"
        "--------\n홈: %s\n--------\n아이템 레벨: 82\n--------\n정확도 +50"
    )

    def test_soul_core_rune_not_discarded_as_c(self):
        text = self.GLOVES % (
            "지정사수 속성 부여 가능 (rune)\n"
            "결속됨: 투사체 피해 20% 증가 (rune)\n"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["total_score"], 0)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(
            res["rune_floor"],
            ["지정사수 속성 부여 가능 (rune)", "결속됨: 투사체 피해 20% 증가 (rune)"],
        )
        self.assertEqual(res["score"]["rune_floor"], res["rune_floor"])
        self.assertIn("룬 하한", res["verdict_reason"])
        self.assertIn("룬 하한 적용", G.format_result(res))

    def test_bonded_english_rune_floor(self):
        text = self.GLOVES % "Bonded: 20% increased Projectile Damage (rune)\n"
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["rune_floor"])

    def test_ordinary_rune_no_floor(self):
        # 일반 룬(저항 등)은 싸고 흔해 후보 폭증 방지 위해 기존대로 C.
        text = self.GLOVES % "냉기 저항 +18% (rune)\n"
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["rune_floor"])

    def test_two_sockets_not_discarded_as_c(self):
        res = G.grade_item(self.ARMOUR % "S S", self.rules)
        self.assertEqual(res["total_score"], 0)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["socket_floor"], 2)
        self.assertEqual(res["score"]["socket_floor"], 2)
        self.assertIn("홈 하한", res["verdict_reason"])
        self.assertIn("홈 하한 적용", G.format_result(res))

    def test_one_socket_no_floor(self):
        res = G.grade_item(self.ARMOUR % "S", self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["socket_floor"])

    def test_corrupted_two_sockets_floor_keeps_sale_only_action(self):
        # 타락으로 홈이 늘어난 경우: 등급 하한은 적용하되 제작 추천은 하지 않는다.
        res = G.grade_item((self.ARMOUR % "S S") + "\n--------\n타락함", self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["blocked"])
        self.assertTrue(any("판매/경매장 가치만 확인" in a for a in res["actions"]))

    def test_normal_low_base_two_sockets_floor(self):
        text = (
            "아이템 종류: 갑옷\n희귀도: 일반\n낡은 갑옷\n"
            "--------\n홈: S S\n--------\n아이템 레벨: 82"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["socket_floor"], 2)


class Audit16BlockedIndeterminateFloorTests(GraderTestBase):
    """감사 16차: blocked(타락·축성·복제)는 제작만 막을 뿐 판매 가치는
    남는다. 전용 판정(주얼·플라스크)에서는 판정 불가 B 하한에 blocked
    제외가 걸려 있어, 미해석 옵션이 있어도 C(버림)가 됐다."""

    JEWEL = (
        "아이템 종류: 주얼\n희귀도: 희귀\n시험 주얼\n루비 주얼\n"
        "--------\n아이템 레벨: 82\n--------\n"
        "민첩 +5\n새로운 핵심 옵션 피해 50%% 증가\n--------\n%s"
    )
    FLASK = (
        "아이템 종류: 생명력 플라스크\n희귀도: 매직\n%s\n"
        "--------\n아이템 레벨: 82\n--------\n"
        "새로운 핵심 옵션 피해 50%% 증가\n--------\n타락함"
    )

    def test_blocked_jewel_unknown_mod_not_c(self):
        for state in ("타락함", "축성됨", "복제됨"):
            res = G.grade_item(self.JEWEL % state, self.rules)
            self.assertEqual(res["grade"], "B", state)
            self.assertTrue(res["blocked"], state)
            self.assertTrue(res["indeterminate"], state)
            self.assertIn("판정 불가", res["verdict_reason"], state)
            self.assertTrue(
                any("판매/경매장 가치만 확인" in a for a in res["actions"]), state
            )

    def test_corrupted_flask_unknown_mod_not_c(self):
        res = G.grade_item(self.FLASK % "궁극의 생명력 플라스크", self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["blocked"])
        self.assertIn("판정 불가", res["verdict_reason"])
        self.assertTrue(any("판매/경매장 가치만 확인" in a for a in res["actions"]))

    def test_low_base_flask_gate_still_caps_c(self):
        # 낮은 베이스 게이트(base_cap C)는 의도된 상한이라 하한이 덮지 않는다.
        res = G.grade_item(self.FLASK % "거인 생명력 플라스크", self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertEqual(res["score"]["base_cap"], "C")

    def test_blocked_main_unknown_mod_not_c(self):
        text = (
            "아이템 종류: 목걸이\n희귀도: 희귀\n시험 목걸이\n태양의 목걸이\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "민첩 +5\n징표 스킬 제한 +1\n--------\n타락함"
        )
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["blocked"])


class Audit17SpecialSourceUnknownTests(SlotAffixGateBase):
    """감사 17차: 모독·에센스 등 특수 출처 옵션은 슬롯 일반 패밀리 표에
    없어 미해석으로 떨어진다. 가이드 유효 개념이면 점수를 못 매겨도
    C(버림)로 묻지 않고 B 하한으로 남긴다. 퀄리티 20 초과도 같은 취급."""

    def test_special_source_concepts_not_discarded_as_c(self):
        cases = [
            ("Gloves", "가죽 장갑", ["소환수 피해 25% 증가", "힘 +5"]),
            ("Amulets", "태양의 목걸이", ["원소 저항 관통 15%", "힘 +5"]),
            ("Rings", "루비 반지", ["공격 피해의 6%를 생명력으로 흡수", "힘 +5"]),
            ("Rings", "루비 반지",
             ["받는 피해의 12%를 4초에 걸쳐 생명력으로 회복", "힘 +5"]),
            ("Belts", "생가죽 허리띠", ["재사용 대기시간 회복 속도 20% 증가", "힘 +5"]),
            ("Tower Shields", "거대 방패", ["모든 최대 저항 +2%", "힘 +5"]),
            ("Amulets", "태양의 목걸이", ["효과 범위 25% 증가", "힘 +5"]),
        ]
        for item_class, base, mods in cases:
            res = self.grade(item_class, base, mods)
            self.assertEqual(res["grade"], "B", mods)
            self.assertTrue(res["indeterminate"], mods)
            self.assertIn("미등록·미해석 옵션", res["indeterminate_reasons"], mods)

    def test_minion_life_wording_alias_matched(self):
        # 룰셋 `소환수 최대 생명력` ↔ 인게임 `소환수의 최대 생명력`
        res = self.grade("Sceptres", "신성한 셉터", [
            "정신력 42% 증가", "소환수의 최대 생명력 45% 증가",
        ])
        self.assertIn("MinionLife", self.matched_families(res))
        self.assertEqual(res["unmatched_mods"], [])

    def test_beneficial_reduction_is_not_penalty(self):
        res = self.grade(
            "Body Armours", "판금 갑옷", ["받는 피해 10% 감소", "힘 +5"],
            requires="Level 76, 163 Str",
        )
        self.assertEqual(res["grade"], "B")
        self.assertIn("받는 피해 10% 감소", res["unmatched_mods"])
        # 받는 피해 증가는 키워드가 있어도 페널티라 하한이 없다.
        bad = self.grade(
            "Body Armours", "판금 갑옷", ["받는 피해 10% 증가", "힘 +5"],
            requires="Level 76, 163 Str",
        )
        self.assertEqual(bad["grade"], "C")

    def test_quality_above_20_floor_and_20_no_floor(self):
        def with_quality(q):
            text = self.make_item("Bows", "광신도 활", ["정확도 +10", "힘 +5"])
            return text.replace(
                "Item Level: 82", "퀄리티: +%d%% (증폭됨)\n--------\nItem Level: 82" % q
            )
        res = G.grade_item(with_quality(30), self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["quality_floor"], 30.0)
        self.assertEqual(res["score"]["quality_floor"], 30.0)
        self.assertIn("퀄리티 하한", res["verdict_reason"])
        res20 = G.grade_item(with_quality(20), self.rules)
        self.assertEqual(res20["grade"], "C")
        self.assertIsNone(res20["quality_floor"])

    def test_catalyst_quality_parsed(self):
        text = self.make_item("Rings", "루비 반지", ["생명력 최대치 +40", "힘 +5"])
        text = text.replace(
            "Item Level: 82",
            "퀄리티 (생명력 속성): +20% (증폭됨)\n--------\nItem Level: 82",
        )
        self.assertEqual(G.parse_item_text(text)["quality"], 20.0)
        en = text.replace("퀄리티 (생명력 속성): +20% (증폭됨)",
                          "Quality (Life Modifiers): +20% (augmented)")
        self.assertEqual(G.parse_item_text(en)["quality"], 20.0)

    def test_desecrated_and_crafted_headers(self):
        res = self.grade("Rings", "루비 반지", [
            '{ 모독된 접두어 속성 부여 "심연" (등급: 5) — 생명력 }',
            "생명력 최대치 +40",
            '{ 접미어 속성 부여 "힘" (등급: 8) — 힘 }',
            "힘 +5",
        ])
        flags = {m["family"]: m.get("desecrated") for m in res["matches"]}
        self.assertEqual(flags.get("IncreasedLife"), True)
        self.assertEqual(flags.get("Strength"), False)
        en = self.grade("Rings", "Ruby Ring", [
            '{ Crafted Prefix Modifier "Artisan" (Tier: 5) — Life }',
            "+40 to maximum Life",
            '{ Suffix Modifier "Strength" (Tier: 8) — Strength }',
            "+5 to Strength",
        ])
        flags_en = {m["family"]: m.get("crafted") for m in en["matches"]}
        self.assertEqual(flags_en.get("IncreasedLife"), True)
        self.assertEqual(flags_en.get("Strength"), False)
        self.assertEqual(G.line_annotation_kind("소환수 피해 25% 증가 (모독됨)"),
                         "desecrated")
        self.assertEqual(G.line_annotation_kind("생명력 최대치 +40 (제작됨)"),
                         "crafted")


class Audit18DedicatedSeparableFloorTests(GraderTestBase):
    """감사 18차: 인챈트·퀄리티 20 초과 등 분리 불가 가치 하한이
    일반 장비 경로에만 걸려, 전용 판정(주얼·플라스크·경로석)은
    같은 가치가 있어도 C(버림)가 되던 것을 통일한다."""

    def test_jewel_quality_over_20_floor(self):
        res = G.grade_item(
            "아이템 종류: 주얼\n희귀도: 희귀\n고통의 눈\n루비\n--------\n"
            "퀄리티: +25%\n아이템 레벨: 82\n--------\n화염 피해 8% 증가\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["quality_floor"], 25.0)
        self.assertEqual(res["score"]["quality_floor"], 25.0)
        self.assertIn("퀄리티 하한", res["verdict_reason"])

    def test_jewel_enchant_floor_keeps_blocked_action(self):
        res = G.grade_item(
            "아이템 종류: 주얼\n희귀도: 희귀\n고통의 눈\n루비\n--------\n"
            "아이템 레벨: 82\n--------\n공격 피해 12% 증가 (인챈트)\n--------\n"
            "화염 피해 8% 증가\n--------\n타락함\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["enchant_floor"], ["공격 피해 12% 증가 (인챈트)"])
        self.assertIn("판매/경매장 가치만 확인", " ".join(res["actions"]))

    def test_flask_quality_over_20_and_enchant_floors(self):
        quality = G.grade_item(
            "아이템 종류: 생명력 플라스크\n희귀도: 매직\n궁극의 생명력 플라스크\n"
            "--------\n퀄리티: +30%\n사용 시 충전 10/75 소모\n--------\n"
            "아이템 레벨: 83\n--------\n회복량 40% 증가\n",
            self.rules,
        )
        self.assertEqual(quality["grade"], "B")
        self.assertEqual(quality["quality_floor"], 30.0)
        enchant = G.grade_item(
            "아이템 종류: 생명력 플라스크\n희귀도: 매직\n궁극의 생명력 플라스크\n"
            "--------\n사용 시 충전 10/75 소모\n--------\n아이템 레벨: 83\n"
            "--------\n회복량 78% 증가 (인챈트)\n--------\n회복량 40% 증가\n"
            "--------\n타락함\n",
            self.rules,
        )
        self.assertEqual(enchant["grade"], "B")
        self.assertEqual(enchant["enchant_floor"], ["회복량 78% 증가 (인챈트)"])
        self.assertIn("판매/경매장 가치만 확인", " ".join(enchant["actions"]))

    def test_flask_quality_20_no_floor(self):
        # 퀄리티 20 이하는 흔해서 기존 정책대로 하한 대상이 아니다.
        res = G.grade_item(
            "아이템 종류: 생명력 플라스크\n희귀도: 매직\n궁극의 생명력 플라스크\n"
            "--------\n퀄리티: +20%\n사용 시 충전 10/75 소모\n--------\n"
            "아이템 레벨: 83\n--------\n회복량 40% 증가\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["quality_floor"])

    def test_waystone_quality_floor_but_enchant_already_scored(self):
        quality = G.grade_item(
            "아이템 종류: 경로석\n희귀도: 희귀\n불타는 경로석\n--------\n"
            "경로석 등급: 15\n몬스터 레벨: 79\n부활 횟수: 1\n--------\n"
            "퀄리티: +30%\n아이템 레벨: 79\n--------\n몬스터의 정확도 40% 증가\n",
            self.rules,
        )
        self.assertEqual(quality["grade"], "B")
        self.assertEqual(quality["quality_floor"], 30.0)
        # 경로석 인챈트는 보상 점수에 이미 들어가므로 하한으로 이중 계산하지 않는다.
        enchant = G.grade_item(
            "아이템 종류: 경로석\n희귀도: 희귀\n불타는 경로석\n--------\n"
            "경로석 등급: 15\n몬스터 레벨: 79\n부활 횟수: 1\n--------\n"
            "아이템 레벨: 79\n--------\n"
            "이 지역에서 발견하는 아이템의 수량 12% 증폭 (인챈트)\n--------\n"
            "몬스터의 정확도 40% 증가\n--------\n타락함\n",
            self.rules,
        )
        # 감사 26차: 인챈트 섹션 뒤 명시 옵션(정확도 위험 -3)도 채점된다.
        self.assertEqual(enchant["total_score"], 17)
        # 감사 43차: 인챈트 하한은 없지만 15등급 베이스 하한으로 B.
        self.assertEqual(enchant["grade"], "B")
        self.assertIsNone(enchant["enchant_floor"])
        self.assertEqual(enchant["base_floor"], "15등급 경로석 베이스")


class Audit19AllocateEnchantCharmSlotTests(GraderTestBase):
    """감사 19차: 숫자 없는 할당(주입) 인챈트와 호신부 슬롯 3개 고정 속성.

    할당 인챈트는 노터블 이름만 적혀 숫자·가치 키워드 조건에 안 걸렸고,
    호신부 슬롯 3개는 명시 옵션 총점 15점 조건과 일반 등급 경로 부재로
    명시 옵션이 약하면 C(버림)가 됐다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    AMULET = (
        "아이템 종류: 목걸이\n희귀도: 희귀\n시험 목걸이\n태양의 목걸이\n"
        "--------\n아이템 레벨: 82\n--------\n%s\n--------\n민첩 +5"
    )
    BELT = (
        "아이템 종류: 허리띠\n희귀도: %s\n시험 허리띠\n생가죽 허리띠\n"
        "--------\n아이템 레벨: 82\n--------\n%s (고정)%s"
    )

    def test_allocate_enchant_without_digit_not_c(self):
        for line in (
            "거대한 반향 할당 (인챈트)",
            "주요 패시브 스킬 할당: 거대한 반향 (인챈트)",
            "Allocates Whispers of Doom (enchant)",
            "Instilled: Allocates Heavy Ammunition (enchant)",
        ):
            res = G.grade_item(self.AMULET % line, self.rules)
            self.assertEqual(res["grade"], "B", line)
            self.assertEqual(res["enchant_floor"], [line], line)
            self.assertIn("인챈트 하한", res["verdict_reason"], line)

    def test_allocate_enchant_dedicated_jewel_not_c(self):
        res = G.grade_item(
            "아이템 종류: 주얼\n희귀도: 희귀\n시험 주얼\n루비 주얼\n--------\n"
            "아이템 레벨: 82\n--------\n거대한 반향 할당 (인챈트)\n--------\n"
            "화염 피해 8% 증가\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["enchant_floor"])

    def test_max_charm_slots_rare_weak_explicits_not_c(self):
        res = G.grade_item(
            self.BELT % ("희귀", "호신부 슬롯 3개 보유", "\n--------\n민첩 +5"),
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["implicit_floor"], ["호신부 슬롯 3개 보유 (고정)"])
        self.assertIsNotNone(res["score"]["implicit_floor"])
        self.assertIn("고정 속성 하한", res["verdict_reason"])

    def test_max_charm_slots_normal_and_english_not_c(self):
        normal = G.grade_item(
            self.BELT % ("일반", "호신부 슬롯 3개 보유", ""), self.rules)
        self.assertEqual(normal["grade"], "B")
        self.assertIsNotNone(normal["implicit_floor"])
        english = G.grade_item(
            self.BELT % ("희귀", "Has 3 Charm Slots", "\n--------\n민첩 +5"),
            self.rules,
        )
        self.assertEqual(english["grade"], "B")
        self.assertIsNotNone(english["implicit_floor"])

    def test_two_charm_slots_no_floor(self):
        # 슬롯 1~2개는 흔해서 후보 폭증 방지 위해 기존대로 C다.
        for rarity, tail in (("희귀", "\n--------\n민첩 +5"), ("일반", "")):
            res = G.grade_item(
                self.BELT % (rarity, "호신부 슬롯 2개 보유", tail), self.rules)
            self.assertEqual(res["grade"], "C", rarity)
            self.assertIsNone(res["implicit_floor"], rarity)


class Audit20StrongImplicitTests(GraderTestBase):
    """감사 20차: 강한 고정 속성(추가 저주·스킬 레벨·최대 저항 등) B 하한.

    가격을 만드는 고정 개념이 하한 키워드에 없거나 명시 옵션 총점
    15점 조건에 걸려, 명시 옵션이 약하면 0점 C(버림)가 됐다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _item(self, item_class, base, implicit, rarity="희귀", tail="\n--------\n힘 +5"):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: %s\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s (고정)%s\n"
            % (item_class, rarity, base, implicit, tail),
            self.rules,
        )

    def test_strong_implicit_weak_explicits_not_c(self):
        for item_class, base, implicit in (
            ("목걸이", "호박 목걸이", "추가 저주 적용 가능"),
            ("목걸이", "호박 목걸이", "모든 스킬 레벨 +1"),
            ("투구", "명예의 왕관", "소환수 스킬 레벨 +2"),
            ("거대 방패", "타워 방패", "모든 최대 저항 +2%"),
            ("화살통", "테스트 화살통", "추가 화살 1개 발사"),
            ("갑옷", "명예의 예복", "스킬 슬롯 1개 추가"),
        ):
            with self.subTest(implicit=implicit):
                res = self._item(item_class, base, implicit)
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])
                self.assertIn("고정 속성 하한", res["verdict_reason"])

    def test_strong_implicit_normal_and_dedicated_not_c(self):
        normal = self._item(
            "목걸이", "호박 목걸이", "추가 저주 적용 가능",
            rarity="일반", tail="")
        self.assertEqual(normal["grade"], "B")
        self.assertIsNotNone(normal["implicit_floor"])
        jewel = G.grade_item(
            "아이템 종류: 주얼\n희귀도: 희귀\n시험 주얼\n루비\n--------\n"
            "아이템 레벨: 82\n--------\n모든 최대 저항 +1% (고정)\n--------\n"
            "화염 피해 8% 증가\n--------\n타락함\n",
            self.rules,
        )
        self.assertEqual(jewel["grade"], "B")
        self.assertIsNotNone(jewel["implicit_floor"])
        self.assertIn("고정 속성 하한", jewel["verdict_reason"])

    def test_weak_implicit_still_c_and_annotation_variants(self):
        # 흔한 베이스 고정 속성은 기존 15점 조건 유지(후보 폭증 방지).
        res = self._item("반지", "사파이어 반지", "화염 저항 +10%")
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["implicit_floor"])
        # 주석 표기 변형도 고정 속성으로 분리한다.
        self.assertEqual(
            G.line_annotation_kind("추가 저주 적용 가능 (고정 속성)"), "implicit")
        self.assertEqual(G.line_annotation_kind("힘 +5 (룬)"), "rune")
        self.assertEqual(G.line_annotation_kind("힘 +5 (분열)"), "fractured")


class Audit21WordingVariantTests(GraderTestBase):
    """감사 21차: 강한 개념의 표기 변형이 키워드·정규식에서 빠져 C가 됐다.

    `모든 스킬 젬 레벨 +1`은 "스킬 레벨" 부분일치가 아니고, `최대 화염
    저항 +3%`·`모든 원소 저항 최대치 +1%`·`저주 제한 +1`·`투사체 1개
    추가 발사`·숫자 없는 `동결 면역` 고정 속성과, 피해 전환·상태 이상
    확률·모든 저항 등 미해석 옵션은 명시 옵션이 약하면 0점 C(버림)였다.
    표본 180건 재채점에서는 등급 변화가 없어 후보 폭증이 아니다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, lines):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(lines)),
            self.rules,
        )

    def test_strong_implicit_wording_variants_not_c(self):
        for implicit in (
            "모든 스킬 젬 레벨 +1",
            "최대 화염 저항 +3%",
            "모든 원소 저항 최대치 +1%",
            "저주 제한 +1",
            "투사체 1개 추가 발사",
            "동결 면역",
        ):
            with self.subTest(implicit=implicit):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % implicit, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])

    def test_valuable_unmatched_wording_variants_not_c(self):
        for mod in (
            "모든 스킬 젬 레벨 +1",
            "물리 피해의 30%를 화염 피해로 전환",
            "명중 시 동결 확률 20%",
            "모든 저항 +15%",
            "최대 생명력 10% 증가",
            "동결 면역",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_numberless_immunity_enchant_not_c(self):
        res = self._grade(
            "장화", "고급 장화",
            ["동결 면역 (인챈트)", "--------", "힘 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["enchant_floor"])

    def test_common_base_implicit_still_c(self):
        # 흔한 베이스 고정 속성은 기존 15점 조건 유지(후보 폭증 방지).
        for implicit in ("모든 원소 저항 +12%", "정신력 +30", "공격 속도 8% 증가"):
            with self.subTest(implicit=implicit):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % implicit, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "C")
                self.assertIsNone(res["implicit_floor"])


class Audit22GuideConceptKeywordTests(GraderTestBase):
    """감사 22차: 가이드 유효 개념이 가치 키워드 표에 없어 미해석 C였다.

    토템·오라·덫/지뢰·쇠뇌·동료·격노·지속시간·강도·기절·재충전은
    그 슬롯 패밀리 표에 없는 출처로 붙으면 0점
    C(버림)였다. 유형별 받는 피해 감소(`받는 원소 피해 10% 감소`)와
    적 디버프(`적의 화염 저항 10% 감소`, `주변 적들이 받는 피해 10%
    증가`)는 감소/증가 페널티로 오인돼 미해석·인챈트·고정 속성 하한
    모두에서 빠졌다. 표본 180건 재채점 등급 분포(C98/B73/A9)는
    불변이다. `생명력 최대치 +N` 소량 롤은 미해석으로 흔해 키워드에서
    제외했다(표본 4건이 C→B로 바뀌는 것을 확인하고 뺐다).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, lines):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(lines)),
            self.rules,
        )

    def test_guide_concept_unmatched_not_c(self):
        for mod in (
            "토템 피해 40% 증가",
            "오라 효과 20% 증가",
            "버프 효과 20% 증가",
            "징표 효과 30% 증가",
            "쇠뇌 피해 40% 증가",
            "동료 피해 40% 증가",
            "덫 제한 +2",
            "지뢰 피해 40% 증가",
            "격노 최대치 +18",
            "효과 지속시간 30% 증가",
            "동결 지속시간 40% 증가",
            "플라스크 효과 20% 증가",
            "호신부 효과 20% 증가",
            "기절 한계치 +300",
            "막기 회복 40% 증가",
            "위축 강도 35% 증가",
            "감전 효과 30% 증가",
            "최대 마나 8% 증가",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_beneficial_reduction_unmatched_not_c(self):
        for mod in (
            "받는 원소 피해 10% 감소",
            "받는 카오스 피해 10% 감소",
            "받는 물리 피해 10% 감소",
            "받는 치명타 피해 30% 감소",
            "적의 화염 저항 10% 감소",
            "주변 적들이 받는 피해 10% 증가",
            "생명력 비용 20% 감소",
            "마나 예약 20% 감소",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_beneficial_reduction_enchant_and_implicit_not_c(self):
        for mod in (
            "받는 원소 피해 10% 감소",
            "적의 화염 저항 10% 감소",
            "주변 적들이 받는 피해 10% 증가",
        ):
            with self.subTest(mod=mod, kind="enchant"):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (인챈트)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["enchant_floor"])
            with self.subTest(mod=mod, kind="implicit"):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])

    def test_real_penalty_still_c(self):
        # 진짜 페널티와 소량 롤은 기존대로 하한 대상이 아니다(후보 폭증 방지).
        for mod in (
            "이동 속도 10% 감소",
            "받는 피해 10% 증가",
            "명중 시 생명력 2 획득",
            "생명력 최대치 +9",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "C")
        res = self._grade(
            "목걸이", "호박 목걸이",
            ["이동 속도 10% 감소 (인챈트)", "--------", "힘 +5"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["enchant_floor"])
class OverlayDisplayConsistencyTests(GraderTestBase):
    """감사 13차: 오버레이 표시(등급·핵심옵션·배지)가 판정 결과와 어긋나지 않게."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_general_floor_refreshes_key_summary(self):
        # C일 때 비워 둔 핵심 옵션이 인챈트 하한으로 B가 된 뒤에도 비어 있었다.
        res = G.grade_item(
            "아이템 종류: 목걸이\n희귀도: 희귀\n시험 목걸이\n태양의 목걸이\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "모든 스킬 젬 레벨 +1 (인챈트)\n--------\n화염 저항 +30%",
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["key_summary"], "화염저항 +30%")
        self.assertEqual(res["score"]["key_summary"], res["key_summary"])
        self.assertIn("화염저항 +30%", res["verdict_reason"])
        self.assertIn("핵심: 화염저항 +30%", G.format_result(res))

    def test_dedicated_floor_refreshes_key_summary(self):
        res = G.grade_item(
            "아이템 종류: 주얼\n희귀도: 희귀\n시험 주얼\n루비\n--------\n"
            "아이템 레벨: 82\n--------\n퀄리티: +25%\n--------\n"
            "투사체 피해 8% 증가",
            self.rules,
        )
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["key_summary"], "투사체 피해 8% 증가")
        self.assertEqual(res["score"]["key_summary"], res["key_summary"])
        self.assertNotIn("핵심 없음", res["verdict_reason"])

    def test_unique_state_badges_shown(self):
        res = G.grade_item(
            "아이템 종류: 활\n희귀도: 고유\n시험 활\n광신도 활\n--------\n"
            "아이템 레벨: 82\n--------\n물리 피해 10% 증가\n--------\n타락함",
            self.rules,
        )
        self.assertEqual(res["craft_badges"], ["타락(제작 불가)"])
        self.assertIn("타락(제작 불가)", res["grade_label"])
        self.assertIn("타락(제작 불가)", G.format_result(res))

    def test_overlay_score_text_accounts_extras_and_legacy(self):
        flask = G.grade_item(
            "아이템 종류: 생명력 플라스크\n희귀도: 매직\n궁극의 생명력 플라스크\n"
            "--------\n아이템 레벨: 82\n--------\n퀄리티: +20%\n--------\n"
            "생명력 회복 속도 10% 증가",
            self.rules,
        )
        self.assertIn("퀄리티 보정 +10", G._overlay_score_text(flask))
        self.assertIn("퀄리티 보정 +10", G.format_result(flask))
        waystone = G.grade_item(
            "아이템 종류: 경로석\n희귀도: 희귀\n시험 경로석\n16등급 경로석\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "몬스터 무리 규모 20% 증가\n몬스터 생명력 30% 증가",
            self.rules,
        )
        self.assertIn("위험 감점 6", G._overlay_score_text(waystone))
        self.assertIn("위험 감점 6", G.format_result(waystone))
        legacy = {"score": {
            "applied": False, "total": 21, "core": 21, "support_credit": 0,
            "contributions": [
                {"family": "IncreasedLife", "tier": 3, "credited": 5},
                {"family": "FireResistance", "tier": 1, "credited": 16},
            ],
        }}
        text = G._overlay_score_text(legacy)
        self.assertIn("참고 21점", text)
        self.assertIn("점수제 미적용", text)
        # 기여점수는 입력 순서가 아니라 큰 순서로 보여준다.
        self.assertLess(text.index("화염 저항"), text.index("생명력"))

    def test_overlay_reasons_prioritize_grade_changing_reasons(self):
        res = {"reasons": [
            "일반 이유 %d" % i for i in range(5)
        ] + ["인챈트 하한 적용: 모든 스킬 젬 레벨 +1", "인챈트 하한 적용: 모든 스킬 젬 레벨 +1"]}
        lines = G._overlay_reason_lines(res)
        self.assertEqual(len(lines), 5)
        self.assertIn("인챈트 하한", lines[0])
        self.assertEqual(lines.count("인챈트 하한 적용: 모든 스킬 젬 레벨 +1"), 1)
        blocked = {"reasons": ["일반 이유 %d" % i for i in range(5)] + [
            "타락(제작 불가): 제작 화폐 적용 불가 — 판매/경매장 가치만 확인"]}
        self.assertIn("제작 불가", G._overlay_reason_lines(blocked)[0])

    def test_normal_and_early_paths_have_consistent_verdict_display(self):
        cases = [
            # 일반 장비는 점수제가 없어 총점 None으로 뜨면 안 된다.
            ("아이템 종류: 활\n희귀도: 일반\n광신도 활\n--------\n아이템 레벨: 82",
             "B등급 · 일반 베이스 · 핵심 없음"),
            ("아이템 종류: 활\n희귀도: 고유\n시험 활\n광신도 활\n--------\n아이템 레벨: 82",
             "고유 아이템 · 광신도 활"),
            ("아이템 종류: 화폐\n희귀도: 화폐\n제왕의 오브\n--------\n아이템 레벨: 1",
             "판정 대상 아님 · 희귀도 화폐"),
            ("hello", "판정 불가 · PoE2 아이템 텍스트가 아님"),
            ("아이템 종류: 주얼\n희귀도: 고유\n시험 주얼\n루비\n--------\n아이템 레벨: 82",
             "고유 주얼 · 루비"),
        ]
        for text, verdict in cases:
            with self.subTest(verdict=verdict):
                res = G.grade_item(text, self.rules)
                self.assertEqual(res["verdict_reason"], verdict)
                formatted = G.format_result(res)
                self.assertIn("판정 사유: " + verdict, formatted)
                self.assertNotIn("None", formatted)
                self.assertNotIn("False", formatted)
                self.assertNotIn("총점 None점", formatted)

    def test_normal_dedicated_score_metadata_hidden_from_display(self):
        for text in (
            "아이템 종류: 플라스크\n희귀도: 일반\n궁극 생명력 플라스크\n"
            "--------\n퀄리티: +20%\n아이템 레벨: 82",
            "아이템 종류: 경로석\n희귀도: 일반\n16등급 경로석\n"
            "--------\n아이템 레벨: 82",
        ):
            with self.subTest(text=text.splitlines()[2]):
                res = G.grade_item(text, self.rules)
                self.assertIs(res["score"]["display"], False)
                self.assertEqual(G._overlay_score_text(res), "")
                self.assertNotIn("점수:", G.format_result(res))
                self.assertNotIn("0점", res["verdict_reason"])
                self.assertNotIn("10점", res["verdict_reason"])

    def test_waystone_danger_contribution_shows_negative_points(self):
        res = G.grade_item(
            "아이템 종류: 경로석\n희귀도: 희귀\n시험 경로석\n16등급 경로석\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "몬스터 무리 규모 20% 증가\n몬스터 생명력 30% 증가",
            self.rules,
        )
        self.assertIn("중위험 T3 [위험] -6", G.format_result(res))
        self.assertNotIn("중위험 T3 [무효] +0", G.format_result(res))

    def test_c_rarity_key_option_matches_verdict(self):
        res = G.grade_item(
            "아이템 종류: 투구\n희귀도: 희귀\n시험 투구\n제국 대투구\n"
            "--------\n아이템 레벨: 82\n--------\n"
            "발견하는 아이템 희귀도 30% 증가",
            self.rules,
        )
        self.assertEqual(res["grade"], "C")
        self.assertEqual(res["key_summary"], "아이템 희귀도 +30%")
        self.assertIn(res["key_summary"], res["verdict_reason"])
        self.assertIn("핵심: " + res["key_summary"], G.format_result(res))


class FilterConsistencyTests(unittest.TestCase):
    """감사 12차: 필터가 판정기 전용 판정 클래스·기준과 어긋나지 않는지."""

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[2]
        cls.texts = {
            mode: (root / "filters" / ("poe2-all-classes-%s.filter" % mode)).read_text(encoding="ascii")
            for mode in ("endgame", "transition")
        }

    def test_trap_talisman_top_bases_included(self):
        for text in self.texts.values():
            self.assertIn('"Voltaic Trap"', text)
            self.assertIn('"Thunder Talisman"', text)

    def test_flask_charm_dedicated_grading_highlighted(self):
        for text in self.texts.values():
            self.assertIn('Class == "Life Flasks" "Mana Flasks" "Charms"', text)

    def test_waystone_tiers_match_grader_gates(self):
        for text in self.texts.values():
            self.assertIn("WaystoneTier >= 16", text)
            self.assertIn("WaystoneTier >= 13", text)

    def test_socketless_slot_one_socket_highlighted(self):
        # 감사 28차 판정기 홈 하한: 반지·목걸이·허리띠·화살통 1홈은 B 하한인데
        # 필터는 Sockets >= 2만 강조해 매직/일반 1홈이 흐려졌다.
        for text in self.texts.values():
            self.assertIn(
                'Class == "Rings" "Amulets" "Belts" "Quivers"\n\tSockets >= 1',
                text,
            )

    def test_unidentified_magic_rare_not_dimmed(self):
        # 미식별 매직/희귀는 판정기 B(보류) 하한 — 티어 3 미만이어도
        # 저베이스 폴백으로 흐려지면 안 된다.
        for text in self.texts.values():
            self.assertIn("Rarity Magic Rare\n\tIdentified False", text)

    def test_normal_magic_top_bases_at_grader_ilvl_cut(self):
        # 일반 상위 베이스는 ilvl이 핵심 T2 컷(클래스별 65~75) 이상이면
        # 판정기 B(제작 베이스)인데 필터는 ilvl 81+만 강조했다.
        root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(root / "tools"))
        try:
            import build_filter
        finally:
            sys.path.pop(0)
        cut_groups = build_filter.load_top_bases_by_cut()
        gear, acc = build_filter.load_top_bases()
        grouped = set()
        for names in cut_groups.values():
            grouped.update(names)
        self.assertEqual(grouped, set(gear) | set(acc))
        for text in self.texts.values():
            for cut, names in cut_groups.items():
                self.assertIn("ItemLevel >= %d" % cut, text)
                for name in names:
                    self.assertIn('"%s"' % name, text)

    def test_flask_craft_base_highlight_matches_grader(self):
        # 일반 플라스크 제작 베이스 B는 궁극 베이스 ilvl 81+만 — 하위 베이스
        # ilvl 81+와 일반 저레벨 호신부(성유물 블록 동승)를 강조하면 안 된다.
        for text in self.texts.values():
            self.assertIn('BaseType "Ultimate"', text)
            self.assertNotIn(
                'Class == "Life Flasks" "Mana Flasks" "Charms"\n\tItemLevel >= 81',
                text,
            )
            self.assertNotIn('Class == "Relics" "Charms"', text)

    def test_filter_files_match_generator_output(self):
        root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(root / "tools"))
        try:
            import build_filter
        finally:
            sys.path.pop(0)
        gear, acc = build_filter.load_top_bases()
        for mode, text in self.texts.items():
            self.assertEqual(text, build_filter.build_filter(mode, gear, acc))


class Audit23FamilyConceptKeywordTests(GraderTestBase):
    """한국어 매핑 재점검: 룰셋 패밀리에 실재하는 개념이 키워드 표에 없어 미해석 C였다.

    노출 효과·동결 축적·여진·추가 균열·음영/징표 제한·추가 장전·
    형태 변환·어둠 최대치·함성·유탄·파괴되는 방어구·튕겨내기·부패·
    영광·재장전은 그 패밀리가 없는 슬롯에 특수 출처로 붙으면 0점
    C(버림)였다. 표기는 rules-scoring.json 패밀리 kr 원문 기준이다.
    정상 슬롯에서는 이미 매칭되므로 표본 180건 재채점 등급 분포
    (C98/B73/A9)는 불변이다. `화염 피해`·`회피` 같은 넓은 키워드는
    소량 롤 미해석이 C→B로 뒤집혀 후보가 폭증하므로 넣지 않았다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, lines):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(lines)),
            self.rules,
        )

    def test_family_concept_unmatched_not_c(self):
        for mod in (
            "노출 효과 50% 증가",
            "동결 축적 75% 증가",
            "직접 사용하는 강타 스킬이 25%의 초과 확률로 여진 유발",
            "균열을 생성하는 스킬이 50%의 확률로 균열 1개 추가 생성",
            "음영 제한 +1",
            "징표 제한 +1",
            "볼트 2개 추가 장전",
            "형태 변환 형상으로 받는 보너스 25% 증가",
            "어둠 최대치 +8",
            "함성이 공격 1회 추가로 강화",
            "유탄 스킬의 재사용 횟수 +2회",
            "파괴되는 방어구 90% 증가",
            "유발하는 부패 50% 증가",
            "적 처치 시 영광 2 생성",
            "재장전 속도 30% 증가",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_limit_concept_implicit_not_c(self):
        # 제한·횟수형은 저주 제한·스킬 슬롯과 같은 부류라 고정 속성
        # 으로 붙어도 명시 옵션 총점과 무관하게 B 하한이다.
        for mod in (
            "음영 제한 +1",
            "징표 제한 +1",
            "볼트 2개 추가 장전",
            "유탄 스킬의 재사용 횟수 +2회",
        ):
            with self.subTest(mod=mod):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])

    def test_broad_small_roll_still_c(self):
        # 넓은 키워드를 넣지 않은 소량 롤은 기존대로 C다(후보 폭증 방지).
        for mod in (
            "공격 시 화염 피해 3~5 추가",
            "회피 7% 증가",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "C")


class Audit24WordingAndBeneficialReductionTests(GraderTestBase):
    """감사 24차: 표기 어긋남·이로운 감소 변형이 하한에서 빠져 C였다.

    최대 저항 패밀리 원문 `화염 저항 최대치 +3%`는 "최대 저항"
    부분일치가 아니어서 미해석 하한에서 빠졌고, 인챈트로는 수치가
    작아 저항 총합 20% 미만 제외에 걸렸다(고정 속성만 정규식이 이
    표기를 알고 있었다). `플레이어에게 적용되는 감전 지속시간 감소`·
    `명중의 치명타 피해 보너스 감소`·`이동 속도 페널티 감소`는
    이로운 감소인데 페널티로 오인돼 미해석·인챈트·고정 속성 하한
    모두에서 빠졌고, 화살통 코어 `활 스킬로 주는 피해`·허리띠
    `플라스크로 얻는 생명력 회복 속도`는 키워드가 없었다. 표본
    180건 재채점 등급 분포(C98/B73/A9)는 불변이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, lines):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(lines)),
            self.rules,
        )

    def test_wording_variant_unmatched_not_c(self):
        for mod in (
            "화염 저항 최대치 +3%",
            "카오스 저항 최대치 +3%",
            "모든 원소 저항 최대치 +2%",
            "활 스킬로 주는 피해 45% 증가",
            "플라스크로 얻는 생명력 회복 속도 40% 증가",
            "플라스크로 얻는 마나 회복 속도 40% 증가",
        ):
            with self.subTest(mod=mod):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_beneficial_reduction_variants_not_c(self):
        for mod in (
            "플레이어에게 적용되는 감전 지속시간 59% 감소",
            "플레이어에게 적용되는 동결 지속시간 59% 감소",
            "플레이어에게 적용되는 출혈 지속시간 59% 감소",
            "플레이어에 대한 명중의 치명타 피해 보너스 54% 감소",
            "이동 중 스킬 사용 시 적용되는 이동 속도 페널티 10% 감소",
        ):
            with self.subTest(mod=mod, kind="unmatched"):
                res = self._grade("장갑", "고급 장갑", [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])
            with self.subTest(mod=mod, kind="enchant"):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (인챈트)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["enchant_floor"])
            with self.subTest(mod=mod, kind="implicit"):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])

    def test_max_resistance_enchant_not_c(self):
        # 최대 저항 인챈트는 수치가 작아도 저항 총합 제외 대상이 아니다.
        for mod in ("화염 저항 최대치 +3%", "모든 저항 최대치 +1%"):
            with self.subTest(mod=mod):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (인챈트)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["enchant_floor"])

    def test_real_penalty_and_small_resistance_still_c(self):
        # 진짜 페널티와 소량 단일 저항 인챈트는 기존대로 C다.
        res = self._grade("장갑", "고급 장갑", ["이동 속도 10% 감소"])
        self.assertEqual(res["grade"], "C")
        res = self._grade(
            "목걸이", "호박 목걸이",
            ["화염 저항 +10% (인챈트)", "--------", "힘 +5"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["enchant_floor"])


class Audit25HighValueBroadConceptTests(GraderTestBase):
    """감사 25차: 넓은 코어 개념의 상위 티어 수치가 하한에서 빠져 C였다.

    저항·생명력 최대치·물리/원소 피해%·플랫 피해는 소량 롤
    후보 폭증을 막으려 가치 키워드에서 제외했는데(감사 22·23차),
    그 패밀리가 없는 슬롯에 특수 출처로 붙은 상위 티어 수치
    (`화염 저항 +45%` 활, `물리 피해 179% 증가` 장갑)까지 미해석
    0점 C(버림)였고, 고정 속성으로 붙어도 강한 고정 속성 목록에
    없어 명시 옵션이 약하면 C였다. 룰셋 상위 티어 하한을 넘는
    수치만 B 하한으로 인정한다. 표본 180건 재채점 등급 분포
    (C98/B73/A9)는 불변이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, lines):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(lines)),
            self.rules,
        )

    def test_high_value_broad_unmatched_not_c(self):
        for item_class, base, mod in (
            ("활", "광신도 활", "화염 저항 +45%"),
            ("활", "광신도 활", "카오스 저항 +27%"),
            ("장갑", "고급 장갑", "모든 원소 저항 +18%"),
            ("활", "광신도 활", "생명력 최대치 +199"),
            ("장갑", "고급 장갑", "물리 피해 179% 증가"),
            ("장갑", "고급 장갑", "화염 피해 40% 증가"),
            ("장갑", "고급 장갑", "피해의 60%를 추가 화염 피해로 획득"),
            ("목걸이", "호박 목걸이", "공격 시 화염 피해 29~45 추가"),
            ("활", "광신도 활", "+45% to Fire Resistance"),
            ("장갑", "고급 장갑", "179% increased Physical Damage"),
        ):
            with self.subTest(mod=mod):
                res = self._grade(item_class, base, [mod])
                self.assertEqual(res["grade"], "B")
                self.assertIn(mod, res["unmatched_mods"])

    def test_high_value_broad_implicit_not_c(self):
        for mod in (
            "화염 저항 +45%",
            "모든 원소 저항 +18%",
            "생명력 최대치 +199",
            "물리 피해 179% 증가",
        ):
            with self.subTest(mod=mod):
                res = self._grade(
                    "목걸이", "호박 목걸이",
                    ["%s (고정)" % mod, "--------", "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["implicit_floor"])

    def test_small_broad_roll_still_c(self):
        # 기준값 미만 소량 롤은 기존대로 C다(후보 폭증 방지).
        for item_class, base, mod in (
            ("활", "광신도 활", "화염 저항 +10%"),
            ("활", "광신도 활", "생명력 최대치 +9"),
            ("목걸이", "호박 목걸이", "공격 시 화염 피해 3~5 추가"),
            ("장갑", "고급 장갑", "회피 12% 증가"),
        ):
            with self.subTest(mod=mod):
                res = self._grade(item_class, base, [mod])
                self.assertEqual(res["grade"], "C")
        res = self._grade(
            "목걸이", "호박 목걸이",
            ["화염 저항 +10% (고정)", "--------", "힘 +5"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["implicit_floor"])

class PerformanceAudit15Tests(GraderTestBase):
    """감사 15차: 반복 판정·큰 텍스트 병목 회귀 방지."""

    def test_compile_segment_cached(self):
        a = G._compile_segment("생명력 +(90—110)")
        b = G._compile_segment("생명력 +(90—110)")
        self.assertIs(a, b)

    def test_segment_signature_matches_realized_lines(self):
        pairs = [
            ("냉기 피해 (72—81)~(110—123) 추가", "냉기 피해 72~110 추가"),
            ("Adds (72—81) to (110—123) Cold Damage",
             "Adds 72 to 110 Cold Damage"),
            ("모든 투사체 스킬 레벨 +4", "모든 투사체 스킬 레벨 +2"),
            ("물리 공격 피해의 (9—9.9)%를 생명력으로 흡수",
             "물리 공격 피해의 9.5%를 생명력으로 흡수"),
        ]
        for seg_text, line in pairs:
            with self.subTest(seg=seg_text):
                self.assertEqual(
                    G._segment_signature(seg_text), G._segment_signature(line))

    def test_matcher_index_contains_realized_matchers(self):
        # 전 클래스·변형에서 실현한 첫 세그먼트 줄이 인덱스로 자기 매처를 찾아야 한다.
        for canonical, meta in self.rules.classes.items():
            for variant in meta["variants"]:
                index = self.rules.get_matcher_indexes(canonical, variant)["all"]
                for mt in self.rules.get_matchers(canonical, variant):
                    seg = mt["segments"][0]
                    for text in (seg.get("text_kr"), seg.get("text_en")):
                        if not text:
                            continue
                        line = realize(text, "lo")
                        line = G.normalize_text_ws(G.clean_mod_line(line))
                        cands = index.get(G._segment_signature(line), [])
                        self.assertIn(mt, cands, (canonical, variant, line))

    def test_oversized_text_truncated_not_slow_path(self):
        item = self.build_item(
            "Bows", "Rare", "Fanatic Bow", 82,
            ["172% increased Physical Damage"])
        res = G.grade_item(item + "\n" + "잡줄\n" * 20000, self.rules)
        self.assertTrue(res["truncated"])
        self.assertNotEqual(res["grade"], "?")


class BoundaryAudit16Tests(unittest.TestCase):
    """감사 16차: 컷 경계 반올림이 컷 짝·홀에 따라 달라지지 않아야 한다."""

    def test_half_point_rounds_up_at_every_cut(self):
        for cuts in (G.DEFAULT_SCORING["cuts"], G.JEWEL_CUTS,
                     G.FLASK_CHARM_CUTS, G.WAYSTONE_TABLET_CUTS,
                     {"S": 80, "A": 60, "B": 30}, {"S": 75, "A": 55, "B": 30},
                     {"S": 65, "A": 55, "B": 30}):
            for grade, cut in cuts.items():
                self.assertEqual(G.grade_from_total(cut - 0.5, cuts), grade, (cuts, grade))
                below = {"S": "A", "A": "B", "B": "C"}[grade]
                self.assertEqual(G.grade_from_total(cut - 0.51, cuts), below, (cuts, grade))
                self.assertEqual(G.grade_from_total(cut, cuts), grade, (cuts, grade))

    def test_fmt_pts_matches_grade_rounding(self):
        self.assertEqual(G._fmt_pts(54.96), "55")
        self.assertEqual(G._fmt_pts(54.5), "54.5")
        self.assertEqual(G._round_half_up(-0.5), -1)

    def test_jewel_pseudo_tier_boundaries(self):
        self.assertEqual(G._jewel_pseudo_tier(0.8), 1)
        self.assertEqual(G._jewel_pseudo_tier(0.7999), 2)
        self.assertEqual(G._jewel_pseudo_tier(0.55), 2)
        self.assertEqual(G._jewel_pseudo_tier(0.3), 3)
        self.assertEqual(G._jewel_pseudo_tier(0.2999), 4)

    def test_waystone_gate_boundaries(self):
        self.assertEqual(G._waystone_gate(7)[0], "C")
        self.assertEqual(G._waystone_gate(8)[0], "B")
        self.assertEqual(G._waystone_gate(11)[0], "A")
        self.assertIsNone(G._waystone_gate(14)[0])


class BoundaryRoundingReauditTests(unittest.TestCase):
    """등급 경계 반올림 재점검 — 합산 오차·배분·게이트 통일."""

    def test_float_sum_error_at_half_boundary_rounds_up(self):
        # 소수 기여점수 합이 수학적으로 54.5여도 부동소수점 합은
        # 54.49999999999999가 될 수 있다. A컷(55)에서 떨어지면 안 된다.
        total = sum([8.12, 22.24, 17.58, 6.56])
        self.assertLess(total, 54.5)
        self.assertEqual(G._round_half_up(total), 55)
        self.assertEqual(G.grade_from_total(total), "A")
        # 실제로 경계 아래인 값(1e-6 아래)은 그대로 떨어진다.
        self.assertEqual(G._round_half_up(54.499999), 54)
        self.assertEqual(G.grade_from_total(54.49), "B")

    def test_allocate_rounded_half_target_not_bankers(self):
        # round() 은행가 반올림이면 54.5→54, 34.5→34로 배분돼
        # 표시 총점(55·35)과 기여 합이 어긋났다.
        self.assertEqual(sum(G._allocate_rounded([1, 1], 54.5)), 55)
        self.assertEqual(sum(G._allocate_rounded([1, 1], 34.5)), 35)
        self.assertAlmostEqual(
            sum(G._allocate_rounded([1, 1], 2.25, step=0.1)), 2.3)

    def test_fmt_pts_and_dps_places_half_up(self):
        self.assertEqual(G._fmt_pts(2.25), "2.3")
        self.assertEqual(G._fmt_pts(-2.25), "-2.3")
        # 무기 DPS 상한 경계(120·200): 199.95가 199.9로 떨어지면 안 된다.
        self.assertEqual(G._round_half_up_places(199.95, 1), 200.0)
        self.assertEqual(G._round_half_up_places(119.95, 1), 120.0)
        self.assertEqual(G._round_half_up_places(199.94, 1), 199.9)

    def test_paired_gate_uses_rounded_total(self):
        # 총점 29.5는 표시 30점·B컷 통과인데 짝 게이트만 미반올림
        # min_score(30)로 막아 C가 되면 안 된다.
        cfg = G.merge_scoring_config(None)
        cfg["paired_core_gates"] = {
            "GateFam": {"apply_from_tier": 2,
                        "requires_any": ["PairFam"], "min_score": 30}}
        cfg.setdefault("family_weights", {})["PairFam"] = 0.75
        score = G.compute_score(
            [{"family": "GateFam", "tier": 2, "hybrid": False},
             {"family": "PairFam", "tier": 4, "hybrid": False}],
            {"GateFam", "PairFam"}, [], cfg=cfg)
        self.assertEqual(score["total_exact"], 29.5)
        self.assertEqual(score["total"], 30)
        self.assertTrue(score["paired_core_gates"][0]["passed"])
        self.assertIsNone(score["paired_gate_block"])


class Audit26WaystoneTabletSectionTests(GraderTestBase):
    """감사 26차: 경로석·서판이 인챈트·고정 속성 섹션 뒤 명시 옵션을 버렸다.

    표준 클립보드 순서는 아이템 레벨 뒤에 인챈트·고정 속성 섹션이 먼저
    오고 명시 옵션 섹션이 따로 붙는데, _wt_entries가 아이템 레벨 다음
    섹션 하나만 읽어 보상 5줄 경로석이 인챈트 위험 줄만 채점돼 -3점
    C(버림)였고, 고정 속성 섹션이 아이템 레벨 뒤에 온 서판은 0점
    C였다. Ctrl+Alt+C에서도 인챈트 그룹은 mod_groups에 없어 보상
    인챈트가 복사 방식에 따라 사라졌다(감사 18차의 "인챈트는 보상
    점수에 이미 들어간다" 전제가 깨짐). 전 섹션·그룹 밖 줄을 수집해
    복사 방식과 무관하게 같은 줄이 한 번씩만 채점되게 한다.
    """

    def test_waystone_enchant_section_before_explicit(self):
        res = G.grade_item(
            "아이템 종류: 경로석\n희귀도: 희귀\n불타는 경로석\n--------\n"
            "경로석 등급: 15\n몬스터 레벨: 79\n부활 횟수: 1\n--------\n"
            "아이템 레벨: 79\n--------\n"
            "몬스터의 정확도 40% 증가 (인챈트)\n--------\n"
            "이 지역에서 발견하는 아이템의 희귀도 18% 증폭\n"
            "이 지역에서 발견하는 아이템의 수량 12% 증폭\n"
            "무리 규모 10% 증폭\n"
            "마법 및 희귀 몬스터 28% 증폭\n"
            "지역에서 발견하는 경로석 250% 증폭\n--------\n타락함\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["total_score"], 93)
        self.assertEqual(res["unmatched_mods"], [])

    def test_tablet_implicit_section_after_ilvl(self):
        res = G.grade_item(
            "아이템 종류: 서판\n희귀도: 희귀\n시험 서판\n--------\n"
            "아이템 레벨: 82\n--------\n"
            "지도에 균열 추가\n잔여 횟수 10회\n--------\n"
            "이 지역에서 발견하는 아이템의 희귀도 15% 증폭\n"
            "지도에 무작위 속성 2개 추가\n",
            self.rules,
        )
        self.assertEqual(res["grade"], "S")
        self.assertEqual(res["total_score"], 90)
        self.assertEqual(res["unmatched_mods"], [])

    def test_waystone_enchant_counted_in_ctrl_alt_c(self):
        # 인챈트 보상 줄은 Ctrl+C·Ctrl+Alt+C 모두 한 번만 채점된다.
        for enchant_block in (
            "{ 인챈트 속성 부여 }\n"
            "이 지역에서 발견하는 아이템의 수량 12% 증폭\n",
            "이 지역에서 발견하는 아이템의 수량 12% 증폭 (인챈트)\n",
        ):
            with self.subTest(enchant_block=enchant_block):
                res = G.grade_item(
                    "아이템 종류: 경로석\n희귀도: 희귀\n불타는 경로석\n"
                    "--------\n경로석 등급: 15\n--------\n"
                    "아이템 레벨: 79\n--------\n"
                    + enchant_block
                    + "--------\n"
                    "{ 접두어 속성 부여 \"시험\" (등급: 1) }\n"
                    "몬스터의 정확도 40% 증가\n",
                    self.rules,
                )
                self.assertEqual(res["total_score"], 17)
                self.assertEqual(res["score"]["reward_points"], 20)

class RulesetIntegrityAudit17Tests(unittest.TestCase):
    """감사 17차: 룰셋 데이터 무결성(중복 패밀리·잘못된 티어 구간) 전수 고정."""

    @classmethod
    def setUpClass(cls):
        cls.files = {}
        for name in ("rules-draft.json", "rules-scoring.json"):
            with open(os.path.join(ROOT, "rules", name), encoding="utf-8") as f:
                cls.files[name] = json.load(f)

    def test_aliases_deduped_synced_and_unique_across_classes(self):
        for name, data in self.files.items():
            owner = {}
            for canonical, cls in data["classes"].items():
                aliases = cls["aliases"]
                self.assertEqual(len(aliases), len(set(aliases)), (name, canonical))
                self.assertEqual(aliases, data["class_index"][canonical]["aliases"],
                                 (name, canonical))
                for alias in aliases:
                    self.assertNotIn(alias, owner, (name, alias))
                    owner[alias] = canonical

    def test_class_role_lists_disjoint(self):
        # 코어>서포트>무효 우선순위라 겹치면 무효 목록이 조용히 무시된다.
        for name, data in self.files.items():
            for canonical, cls in data["classes"].items():
                lists = {k: cls.get(k) or [] for k in
                         ("core_families", "support_families", "dead_families")}
                for key, lst in lists.items():
                    self.assertEqual(len(lst), len(set(lst)), (name, canonical, key))
                keys = list(lists)
                for i, a in enumerate(keys):
                    for b in keys[i + 1:]:
                        self.assertFalse(set(lists[a]) & set(lists[b]),
                                         (name, canonical, a, b))

    def test_merged_archetype_roles_disjoint(self):
        data = self.files["rules-scoring.json"]
        rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))
        common = G.merge_scoring_config(rules)["archetype_common"]
        for canonical, cls in data["classes"].items():
            for variant_slug, variant in cls["variants"].items():
                archs, _ = G.resolve_archetypes(cls, variant, common)
                for arch in archs:
                    core = arch["core_families"]
                    sup = arch["support_families"]
                    dead = arch["dead_families"]
                    self.assertFalse(core & sup, (canonical, variant_slug, arch["name"]))
                    self.assertFalse(core & dead, (canonical, variant_slug, arch["name"]))
                    self.assertFalse(sup & dead, (canonical, variant_slug, arch["name"]))

    def test_tier_tables_contiguous_and_ilvl_monotonic(self):
        # 같은 티어 번호에 변형 문구 여럿(젬 종류·상태 이상 종류)은 정상이라
        # 티어 집합의 연속성과 문구 템플릿별 ilvl 단조성만 고정한다.
        for name, data in self.files.items():
            for canonical, cls in data["classes"].items():
                for variant_slug, variant in cls["variants"].items():
                    for family, fr in variant["families"].items():
                        tiers = fr["tiers"]
                        self.assertTrue(tiers, (name, canonical, variant_slug, family))
                        tier_set = sorted({t["tier"] for t in tiers})
                        self.assertEqual(tier_set, list(range(1, tier_set[-1] + 1)),
                                         (name, canonical, variant_slug, family))
                        by_template = {}
                        for t in tiers:
                            self.assertTrue(1 <= t["ilvl"] <= 100,
                                            (name, canonical, family, t))
                            self.assertTrue(t["kr"] and t["en"],
                                            (name, canonical, family, t))
                            self.assertEqual(len(t["kr"].split(" / ")),
                                             len(t["en"].split(" / ")),
                                             (name, canonical, family, t))
                            template = re.sub(r"-?\d+(?:\.\d+)?", "#", t["kr"])
                            by_template.setdefault(template, []).append(t)
                        for template, group in by_template.items():
                            group.sort(key=lambda t: t["tier"])
                            for prev, cur in zip(group, group[1:]):
                                self.assertLessEqual(
                                    cur["ilvl"], prev["ilvl"],
                                    (name, canonical, variant_slug, family, template))

    def test_scoring_references_exist_in_family_universe(self):
        data = self.files["rules-scoring.json"]
        universe = set()
        for cls in data["classes"].values():
            for variant in cls["variants"].values():
                universe |= set(variant["families"])
        scoring = data["grading"]["scoring"]
        refs = []
        for key in ("core_families", "support_families", "dead_families"):
            refs += scoring["archetype_common"][key]
        refs += list(scoring["family_weights"])
        refs += list(scoring["role_demotions"])
        refs += scoring["resistance_families"] + scoring["resistance_cap_families"]
        refs += scoring["defence_families"]
        refs += list(scoring["single_core_b_allowlist"])
        for slot, weights in scoring["slot_family_weights"].items():
            self.assertIn(slot, data["classes"])
            refs += list(weights)
        for slot, cuts in scoring["slot_cuts"].items():
            self.assertIn(slot, data["classes"])
            self.assertGreater(cuts["S"], cuts["A"])
            self.assertGreater(cuts["A"], cuts["B"])
        self.assertEqual([f for f in refs if f not in universe], [])


class RulesetIntegrityReauditTests(unittest.TestCase):
    """감사 26차: 룰셋 데이터 무결성 재점검.

    감사 17차가 별칭·역할 겹침·티어 연속성을 고정했다면, 여기서는
    draft↔scoring 공유 구조 동기화, class_index/top_bases 정합,
    미사용(DNT-UNUSED) 베이스 유입, 채점 설정의 깊은 참조,
    에센스 제안·조합·단독 S 참조, 한/영 구간 수치 대응을 고정한다.
    """

    JUNK_TAGS = ("DNT", "UNUSED", "TEST", "DEBUG", "PLACEHOLDER", "DUMMY")

    @classmethod
    def setUpClass(cls):
        cls.files = {}
        for name in ("rules-draft.json", "rules-scoring.json"):
            with open(os.path.join(ROOT, "rules", name), encoding="utf-8") as f:
                cls.files[name] = json.load(f)

    def test_no_junk_bases_in_rules(self):
        # poe2db 원본의 DNT-UNUSED 베이스가 상위 베이스에 섞이면
        # 필터 생성기만 따로 걸러내는 어긋남이 생긴다(감사 26차 수정).
        for name, data in self.files.items():
            for canonical, cls in data["classes"].items():
                for slug, variant in cls["variants"].items():
                    for base_en in variant["base_names"]:
                        self.assertFalse(
                            any(t in base_en.upper() for t in self.JUNK_TAGS),
                            (name, canonical, slug, base_en))
                    for base in variant["top_bases"]:
                        self.assertFalse(
                            any(t in base["name_en"].upper()
                                for t in self.JUNK_TAGS),
                            (name, canonical, slug, base))

    def test_class_index_and_top_bases_sync(self):
        for name, data in self.files.items():
            self.assertEqual(set(data["classes"]), set(data["class_index"]), name)
            for canonical, cls in data["classes"].items():
                idx = data["class_index"][canonical]
                self.assertEqual(idx["name_kr"], cls["name_kr"], (name, canonical))
                self.assertEqual(idx["category"], cls["category"], (name, canonical))
                self.assertEqual(idx["variants"], list(cls["variants"]),
                                 (name, canonical))
                for slug, variant in cls["variants"].items():
                    cut = variant["ilvl_cut"]
                    self.assertEqual(set(cut), {"core_t1", "core_t2", "any_t1_min"},
                                     (name, canonical, slug))
                    self.assertTrue(1 <= cut["core_t2"] <= cut["core_t1"] <= 100,
                                    (name, canonical, slug, cut))
                    self.assertTrue(1 <= cut["any_t1_min"] <= 100,
                                    (name, canonical, slug, cut))
                    seen_slugs = set()
                    for base in variant["top_bases"]:
                        self.assertNotIn(base["slug"], seen_slugs,
                                         (name, canonical, slug, base))
                        seen_slugs.add(base["slug"])
                        info = variant["base_names"].get(base["name_en"])
                        self.assertIsNotNone(info, (name, canonical, slug, base))
                        self.assertEqual(info["slug"], base["slug"],
                                         (name, canonical, slug, base))
                        if base["req_level"] is not None:
                            self.assertTrue(1 <= base["req_level"] <= 100,
                                            (name, canonical, slug, base))
                    for base_en, info in variant["base_names"].items():
                        self.assertEqual(info["name_en"], base_en,
                                         (name, canonical, slug, info))

    def test_draft_scoring_shared_structure_identical(self):
        # scoring 파일은 draft에 채점 표를 얹은 것이므로, 알려진 추가분을
        # 걷어내면 나머지가 완전히 같아야 한다. 한쪽만 고치는 드리프트 방지.
        draft = json.loads(json.dumps(self.files["rules-draft.json"]))
        scoring = json.loads(json.dumps(self.files["rules-scoring.json"]))
        scoring["meta"].pop("guide_valid_options", None)
        scoring["grading"].pop("scoring", None)
        for cls in scoring["classes"].values():
            cls.pop("archetypes", None)
        for data in (draft, scoring):
            engine = data["grading"]["global_rules"]["score_engine_v0_2"]
            for key in ("defence_cap", "defence_decay", "defence_families",
                        "resistance_stack_bonus", "explanation"):
                engine.pop(key, None)
        self.assertEqual(draft, scoring)

    def test_scoring_deep_references(self):
        data = self.files["rules-scoring.json"]
        scoring = data["grading"]["scoring"]
        universe = set()
        class_universe = {}
        for canonical, cls in data["classes"].items():
            fams = set()
            for variant in cls["variants"].values():
                fams |= set(variant["families"])
            class_universe[canonical] = fams
            universe |= fams
        # 슬롯 표는 전 클래스와 1:1
        self.assertEqual(set(scoring["slot_cuts"]), set(data["classes"]))
        self.assertEqual(set(scoring["slot_family_weights"]), set(data["classes"]))
        for canonical in scoring["armour_foundation"]["classes"]:
            self.assertIn(canonical, data["classes"])
        # 짝 게이트: 키·짝 후보 모두 실재 패밀리, 수치는 양수
        for family, gate in scoring["paired_core_gates"].items():
            self.assertIn(family, universe)
            self.assertGreaterEqual(gate["apply_from_tier"], 1)
            self.assertGreater(gate["min_score"], 0)
            for req in gate["requires_any"]:
                self.assertIn(req, universe, (family, req))
        # 단독 B 허용 티어가 실제로 존재하는 티어인지
        for family, max_tier in scoring["single_core_b_allowlist"].items():
            tiers = {t["tier"] for cls in data["classes"].values()
                     for variant in cls["variants"].values()
                     if family in variant["families"]
                     for t in variant["families"][family]["tiers"]}
            self.assertIn(max_tier, tiers, family)
        for family, role in scoring["role_demotions"].items():
            self.assertIn(family, universe)
            self.assertIn(role, ("core", "support", "dead"))
        for family, weight in scoring["family_weights"].items():
            self.assertIn(family, universe)
            self.assertTrue(0 < weight <= 1, (family, weight))
        # 슬롯 가중치는 해당 클래스에서 굴릴 수 있는 패밀리만 가리켜야 한다.
        # 방패 4종은 공통 템플릿을 공유해 서로의 전용 패밀리가 죽은 참조로
        # 남는 것만 예외로 고정한다(새 죽은 참조가 생기면 여기서 걸린다).
        dead = {(slot, family)
                for slot, weights in scoring["slot_family_weights"].items()
                for family, weight in weights.items()
                if family not in class_universe[slot]
                or not (0 < weight <= 1)}
        self.assertEqual(dead, {
            ("Tower Shields", "ReducedExtraDamageFromCrits"),
            ("Tower Shields", "AllResistances"),
            ("Tower Shields", "EvasionAppliesToDeflection"),
            ("Tower Shields", "EnergyShieldRegeneration"),
            ("Targes", "ReducedPhysicalDamageTaken"),
            ("Targes", "AllResistances"),
            ("Targes", "EnergyShieldRegeneration"),
            ("Bucklers", "ReducedPhysicalDamageTaken"),
            ("Bucklers", "ReducedExtraDamageFromCrits"),
            ("Bucklers", "AllResistances"),
            ("Bucklers", "ArmourAppliesToElementalDamage"),
            ("Bucklers", "EnergyShieldRegeneration"),
            ("Crest Shields", "ReducedPhysicalDamageTaken"),
            ("Crest Shields", "ReducedExtraDamageFromCrits"),
            ("Crest Shields", "EvasionAppliesToDeflection"),
        })
        # 저항 스택 보너스는 단계가 오를수록 기준·보상이 함께 커야 한다
        tiers = sorted(scoring["resistance_stack_bonus"]["tiers"],
                       key=lambda t: t["tier"])
        for prev, cur in zip(tiers, tiers[1:]):
            self.assertLess(prev["min_total"], cur["min_total"])
            self.assertLess(prev["min_single"], cur["min_single"])
            self.assertLess(prev["bonus"], cur["bonus"])
        # 전역 규칙 사본과 채점 설정이 어긋나지 않아야 한다
        engine = data["grading"]["global_rules"]["score_engine_v0_2"]
        for key in ("cuts", "resistance_cap", "resistance_families",
                    "resistance_cap_families", "single_core_b_allowlist",
                    "paired_core_gates", "defence_decay", "defence_cap",
                    "defence_families", "resistance_stack_bonus"):
            self.assertEqual(engine[key], scoring[key], key)

    def test_essence_combo_standalone_references(self):
        for name, data in self.files.items():
            essences = {e["slug"]: e for e in data["essences"]}
            self.assertEqual(len(essences), len(data["essences"]), name)
            for canonical, cls in data["classes"].items():
                universe = set()
                for variant in cls["variants"].values():
                    universe |= set(variant["families"])
                for offer in cls["essence_offers"]:
                    self.assertIn(offer["slug"], essences, (name, canonical, offer))
                    self.assertEqual(offer["name_kr"],
                                     essences[offer["slug"]]["name_kr"],
                                     (name, canonical, offer))
                    self.assertTrue(
                        set(offer["mods"]) <= set(essences[offer["slug"]]["mods"]),
                        (name, canonical, offer))
                    self.assertIn(offer["family"], universe, (name, canonical, offer))
                for combo in cls["combos"]:
                    flat = []
                    for req in combo["families"]:
                        flat += req if isinstance(req, list) else [req]
                    self.assertEqual(len(flat), len(set(flat)),
                                     (name, canonical, combo))
                    for family in flat:
                        self.assertIn(family, universe, (name, canonical, combo))
                for entry in cls["standalone_s"]:
                    self.assertIn(entry["family"], universe, (name, canonical, entry))
                    tiers = {t["tier"] for variant in cls["variants"].values()
                             if entry["family"] in variant["families"]
                             for t in variant["families"][entry["family"]]["tiers"]}
                    self.assertIn(entry["tier"], tiers, (name, canonical, entry))

    def test_kr_en_ranges_match_and_no_duplicate_json_keys(self):
        range_re = r"\((-?\d+(?:\.\d+)?)[—~](-?\d+(?:\.\d+)?)\)"
        for name, data in self.files.items():
            for canonical, cls in data["classes"].items():
                for slug, variant in cls["variants"].items():
                    for family, fr in variant["families"].items():
                        for tier in fr["tiers"]:
                            self.assertEqual(re.findall(range_re, tier["kr"]),
                                             re.findall(range_re, tier["en"]),
                                             (name, canonical, slug, family, tier))
            # json.load가 조용히 덮어쓰는 중복 키가 원본에 없는지
            dups = []

            def hook(pairs):
                keys = [k for k, _ in pairs]
                dups.extend(k for k in set(keys) if keys.count(k) > 1)
                return dict(pairs)

            with open(os.path.join(ROOT, "rules", name), encoding="utf-8") as f:
                json.load(f, object_pairs_hook=hook)
            self.assertEqual(dups, [], name)

    def test_known_collisions_are_only_documented_ones(self):
        # 같은 문구 템플릿을 두 패밀리가 공유하면 매처가 헷갈릴 수 있다.
        # 아이템 희귀도 접두/접미 쌍만 실재하는 충돌로 고정한다.
        for name, data in self.files.items():
            collisions = set()
            base_owner = {}
            multi_class_bases = set()
            for canonical, cls in data["classes"].items():
                for slug, variant in cls["variants"].items():
                    templates = {}
                    for family, fr in variant["families"].items():
                        for tier in fr["tiers"]:
                            tmpl = re.sub(r"-?\d+(?:\.\d+)?", "#", tier["kr"])
                            templates.setdefault(tmpl, set()).add(family)
                    for families in templates.values():
                        if len(families) > 1:
                            collisions.add(tuple(sorted(families)))
                    for base_en in variant["base_names"]:
                        if base_en in base_owner and base_owner[base_en] != canonical:
                            multi_class_bases.add(base_en)
                        base_owner[base_en] = canonical
            self.assertEqual(
                collisions,
                {("ItemFoundRarityIncrease", "ItemFoundRarityIncreasePrefix")},
                name)
            self.assertEqual(multi_class_bases, {"Energy Blade"}, name)


class Audit27PairedGateIndependentTests(GraderTestBase):
    """감사 27차: 짝 조건 게이트 독립 통과 기준 55→30.

    게이트 취지는 약한 단독 코어의 B 승격 방지인데, 독립 통과 기준이
    나머지 코어 55점(A컷)으로 잡혀 있어 짝 목록에 없는 코어가 단독으로
    B컷(30)에 닿는 아이템까지 C로 막혔다. 실측: 활 물리 피해% T2(22)
    + 화염 플랫 T1(30, 짝 목록 밖) 합산 52점이 C(버림)였다. 주석의
    원래 의도대로 나머지 코어만으로 B컷에 닿으면 독립 가치를 인정한다.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.full_rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_other_core_at_b_cut_passes_gate_independently(self):
        score = G.compute_score(
            [
                {"family": "SpellDamage", "tier": 2, "hybrid": False},
                {"family": "IncreasedLife", "tier": 1, "hybrid": False},
            ],
            {"SpellDamage", "IncreasedLife"},
            [],
            cfg=G.DEFAULT_SCORING,
        )
        self.assertEqual(score["total"], 52)
        self.assertIsNone(score["paired_gate_block"])
        gate = score["paired_core_gates"][0]
        self.assertTrue(gate["passed"])
        self.assertTrue(gate["independent_pass"])
        self.assertEqual(gate["other_core_credited"], 30.0)
        self.assertEqual(gate["pairs"], [])

    def test_other_core_below_b_cut_still_blocked(self):
        # 나머지 코어 22점(생명력 T2)은 단독으로 B에 못 닿으므로 짝 없으면 C 유지
        score = G.compute_score(
            [
                {"family": "SpellDamage", "tier": 2, "hybrid": False},
                {"family": "IncreasedLife", "tier": 2, "hybrid": False},
            ],
            {"SpellDamage", "IncreasedLife"},
            [],
            cfg=G.DEFAULT_SCORING,
        )
        self.assertEqual(score["total"], 44)
        self.assertIsNotNone(score["paired_gate_block"])
        self.assertFalse(score["paired_core_gates"][0]["independent_pass"])

    def test_bow_phys_percent_with_elemental_flat_not_discarded(self):
        text = self.build_item(
            "Bows", "Rare", "Fanatic Bow", 82,
            [
                self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2),
                self.tier_text("Bows", "Bows", "FireDamage", 1),
            ],
            requires="Level 76, 163 Dex",
        )
        res = G.grade_item(text, self.full_rules)
        self.assertEqual(res["total_score"], 52)
        self.assertIsNone(res["score"]["paired_gate_block"])
        self.assertEqual(res["grade"], "B")
        self.assertFalse(any("짝 조건 미충족" in r for r in res["reasons"]))
class OverlayExecutionConfigErrorTests(unittest.TestCase):
    """감사 18차: 오버레이 실행·설정 파일 오류 경로."""

    SAMPLE = (
        "아이템 종류: 셉터\n아이템 희귀도: 희귀\n신성한 셉터\n--------\n"
        "아이템 레벨: 82\n--------\n정신력 42% 증가\n"
    )

    def _write(self, tmp, name, content, binary=False):
        path = os.path.join(tmp, name)
        mode = "wb" if binary else "w"
        with open(path, mode, **({} if binary else {"encoding": "utf-8"})) as f:
            f.write(content)
        return path

    def test_rules_load_errors_are_friendly(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cases = [
                os.path.join(tmp, "missing.json"),
                tmp,  # 폴더
                self._write(tmp, "bad.json", "{bad"),
                self._write(tmp, "arr.json", "[]"),
                self._write(tmp, "empty.json", "{}"),
                self._write(tmp, "cls.json", '{"classes": [], "class_index": {}}'),
            ]
            for path in cases:
                with self.assertRaises(G.RulesLoadError, msg=path):
                    G.Rules.load(path)

    def test_rules_load_bom_and_main_exit_code(self):
        import io, tempfile
        from contextlib import redirect_stderr, redirect_stdout
        data = Path(ROOT, "rules", "rules-scoring.json").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            bom = self._write(tmp, "bom.json", b"\xef\xbb\xbf" + data, binary=True)
            self.assertIsInstance(G.Rules.load(bom), G.Rules)
            err = io.StringIO()
            with redirect_stderr(err):
                rc = G.main(["--rules", os.path.join(tmp, "nope.json"), "--text", "x"])
            self.assertEqual(rc, 2)
            self.assertIn("규칙 파일", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())

    def test_malformed_scoring_config_falls_back(self):
        import copy
        data = json.loads(Path(ROOT, "rules", "rules-scoring.json").read_text(encoding="utf-8"))
        for mutate in (
            lambda d: d.__setitem__("grading", "bad"),
            lambda d: d.__setitem__("meta", "bad"),
            lambda d: d.setdefault("grading", {}).__setitem__("scoring", {"cuts": "bad"}),
        ):
            broken = copy.deepcopy(data)
            mutate(broken)
            res = G.grade_item(self.SAMPLE, G.Rules(broken))
            self.assertIn(res["grade"], ("S", "A", "B", "C"))

    def test_cli_flag_combinations(self):
        import io
        from contextlib import redirect_stderr
        for argv in (["--json"], ["--gui", "--text", "x"], ["--gui", "--stdin"]):
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    G.main(argv)
            self.assertEqual(cm.exception.code, 2)

    def test_non_string_inputs(self):
        self.assertFalse(G.looks_like_item_text(None))
        self.assertFalse(G.looks_like_item_text(123))
        rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))
        self.assertEqual(G.grade_item(None, rules)["grade"], "?")

    def test_poll_reschedules_even_when_show_fails(self):
        overlay = G.GraderOverlay.__new__(G.GraderOverlay)
        overlay.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))
        overlay.last_text = None
        overlay.show_result = lambda res: (_ for _ in ()).throw(RuntimeError("boom"))
        scheduled = []

        class FakeRoot:
            def clipboard_get(self):
                return OverlayExecutionConfigErrorTests.SAMPLE + "x" * 40
            def after(self, ms, fn):
                scheduled.append((ms, fn))
        overlay.root = FakeRoot()
        overlay.poll()  # 예외가 밖으로 새지 않고 다음 폴링이 예약돼야 한다
        self.assertEqual(len(scheduled), 1)
        self.assertEqual(scheduled[0][0], G.GraderOverlay.POLL_MS)


class OverlayExecutionConfigReauditTests(unittest.TestCase):
    """오버레이 실행·설정 오류 경로 재점검.

    최상위 타입만 검사하던 설정 정제는 중첩 오타(cuts.S·core_points.1·
    slot_cuts·짝 게이트 수치 등)에서 판정 도중 터졌고, families/tiers
    구조가 깨진 규칙 파일도 로드가 통과해 판정 때 KeyError가 났다.
    CLI 플래그 조합·표준입력·단축키 실패·팝업 생성 실패도 같은 축이다.
    """

    GLOVE = (
        "아이템 종류: 장갑\n아이템 희귀도: 희귀\nx\n--------\n"
        "아이템 레벨: 82\n--------\n생명력 최대치 +159\n"
        "공격 속도 13% 증가\n냉기 저항 +45%\n화염 저항 +45%\n번개 저항 +45%\n"
    )

    def _data(self):
        return json.loads(
            Path(ROOT, "rules", "rules-scoring.json").read_text(encoding="utf-8")
        )

    def test_nested_scoring_typos_keep_baseline_score(self):
        import copy

        baseline = G.grade_item(self.GLOVE, G.Rules(self._data()))
        mutations = [
            lambda s: s.__setitem__("cuts", {"S": "bad"}),
            lambda s: s.__setitem__("cuts", {"S": float("nan")}),
            lambda s: s.__setitem__("core_points", {"1": "bad"}),
            lambda s: s.__setitem__("slot_cuts", {"Gloves": {"S": "bad"}}),
            lambda s: s.__setitem__(
                "slot_family_weights", {"Gloves": {"IncreasedLife": "bad"}}
            ),
            lambda s: s.__setitem__("family_weights", {"IncreasedLife": "bad"}),
            lambda s: s.__setitem__(
                "paired_core_gates",
                {"IncreasedLife": {"apply_from_tier": "x", "requires_any": 123,
                                   "min_score": "y"}},
            ),
            lambda s: s.__setitem__(
                "armour_foundation",
                {"classes": 123, "min_resistance_total": "x"},
            ),
            lambda s: s.__setitem__("enabled", "false"),
            lambda s: s.__setitem__("core_low_decay", ["bad"]),
        ]
        for mutate in mutations:
            data = copy.deepcopy(self._data())
            mutate(data["grading"]["scoring"])
            res = G.grade_item(self.GLOVE, G.Rules(data))
            self.assertEqual(res["grade"], baseline["grade"])
            self.assertEqual(res["total_score"], baseline["total_score"])

    def test_broken_core_structure_is_load_error(self):
        import copy

        def break_variant(d):
            d["classes"]["Sceptres"] = {"variants": {"x": 123}}

        def break_family(d):
            variant = next(iter(d["classes"]["Sceptres"]["variants"].values()))
            variant["families"] = {"X": 123}

        def break_tier(d):
            variant = next(iter(d["classes"]["Sceptres"]["variants"].values()))
            family = next(iter(variant["families"].values()))
            family["tiers"][0]["kr"] = 123

        for mutate in (break_variant, break_family, break_tier):
            data = copy.deepcopy(self._data())
            mutate(data)
            with self.assertRaises(G.RulesLoadError):
                G.Rules(data)
        for path in ("", 123):
            with self.assertRaises(G.RulesLoadError):
                G.Rules.load(path)

    def test_broken_optional_class_config_does_not_crash(self):
        import copy

        data = copy.deepcopy(self._data())
        gloves = data["classes"]["Gloves"]
        gloves["combos"] = [123, {"name": "x"}]
        gloves["standalone_s"] = [123, {"family": "IncreasedLife", "tier": "x"}]
        gloves["essence_offers"] = [123]
        variant = next(iter(gloves["variants"].values()))
        variant["archetype_common"] = {"core_families": 123}
        variant["required_families"] = [
            {"family": "IncreasedLife", "substitutes": 123,
             "min_substitutes": float("inf")}
        ]
        variant["ilvl_cut"] = {"core_t2": "bad"}
        variant["top_bases"] = "bad"
        res = G.grade_item(self.GLOVE, G.Rules(data))
        self.assertIn(res["grade"], ("S", "A", "B", "C"))
        normal = self.GLOVE.replace("희귀도: 희귀", "희귀도: 일반")
        res = G.grade_item(normal, G.Rules(data))
        self.assertIn(res["grade"], ("S", "A", "B", "C"))

    def test_cli_combinations_and_stdin_errors(self):
        import io
        from contextlib import redirect_stderr

        for argv in (
            ["--text", "x", "--stdin"],
            ["--rules", "", "--text", "x"],
            ["--gui", "--json"],
        ):
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    G.main(argv)
            self.assertEqual(cm.exception.code, 2)

        class ClosedStdin:
            def read(self):
                raise ValueError("closed file")

        old_stdin = sys.stdin
        try:
            sys.stdin = ClosedStdin()
            with redirect_stderr(io.StringIO()):
                self.assertEqual(G.main(["--stdin"]), 2)
        finally:
            sys.stdin = old_stdin

    def test_hotkey_failure_still_opens_gui(self):
        import io
        from contextlib import redirect_stderr

        calls = []

        class FakeOverlay:
            def __init__(self, rules, sample_logger=None):
                calls.append("created")
                calls.append(sample_logger)

            def run(self):
                calls.append("run")

        old_listener = G.start_ctrl_d_hotkey_listener
        old_overlay = G.GraderOverlay
        try:
            G.start_ctrl_d_hotkey_listener = lambda: (_ for _ in ()).throw(
                RuntimeError("thread fail")
            )
            G.GraderOverlay = FakeOverlay
            with redirect_stderr(io.StringIO()):
                self.assertEqual(G.main([]), 0)
        finally:
            G.start_ctrl_d_hotkey_listener = old_listener
            G.GraderOverlay = old_overlay
        self.assertEqual(calls[0], "created")
        self.assertIsInstance(calls[1], G.SampleLogger)
        self.assertEqual(calls[2], "run")

    def test_show_failure_cleans_popup_and_poll_print_failure(self):
        destroyed = []

        class FakeTop:
            def withdraw(self):
                raise RuntimeError("boom")

            def destroy(self):
                destroyed.append(True)

        class FakeTk:
            @staticmethod
            def Toplevel(root):
                return FakeTop()

        overlay = G.GraderOverlay.__new__(G.GraderOverlay)
        overlay.tk = FakeTk
        overlay.root = object()
        overlay.popup = None
        overlay.hide_job = None
        with self.assertRaises(RuntimeError):
            overlay.show_result({"grade": "B"})
        self.assertEqual(destroyed, [True])
        self.assertIsNone(overlay.popup)
        self.assertIsNone(overlay.hide_job)

        # 콘솔 출력이 깨져도 팝업 표시는 계속돼야 한다.
        overlay.rules = G.Rules.load(
            os.path.join(ROOT, "rules", "rules-scoring.json")
        )
        overlay.last_text = None
        shown = []
        overlay.show_result = lambda res: shown.append(res["grade"])

        class FakeRoot:
            def clipboard_get(self):
                return OverlayExecutionConfigErrorTests.SAMPLE

            def after(self, ms, fn):
                pass

        overlay.root = FakeRoot()
        G.print = lambda *a, **k: (_ for _ in ()).throw(OSError("closed"))
        try:
            overlay.poll()
        finally:
            del G.print
        self.assertEqual(len(shown), 1)


class Audit28NoSocketSlotAndCatalystQualityTests(GraderTestBase):
    """감사 28차: 홈 없는 슬롯의 1홈·촉매 퀄리티 20%가 하한에서 빠져 C였다.

    홈 하한(15차)은 2홈 이상만 걸려, 원래 홈이 없는 반지·목걸이·
    허리띠·화살통에 타락 등으로 홈 1개가 붙어도 명시 옵션이 약하면
    C(버림)였다. 퀄리티 하한(17차)은 20 초과만 걸려, 촉매 여러 개가
    든 촉매 퀄리티 최대치 20%(`퀄리티 (생명력 속성): +20%`)도 일반
    퀄리티 20%와 구분 없이 C였다. 무기·방어구 1홈과 일반 퀄리티
    20%는 흔해서 기존대로 제외한다. 표본 180건 재채점 등급 분포
    (C98/B73/A9)는 불변이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, extra):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "%s\n--------\n아이템 레벨: 82\n--------\n힘 +5\n"
            % (item_class, base, extra),
            self.rules,
        )

    def test_one_socket_on_no_socket_slot_not_c(self):
        for item_class, base in (
            ("반지", "호박 반지"),
            ("목걸이", "호박 목걸이"),
            ("허리띠", "무거운 허리띠"),
            ("화살통", "기민한 화살통"),
        ):
            with self.subTest(item_class=item_class):
                res = self._grade(item_class, base, "홈: S")
                self.assertEqual(res["grade"], "B")
                self.assertEqual(res["socket_floor"], 1)
                self.assertEqual(res["score"]["socket_floor"], 1)
                self.assertIn("홈 하한", res["verdict_reason"])

    def test_one_socket_on_armour_still_c(self):
        # 무기·방어구 1홈은 흔해서 후보 폭증 방지 위해 기존대로 C.
        for item_class, base in (
            ("장갑", "고급 장갑"),
            ("갑옷", "화려한 판금 갑옷"),
        ):
            with self.subTest(item_class=item_class):
                res = self._grade(item_class, base, "홈: S")
                self.assertEqual(res["grade"], "C")
                self.assertIsNone(res["socket_floor"])

    def test_catalyst_quality_20_not_c(self):
        for extra in (
            "퀄리티 (생명력 속성): +20%",
            "Quality (Life Modifiers): +20%",
        ):
            with self.subTest(extra=extra):
                res = self._grade("반지", "호박 반지", extra)
                self.assertEqual(res["grade"], "B")
                self.assertEqual(res["quality_floor"], 20.0)
                self.assertEqual(res["score"]["quality_floor"], 20.0)
                self.assertIn("퀄리티 하한", res["verdict_reason"])
        res = self._grade("목걸이", "호박 목걸이", "퀄리티 (저항 속성): +20%")
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["item"]["quality_type"], "저항 속성")

    def test_plain_quality_20_and_catalyst_19_still_c(self):
        for extra in ("퀄리티: +20%", "퀄리티 (생명력 속성): +19%"):
            with self.subTest(extra=extra):
                res = self._grade("반지", "호박 반지", extra)
                self.assertEqual(res["grade"], "C")
                self.assertIsNone(res["quality_floor"])
class DocumentationConsistencyAudit19Tests(unittest.TestCase):
    """감사 19차: 문서가 실제 짝 게이트·실행 방식을 그대로 적는지 고정한다."""

    def test_scoring_doc_paired_gate_matches_rules(self):
        doc = Path(ROOT, "docs", "scoring-exceptions-v0.2.md").read_text(encoding="utf-8")
        rules = json.loads(Path(ROOT, "rules", "rules-scoring.json").read_text(encoding="utf-8"))
        gates = rules["grading"]["scoring"]["paired_core_gates"]
        # 정신력% 짝은 직접 짝 2종뿐 — 문서가 PresenceRadius 등을 짝으로 적으면 안 된다.
        self.assertEqual(
            gates["LocalIncreasedSpiritPercent"]["requires_any"],
            ["BaseSpirit", "LocalIncreasedSpiritAndMana"],
        )
        self.assertIn("`PresenceRadius`·`MinionLife`", doc)
        self.assertIn("는 짝이 아니다", doc)
        # 이동 속도 짝에는 방어 계열도 들어간다.
        self.assertIn("BaseLocalDefences", gates["MovementVelocity"]["requires_any"])
        self.assertIn("생명력·저항·방어 계열", doc)
        # 감사 27차 독립 통과가 문서에 반영돼 있어야 한다.
        self.assertIn("independent_pass", doc)

    def test_readme_overlay_and_test_count_current(self):
        # 감사 28차: 옛 숫자(412)가 README 변경 이력에 남아 있어 하드코딩
        # 대조가 통과하던 문제를 막는다. 문서의 현재 수치는 실제 테스트
        # 수와 같아야 하고, 최종 점검 줄은 하나만 있어야 한다.
        readme = Path(ROOT, "README.md").read_text(encoding="utf-8")
        self.assertIn("`Ctrl+D` 고급 복사 트리거", readme)
        total = unittest.TestLoader().discover(
            os.path.join(ROOT, "overlay", "tests")).countTestCases()
        finals = re.findall(r"최종 점검: 전체 테스트 (\d+)개 통과", readme)
        self.assertEqual(finals, [str(total)])
        doc = Path(ROOT, "docs", "scoring-exceptions-v0.2.md").read_text(encoding="utf-8")
        self.assertIn("현재 전체 %d개" % total, doc)
        self.assertEqual(doc.count("실측 픽스처 전/후"), 1)
        for key in ("combo", "badges", "combo_excluded_families"):
            self.assertIn("`%s`" % key, doc)
        # 실행법·기본 규칙 파일·필터 범위가 구현과 같아야 한다.
        self.assertIn("rules/rules-scoring.json`을 우선", readme)
        self.assertIn("`tools/`", readme)
        self.assertNotIn("고가 통화만 강조", readme)
        grader_src = Path(ROOT, "overlay", "poe2_grader.py").read_text(encoding="utf-8")
        self.assertIn("rules-scoring.json 우선", grader_src)
        self.assertIn("--gui", grader_src)
        # 필터 헤더 클래스 수는 룰셋 클래스 수와 같아야 한다.
        rules = json.loads(Path(ROOT, "rules", "rules-draft.json").read_text(encoding="utf-8"))
        for fname in ("poe2-all-classes-endgame.filter",
                      "poe2-all-classes-transition.filter"):
            filt = Path(ROOT, "filters", fname).read_text(encoding="ascii")
            self.assertIn("(%d CLASSES" % len(rules["classes"]), filt)
        checklist = Path(ROOT, "docs", "audit-checklist.md").read_text(encoding="utf-8")
        self.assertNotIn("착수 전 필수", checklist)
        self.assertIn("미확인", checklist)
        log = Path(ROOT, "docs", "c-false-negative-log.md").read_text(encoding="utf-8")
        self.assertIn("거짓음성 / 거짓양성 / 분모", log)
        self.assertIn("전체 옵션 원문 | 리그·매물 총수", log)


class IntegrationEdgeAuditTests(GraderTestBase):
    """통합 감사: 전각 콜론·BOM·유니코드 구분선이 전 판정 경로에서 동일해야 한다.

    모드 줄 추출은 전각 콜론(：)을 콜론으로 취급하는데 필드 정규식은
    ASCII 콜론만 받아, 전각 콜론 텍스트는 종류·희귀도를 못 읽어 통째로
    판정 불가(?)였다. BOM·em 대시 구분선도 같은 종류의 진입점 불일치였다.
    """

    BOW = "\n".join([
        "Item Class: Bows", "Rarity: Rare", "Doom Song", "Fanatic Bow",
        "--------", "Physical Damage: 100-200", "Attacks per Second: 1.5",
        "Quality: +25%", "Sockets: S S", "--------", "Item Level: 82",
        "--------", "175% increased Physical Damage",
        "Adds 32 to 66 Physical Damage", "+35% to Cold Resistance",
    ])

    def _summary(self, text):
        res = G.grade_item(text, self.rules)
        return (res["grade"], res["total_score"], res["weapon_dps"],
                res["item"]["quality"], res["item"]["sockets"],
                res["item"]["item_level"], res["key_summary"])

    def test_fullwidth_colon_matches_ascii(self):
        self.assertEqual(self._summary(self.BOW.replace(":", "：")),
                         self._summary(self.BOW))
        self.assertTrue(G.looks_like_item_text(self.BOW.replace(":", "：")))

    def test_bom_and_unicode_separator_match_ascii(self):
        self.assertEqual(self._summary("\ufeff" + self.BOW),
                         self._summary(self.BOW))
        self.assertEqual(self._summary(self.BOW.replace("--------", "————")),
                         self._summary(self.BOW))

    def test_fullwidth_colon_korean_and_dedicated_paths(self):
        kr = "\n".join([
            "아이템 종류: 활", "희귀도: 희귀", "파멸의 노래", "광신도 활",
            "--------", "아이템 레벨: 82", "--------", "물리 피해 175% 증가",
        ])
        self.assertEqual(self._summary(kr.replace(":", "：")),
                         self._summary(kr))
        # 전용 판정(경로석 등급)은 raw_text를 직접 읽으므로 같은 정규화가 닿아야 한다.
        ws = "\n".join([
            "아이템 종류: 경로석", "희귀도: 희귀", "황폐한 경로석", "경로석",
            "--------", "경로석 등급: 15", "아이템 레벨: 82", "--------",
            "무리 규모 30% 증가",
        ])
        a = G.grade_item(ws, self.rules)
        b = G.grade_item(ws.replace(":", "："), self.rules)
        self.assertEqual((b["grade"], b["total_score"]),
                         (a["grade"], a["total_score"]))

    def test_defence_header_fullwidth_colon(self):
        text = "회피: 1200\n에너지 보호막: 300"
        self.assertEqual(G.compute_defence_header(text.replace(":", "：")),
                         G.compute_defence_header(text))


class Audit29FracturedFloorTests(GraderTestBase):
    """감사 29차: 분열 코어/서포트 T1~T2 제작 베이스 가치가 C였다.

    분열 옵션은 나머지 옵션을 다시 굴려도 남아 가치가 아이템에
    묶이는데, 현재 조합 점수만 보면 나머지 옵션이 약할 때
    분열 코어 T2(활 물리 피해 165% 증가 + 잡옵션 22점)도
    C(버림)였다. 짝 조건 게이트(셉터 정신력% T1)·슬롯 가중치
    할인(화살통 관통 T1)에 막힌 경우도 마찬가지다. 무효(dead)
    옵션과 T3 이하 저티어 분열은 제외하고, 전용 판정의 낮은
    베이스/잔여 횟수 게이트 상한 C는 덮지 않는다. 표본 180건
    재채점 등급 분포(C98/B73/A9)는 불변이다(분열 표본 없음).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, mods, rarity="희귀", tail=""):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: %s\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s%s\n"
            % (item_class, rarity, base, "\n".join(mods), tail),
            self.rules,
        )

    def test_fractured_core_t1_t2_weak_rest_not_c(self):
        for item_class, base, mod in (
            ("활", "광신도 활", "물리 피해 165% 증가 (분열)"),
            ("셉터", "마법 셉터", "정신력 65% 증가 (분열)"),
            ("화살통", "기민한 화살통", "대상을 관통할 초과 확률 +26% (분열)"),
            ("반지", "루비 반지", "화염 저항 +40% (분열)"),
        ):
            with self.subTest(mod=mod):
                res = self._grade(item_class, base, [mod, "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["fractured_floor"])
                self.assertEqual(res["score"]["fractured_floor"],
                                 res["fractured_floor"])
                self.assertIn("분열 하한", res["verdict_reason"])

    def test_fractured_support_and_other_t1_not_c(self):
        for item_class, base, mod in (
            ("목걸이", "호박 목걸이", "모든 능력치 +24 (분열)"),
            ("활", "광신도 활", "민첩 +33 (분열)"),
            ("마법봉", "마법 마법봉", "저주 강도 25% 증가 (분열)"),
        ):
            with self.subTest(mod=mod):
                res = self._grade(item_class, base, [mod, "힘 +5"])
                self.assertEqual(res["grade"], "B")
                self.assertIsNotNone(res["fractured_floor"])

    def test_fractured_dead_and_low_tier_still_c(self):
        for item_class, base, mod in (
            ("목걸이", "호박 목걸이", "발견하는 아이템 희귀도 19% 증가 (분열)"),
            ("활", "광신도 활", "물리 피해 150% 증가 (분열)"),
            ("활", "광신도 활", "민첩 +20 (분열)"),
            ("활", "광신도 활", "물리 피해 165% 증가"),
        ):
            with self.subTest(mod=mod):
                res = self._grade(item_class, base, [mod, "힘 +5"])
                self.assertEqual(res["grade"], "C")
                self.assertIsNone(res["fractured_floor"])

    def test_corrupted_fractured_floor_keeps_blocked_action(self):
        res = self._grade(
            "활", "광신도 활",
            ["물리 피해 165% 증가 (분열)", "힘 +5"],
            tail="\n--------\n타락함",
        )
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["blocked"])
        self.assertIn("판매/경매장 가치만 확인", res["actions"][0])

    def test_dedicated_fractured_floor_and_gate_cap(self):
        # 코어 T2 분열: 감사 42차 코어 T1 하한과 겹치지 않게 T2로 본다.
        jewel = self._grade(
            "주얼", "루비", ["주문 피해 11% 증가 (분열)"], rarity="매직")
        self.assertEqual(jewel["grade"], "B")
        self.assertIsNotNone(jewel["fractured_floor"])
        self.assertIn("분열 하한", jewel["verdict_reason"])
        # 낮은 베이스/잔여 횟수 게이트 상한 C는 분열 하한이 덮지 않는다.
        flask = self._grade(
            "생명력 플라스크", "거인 생명력 플라스크",
            ["회복량 78% 증가 (분열)"], rarity="매직")
        self.assertEqual(flask["grade"], "C")
        self.assertIsNone(flask.get("fractured_floor"))
        tablet = self._grade(
            "서판", "균열 선구자 서판",
            ["잔여 횟수 2회",
             "지도에서 발견하는 아이템의 희귀도 15% 증가 (분열)"],
            rarity="매직")
        self.assertEqual(tablet["grade"], "C")
        self.assertIsNone(tablet.get("fractured_floor"))


class Audit30VariantFallbackTieTests(GraderTestBase):
    """감사 30차: 변형 폴백 해석 줄 수 동률에서 방어% T1이 버려졌다.

    방어구 변형(힘/민첩/지능) 폴백(감사 10차)은 해석된 줄이 더
    많은 변형만 채택했는데, ES 투구에 힘 잡옵션이 붙으면 힘 변형
    (생명력+힘)과 지능 변형(생명력+ES%)이 2줄씩 해석해 동률이라
    ES% T1이 미해석으로 남아 C(버림)였다. 동률에서는 매칭 티어
    점수 합이 높은 변형을 채택한다. 표본 180건 재채점 등급 분포
    (C98/B73/A9)는 불변이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, mods):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(mods)),
            self.rules,
        )

    def test_cross_attribute_junk_does_not_block_defence_percent(self):
        res = self._grade(
            "투구", "위엄의 왕관",
            ["생명력 최대치 +150", "에너지 보호막 120% 증가", "힘 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["variant"], "Helmets_int")
        self.assertNotIn("에너지 보호막 120% 증가", res["unmatched_mods"])

    def test_evasion_helmet_with_intelligence_junk(self):
        res = self._grade(
            "장갑", "가죽 장갑",
            ["생명력 최대치 +150", "회피 120% 증가", "지능 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["variant"], "Gloves_dex")
        self.assertNotIn("회피 120% 증가", res["unmatched_mods"])

    def test_matching_variant_still_wins(self):
        # 힘 변형이 실제로 맞는 아이템은 그대로 힘 변형으로 남는다.
        res = self._grade(
            "투구", "판금 투구",
            ["생명력 최대치 +150", "방어도 120% 증가", "지능 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["variant"], "Helmets_str")
        self.assertEqual(res["unmatched_mods"], [])


class Audit31DuplicateFamilyMergeTests(GraderTestBase):
    """감사 31차: 같은 패밀리 두 줄(일반+하이브리드) 합산이 버려졌다.

    물리 피해% 일반 줄과 물리 피해%+정확도 하이브리드 줄처럼 같은
    패밀리가 두 줄로 붙으면 실제 총합은 합산값인데, 채점은 패밀리별
    최고 티어 1줄만 남겨 물리 피해 100%+80%(합 180%=T1)가 T5
    5점 C(버림)였다. 표본 180건에도 공격 속도 9+11% 화살통 등
    중복 패밀리가 13건 있었다. 단일 수치 줄끼리 합산해 재티어링
    한다. 표본 재채점 분포는 C98/B73/A9 → C98/B72/A10
    (공격 속도 합 20% 화살통 1건 B→A).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, mods):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(mods)),
            self.rules,
        )

    def test_physical_percent_two_lines_sum_to_t1(self):
        res = self._grade(
            "활", "광신도 활",
            ["물리 피해 100% 증가", "물리 피해 80% 증가", "정확도 +200"])
        self.assertEqual(res["grade"], "B")
        merged = [m for m in res["matches"]
                  if m.get("merged_duplicate_family")]
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["tier"], 1)
        self.assertEqual(merged[0]["merged_duplicate_family"]["total"], 180.0)

    def test_life_and_resistance_two_lines_sum(self):
        res = self._grade(
            "투구", "위엄의 왕관",
            ["생명력 최대치 +100", "생명력 최대치 +80"])
        self.assertEqual(res["grade"], "B")
        res = self._grade(
            "반지", "루비 반지",
            ["화염 저항 +30%", "화염 저항 +25%"])
        self.assertEqual(res["grade"], "B")

    def test_single_line_unchanged(self):
        res = self._grade("활", "광신도 활", ["물리 피해 179% 증가", "힘 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertFalse([m for m in res["matches"]
                          if m.get("merged_duplicate_family")])


class Audit32DuplicateRangeMergeTests(GraderTestBase):
    """감사 32차: 플랫 피해 범위 줄 중복 합산이 버려졌다.

    감사 31차 병합은 범위 수치(물리 피해 30~50 추가)를 제외해,
    같은 패밀리 플랫 피해 두 줄(합 55~95)은 최고 티어 1줄만
    채점됐다. 최소·최대를 각각 합산한 평균으로 재티어링한다.
    표본 180건 재채점 분포(C98/B72/A10)는 불변이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, mods):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n시험 아이템\n%s\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n"
            % (item_class, base, "\n".join(mods)),
            self.rules,
        )

    def test_flat_physical_two_range_lines_sum(self):
        res = self._grade(
            "활", "광신도 활",
            ["물리 피해 30~50 추가", "물리 피해 25~45 추가"])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["total_score"], 30)
        merged = [m for m in res["matches"]
                  if m.get("merged_duplicate_family")]
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["tier"], 1)

    def test_single_range_line_unchanged(self):
        res = self._grade(
            "활", "광신도 활", ["물리 피해 30~50 추가", "힘 +5"])
        self.assertEqual(res["total_score"], 22)
        self.assertFalse([m for m in res["matches"]
                          if m.get("merged_duplicate_family")])


class Audit33LifeImplicitFloorTests(GraderTestBase):
    """감사 33차: 생명력 고정 속성이 하한 키워드에 없었다.

    생가죽 허리띠 생명력 최대치 +40(최대 롤) 고정 속성에 명시
    화염 저항 T2가 붙어도 총점 23점 C(버림)였다. 저항·정신력
    고정 속성과 같은 원칙으로 상위 롤(+30 이상)만 기존 명시
    총점 15점 조건 하한 대상으로 인정한다. 표본 180건 재채점
    분포(C98/B72/A10)는 불변이다(고정 속성 표본 없음).
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, implicit, mods):
        return G.grade_item(
            "아이템 종류: 허리띠\n희귀도: 희귀\n시험 아이템\n생가죽 허리띠\n"
            "--------\n%s (고정 속성)\n--------\n아이템 레벨: 82\n--------\n%s\n"
            % (implicit, "\n".join(mods)),
            self.rules,
        )

    def test_high_life_implicit_floor(self):
        res = self._grade("생명력 최대치 +40", ["화염 저항 +40%", "힘 +5"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_low_life_implicit_still_c(self):
        res = self._grade("생명력 최대치 +29", ["화염 저항 +40%", "힘 +5"])
        self.assertEqual(res["grade"], "C")

    def test_life_implicit_weak_explicit_still_c(self):
        res = self._grade("생명력 최대치 +40", ["힘 +5"])
        self.assertEqual(res["grade"], "C")


class Audit34TopBaseImplicitFloorTests(GraderTestBase):
    """감사 34차: 상위 베이스 고정 속성 개념이 하한 목록에 없었다.

    화살통 치명타/화살 속도·쇠뇌 재사용 대기시간 회복 고정 속성은
    명시 코어 T2(22점)와 붙어도 C(버림)였다. 같은 개념이 미해석
    명시 옵션으로 붙으면 가치 키워드 하한으로 B가 되므로, 상위
    베이스 고정 속성으로 실재하는 개념만 좁혀 기존 명시 총점
    15점 조건 하한 대상으로 인정한다. 가치 키워드를 통째로
    재사용하면 호신부 슬롯 1~2개(감사 19차 제외)까지 걸려
    표본 11건이 C→B로 뒤집히므로 그쪽은 제외를 유지한다.
    표본 180건 재채점은 화살 속도 고정 속성 화살통(10엑잘,
    25점) 1건만 C→B로 분포 C98/B72/A10 → C97/B73/A10이다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, cls_name, base, implicit, mods):
        lines = [
            "아이템 종류: %s" % cls_name, "희귀도: 희귀", "시험 아이템", base,
            "--------",
        ]
        if implicit:
            lines += ["%s (고정 속성)" % implicit, "--------"]
        lines += ["아이템 레벨: 82", "--------"] + mods
        return G.grade_item("\n".join(lines), self.rules)

    def test_quiver_crit_implicit_floor(self):
        res = self._grade(
            "화살통", "시험 화살통",
            "공격 치명타 명중 확률 30% 증가", ["공격 속도 12% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_quiver_arrow_speed_implicit_floor(self):
        res = self._grade(
            "화살통", "기민한 화살통",
            "화살 속도 30% 증가", ["공격 속도 12% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_crossbow_cooldown_implicit_floor(self):
        res = self._grade(
            "쇠뇌", "황량한 석궁",
            "재사용 대기시간 회복 속도 25% 증가", ["공격 속도 12% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_no_implicit_still_c(self):
        res = self._grade(
            "화살통", "시험 화살통", None, ["공격 속도 12% 증가"])
        self.assertEqual(res["grade"], "C")

    def test_weak_explicit_still_c(self):
        # 명시 총점 15점 조건 유지 — 고정 속성만으로 후보 폭증 방지.
        res = self._grade(
            "화살통", "시험 화살통",
            "공격 치명타 명중 확률 30% 증가", ["힘 +5"])
        self.assertEqual(res["grade"], "C")

    def test_charm_slot_two_still_c(self):
        # 호신부 슬롯 1~2개는 감사 19차대로 제외 유지.
        res = self._grade(
            "허리띠", "시험 허리띠",
            "호신부 슬롯 2개 보유", ["화염 저항 +40%", "힘 +5"])
        self.assertEqual(res["grade"], "C")


class Audit35RemainingTopBaseImplicitTests(GraderTestBase):
    """감사 35차: 감사 34차 목록에도 top_bases 고정 속성 개념이 남아 있었다.

    스킬 부여·접두/접미 개수·최대 퀄리티(균열 반지)·격노 최대치·
    소환수 피해·반지 속성 부여 가능·원소 주입 수치·균열 추가 파생·
    투사체 2배 고정 속성은 명시 코어 T2(22점)와 붙어도 C(버림)였다.
    같은 개념이 미해석 명시 옵션으로 붙으면 가치 키워드 하한으로
    B가 되므로, 상위 베이스 고정 속성 개념만 좁혀 기존 명시 총점
    15점 조건 하한 대상으로 인정한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, cls_name, base, implicit, mods):
        lines = [
            "아이템 종류: %s" % cls_name, "희귀도: 희귀", "시험 아이템", base,
            "--------",
        ]
        if implicit:
            lines += ["%s (고정 속성)" % implicit, "--------"]
        lines += ["아이템 레벨: 82", "--------"] + mods
        return G.grade_item("\n".join(lines), self.rules)

    def test_granted_skill_implicit_floor(self):
        res = self._grade(
            "창", "우수한 창", "스킬 부여: 창 투척", ["물리 피해 165% 증가"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_affix_count_implicit_floor(self):
        res = self._grade(
            "목걸이", "황혼 목걸이",
            "접두어 속성 부여의 최대 개수 +1개", ["화염 저항 +40%"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_max_quality_implicit_floor(self):
        res = self._grade(
            "반지", "제련된 균열 반지", "최대 퀄리티 +25%", ["화염 저항 +40%"])
        self.assertEqual(res["grade"], "B")
        self.assertIsNotNone(res["score"]["implicit_floor"])

    def test_rage_and_minion_implicit_floor(self):
        for cls_name, base, implicit in (
            ("부적", "마지 부적", "격노 최대치 +10"),
            ("부적", "송곳니 부적", "소환수가 주는 피해 50% 증가"),
        ):
            res = self._grade(cls_name, base, implicit, ["물리 피해 165% 증가"])
            self.assertEqual(res["grade"], "B", implicit)
            self.assertIsNotNone(res["score"]["implicit_floor"], implicit)

    def test_ring_enchantable_and_infusion_implicit_floor(self):
        for cls_name, base, implicit in (
            ("갑옷", "탐욕스러운 사슬옷", "반지 속성 부여 가능"),
            ("갑옷", "비전 의복", "원소 주입 수치 최대치 +1"),
        ):
            res = self._grade(cls_name, base, implicit, ["화염 저항 +40%"])
            self.assertEqual(res["grade"], "B", implicit)

    def test_fissure_and_double_projectile_implicit_floor(self):
        for cls_name, base, implicit in (
            ("육척봉", "면도날 육척봉",
             "균열이 100%의 초과 확률로 1회 추가 파생"),
            ("쇠뇌", "사치스러운 석궁",
             "20% 확률로 합쳐지는 스킬의 투사체 2배"),
        ):
            res = self._grade(cls_name, base, implicit, ["물리 피해 165% 증가"])
            self.assertEqual(res["grade"], "B", implicit)

    def test_weak_explicit_still_c(self):
        # 명시 총점 15점 조건 유지 — 고정 속성만으로 후보 폭증 방지.
        res = self._grade(
            "반지", "제련된 균열 반지", "최대 퀄리티 +25%", ["힘 +5"])
        self.assertEqual(res["grade"], "C")

    def test_charm_slot_two_still_c(self):
        # 호신부 슬롯 1~2개는 감사 19차대로 제외 유지.
        res = self._grade(
            "허리띠", "시험 허리띠",
            "호신부 슬롯 2개 보유", ["화염 저항 +40%", "힘 +5"])
        self.assertEqual(res["grade"], "C")


class PerformanceMemoryAuditTests(GraderTestBase):
    """성능·메모리 재점검: 경계 있는 캐시와 서명 게이트 회귀 방지."""

    def test_text_caches_are_bounded(self):
        for fn in (
            G._normalize_text_ws_cached,
            G._normalized_mod_line_cached,
            G._display_only_kind_cached,
            G._segment_signature_cached,
            G._kr_alias_variants_cached,
            G._is_valuable_unknown_line,
            G._roll_percentile_cached,
            G._compile_segment,
        ):
            self.assertLessEqual(fn.cache_info().maxsize, 4096, fn.__name__)

    def test_alias_variants_return_copy_not_cache(self):
        first = G._kr_alias_variants("정신력 +(47~50)")
        first.append("오염")
        self.assertNotIn("오염", G._kr_alias_variants("정신력 +(47~50)"))

    def test_matcher_index_reuses_lists_and_added_damage_gate(self):
        variant = next(iter(self.rules.classes["Bows"]["variants"]))
        index = self.rules.get_matcher_indexes("Bows", variant)
        self.assertIs(index, self.rules.get_matcher_indexes("Bows", variant))
        self.assertTrue(index["singles_list"])
        self.assertTrue(index["hybrid_list"])
        self.assertTrue(index["added_damage_by_signature"])
        # 서명이 안 맞는 미해석 줄은 추가피해 전수 스캔 없이 None이어야 한다.
        self.assertIsNone(
            G._added_damage_band_crossing(
                index["singles_list"], "알 수 없는 옵션 12%",
                candidates=index["added_damage_by_signature"].get(
                    G._segment_signature("알 수 없는 옵션 12%"), []),
            )
        )

    def test_resistance_totals_skip_and_dual_still_counted(self):
        totals = G.compute_total_resistances({
            "mod_lines": [
                "물리 피해 172% 증가",
                "화염 및 냉기 저항 +16%",
                "+44% to Fire Resistance",
                "모든 저항 +10%",
            ],
            "rune_lines": ["번개 저항 +20% (rune)"],
        })
        self.assertEqual(totals["fire"], 70)
        self.assertEqual(totals["cold"], 26)
        self.assertEqual(totals["lightning"], 30)
        self.assertEqual(totals["chaos"], 10)

    def test_merge_scoring_config_mutation_isolation(self):
        cfg = G.merge_scoring_config(self.rules)
        cfg["slot_family_weights"]["Bows"]["PhysicalDamage"] = 0.01
        cfg["archetype_common"]["core_families"].append("오염")
        fresh = G.merge_scoring_config(self.rules)
        self.assertNotEqual(
            fresh["slot_family_weights"]["Bows"].get("PhysicalDamage"), 0.01)
        self.assertNotIn("오염", fresh["archetype_common"]["core_families"])
        default_cfg = G.merge_scoring_config(None)
        self.assertTrue(default_cfg["slot_family_weights"])
        self.assertTrue(default_cfg["slot_cuts"])
        self.assertIn("core_families", default_cfg["archetype_common"])

    def test_roll_percentile_repeatable(self):
        match = {
            "tier_text_kr": "생명력 +(90—110)",
            "tier_text_en": None,
            "lines": ["생명력 +100"],
            "roll_ranges": None,
        }
        self.assertEqual(G._roll_percentile(match), 0.5)
        self.assertEqual(G._roll_percentile(match), 0.5)



class Audit36EnglishKeywordParityTests(GraderTestBase):
    """감사 36차: 영문 미해석 핵심 옵션이 한국어와 달리 C였다.

    전 패밀리 T1 영문 원문을 다른 슬롯에 붙여 전수 확인한 결과,
    스킬 레벨·정신력·관통·막기 확률·최대 원소 저항·이동 속도·
    동료·저주 강도·원소 주입·충전·투사체 개념에 영문 가치
    키워드가 없어 특수 출처로 붙으면 미해석 0점 C(버림)였다.
    한국어 표기는 이미 전부 B 하한이라 영문만 맞춘다. 방어
    flat·정확도·희귀도처럼 한국어에서도 제외한 넓은 개념은
    영문에서도 제외를 유지한다.
    """

    def _grade_en(self, mod):
        return G.grade_item(
            "Item Class: Gloves\nRarity: Rare\nTest Item\nPlate Gloves\n"
            "--------\nItem Level: 82\n--------\n%s\n+5 to Strength\n" % mod,
            self.rules,
        )

    def test_english_core_concepts_not_discarded(self):
        for mod in (
            "+4 to Level of all Projectile Skills",
            "+61 to Spirit",
            "+26% Surpassing chance to Pierce a target",
            "30% increased Block chance",
            "+2% to all Maximum Elemental Resistances",
            "35% increased Movement Speed",
            "Allies in your Presence deal 119% increased Damage",
            "25% increased Curse Magnitudes",
            "+2 to maximum number of Elemental Infusions",
            "50% chance when you gain a Frenzy Charge to gain an additional Frenzy Charge",
            "Bow Attacks have +200% Surpassing chance to fire an additional Projectile",
            "23% reduced Flask Charges used",
            "56% reduced Duration of Bleeding on You",
        ):
            res = self._grade_en(mod)
            self.assertEqual(res["grade"], "B", mod)
            self.assertIn(mod, res["unmatched_mods"], mod)

    def test_english_broad_concepts_still_c(self):
        # 한국어에서도 제외한 넓은 개념(희귀도 등)은 영문도 제외 유지.
        res = self._grade_en("18% increased Rarity of Items found")
        self.assertEqual(res["grade"], "C")

    def test_english_strong_implicit(self):
        for line in (
            "+2% to all Maximum Elemental Resistances",
            "+3% to maximum Fire Resistance",
            "Enemies take 10% increased Damage",
            "10% reduced Damage taken",
        ):
            self.assertEqual(G._strong_implicit_lines([line]), [line], line)

    def test_beneficial_reduction_wording(self):
        self.assertTrue(G._valuable_unknown_lines(["충전 소모 30% 감소"]))
        self.assertFalse(G._valuable_unknown_lines(["이동 속도 10% 감소"]))
        self.assertFalse(G._valuable_unknown_lines(["10% reduced Movement Speed"]))


class Audit37BeyondBaseImplicitTests(GraderTestBase):
    """감사 37차: 베이스 최대치를 넘는 이동 속도·정신력 고정 속성.

    이동 속도·정신력 고정 속성은 가치 목록에 있어도 명시 총점
    15점 조건에 걸려 명시 옵션이 약하면 C(버림)였다. 룰셋
    top_bases 기준 베이스 고정 속성은 갑옷 이동 속도 5%, 정신력
    flat 갑옷 +(20—30)·목걸이 +(10—15)가 최대라, 이동 속도
    10% 이상·정신력 +31 이상은 타락 등으로 붙은 분리 불가
    가치다. 베이스 범위 안 수치는 기존 15점 조건을 유지한다.
    """

    def _grade_ko(self, item_class, implicit):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n테스트\n\n--------\n"
            "%s (고정 속성)\n--------\n아이템 레벨: 82\n--------\n힘 +5\n"
            % (item_class, implicit),
            self.rules,
        )

    def test_movement_speed_implicit_beyond_base_not_discarded(self):
        res = self._grade_ko("장화", "이동 속도 15% 증가")
        self.assertEqual(res["grade"], "B")
        self.assertIn("고정 속성 하한", res["verdict_reason"])

    def test_spirit_implicit_beyond_base_not_discarded(self):
        res = self._grade_ko("목걸이", "정신력 +50")
        self.assertEqual(res["grade"], "B")
        self.assertIn("고정 속성 하한", res["verdict_reason"])

    def test_base_range_implicit_keeps_15pt_condition(self):
        # 갑옷 베이스 이동 속도 5%·정신력 +30은 베이스 범위라
        # 명시 옵션이 약하면 기존대로 C다(후보 폭증 방지).
        self.assertEqual(
            self._grade_ko("갑옷", "이동 속도 5% 증가")["grade"], "C")
        self.assertEqual(
            self._grade_ko("갑옷", "정신력 +30")["grade"], "C")
        self.assertEqual(
            self._grade_ko("목걸이", "정신력 +15")["grade"], "C")

    def test_english_beyond_base_implicit(self):
        for line in ("15% increased Movement Speed", "+50 to Spirit"):
            self.assertEqual(G._strong_implicit_lines([line]), [line], line)
        for line in ("5% increased Movement Speed", "+30 to Spirit",
                     "12% increased Spirit"):
            self.assertEqual(G._strong_implicit_lines([line]), [], line)


class Audit38BeyondBaseImplicitTests(GraderTestBase):
    """감사 38차: 베이스 최대치 초과 고정 속성을 다른 개념으로 확장.

    감사 37차 원칙(이동 속도·정신력)이 다른 개념에는 적용되지
    않아, 막기 확률 +25%(베이스 최대 +18%)·공격 속도 15%
    (화살통 최대 10%)·치명타 명중 확률 40%(화살통 최대 30%)·
    생명력 최대치 +100(갑옷 최대 +80) 같은 고정 속성은 명시
    옵션이 약하면 0점 C(버림)였다. top_bases 고정 속성 최대치를
    넘는 수치만 강한 고정 속성으로 인정한다.
    """

    def _grade_ko(self, item_class, implicit):
        return G.grade_item(
            "아이템 종류: %s\n희귀도: 희귀\n테스트\n\n--------\n"
            "%s (고정 속성)\n--------\n아이템 레벨: 82\n--------\n힘 +5\n"
            % (item_class, implicit),
            self.rules,
        )

    def test_beyond_base_implicit_not_discarded(self):
        for item_class, implicit in (
            ("목걸이", "막기 확률 +25%"),
            ("화살통", "공격 속도 15% 증가"),
            ("화살통", "공격 치명타 명중 확률 40% 증가"),
            ("갑옷", "생명력 최대치 +100"),
            ("목걸이", "에너지 보호막 최대치 +50"),
            ("육척봉", "정신력 20% 증가"),
            ("활", "투사체 공격 시 50% 확률로 연쇄"),
            ("화살통", "대상을 관통할 초과 확률 +150%"),
            ("목걸이", "공격 시 물리 피해 20~30 추가"),
        ):
            res = self._grade_ko(item_class, implicit)
            self.assertEqual(res["grade"], "B", implicit)
            self.assertIn("고정 속성 하한", res["verdict_reason"], implicit)

    def test_base_range_implicit_not_strong(self):
        # 베이스 최대치 이내 수치는 기존 명시 총점 15점 조건을
        # 유지한다(후보 폭증 방지).
        for line in (
            "막기 확률 +18%",
            "공격 속도 10% 증가",
            "공격 치명타 명중 확률 30% 증가",
            "생명력 최대치 +80",
            "최대 퀄리티 +25%",
            "정신력 12% 증가",
            "공격 시 물리 피해 9~15 추가",
        ):
            self.assertEqual(G._strong_implicit_lines([line]), [], line)

    def test_english_beyond_base_implicit(self):
        for line in (
            "+25% to Block chance",
            "15% increased Attack Speed",
            "+100 to maximum Life",
            "10% increased maximum Life",
        ):
            self.assertEqual(G._strong_implicit_lines([line]), [line], line)
        for line in ("+18% to Block chance", "10% increased Attack Speed"):
            self.assertEqual(G._strong_implicit_lines([line]), [], line)


class Audit39EnglishCommonImplicitTests(GraderTestBase):
    """감사 39차: 영문 일반 고정 속성 하한이 한국어와 달랐다.

    강한 고정 속성과 미해석 키워드는 영문을 맞췄지만(20·36~38차),
    베이스 범위 안 수치에 명시 총점 15점 조건을 거는 일반 고정
    속성 하한은 한국어 키워드만 봐서, 영문 생명력 +40·공격 속도
    10%·정신력 +15·이동 속도 5%·막기 확률 +18% 고정 속성은
    명시 코어 T2(22점)와 붙어도 C(버림)였다. 같은 개념·같은
    15점 조건으로 맞추고, 호신부 슬롯 1~2개와 생명력 flat
    +29 이하 제외는 유지한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _grade(self, item_class, base, implicit, mods):
        lines = [
            "Item Class: %s" % item_class, "Rarity: Rare", "Test Item", base,
            "--------", "%s (implicit)" % implicit, "--------",
            "Item Level: 82", "--------",
        ] + mods
        return G.grade_item("\n".join(lines), self.rules)

    def test_english_common_implicit_floor(self):
        for item_class, base, implicit, mods in (
            ("Belts", "Rawhide Belt", "+40 to maximum Life",
             ["+40% to Fire Resistance", "+5 to Strength"]),
            ("Quivers", "Test Quiver", "10% increased Attack Speed",
             ["12% increased Attack Speed"]),
            ("Quivers", "Test Quiver", "30% increased Critical Hit Chance",
             ["12% increased Attack Speed"]),
            ("Amulets", "Solar Amulet", "+15 to Spirit",
             ["+40% to Fire Resistance"]),
            ("Body Armours", "Corsair Coat", "5% increased Movement Speed",
             ["+40% to Fire Resistance"]),
            ("Quarterstaves", "Test Quarterstaff", "+18% to Block chance",
             ["165% increased Physical Damage"]),
            ("Rings", "Test Ring", "+25% to Fire Resistance",
             ["+40% to Cold Resistance"]),
        ):
            res = self._grade(item_class, base, implicit, mods)
            self.assertEqual(res["grade"], "B", implicit)
            self.assertIsNotNone(res["score"]["implicit_floor"], implicit)

    def test_english_common_implicit_exclusions_still_c(self):
        # 생명력 flat 하위 롤과 호신부 슬롯 2개는 한국어와 같은 제외.
        for item_class, base, implicit, mods in (
            ("Belts", "Rawhide Belt", "+29 to maximum Life",
             ["+40% to Fire Resistance", "+5 to Strength"]),
            ("Belts", "Test Belt", "Has 2 Charm Slots",
             ["+40% to Fire Resistance", "+5 to Strength"]),
        ):
            res = self._grade(item_class, base, implicit, mods)
            self.assertEqual(res["grade"], "C", implicit)

    def test_english_common_implicit_weak_explicit_still_c(self):
        # 명시 총점 15점 조건 유지 — 고정 속성만으로 후보 폭증 방지.
        res = self._grade(
            "Quivers", "Test Quiver", "10% increased Attack Speed",
            ["+5 to Strength"])
        self.assertEqual(res["grade"], "C")

    def test_english_common_implicit_concepts(self):
        for line in (
            "Grants Skill: Spear Throw",
            "+1 to maximum number of Prefix Modifiers",
            "Can be Enchanted with a Ring Enchantment",
            "Minions deal 50% increased Damage",
            "25% increased Cooldown Recovery Rate",
            "+12 to all Attributes",
            "20% increased Mana Regeneration Rate",
            "Enemies can have +1 additional instance of your Poison",
        ):
            self.assertEqual(
                G._valuable_common_implicit_lines([line]), [line], line)
        self.assertEqual(
            G._valuable_common_implicit_lines(["Has 2 Charm Slots"]), [])


class Audit40WeaponDpsFloorTests(GraderTestBase):
    """감사 40차(거짓 음성): 헤더 무기 DPS는 낮은 DPS 상한에만 쓰이고
    하한으로는 안 쓰여, 명시 옵션이 점수표에서 약하게 잡히는 물리
    무기는 총 DPS 675여도 0점 C(버림)였다. 거래소에서는 DPS 구간
    자체가 가격 축이라(활 400대 매물 15~30카오스 실측) 물리 무기
    총 DPS 400 이상은 B 하한으로 남긴다. 주문 무기 DPS와 400 미만은
    기존대로 제외한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _weapon(self, item_class, header, mods, extra=""):
        lines = [
            "아이템 종류: %s" % item_class, "희귀도: 희귀", "시험 무기",
            "--------", header, "--------", "아이템 레벨: 82",
            "--------", mods,
        ]
        if extra:
            lines += ["--------", extra]
        return G.grade_item("\n".join(lines), self.rules)

    def test_high_dps_phys_weapon_floor_b(self):
        res = self._weapon(
            "활", "물리 피해: 300-600\n초당 공격 횟수: 1.50", "힘 +5")
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["weapon_dps_floor"], 675.0)
        self.assertEqual(res["score"]["weapon_dps_floor"], 675.0)
        self.assertIn("무기 DPS 하한", res["verdict_reason"])
        # 쇠뇌·원소 DPS도 같은 하한, 영문 헤더도 동일.
        res = self._weapon(
            "쇠뇌", "물리 피해: 300-600\n초당 공격 횟수: 1.50", "힘 +5")
        self.assertEqual(res["grade"], "B")
        res = self._weapon(
            "활", "원소 피해: 200-400 (화염)\n초당 공격 횟수: 1.50", "힘 +5")
        self.assertEqual(res["grade"], "B")
        res = G.grade_item(
            "Item Class: Bows\nRarity: Rare\nTest Bow\n--------\n"
            "Physical Damage: 300-600\nAttacks per Second: 1.50\n"
            "--------\nItem Level: 82\n--------\n+5 to Strength",
            self.rules)
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["weapon_dps_floor"], 675.0)

    def test_dps_floor_boundary_and_exclusions_still_c(self):
        # 경계 400은 하한, 399와 고베이스+퀄리티 234는 기존대로 C.
        res = self._weapon(
            "활", "물리 피해: 200-600\n초당 공격 횟수: 1.00", "힘 +5")
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["weapon_dps_floor"], 400.0)
        for header in (
            "물리 피해: 198-600\n초당 공격 횟수: 1.00",
            "퀄리티: +20%\n물리 피해: 120-240\n초당 공격 횟수: 1.30",
        ):
            res = self._weapon("활", header, "힘 +5")
            self.assertEqual(res["grade"], "C", header)
            self.assertIsNone(res["weapon_dps_floor"], header)
        # 주문 무기(마법봉)는 DPS가 가치가 아니라 하한 제외.
        res = self._weapon(
            "마법봉", "물리 피해: 300-600\n초당 공격 횟수: 1.50", "힘 +5")
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["weapon_dps_floor"])

    def test_dps_floor_corrupted_and_already_b(self):
        # 타락(제작 잠김)도 판매 가치는 남아 하한 적용, 안내는 판매 전용.
        res = self._weapon(
            "활", "물리 피해: 300-600\n초당 공격 횟수: 1.50", "힘 +5",
            extra="타락됨")
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["weapon_dps_floor"], 675.0)
        self.assertTrue(any("판매/경매장 가치만 확인" in a
                            for a in res["actions"]))
        # 이미 B인 무기는 하한 기록 없이 그대로.
        res = self._weapon(
            "활", "물리 피해: 300-600\n초당 공격 횟수: 1.50",
            "물리 피해 180% 증가")
        self.assertEqual(res["grade"], "B")
        self.assertIsNone(res["weapon_dps_floor"])


class Audit41CraftBaseJunkSlotTests(GraderTestBase):
    """감사 41차(거짓 음성): 무효(dead) 옵션과 가치 없는 미해석 잡옵션이
    하나라도 있으면 제작 베이스 표시가 사라져, 방어 T1 두 개가 붙은
    장갑도 C(버림/상점행)로 안내됐다. 잡옵션은 차지한 칸 수로만 세고
    빈 칸이 기준 이상 남으면 제작 베이스로 본다. 가치 있는 미해석
    옵션은 판정 불가 B 하한이 따로 걸리므로 기존대로 제외한다.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _gloves(self, mods):
        lines = [
            "아이템 종류: 장갑", "희귀도: 희귀", "시험 장갑", "사이렌비늘 장갑",
            "--------", "요구 사항: 레벨 80, 100 지능", "--------",
            "에너지 보호막: 220", "--------", "아이템 레벨: 82", "--------",
        ] + mods
        return G.grade_item("\n".join(lines), self.rules)

    def test_junk_unmatched_and_dead_do_not_block_craft_base(self):
        core = ["에너지 보호막 100% 증가", "에너지 보호막 최대치 +60"]
        # 지능 변형 장갑의 힘 +5는 미해석 잡옵션, 희귀도는 무효 옵션.
        for junk in ("힘 +5", "발견하는 아이템 희귀도 18% 증가"):
            res = self._gloves(core + [junk])
            # 감사 45차: ES 220 헤더(상위 베이스 54의 4배)라 방어
            # 수치 하한으로 B다. 제작 베이스 표시는 그대로 유지.
            self.assertEqual(res["grade"], "B", junk)
            self.assertIsNotNone(res["craft_base"], junk)
            self.assertEqual(res["craft_base"]["core_count"], 2, junk)
            self.assertEqual(res["craft_base"]["occupied_slots"], 3, junk)
            self.assertEqual(res["craft_base"]["empty_slots"], 3, junk)
            self.assertTrue(any("제작 베이스로 보관" in a
                                for a in res["actions"]), junk)

    def test_full_of_junk_is_not_craft_base(self):
        # 잡옵션이 칸을 다 채우면 빈 칸이 없어 제작 베이스가 아니다.
        res = self._gloves([
            "에너지 보호막 100% 증가", "에너지 보호막 최대치 +60",
            "힘 +5", "힘 +6", "힘 +7", "힘 +8",
        ])
        # 제작 베이스는 아니지만 ES 220 헤더 방어 수치 하한(45차)으로
        # 버림이 아니라 B 후보다.
        self.assertEqual(res["grade"], "B")
        self.assertIsNone(res["craft_base"])
        self.assertFalse(any(a.startswith("패스") for a in res["actions"]))

    def test_valuable_unknown_still_excluded_but_floored_b(self):
        # 가치 있는 미해석 옵션은 핵심일 수 있어 제작 베이스에서 빼되,
        # 판정 불가 B 하한으로 버리지 않는다.
        res = self._gloves([
            "에너지 보호막 100% 증가", "에너지 보호막 최대치 +60",
            "모든 스킬 젬 레벨 +1",
        ])
        self.assertEqual(res["grade"], "B")
        self.assertIsNone(res["craft_base"])


class Audit42JewelCoreT1FloorTests(GraderTestBase):
    """감사 42차: 주얼 코어 의사 T1(30점)이 전용 B컷 35에 못 미쳐
    매직 단일 코어·희귀 코어+잡옵션이 구조적으로 C(버림)였다."""

    def jewel(self, mods, rarity="매직", extra=""):
        return G.grade_item(
            "아이템 종류: 주얼\n희귀도: %s\n시험\n에메랄드\n--------\n"
            "아이템 레벨: 82\n--------\n%s\n%s"
            % (rarity, "\n".join(mods), extra),
            self.rules,
        )

    def test_magic_single_core_t1_floored_b(self):
        for mod in ("공격 속도 8% 증가", "주문 피해 12% 증가",
                    "물리 피해 25% 증가"):
            res = self.jewel([mod])
            self.assertEqual(res["total_score"], 30, mod)
            self.assertEqual(res["grade"], "B", mod)
            self.assertEqual(res["jewel_core_floor"], [mod], mod)
            self.assertEqual(res["score"]["jewel_core_floor"], [mod], mod)
            self.assertIn("주얼 코어 T1 하한", res["verdict_reason"], mod)

    def test_rare_core_t1_with_junk_floored_b(self):
        # 힘 +5는 미해석이라 판정 불가 하한이 먼저 걸리지만, 어느
        # 하한이든 코어 T1 희귀 주얼이 C로 버려지지 않는다.
        res = self.jewel(
            ["공격 속도 8% 증가", "힘 +5"], rarity="희귀")
        self.assertEqual(res["grade"], "B")

    def test_core_t2_single_stays_c(self):
        # 코어 T2(22점) 단독은 일반 장비와 같이 승격하지 않는다.
        res = self.jewel(["주문 피해 11% 증가"])
        self.assertEqual(res["total_score"], 22)
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["jewel_core_floor"])

    def test_corrupted_core_t1_floored_b_sale_only(self):
        res = self.jewel(
            ["공격 속도 8% 증가"], rarity="희귀",
            extra="--------\n타락됨\n")
        self.assertEqual(res["grade"], "B")
        self.assertTrue(any("판매/경매장 가치만 확인" in a
                            for a in res["actions"]))


class Audit43DedicatedBaseFloorTests(GraderTestBase):
    """감사 43차: 일반 등급이면 B/A인 전용 베이스(13등급+ 경로석·
    다이아몬드 주얼)가 약한/위험 옵션만으로 C(버림)였다.
    베이스 가치는 옵션과 무관하게 남으므로 B 하한으로 남긴다."""

    def dedicated(self, cls, rarity, base, mods, extra=()):
        lines = ["아이템 종류: %s" % cls, "희귀도: %s" % rarity,
                 "시험", base, "--------", "요구 사항: 레벨 65", "--------"]
        lines += list(extra)
        lines += ["아이템 레벨: 82", "--------"] + list(mods)
        return G.grade_item("\n".join(lines), self.rules)

    def test_high_waystone_danger_only_floored_b(self):
        for tier in (13, 15, 16):
            res = self.dedicated(
                "경로석", "매직", "경로석 (등급 %d)" % tier,
                ["몬스터 피해 30% 증가"],
                extra=["경로석 등급: %d" % tier])
            self.assertEqual(res["grade"], "B", tier)
            self.assertEqual(
                res["base_floor"], "%d등급 경로석 베이스" % tier, tier)
            self.assertEqual(res["score"]["base_floor"], res["base_floor"])
            self.assertIn("베이스 하한", res["verdict_reason"], tier)

    def test_low_waystone_danger_only_stays_c(self):
        res = self.dedicated(
            "경로석", "매직", "경로석 (등급 12)",
            ["몬스터 피해 30% 증가"], extra=["경로석 등급: 12"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["base_floor"])

    def test_diamond_jewel_weak_mods_floored_b(self):
        for rarity, mods in (
                ("매직", ["화염 저항 +15%"]),
                ("희귀", ["화염 저항 +15%", "냉기 저항 +15%"])):
            res = self.dedicated("주얼", rarity, "다이아몬드", mods)
            self.assertEqual(res["grade"], "B", rarity)
            self.assertEqual(res["base_floor"], "다이아몬드 주얼 베이스")

    def test_plain_jewel_base_weak_mods_stays_c(self):
        res = self.dedicated("주얼", "매직", "루비", ["화염 저항 +15%"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["base_floor"])

    def test_flask_and_charm_low_roll_stay_c(self):
        # 플라스크·호신부는 매직 저롤이 흔하고 재굴림이 어려워
        # 후보 폭증 방지 위해 베이스 하한에서 제외한다.
        res = self.dedicated(
            "생명력 플라스크", "매직", "궁극의 생명력 플라스크",
            ["회복량 41% 증가"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["base_floor"])
        res = self.dedicated(
            "호신부", "매직", "황금 호신부", ["지속시간 16% 증가"])
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["base_floor"])

    def test_corrupted_high_waystone_still_floored_b(self):
        # 타락해도 16등급 경로석 자체는 사용/판매 가치가 남아 버리지 않는다.
        res = self.dedicated(
            "경로석", "희귀", "경로석 (등급 16)",
            ["몬스터 피해 30% 증가", "--------", "타락됨"],
            extra=["경로석 등급: 16"])
        self.assertEqual(res["grade"], "B")
        self.assertEqual(res["base_floor"], "16등급 경로석 베이스")


class Audit44PureEnergyShieldFoundationTests(GraderTestBase):
    """감사 44차: 방어 부위 순수 ES는 BaseLocalDefences·
    DefencesPercent 패밀리로 들어오는데 기초 판정이 목걸이 전용
    ES 패밀리명만 봐서 ES T1 장갑이 기초 부족 C 상한에 걸렸다."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def gloves(self, requires, mods):
        lines = ["Item Class: Gloves", "Rarity: Rare", "시험 장갑",
                 "--------", "Requires: %s" % requires, "--------",
                 "Item Level: 82", "--------"] + list(mods)
        return G.grade_item("\n".join(lines), self.rules)

    def test_pure_es_gloves_not_foundation_capped(self):
        for mods in (
            ["에너지 보호막 최대치 +60", "에너지 보호막 100% 증가",
             "화염 저항 +40%"],
            ["에너지 보호막 최대치 +60", "화염 저항 +40%"],
            ["+60 to maximum Energy Shield",
             "100% increased Energy Shield", "+40% to Fire Resistance"],
        ):
            res = self.gloves("Level 80, 101 Int", mods)
            self.assertEqual(res["grade"], "B", mods)
            self.assertNotIn(
                "armour_foundation_sparse", res["score"]["applied_caps"], mods)

    def test_armour_only_gloves_still_foundation_capped(self):
        # 같은 패밀리라도 방어도 변형은 ES 기초가 아니다.
        res = self.gloves(
            "Level 80, 101 Str", ["방어도 +200", "화염 저항 +40%"])
        self.assertEqual(res["grade"], "C")
        self.assertIn(
            "armour_foundation_sparse", res["score"]["applied_caps"])


class Audit45DefenceHeaderFloorTests(GraderTestBase):
    """감사 45차(거짓 음성): 헤더 방어 수치는 낮은 베이스 상한에만
    쓰이고 하한으로는 안 쓰여, 방어도 2000 갑옷·ES 900 갑옷도
    명시 옵션이 약하면 0점 C(버림)였다. 상위 베이스 최대치의
    2.5배 이상이면 방어 구간 가치로 B 하한을 적용한다."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _armour(self, base, header, requires, mods, extra=""):
        lines = [
            "아이템 종류: 갑옷", "희귀도: 희귀", "시험 갑옷", base,
            "--------", header, "--------",
            "요구 사항: %s" % requires, "--------",
            "아이템 레벨: 82", "--------", mods,
        ]
        if extra:
            lines += ["--------", extra]
        return G.grade_item("\n".join(lines), self.rules)

    def test_high_defence_header_floor_b(self):
        res = self._armour(
            "전쟁군주 흉갑", "방어도: 2000 (augmented)",
            "레벨 80, 180 힘", "힘 +10")
        self.assertEqual(res["grade"], "B")
        self.assertGreaterEqual(res["defence_floor"], 2.5)
        self.assertEqual(res["score"]["defence_floor"], res["defence_floor"])
        self.assertIn("방어 수치 하한", res["verdict_reason"])
        # ES 갑옷도 같은 하한.
        res = self._armour(
            "깃털 의복", "에너지 보호막: 900 (augmented)",
            "레벨 80, 180 지능", "힘 +10")
        self.assertEqual(res["grade"], "B")
        self.assertGreaterEqual(res["defence_floor"], 2.5)

    def test_below_threshold_still_c(self):
        # 방어도 1000(상위 베이스의 약 1.8배)은 방어% 한 줄 수준이라 제외.
        res = self._armour(
            "전쟁군주 흉갑", "방어도: 1000 (augmented)",
            "레벨 80, 180 힘", "힘 +10")
        self.assertEqual(res["grade"], "C")
        self.assertIsNone(res["defence_floor"])

    def test_corrupted_and_already_above_b(self):
        res = self._armour(
            "전쟁군주 흉갑", "방어도: 2000 (augmented)",
            "레벨 80, 180 힘", "힘 +10", extra="타락됨")
        self.assertEqual(res["grade"], "B")
        self.assertTrue(any("판매/경매장 가치만 확인" in a
                            for a in res["actions"]))
        # 이미 A인 갑옷은 하한 기록 없이 그대로.
        res = self._armour(
            "전쟁군주 흉갑", "방어도: 2000 (augmented)",
            "레벨 80, 180 힘", "생명력 최대치 +250\n화염 저항 +45%")
        self.assertEqual(res["grade"], "A")
        self.assertIsNone(res["defence_floor"])


class Audit46SupportT2CoreNearMissTests(GraderTestBase):
    """감사 46차(거짓 음성): 코어 T2급(22점)에 서포트 T1이 붙은
    조합도 서포트 단독 B 돌파 금지 절벽에 걸렸다. 허리띠 생명력
    T2+플라스크 회복 속도 T1[서포트] 총점 35가 C(버림)였다.
    코어 B컷-8 이상 + 인정 서포트 T1~T2 + 총점 B컷+5 이상이면
    B 후보로 남긴다. 표본 180건 분포는 불변이다."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def _belt(self, mods):
        txt = "\n".join([
            "아이템 종류: 허리띠", "희귀도: 희귀", "시험 허리띠",
            "--------", "아이템 레벨: 82", "--------", mods,
        ])
        return G.grade_item(txt, self.rules)

    def test_core_t2_plus_support_t1_stays_b(self):
        res = self._belt(
            "생명력 최대치 +150\n"
            "플라스크로 얻는 생명력 회복 속도 30% 증가\n"
            "플라스크로 얻는 마나 회복 속도 30% 증가")
        self.assertEqual(res["grade"], "B")
        self.assertTrue(res["score"]["support_near_miss_b"])
        self.assertNotIn("support_no_breakthrough_b",
                         [c["code"] for c in res["score"]["caps"]])

    def test_weak_core_still_c(self):
        # 코어 T3급(15점)+서포트 T1 다수 총점 24는 기존대로 C.
        txt = "\n".join([
            "아이템 종류: 반지", "희귀도: 희귀", "시험 반지",
            "--------", "아이템 레벨: 82", "--------",
            "생명력 최대치 +90\n마나 최대치 +200\n힘 +40\n민첩 +40",
        ])
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res["score"]["support_near_miss_b"])


class Audit47SherryFTests(GraderTestBase):
    """셰리 판정 F1·F3·F4·F2 회귀."""

    @classmethod
    def setUpClass(cls):
        cls.rules = G.Rules.load(os.path.join(ROOT, "rules", "rules-scoring.json"))

    def test_f1_armour_mana_hybrid_not_es_foundation(self):
        cfg = G.merge_scoring_config(None)
        for lines in (["방어도 80% 증가", "마나 최대치 +60"],
                      ["회피 80% 증가", "마나 최대치 +60"]):
            matches = [{"family": "BaseLocalDefencesAndMana", "tier": 1,
                        "lines": lines}]
            caps = G.armour_foundation_caps(
                "Helmets", "rare", matches, [], [], 0, cfg)
            self.assertEqual([c["code"] for c in caps],
                             ["armour_foundation_sparse"], lines)
        # 순수 ES+마나는 기초 인정.
        matches = [{"family": "BaseLocalDefencesAndMana", "tier": 1,
                    "lines": ["에너지 보호막 80% 증가", "마나 최대치 +60"]}]
        self.assertEqual(G.armour_foundation_caps(
            "Helmets", "rare", matches, [], [], 0, cfg), [])

    def test_f3_weak_core_sum_does_not_open_exception(self):
        # 생명력 T3+저항 T4+T5 합산 24점+서포트 T1이어도 실제 코어
        # T2가 없으면 근접 예외가 열리지 않는다(수정 전 B).
        txt = "\n".join([
            "아이템 종류: 장갑", "희귀도: 희귀", "시험 장갑",
            "--------", "요구 사항: 레벨 80, 101 힘", "--------",
            "아이템 레벨: 82", "--------",
            "생명력 최대치 +110\n화염 저항 +30%\n냉기 저항 +25%\n"
            "힘 +40\n민첩 +40",
        ])
        res = G.grade_item(txt, self.rules)
        self.assertEqual(res["grade"], "C")
        self.assertFalse(res["score"]["support_near_miss_b"])

    def test_f4_f2_hybrid_floor_uses_max_ratio_cap_uses_average(self):
        top = [{"properties": ["방어도: 100", "회피: 100",
                               "에너지 보호막: 100"]}]
        # 2특성: 한 스탯 3배, 다른 스탯 0.5배 → 평균 1.75, 최대 3.
        header2 = {"armour": 300, "evasion": 50}
        self.assertEqual(G.defence_base_ratio(header2, top), 1.75)
        self.assertEqual(G.defence_base_ratio_max(header2, top), 3.0)
        # 3특성도 같은 기준(최대)으로 하한이 열린다.
        header3 = {"armour": 300, "evasion": 50, "energy_shield": 50}
        self.assertLess(G.defence_base_ratio(header3, top), 2.5)
        self.assertEqual(G.defence_base_ratio_max(header3, top), 3.0)
        self.assertEqual(
            G._defence_floor_value(
                G.defence_base_ratio_max(header3, top),
                "Body Armours", ["Body Armours"]), 3.0)


class SampleLogTests(GraderTestBase):
    """Ctrl+C 로컬 표본 로그: 가격 메모 분류·중복 제거·요약."""

    ITEM = "\n".join([
        "아이템 종류: 장화", "희귀도: 희귀", "시험 장화", "강철침 신발",
        "--------", "요구 사항: 레벨 45, 34 민첩", "--------",
        "아이템 레벨: 82", "--------",
        "이동 속도 30% 증가", "생명력 최대치 +110", "화염 저항 +35%",
    ])

    def test_price_note_variants(self):
        cases = [
            ("메모: ~b/o 60 divine", 60, "divine"),
            ("메모: ~price 1.5 exalted", 1.5, "exalted"),
            ("Note: ~b/o 1 chaos", 1, "chaos"),
            ("메모: ~b/o 2 디바인", 2, "divine"),
            ("메모: ~price 10 엑잘", 10, "exalted"),
            ("메모: ~b/o60divine", 60, "divine"),
        ]
        for line, amount, currency in cases:
            price = G.parse_price_note(self.ITEM + "\n--------\n" + line)
            self.assertIsNotNone(price, line)
            self.assertEqual(price["amount"], amount, line)
            self.assertEqual(price["currency"], currency, line)
        self.assertIsNone(G.parse_price_note(self.ITEM))
        self.assertIsNone(G.parse_price_note(self.ITEM + "\n메모: test"))

    def test_listing_vs_drop_record(self):
        res = G.grade_item(self.ITEM, self.rules)
        drop = G.build_sample_record(self.ITEM, res)
        self.assertEqual(drop["source"], "drop")
        self.assertIsNone(drop["price"])
        self.assertEqual(drop["item_level"], 82)
        self.assertIn("raw_text", drop)
        self.assertEqual(drop["indeterminate_reasons"],
                         res.get("indeterminate_reasons") or [])
        self.assertEqual(drop["unmatched_mods"], res.get("unmatched_mods") or [])
        listed_text = self.ITEM + "\n--------\n메모: ~b/o 60 divine"
        listed = G.build_sample_record(listed_text, G.grade_item(listed_text, self.rules))
        self.assertEqual(listed["source"], "listing")
        self.assertEqual(listed["price"]["amount"], 60)
        self.assertEqual(listed["price"]["currency"], "divine")

    def test_non_poe_clipboard_ignored(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "sample-log.jsonl")
            logger = G.SampleLogger(path=path)
            self.assertIsNone(logger.record("비밀번호 hunter2 메모: ~b/o 60 divine", {}))
            self.assertIsNone(logger.record("그냥 복사한 긴 문장입니다. " * 5, {}))
            self.assertFalse(os.path.exists(path))

    def test_dedupe_across_sessions(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "nested", "sample-log.jsonl")
            res = G.grade_item(self.ITEM, self.rules)
            first = G.SampleLogger(path=path)
            self.assertIsNotNone(first.record(self.ITEM, res))
            self.assertIsNone(first.record(self.ITEM, res))
            # 새 세션(새 로거)도 기존 로그 해시를 읽어 중복을 막는다.
            second = G.SampleLogger(path=path)
            self.assertIsNone(second.record(self.ITEM + "\n", res))
            records = G.load_sample_records(path)
            self.assertEqual(len(records), 1)
            # 꺼진 로거는 기록하지 않는다.
            off = G.SampleLogger(path=os.path.join(td, "off.jsonl"), enabled=False)
            self.assertIsNone(off.record(self.ITEM, res))
            self.assertFalse(os.path.exists(os.path.join(td, "off.jsonl")))

    def test_summary_counts_and_candidates(self):
        def rec(grade, source, slot, score, price=None, **kw):
            base = {
                "grade": grade, "source": source, "slot": slot, "score": score,
                "base": "시험 베이스", "item_level": 82, "price": price,
            }
            base.update(kw)
            return base

        records = [
            rec("C", "listing", "Boots", 10, {"amount": 60, "currency": "divine"}),
            rec("C", "listing", "Boots", 25, {"amount": 5, "currency": "divine"}),
            rec("C", "listing", "Gloves", 5, {"amount": 100, "currency": "chaos"}),
            rec("B", "listing", "Boots", 40, {"amount": 1, "currency": "chaos"}),
            rec("B", "listing", "Talismans", 45, {"amount": 15, "currency": "divine"},
                indeterminate=True, verdict_reason="B등급 · 판정 불가",
                raw_text="아이템 종류: 부적\n우두머리 부적 원문"),
            rec("B", "listing", "Boots", 35, {"amount": 1, "currency": "mirror"}),
            rec("B", "listing", "Boots", 33, {"amount": 0.5, "currency": "divine"}),
            rec("B", "drop", "Boots", 38, indeterminate=True,
                indeterminate_reasons=["미등록·미해석 옵션"],
                unmatched_mods=["알 수 없는 옵션 +1"], raw_text="장화 원문"),
            rec("S", "drop", "Bows", 90),
        ]
        summary = G.summarize_samples(records)
        self.assertIn("표본 9개", summary)
        # 슬롯명은 표시 계층에서만 한국어로 바꾼다(기존 영어 저장값 포함).
        self.assertIn("C · 매물 · 장화: 2", summary)
        self.assertIn("B · 드랍 · 장화: 1", summary)
        self.assertNotIn("Boots", summary)
        # 가격 붙은 C는 화폐별로 비싼 순.
        self.assertLess(summary.index("60 divine"), summary.index("5 divine"))
        self.assertIn("100 chaos", summary)
        # divine 1 이상·mirror는 싼 B가 아니라 비싼 B(거짓 음성 후보)로 분리.
        expensive = summary.split("[가격 붙은 B 중 비싼 것")[1].split("[가격 붙은 B 중 싼 것")[0]
        self.assertIn("15 divine", expensive)
        self.assertIn("1 mirror", expensive)
        self.assertIn("잠정 상한", expensive)
        # 비싼 B 상위에는 사유와 기존 로그 raw_text 원문이 붙는다.
        self.assertIn("우두머리 부적 원문", expensive)
        cheap = summary.split("[가격 붙은 B 중 싼 것")[1].split("[판정 불가")[0]
        self.assertIn("1 chaos", cheap)
        self.assertIn("0.5 divine", cheap)
        self.assertNotIn("15 divine", cheap)
        self.assertNotIn("mirror", cheap)
        # 판정 불가 상위에는 사유·미해석 줄·원문이 붙는다.
        self.assertIn("[판정 불가 2개]", summary)
        self.assertIn("미등록·미해석 옵션", summary)
        self.assertIn("알 수 없는 옵션 +1", summary)
        self.assertIn("장화 원문", summary)
        self.assertIn("[경계선 C 1개", summary)
        self.assertIn("표본 0개", G.summarize_samples([]))

    def test_default_path_under_documents(self):
        path = G.default_sample_log_path()
        self.assertEqual(path.name, "sample-log.jsonl")
        self.assertEqual(path.parent.name, "poe2-item-grader")


if __name__ == "__main__":
    unittest.main(verbosity=2)
