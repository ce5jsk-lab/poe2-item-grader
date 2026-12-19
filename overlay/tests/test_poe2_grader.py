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
        text = self.build_item("Flask", "Rare", "Some Flask", 82, ["x 1"])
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
        self.assertEqual(res["grade"], "X")
        self.assertTrue(res["blocked"])
        self.assertIn("타락함", res["reasons"][0])
        # 제작 추천(제왕/에센스/엑잘 후보)이 행동에 나오지 않는다
        for a in res["actions"]:
            self.assertNotIn("후보", a)
        self.assertIn("추천 안 함", res["actions"][0])
        self.assertIn("원본 등급 참고: S", " ".join(res["reasons"]))

    def test_fractured_blocks_crafting(self):
        res = G.grade_item(self.make_good_bow(fractured=True), self.rules)
        self.assertEqual(res["grade"], "X")
        self.assertTrue(res["blocked"])
        self.assertIn("분열", res["reasons"][0])
        self.assertIn("추천 안 함", res["actions"][0])

    def test_korean_타락함_line(self):
        text = self.make_good_bow().replace("Item Class: Bows", "아이템 종류: 활").replace("Rarity: Rare", "희귀도: 희귀")
        text += "\n--------\n타락함"
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "X")
        self.assertTrue(res["blocked"])

    def test_fractured_annotation_on_mod_line(self):
        # 모드 줄 끝에 (fractured) 주석이 붙는 형태도 분열로 잡고, 모드 매칭은 유지한다
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 1) + " (fractured)",
            self.tier_text("Bows", "Bows", "PhysicalDamage", 2, mode="lo"),
        ]
        text = self.build_item("Bows", "Rare", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "X")
        self.assertTrue(res["blocked"])
        self.assertIn("LocalPhysicalDamagePercent", [m["family"] for m in res["matches"]])
        self.assertIn("원본 등급 참고: S", " ".join(res["reasons"]))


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
            self.tier_text("Bows", "Bows", "PhysicalDamage", 2, mode="lo"),
        ]
        text = self.build_item("Bows", "Magic", "Fanatic Bow", 82, mods)
        res = G.grade_item(text, self.rules)
        self.assertEqual(res["grade"], "S")
        self.assertTrue(any("제왕" in a and "에센스" in a for a in res["actions"]))

    def test_magic_two_line_t2_t2_a(self):
        mods = [
            self.tier_text("Bows", "Bows", "LocalPhysicalDamagePercent", 2, mode="lo"),
            self.tier_text("Bows", "Bows", "PhysicalDamage", 2, mode="lo"),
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
            self.tier_text("Bows", "Bows", "PhysicalDamage", 2, mode="lo"),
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
