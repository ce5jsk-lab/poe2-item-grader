# -*- coding: utf-8 -*-
"""data/classes/*.json + data/essences.json → rules-draft.json / docs/tiers-draft.md 생성.

- 모든 티어·수치·ilvl 은 poe2db.tw/kr 1.0 클래스 페이지(raw 스냅샷)에서 추출한 data/classes 를 그대로 사용한다.
- 규칙(코어 조합·단독 S·매직 분기·등급 컷)은 2026-12-19 셋톡 합의안(제리·투들스·셰리·톰)을 반영한 '초안'이다.
"""
import json
import os
import re
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "classes")
OUT_RULES = os.path.join(ROOT, "rules", "rules-draft.json")
OUT_DOC = os.path.join(ROOT, "docs", "tiers-draft.md")
FETCHED = "2026-12-19 (poe2db.tw/kr 1.0 / 일부 us 페이지)"

# ---------------------------------------------------------------------------
# 1. 클래스(인게임 Item Class) 정의
# ---------------------------------------------------------------------------
# key: rules-draft.json 의 classes 키(인게임 영문 Item Class 표기)
# value: (한글, 카테고리, [variant slug...], [별칭...])
CLASS_DEFS = OrderedDict(
    [
        ("Bows", ("활", "weapon_phys", ["Bows"], ["Bow", "활"])),
        ("Crossbows", ("쇠뇌", "weapon_phys", ["Crossbows"], ["Crossbow", "쇠뇌"])),
        ("Spears", ("창", "weapon_phys", ["Spears"], ["Spear", "창"])),
        ("Quarterstaves", ("육척봉", "weapon_phys", ["Quarterstaves"], ["Quarterstaff", "육척봉"])),
        ("One Hand Swords", ("한손 검", "weapon_phys", ["One_Hand_Swords"], ["One Hand Sword", "한손 검"])),
        ("Two Hand Swords", ("양손 검", "weapon_phys", ["Two_Hand_Swords"], ["Two Hand Sword", "양손 검"])),
        ("One Hand Axes", ("한손 도끼", "weapon_phys", ["One_Hand_Axes"], ["One Hand Axe", "한손 도끼"])),
        ("Two Hand Axes", ("양손 도끼", "weapon_phys", ["Two_Hand_Axes"], ["Two Hand Axe", "양손 도끼"])),
        ("One Hand Maces", ("한손 철퇴", "weapon_phys", ["One_Hand_Maces"], ["One Hand Mace", "한손 철퇴"])),
        ("Two Hand Maces", ("양손 철퇴", "weapon_phys", ["Two_Hand_Maces"], ["Two Hand Mace", "양손 철퇴"])),
        ("Claws", ("클로", "weapon_phys", ["Claws"], ["Claw", "클로"])),
        ("Daggers", ("단검", "weapon_phys", ["Daggers"], ["Dagger", "단검"])),
        ("Flails", ("도리깨", "weapon_phys", ["Flails"], ["Flail", "도리깨"])),
        ("Wands", ("마법봉", "caster", ["Wands"], ["Wand", "마법봉"])),
        ("Staves", ("지팡이", "caster", ["Staves"], ["Staff", "지팡이"])),
        ("Sceptres", ("셉터", "sceptre", ["Sceptres"], ["Sceptre", "셉터"])),
        # 1.0 신규 무기 계열(2026-12-19 poe2db 재확인): 덫(ItemClassesCode TrapTool)·부적(ItemClassesCode Talisman)
        ("Traps", ("덫", "trap", ["Traps"], ["Trap", "TrapTool", "Trap Tool", "함정"])),
        ("Talismans", ("부적", "talisman", ["Talismans"], ["Talisman", "부적"])),
        ("Quivers", ("화살통", "quiver", ["Quivers"], ["Quiver", "화살통"])),
        ("Tower Shields", ("거대 방패", "shield", ["Tower_Shields"], ["Tower Shield", "거대 방패"])),
        ("Targes", ("타지", "shield", ["Targes"], ["Targe", "타지"])),
        ("Bucklers", ("버클러", "shield", ["Bucklers"], ["Buckler", "버클러"])),
        ("Crest Shields", ("문양 방패", "shield", ["Crest_Shields"], ["Crest Shield", "문양 방패"])),
        ("Foci", ("집중구", "focus", ["Foci"], ["Focus", "집중구"])),
        (
            "Gloves",
            (
                "장갑",
                "armour_gloves",
                ["Gloves_str", "Gloves_dex", "Gloves_int", "Gloves_str_dex", "Gloves_str_int", "Gloves_dex_int"],
                ["Glove", "장갑"],
            ),
        ),
        (
            "Boots",
            (
                "장화",
                "armour_boots",
                ["Boots_str", "Boots_dex", "Boots_int", "Boots_str_dex", "Boots_str_int", "Boots_dex_int"],
                ["Boot", "장화"],
            ),
        ),
        (
            "Body Armours",
            (
                "갑옷",
                "armour_body",
                [
                    "Body_Armours_str",
                    "Body_Armours_dex",
                    "Body_Armours_int",
                    "Body_Armours_str_dex",
                    "Body_Armours_str_int",
                    "Body_Armours_dex_int",
                    "Body_Armours_str_dex_int",
                ],
                ["Body Armour", "갑옷"],
            ),
        ),
        (
            "Helmets",
            (
                "투구",
                "armour_helm",
                ["Helmets_str", "Helmets_dex", "Helmets_int", "Helmets_str_dex", "Helmets_str_int", "Helmets_dex_int"],
                ["Helmet", "투구"],
            ),
        ),
        ("Amulets", ("목걸이", "amulet", ["Amulets"], ["Amulet", "목걸이"])),
        ("Rings", ("반지", "ring", ["Rings"], ["Ring", "반지"])),
        ("Belts", ("허리띠", "belt", ["Belts"], ["Belt", "허리띠"])),
    ]
)

# 액세서리/화살통은 요구 레벨이 엔드게임 컷을 대표하지 못하므로 고정 옵션이 좋은 베이스를 직접 지정
TOP_BASE_OVERRIDES = {
    "Amulets": [
        "Stellar_Amulet",
        "Solar_Amulet",
        "Crimson_Amulet",
        "Pearlescent_Amulet",
        "Veridical_Chain",
        "Dusk_Amulet",
        "Gloam_Amulet",
        "Gold_Amulet",
        "Bloodstone_Amulet",
        "Lunar_Amulet",
    ],
    "Rings": [
        "Vitalic_Ring",
        "Pearl_Ring",
        "Amethyst_Ring",
        "Prismatic_Ring",
        "Two-Stone_Ring",
        "Golden_Hoop",
        "Emerald_Ring",
        "Kinetic_Ring",
        "Oneiric_Ring",
        "Unset_Ring",
        "Biostatic_Ring",
        "Refined_Breach_Ring",
        "Breach_Ring",
    ],
    "Belts": [
        "Fine_Belt",
        "Loaded_Belt",
        "Utility_Belt",
        "Heavy_Belt",
        "Stalking_Belt",
        "Mail_Belt",
        "Double_Belt",
    ],
    "Quivers": [
        "Visceral_Quiver",
        "Penetrating_Quiver",
        "Primed_Quiver",
        "Volant_Quiver",
        "Two-Point_Quiver",
        "Serrated_Quiver",
        "Toxic_Quiver",
        "Broadhead_Quiver",
    ],
}

# ---------------------------------------------------------------------------
# 2. 카테고리별 스코어링 설정(초안)
# ---------------------------------------------------------------------------
# core: 핵심(코어) 옵션 패밀리
# support: '죽은 옵션'은 아니지만 단독으로는 코어가 아닌 패밀리(저항·생명·속성 등)
# combos: S/A 판정용 2옵션 조합. 각 원소는 문자열 또는 대안 리스트(OR).
# standalone_s: 조합 없이 1줄만으로 S인 초저확률 옵션 {family, tier<=1, note}
SCORING = {
    "weapon_phys": {
        "core_families": [
            "LocalPhysicalDamagePercent",
            "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
            "PhysicalDamage",
            "IncreasedWeaponElementalDamagePercent",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
            "IncreasedAttackSpeed",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreaseSocketedGemLevel",
        ],
        "support_families": [
            "IncreasedAccuracy",
            "Dexterity",
            "Strength",
            "Intelligence",
            "LifeLeech",
            "ManaLeech",
            "LifeGainedFromEnemyDeath",
            "ManaGainedFromEnemyDeath",
            "StunDamageIncrease",
            "ArmourBreak",
            "AilmentEffect",
            "MaximumRage",
            "GloryGeneration",
        ],
        "combos": [
            {"name": "물리 핵심 2종(물리% + 플랫 물리)", "families": ["LocalPhysicalDamagePercent", "PhysicalDamage"]},
            {
                "name": "물리 하이브리드(물리%+정확도 + 플랫 물리)",
                "families": ["LocalIncreasedPhysicalDamagePercentAndAccuracyRating", "PhysicalDamage"],
            },
            {
                "name": "원소 공격(원소 피해% + 원소 플랫)",
                "families": [
                    "IncreasedWeaponElementalDamagePercent",
                    ["FireDamage", "ColdDamage", "LightningDamage"],
                ],
            },
            {"name": "물리% + 공격 속도", "families": ["LocalPhysicalDamagePercent", "IncreasedAttackSpeed"]},
            {"name": "물리% + 치명타 확률", "families": ["LocalPhysicalDamagePercent", "CriticalStrikeChanceIncrease"]},
            {"name": "물리% + 치명타 피해", "families": ["LocalPhysicalDamagePercent", "CriticalStrikeMultiplier"]},
            {"name": "플랫 물리 + 공격 속도", "families": ["PhysicalDamage", "IncreasedAttackSpeed"]},
            {"name": "원소 피해% + 공격 속도", "families": ["IncreasedWeaponElementalDamagePercent", "IncreasedAttackSpeed"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급"},
            {"family": "LocalPhysicalDamagePercent", "tier": 1, "note": "물리 피해 170~179% T1 — 단독으로도 판매 가치"},
        ],
        "dead_families": [
            "LightRadiusAndAccuracy",
            "LifeGainPerTarget",
            "MovementVelocityPenalty",
            "AdditionalChargeChance",
            "LocalAttributeRequirements",
        ],
    },
    # 덫(ItemClassesCode TrapTool) — 파편 덫 스킬을 부여하는 덫 투척용 무기 계열. 덫 쿨타임 회복·덫 제한이 빌드 메커니즘.
    "trap": {
        "core_families": [
            "LocalPhysicalDamagePercent",
            "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
            "PhysicalDamage",
            "IncreasedWeaponElementalDamagePercent",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
            "IncreasedAttackSpeed",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreaseSocketedGemLevel",
            "TrapCooldownRecoveryWeapon",
            "TrapGlobalLimit",
        ],
        "support_families": [
            "IncreasedAccuracy",
            "Dexterity",
            "Intelligence",
            "LifeLeech",
            "ManaLeech",
            "LifeGainedFromEnemyDeath",
            "ManaGainedFromEnemyDeath",
        ],
        "combos": [
            {"name": "덫 스킬 레벨 + 덫 쿨타임 회복", "families": ["IncreaseSocketedGemLevel", "TrapCooldownRecoveryWeapon"]},
            {"name": "덫 스킬 레벨 + 덫 제한", "families": ["IncreaseSocketedGemLevel", "TrapGlobalLimit"]},
            {"name": "덫 쿨타임 회복 + 덫 제한", "families": ["TrapCooldownRecoveryWeapon", "TrapGlobalLimit"]},
            {"name": "물리 핵심 2종(물리% + 플랫 물리)", "families": ["LocalPhysicalDamagePercent", "PhysicalDamage"]},
            {"name": "물리% + 공격 속도", "families": ["LocalPhysicalDamagePercent", "IncreasedAttackSpeed"]},
            {
                "name": "원소 공격(원소 피해% + 원소 플랫)",
                "families": ["IncreasedWeaponElementalDamagePercent", ["FireDamage", "ColdDamage", "LightningDamage"]],
            },
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "모든 덫 스킬 레벨 +5 (T1, ilvl81, weight 1) — 단독 S급"},
            {"family": "TrapGlobalLimit", "tier": 1, "note": "덫 제한 +2 (T1, ilvl70, weight 1) — 단독 S급"},
            {"family": "TrapCooldownRecoveryWeapon", "tier": 1, "note": "덫 투척 재사용 대기시간 회복 속도 32~38% (T1, ilvl80, weight 1) — 단독 S급"},
        ],
        "dead_families": ["LightRadiusAndAccuracy", "LifeGainPerTarget", "LocalAttributeRequirements"],
    },
    # 부적(ItemClassesCode Talisman) — 근접 무기형 부적. 타격 계열 옵션 + 함성/형태 변환 옵션.
    "talisman": {
        "core_families": [
            "LocalPhysicalDamagePercent",
            "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
            "PhysicalDamage",
            "IncreasedWeaponElementalDamagePercent",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
            "IncreasedAttackSpeed",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreaseSocketedGemLevel",
            "WarcriesExertAnAdditionalAttack",
            "DruidShapeshiftEffect",
        ],
        "support_families": [
            "IncreasedAccuracy",
            "Strength",
            "Intelligence",
            "LifeLeech",
            "ManaLeech",
            "LifeGainedFromEnemyDeath",
            "ManaGainedFromEnemyDeath",
            "StunDamageIncrease",
            "MaximumRage",
            "GloryGeneration",
            "AdditionalChargeChance",
        ],
        "combos": [
            {"name": "물리 핵심 2종(물리% + 플랫 물리)", "families": ["LocalPhysicalDamagePercent", "PhysicalDamage"]},
            {
                "name": "물리 하이브리드(물리%+정확도 + 플랫 물리)",
                "families": ["LocalIncreasedPhysicalDamagePercentAndAccuracyRating", "PhysicalDamage"],
            },
            {
                "name": "원소 공격(원소 피해% + 원소 플랫)",
                "families": ["IncreasedWeaponElementalDamagePercent", ["FireDamage", "ColdDamage", "LightningDamage"]],
            },
            {"name": "물리% + 공격 속도", "families": ["LocalPhysicalDamagePercent", "IncreasedAttackSpeed"]},
            {"name": "물리% + 치명타 확률", "families": ["LocalPhysicalDamagePercent", "CriticalStrikeChanceIncrease"]},
            {"name": "근접 스킬 레벨 + 공격 속도", "families": ["IncreaseSocketedGemLevel", "IncreasedAttackSpeed"]},
            {"name": "형태 변환 보너스% + 공격 속도", "families": ["DruidShapeshiftEffect", "IncreasedAttackSpeed"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "모든 근접 스킬 레벨 +5 (T1, ilvl81, weight 100) — 단독 S급"},
            {"family": "LocalPhysicalDamagePercent", "tier": 1, "note": "물리 피해 170~179% T1 (weight 25) — 단독으로도 판매 가치"},
        ],
        "dead_families": ["LightRadiusAndAccuracy", "LifeGainPerTarget", "LocalAttributeRequirements"],
    },
    "caster": {
        "core_families": [
            "WeaponCasterDamagePrefix",
            "SpellDamageAndMana",
            "IncreasedCastSpeed",
            "SpellCriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreaseSocketedGemLevel",
        ],
        "support_families": [
            "IncreasedMana",
            "ManaRegeneration",
            "Intelligence",
            "ManaGainedFromEnemyDeath",
            "LifeGainedFromEnemyDeath",
            "FreezeDamageIncrease",
            "IgniteChanceIncrease",
            "ShockChanceIncrease",
            "CurseEffectiveness",
            "ExposureEffect",
            "ElementalInfusion",
        ],
        "combos": [
            {"name": "주문 피해 증폭 + 시전 속도", "families": ["WeaponCasterDamagePrefix", "IncreasedCastSpeed"]},
            {
                "name": "주문 피해 증폭 + 주문 치명타 확률",
                "families": ["WeaponCasterDamagePrefix", "SpellCriticalStrikeChanceIncrease"],
            },
            {
                "name": "주문 피해 증폭 + 주문 치명타 피해",
                "families": ["WeaponCasterDamagePrefix", "CriticalStrikeMultiplier"],
            },
            {"name": "시전 속도 + 주문 치명타 확률", "families": ["IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease"]},
            {"name": "주문 피해(하이브리드) + 시전 속도", "families": ["SpellDamageAndMana", "IncreasedCastSpeed"]},
            {"name": "+주문 스킬 레벨 + 시전 속도", "families": ["IncreaseSocketedGemLevel", "IncreasedCastSpeed"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "주문 +스킬 레벨 T1(마법봉 원소 주문 +4@75 / 지팡이 모든 주문 +4·원소 +5@78) — 단독 S급"},
            {"family": "IncreaseSocketedGemLevel", "tier": 2, "note": "모든 주문 스킬 레벨 +3 T2(마법봉 @60 / 지팡이 @55, weight 1) — 실사용 가치는 S급"},
        ],
        "dead_families": [
            "LightRadiusAndManaRegeneration",
            "AdditionalChargeChance",
            "LocalAttributeRequirements",
        ],
    },
    "sceptre": {
        "core_families": [
            "LocalIncreasedSpiritPercent",
            "AllDamage",
            "MinionLife",
            "IncreaseSocketedGemLevel",
            "IncreasedCastSpeed",
            "IncreasedAttackSpeed",
            "PresenceRadius",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
        ],
        "support_families": [
            "IncreasedMana",
            "ManaRegeneration",
            "Intelligence",
            "Strength",
            "LifeRegeneration",
            "AllResistances",
            "LocalIncreasedSpiritAndMana",
            "PhysicalDamage",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
        ],
        "combos": [
            {"name": "정신력% + 정신력/마나", "families": ["LocalIncreasedSpiritPercent", "LocalIncreasedSpiritAndMana"]},
            {"name": "소환수 스킬 레벨 + 동료 피해%", "families": ["IncreaseSocketedGemLevel", "AllDamage"]},
            {"name": "동료 피해% + 소환수 생명력%", "families": ["AllDamage", "MinionLife"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "모든 소환수 스킬 레벨 +4 (T1, ilvl78) — 단독 S급"},
        ],
        "dead_families": ["LightRadiusAndManaRegeneration", "LocalAttributeRequirements"],
    },
    "quiver": {
        "core_families": [
            "DamageWithWeaponTypeSkill",
            "AdditionalArrows",
            "IncreasedAttackSpeed",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "PhysicalDamage",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
            "ChanceToPierce",
            "ProjectileSpeed",
        ],
        "support_families": ["IncreasedAccuracy", "Dexterity", "LifeGainedFromEnemyDeath", "ManaGainedFromEnemyDeath"],
        "combos": [
            {"name": "활 스킬 피해% + 추가 화살", "families": ["DamageWithWeaponTypeSkill", "AdditionalArrows"]},
            {"name": "활 스킬 피해% + 공격 속도", "families": ["DamageWithWeaponTypeSkill", "IncreasedAttackSpeed"]},
            {
                "name": "활 스킬 피해% + 치명타 확률",
                "families": ["DamageWithWeaponTypeSkill", "CriticalStrikeChanceIncrease"],
            },
            {
                "name": "활 스킬 피해% + 치명타 피해",
                "families": ["DamageWithWeaponTypeSkill", "CriticalStrikeMultiplier"],
            },
            {"name": "활 스킬 피해% + 플랫 물리", "families": ["DamageWithWeaponTypeSkill", "PhysicalDamage"]},
            {"name": "추가 화살 + 공격 속도", "families": ["AdditionalArrows", "IncreasedAttackSpeed"]},
        ],
        "standalone_s": [
            {"family": "AdditionalArrows", "tier": 1, "note": "추가 투사체 확률 +41~60% (T1, ilvl80, weight 1) — 초저확률 단독 S급"},
            {"family": "DamageWithWeaponTypeSkill", "tier": 1, "note": "활 스킬로 주는 피해 41~45% 증가 T1(ilvl81) — 단독으로도 S"},
        ],
        "dead_families": ["IncreaseSocketedGemLevel"],
    },
    "shield": {
        "core_families": [
            "IncreasedLife",
            "DefencesPercent",
            "BaseLocalDefences",
            "IncreasedShieldBlockPercentage",
            "MaximumResistances",
            "MaximumChaosResistance",
            "MaximumFireResist",
            "MaximumColdResist",
            "MaximumLightningResistance",
            "ReducedPhysicalDamageTaken",
            "ReducedExtraDamageFromCrits",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "AllResistances",
            "ArmourAppliesToElementalDamage",
            "EvasionAppliesToDeflection",
            "EnergyShieldRegeneration",
        ],
        "support_families": ["Strength", "Dexterity", "Intelligence", "StunThreshold", "LifeRegeneration", "IncreasedMana"],
        "combos": [
            {"name": "생명력 + 막기 확률", "families": ["IncreasedLife", "IncreasedShieldBlockPercentage"]},
            {"name": "생명력 + 저항 최대치", "families": ["IncreasedLife", "MaximumResistances"]},
            {"name": "방어% + 방어도/회피/ES", "families": ["DefencesPercent", "BaseLocalDefences"]},
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance", "AllResistances"]],
            },
            {
                "name": "막기 확률 + 저항 최대치",
                "families": ["IncreasedShieldBlockPercentage", "MaximumResistances"],
            },
            {"name": "생명력 + 받는 물리 피해 감소", "families": ["IncreasedLife", "ReducedPhysicalDamageTaken"]},
        ],
        "standalone_s": [
            {"family": "MaximumResistances", "tier": 1, "note": "모든 원소 저항 최대치 +2% (T1, ilvl81) — 단독 S급"},
        ],
        "dead_families": ["Thorns"],  # StunThreshold는 support(가중치 0.4) — dead와 겹치면 무효 목록이 무시됨(감사 17차)
    },
    "focus": {
        "core_families": [
            "DefencesPercent",
            "BaseLocalDefences",
            "BaseLocalDefencesAndMana",
            "IncreasedCastSpeed",
            "SpellCriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreasedMana",
            "IncreaseSocketedGemLevel",
            "WeaponCasterDamagePrefix",
        ],
        "support_families": [
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "Intelligence",
            "ManaRegeneration",
            "EnergyShieldRegeneration",
        ],
        "combos": [
            {"name": "ES% + ES 최대치", "families": ["DefencesPercent", "BaseLocalDefences"]},
            {"name": "ES% + 시전 속도", "families": ["DefencesPercent", "IncreasedCastSpeed"]},
            {"name": "시전 속도 + 주문 치명타 확률", "families": ["IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease"]},
            {"name": "주문 치명타 확률 + 치명타 피해", "families": ["SpellCriticalStrikeChanceIncrease", "CriticalStrikeMultiplier"]},
            {"name": "ES% + 주문 피해 증폭", "families": ["DefencesPercent", "WeaponCasterDamagePrefix"]},
        ],
        "standalone_s": [],
        "dead_families": ["LightRadiusAndAccuracy", "LocalAttributeRequirements"],
    },
    "armour_helm": {
        "core_families": [
            "IncreasedLife",
            "DefencesPercent",
            "BaseLocalDefences",
            "BaseLocalDefencesAndLife",
            "BaseLocalDefencesAndMana",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "ArmourAppliesToElementalDamage",
            "EvasionAppliesToDeflection",
            "EnergyShieldRegeneration",
            "IncreaseSocketedGemLevel",
            "CriticalStrikeChanceIncrease",
            "IncreasedAccuracy",
        ],
        "support_families": [
            "Strength",
            "Dexterity",
            "Intelligence",
            "LifeRegeneration",
            "StunThreshold",
            "IncreasedMana",
        ],
        "combos": [
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "생명력 + 방어%", "families": ["IncreasedLife", "DefencesPercent"]},
            {"name": "생명력 + 방어도/회피/ES", "families": ["IncreasedLife", "BaseLocalDefences"]},
            {"name": "방어% + 방어도/회피/ES", "families": ["DefencesPercent", "BaseLocalDefences"]},
            {"name": "생명력 + 치명타 확률", "families": ["IncreasedLife", "CriticalStrikeChanceIncrease"]},
            {"name": "방어% + 생명력(하이브리드)", "families": ["DefencesPercent", "BaseLocalDefencesAndLife"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "모든 소환수 스킬 레벨 +2 (T1, ilvl41) — 단독으로는 낮은 확률의 부가 가치"},
        ],
        "dead_families": ["LightRadiusAndAccuracy", "Thorns", "ItemFoundRarityIncrease", "ItemFoundRarityIncreasePrefix"],
    },
    "armour_body": {
        "core_families": [
            "IncreasedLife",
            "DefencesPercent",
            "BaseLocalDefences",
            "BaseLocalDefencesAndDefencePercent",
            "BaseLocalDefencesAndLife",
            "BaseSpirit",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "ArmourAppliesToElementalDamage",
            "EvasionAppliesToDeflection",
            "EnergyShieldRegeneration",
            "LifeRegeneration",
        ],
        "support_families": [
            "Strength",
            "Dexterity",
            "Intelligence",
            "StunThreshold",
            "ReducedAilmentDuration",
            "Thorns",
        ],
        "combos": [
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "생명력 + 방어%", "families": ["IncreasedLife", "DefencesPercent"]},
            {"name": "생명력 + 방어도/회피/ES", "families": ["IncreasedLife", "BaseLocalDefences"]},
            {"name": "방어% + 방어도/회피/ES", "families": ["DefencesPercent", "BaseLocalDefences"]},
            {"name": "생명력 + 정신력", "families": ["IncreasedLife", "BaseSpirit"]},
            {"name": "방어% + 생명력(하이브리드)", "families": ["DefencesPercent", "BaseLocalDefencesAndLife"]},
            {"name": "방어% + 방어도/회피/ES(하이브리드)", "families": ["DefencesPercent", "BaseLocalDefencesAndDefencePercent"]},
        ],
        "standalone_s": [
            {"family": "BaseSpirit", "tier": 1, "note": "정신력 +57~61 (T1, ilvl78) — 갑옷 정신력은 1.0에서 고가"},
        ],
        "dead_families": [],  # Thorns·ReducedAilmentDuration은 support — dead 중복 제거(감사 17차)
    },
    "armour_gloves": {
        "core_families": [
            "IncreasedLife",
            "DefencesPercent",
            "BaseLocalDefences",
            "BaseLocalDefencesAndLife",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "ArmourAppliesToElementalDamage",
            "EvasionAppliesToDeflection",
            "EnergyShieldRegeneration",
            "IncreasedAttackSpeed",
            "CriticalStrikeChanceIncrease",
            "IncreasedAccuracy",
            "IncreaseSocketedGemLevel",
        ],
        "support_families": [
            "Strength",
            "Dexterity",
            "Intelligence",
            "LifeRegeneration",
            "LifeLeech",
            "ManaLeech",
            "PhysicalDamage",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
        ],
        "combos": [
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "생명력 + 방어%", "families": ["IncreasedLife", "DefencesPercent"]},
            {"name": "생명력 + 공격 속도", "families": ["IncreasedLife", "IncreasedAttackSpeed"]},
            {"name": "공격 속도 + 치명타 확률", "families": ["IncreasedAttackSpeed", "CriticalStrikeChanceIncrease"]},
            {"name": "방어% + 방어도/회피/ES", "families": ["DefencesPercent", "BaseLocalDefences"]},
            {"name": "생명력 + 방어도/회피/ES", "families": ["IncreasedLife", "BaseLocalDefences"]},
        ],
        "standalone_s": [
            {"family": "IncreaseSocketedGemLevel", "tier": 1, "note": "모든 근접 스킬 레벨 +2 (T1, ilvl41) — 부가 가치"},
        ],
        "dead_families": ["ItemFoundRarityIncrease", "LifeGainPerTarget"],
    },
    "armour_boots": {
        "core_families": [
            "MovementVelocity",
            "IncreasedLife",
            "DefencesPercent",
            "BaseLocalDefences",
            "DefencesPercentAndStunThreshold",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "StunThreshold",
            "ArmourAppliesToElementalDamage",
            "EvasionAppliesToDeflection",
            "EnergyShieldRegeneration",
            "LifeRegeneration",
        ],
        "support_families": ["Strength", "Dexterity", "Intelligence", "IncreasedMana", "ReducedAilmentDuration"],
        "combos": [
            {"name": "이동 속도 + 생명력", "families": ["MovementVelocity", "IncreasedLife"]},
            {
                "name": "이동 속도 + 원소 저항",
                "families": ["MovementVelocity", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "이동 속도 + 방어%", "families": ["MovementVelocity", "DefencesPercent"]},
            {"name": "이동 속도 + 방어도/회피/ES", "families": ["MovementVelocity", "BaseLocalDefences"]},
            {"name": "생명력 + 원소 저항", "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]]},
        ],
        "standalone_s": [
            {"family": "MovementVelocity", "tier": 1, "note": "이동 속도 35% 증가 (T1, ilvl82) — 단독 S급"},
        ],
        "dead_families": ["ItemFoundRarityIncrease"],  # LifeRegeneration은 core(서포트 강등) — dead 중복 제거(감사 17차)
    },
    "amulet": {
        "core_families": [
            "IncreaseSocketedGemLevel",
            "BaseSpirit",
            "IncreasedLife",
            "AllResistances",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "CriticalStrikeChanceIncrease",
            "CriticalStrikeMultiplier",
            "IncreasedCastSpeed",
            "SpellDamage",
            "MaximumLifeIncreasePercent",
            "MaximumManaIncreasePercent",
            "AllAttributes",
            "IncreasedEnergyShield",
            "EnergyShieldPercent",
            "EvasionRatingPercent",
            "IncreasedPhysicalDamageReductionRatingPercent",
            "PercentDamageGoesToMana",
            "DamageTakenGainedAsLife",
        ],
        "support_families": [
            "Strength",
            "Dexterity",
            "Intelligence",
            "IncreasedMana",
            "ManaRegeneration",
            "LifeRegeneration",
            "IncreasedAccuracy",
            "ItemFoundRarityIncreasePrefix",
            "ItemFoundRarityIncrease",
        ],
        "combos": [
            {"name": "+스킬 레벨 + 정신력", "families": ["IncreaseSocketedGemLevel", "BaseSpirit"]},
            {"name": "+스킬 레벨 + 생명력", "families": ["IncreaseSocketedGemLevel", "IncreasedLife"]},
            {"name": "+스킬 레벨 + 모든 원소 저항", "families": ["IncreaseSocketedGemLevel", "AllResistances"]},
            {"name": "+스킬 레벨 + 치명타 피해", "families": ["IncreaseSocketedGemLevel", "CriticalStrikeMultiplier"]},
            {"name": "정신력 + 생명력", "families": ["BaseSpirit", "IncreasedLife"]},
            {"name": "정신력 + 모든 원소 저항", "families": ["BaseSpirit", "AllResistances"]},
            {"name": "생명력 + 모든 원소 저항", "families": ["IncreasedLife", "AllResistances"]},
            {"name": "생명력% + 모든 원소 저항", "families": ["MaximumLifeIncreasePercent", "AllResistances"]},
            {"name": "시전 속도 + 주문 피해", "families": ["IncreasedCastSpeed", "SpellDamage"]},
            {"name": "치명타 확률 + 치명타 피해", "families": ["CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier"]},
        ],
        "standalone_s": [
            {
                "family": "IncreaseSocketedGemLevel",
                "tier": 1,
                "note": "모든 주문/소환수/근접/투사체 스킬 레벨 +3 (T1, ilvl75) — 단독 S급",
            },
            {"family": "BaseSpirit", "tier": 1, "note": "정신력 +47~50 (T1, ilvl54) — 단독 S급(고수치 정신력)"},
        ],
        "dead_families": [],
    },
    "ring": {
        "core_families": [
            "IncreasedLife",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "AllResistances",
            "IncreasedCastSpeed",
            "PhysicalDamage",
            "FireDamage",
            "ColdDamage",
            "LightningDamage",
            "FireDamagePercentage",
            "ColdDamagePercentage",
            "LightningDamagePercentage",
            "IncreasedChaosDamage",
            "IncreasedAccuracy",
            "Dexterity",
            "Intelligence",
            "Strength",
            "AllAttributes",
            "IncreasedMana",
            "ManaRegeneration",
        ],
        "support_families": [
            "IncreasedEvasionRating",
            "LifeRegeneration",
            "ItemFoundRarityIncreasePrefix",
            "ItemFoundRarityIncrease",
            "LifeLeech",
            "ManaLeech",
        ],
        "combos": [
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "생명력 + 카오스 저항", "families": ["IncreasedLife", "ChaosResistance"]},
            {"name": "생명력 + 모든 원소 저항", "families": ["IncreasedLife", "AllResistances"]},
            {"name": "원소 저항 + 모든 원소 저항", "families": [["FireResistance", "ColdResistance", "LightningResistance"], "AllResistances"]},
            {"name": "시전 속도 + 생명력/마나", "families": ["IncreasedCastSpeed", ["IncreasedMana", "IncreasedLife"]]},
            {"name": "시전 속도 + 번개 플랫", "families": ["IncreasedCastSpeed", "LightningDamage"]},
            {"name": "화염 피해% + 화염 플랫", "families": ["FireDamagePercentage", "FireDamage"]},
            {"name": "냉기 피해% + 냉기 플랫", "families": ["ColdDamagePercentage", "ColdDamage"]},
            {"name": "번개 피해% + 번개 플랫", "families": ["LightningDamagePercentage", "LightningDamage"]},
            {"name": "속성 + 생명력", "families": [["Dexterity", "Intelligence", "Strength", "AllAttributes"], "IncreasedLife"]},
        ],
        "standalone_s": [
            {"family": "IncreasedCastSpeed", "tier": 1, "note": "시전 속도 19~20% (T1, ilvl60, weight 1) — 초저확률 단독 S급"},
            {"family": "ChaosResistance", "tier": 1, "note": "카오스 저항 +24~27% (T1, ilvl81) — 단독으로도 고가"},
        ],
        "dead_families": ["LightRadiusAndManaRegeneration"],
    },
    "belt": {
        "core_families": [
            "IncreasedLife",
            "FireResistance",
            "ColdResistance",
            "LightningResistance",
            "ChaosResistance",
            "BeltFlaskChargesGained",
            "BeltCharmChargesGained",
            "BeltFlaskChargesUsed",
            "BeltCharmChargesUsed",
            "BeltFlaskRecoveryRate",
            "FlaskChargeGeneration",
            "BeltCharmDuration",
            "IncreasedPhysicalDamageReductionRating",
            "StunThreshold",
            "Strength",
            "IncreasedMana",
        ],
        "support_families": ["LifeRegeneration", "Thorns"],
        "combos": [
            {
                "name": "생명력 + 원소 저항",
                "families": ["IncreasedLife", ["FireResistance", "ColdResistance", "LightningResistance"]],
            },
            {"name": "생명력 + 카오스 저항", "families": ["IncreasedLife", "ChaosResistance"]},
            {"name": "생명력 + 호신부 충전량", "families": ["IncreasedLife", "BeltCharmChargesGained"]},
            {"name": "생명력 + 플라스크 충전량", "families": ["IncreasedLife", "BeltFlaskChargesGained"]},
            {"name": "생명력 + 플라스크 회복 속도", "families": ["IncreasedLife", "BeltFlaskRecoveryRate"]},
            {"name": "플라스크 충전 생성 + 플라스크 회복 속도", "families": ["FlaskChargeGeneration", "BeltFlaskRecoveryRate"]},
            {"name": "생명력 + 힘", "families": ["IncreasedLife", "Strength"]},
        ],
        "standalone_s": [
            {"family": "FlaskChargeGeneration", "tier": 1, "note": "플라스크가 1초마다 충전 (0.57~0.62) (T1, ilvl75, weight 1) — 초저확률 단독 S급"},
        ],
        "dead_families": [],  # Thorns는 support — dead 중복 제거(감사 17차)
    },
}

# 에센스 제안 매핑: group 카테고리 → [{slug, name_kr, family, note}]
ESSENCE_BY_CATEGORY = {
    "weapon_phys": [
        ("Greater_Essence_of_Abrasion", "PhysicalDamage", "물리 플랫 추가"),
        ("Greater_Essence_of_Flames", "FireDamage", "화염 플랫 추가"),
        ("Greater_Essence_of_Ice", "ColdDamage", "냉기 플랫 추가"),
        ("Greater_Essence_of_Electricity", "LightningDamage", "번개 플랫 추가"),
        ("Greater_Essence_of_Haste", "IncreasedAttackSpeed", "공격 속도 증가"),
    ],
    "trap": [
        ("Greater_Essence_of_Abrasion", "PhysicalDamage", "물리 플랫 추가"),
        ("Greater_Essence_of_Flames", "FireDamage", "화염 플랫 추가"),
        ("Greater_Essence_of_Ice", "ColdDamage", "냉기 플랫 추가"),
        ("Greater_Essence_of_Electricity", "LightningDamage", "번개 플랫 추가"),
    ],
    "caster": [
        ("Greater_Essence_of_Sorcery", "WeaponCasterDamagePrefix", "주문 피해 증폭"),
        ("Greater_Essence_of_Alacrity", "IncreasedCastSpeed", "시전 속도 증가"),
        ("Greater_Essence_of_Seeking", "SpellCriticalStrikeChanceIncrease", "주문 치명타 확률"),
    ],
    "sceptre": [
        ("Greater_Essence_of_Command", "AllDamage", "동료 피해 증가"),
    ],
    "quiver": [
        ("Greater_Essence_of_Battle", "IncreasedAccuracy", "정확도"),
    ],
    "focus": [
        ("Greater_Essence_of_Sorcery", "WeaponCasterDamagePrefix", "주문 피해 증폭"),
        ("Greater_Essence_of_Alacrity", "IncreasedCastSpeed", "시전 속도 증가"),
    ],
    "shield": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Enhancement", "DefencesPercent", "방어도/회피/ES %"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
        ("Greater_Essence_of_Ruin", "ChaosResistance", "카오스 저항"),
    ],
    "armour_helm": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Enhancement", "DefencesPercent", "방어도/회피/ES %"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
    ],
    "armour_body": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Enhancement", "DefencesPercent", "방어도/회피/ES %"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
    ],
    "armour_gloves": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Enhancement", "DefencesPercent", "방어도/회피/ES %"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
    ],
    "armour_boots": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Enhancement", "DefencesPercent", "방어도/회피/ES %"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
    ],
    "amulet": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
        ("Greater_Essence_of_Ruin", "ChaosResistance", "카오스 저항"),
    ],
    "ring": [
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
        ("Greater_Essence_of_Ruin", "ChaosResistance", "카오스 저항"),
    ],
    "belt": [
        ("Greater_Essence_of_the_Body", "IncreasedLife", "생명력 최대치"),
        ("Greater_Essence_of_Insulation", "FireResistance", "화염 저항"),
        ("Greater_Essence_of_Thawing", "ColdResistance", "냉기 저항"),
        ("Greater_Essence_of_Grounding", "LightningResistance", "번개 저항"),
        ("Greater_Essence_of_Ruin", "ChaosResistance", "카오스 저항"),
    ],
}


def clean_num(s):
    return float(str(s).replace(",", ""))


def load_classes():
    out = {}
    for fn in os.listdir(DATA):
        if not fn.endswith(".json"):
            continue
        rec = json.load(open(os.path.join(DATA, fn), encoding="utf-8"))
        out[rec["slug"]] = rec
    return out


_JUNK_BASE_TAGS = ("DNT", "UNUSED", "TEST", "DEBUG", "PLACEHOLDER", "DUMMY")


def _is_junk_base(base):
    """poe2db 원본에 섞인 미사용(DNT-UNUSED 등) 베이스는 룰셋에 넣지 않는다.

    감사 26차: Staves/Targes 상위 베이스에 DNT-UNUSED 베이스가 들어가
    필터 생성기만 따로 걸러내고 있었다. 생성 단계에서 제외해
    rules-draft/rules-scoring/tiers-draft가 같은 목록을 보게 한다.
    """
    text = " ".join(
        str(base.get(k) or "") for k in ("slug", "name", "name_en")
    ).upper()
    return any(tag in text for tag in _JUNK_BASE_TAGS)


def top_bases_for(canonical, slug, rec):
    bases = [b for b in rec["bases"] if not _is_junk_base(b)]
    by_slug = {b["slug"]: b for b in bases}
    if canonical in TOP_BASE_OVERRIDES:
        out = []
        for s in TOP_BASE_OVERRIDES[canonical]:
            if s in by_slug:
                b = by_slug[s]
                out.append(
                    {
                        "slug": b["slug"],
                        "name_kr": b["name"],
                        "name_en": b.get("name_en"),
                        "req_level": b["req_level"],
                        "implicit": b.get("implicit") or "",
                        "properties": b.get("properties") or [],
                    }
                )
        return out
    normal = [
        b
        for b in bases
        if not b["slug"].startswith(("Runeforged_", "Runemastered_")) and b.get("req_level") is not None
    ]
    if not normal:
        return []
    normal.sort(key=lambda b: (-b["req_level"], b["slug"]))
    sel = normal[:6]
    return [
        {
            "slug": b["slug"],
            "name_kr": b["name"],
            "name_en": b.get("name_en"),
            "req_level": b["req_level"],
            "implicit": _clean_implicit(b.get("implicit") or ""),
            "properties": b.get("properties") or [],
        }
        for b in sel
    ]


def _clean_implicit(s):
    """poe2db 내부 메타 문자열(local weapon implicit hidden ...)은 표시하지 않는다."""
    if not s:
        return ""
    if "implicit hidden" in s.lower():
        return ""
    return s


def build_family_rules(rec):
    """rules용 패밀리 사전: 모든 티어(티어·ilvl·수치·문구) 포함."""
    fams = rec["families"]
    out = {}
    for name, f in fams.items():
        tiers = []
        for t in f["tiers"]:
            tiers.append(
                {
                    "tier": t["tier"],
                    "ilvl": t["ilvl"],
                    "kr": t["text"],
                    "en": t.get("text_en"),
                    "weight": t["weight"],
                }
            )
        out[name] = {
            "gen": f["gen"],
            "tags": f.get("tags") or [],
            "tiers": tiers,
        }
    return out


def compute_ilvl_cut(fam_rules, scoring):
    """핵심 패밀리 기준 T1/T2 컷(최소 ilvl). 카테고리 공통."""
    t1s, t2s = [], []
    for fam in scoring["core_families"]:
        fr = fam_rules.get(fam)
        if not fr or not fr["tiers"]:
            continue
        top = fr["tiers"][0]
        if top["tier"] == 1:
            t1s.append(top["ilvl"])
        t2 = next((x for x in fr["tiers"] if x["tier"] == 2), None)
        if t2:
            t2s.append(t2["ilvl"])
    return {
        "core_t1": max(t1s) if t1s else None,
        "core_t2": max(t2s) if t2s else None,
        "any_t1_min": min(t1s) if t1s else None,
    }


def main():
    classes = load_classes()
    essences = json.load(open(os.path.join(ROOT, "data", "essences.json"), encoding="utf-8"))
    ess_by_slug = {e["slug"]: e for e in essences}

    rules = OrderedDict()
    rules["meta"] = {
        "name": "poe2-item-grader rules draft",
        "version": "0.1.0",
        "generated": "2026-12-19",
        "source": "poe2db.tw/kr 1.0 클래스 페이지(raw/ 스냅샷, " + FETCHED + ")",
        "scope": "전 직업·전 부위 범용 엔드게임 기준 (특정 빌드 편향 배제)",
        "status": "v0.2 — 수치·ilvl·티어는 poe2db 실제 데이터, 등급은 연속식 60% 점수제(저항군 상한 30·단일 코어 B 예외표), 덫·부적 포함",
        "scoring_doc": "docs/scoring-exceptions-v0.2.md",
        "data_files": {
            "classes": "data/classes/<slug>.json (원본 추출물)",
            "essences": "data/essences.json",
            "index": "data/index.json",
        },
    }

    rules["grading"] = {
        # 정본: 연속식 60% 점수제(2026-12-19 셋톡 합의, docs/scoring-exceptions-v0.2.md)
        # S 70+ / A 55+ / B 30+ / 미만 C. 옛 '코어 조합 T1+T1 = S' 기준은 폐기.
        "grades": {
            "S": {
                "label": "시세 검색 후보 (S)",
                "criteria": "연속식 점수제 총점 70점 이상 + 상위 엔드게임 베이스 게이트 통과 (옛 코어 조합 T1+T1 기준 폐기)",
                "action": "시세 검색 후보 — 시세 확인 후 판매 / 엑잘(빈 접두·접미) 제작 판단",
            },
            "A": {
                "label": "시세 검색 후보 (A)",
                "criteria": "연속식 점수제 총점 55~69점 (코어·서포트 인정점 합산, 저항군 상한 30 적용 후)",
                "action": "시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인",
            },
            "B": {
                "label": "애매·보류 (B)",
                "criteria": "연속식 점수제 총점 30~54점, 또는 단일 코어 B 예외표(해당 패밀리 T1~T2) 해당. 필수옵 누락·iLvl 컷·불확정 티어 상한은 최대 B",
                "action": "애매·보류 — 시세 확인 후 패스(버림/상점행) 판단",
            },
            "C": {
                "label": "패스 (C)",
                "criteria": "연속식 점수제 총점 30점 미만 (단일 코어 B 예외표 해당 없음) · 코어 부재",
                "action": "패스 — 버림/상점행",
            },
            "X": {
                "label": "제작 불가(타락/분열)",
                "criteria": "타락함 또는 분열(items): 제작 추천을 끄고 판매/사용 가치만 표시",
                "action": "판매/보관/사용만 — 제왕·에센스·엑잘 추천 안 함",
            },
        },
        "global_rules": {
            "corrupted": {
                "priority": 1,
                "detect": ["타락함", "Corrupted"],
                "effect": "제작 추천 전면 차단(block_crafting=true). 판매/사용 가치만 표시.",
                "reason": "타락 아이템은 제왕·에센스·엑잘이 적용되지 않음",
            },
            "fractured": {
                "priority": 2,
                "detect": ["분열", "Fractured"],
                "effect": "제작 추천 전면 차단(block_crafting=true). 판매/사용 가치만 표시.",
                "reason": "2026-12-19 셋톡 합의: 타락·분열은 제작 추천 자체를 끄고 판매/사용 가치만 보기",
            },
            "score_engine_v0_2": {
                "doc": "docs/scoring-exceptions-v0.2.md",
                "cuts": {"S": 70, "A": 55, "B": 30},
                "resistance_cap": 30,
                "resistance_families": [
                    "FireResistance",
                    "ColdResistance",
                    "LightningResistance",
                    "ChaosResistance",
                    "AllResistances",
                ],
                # 카오스는 원소 저항 상한에서 분리(2026-12-19 주인님 승인)
                "resistance_cap_families": [
                    "FireResistance",
                    "ColdResistance",
                    "LightningResistance",
                    "AllResistances",
                ],
                "single_core_b_allowlist": {
                    "MovementVelocity": 1,
                    "BaseSpirit": 1,
                    "IncreaseSocketedGemLevel": 2,
                },
                "paired_core_gates": {
                    "MovementVelocity": {
                        "apply_from_tier": 2,
                        "requires_any": ["IncreasedLife", "FireResistance", "ColdResistance", "LightningResistance", "ChaosResistance", "AllResistances"],
                        "min_score": 30,
                    },
                    "LocalPhysicalDamagePercent": {
                        "apply_from_tier": 2,
                        "requires_any": ["PhysicalDamage", "IncreasedAttackSpeed", "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier"],
                        "min_score": 30,
                    },
                    "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": {
                        "apply_from_tier": 2,
                        "requires_any": ["PhysicalDamage", "IncreasedAttackSpeed", "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier"],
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
                        "requires_any": ["BaseSpirit", "LocalIncreasedSpiritAndMana"],
                        "min_score": 30,
                    },
                },
                "explanation": "저항군 상한 30점. 단독 B 예외는 MovementVelocity T1 / BaseSpirit T1 / IncreaseSocketedGemLevel T1~T2만 허용. 이속 T2·물리% T2·주문% T2·스피릿% 전체는 짝 옵션+30점 이상일 때만 B.",
            },
            "magic_branch": {
                "note": "점수제 엔진(v0.2) 적용 시 매직도 동일 점수제로 판정한다. 아래 분기는 점수제 룰이 꺼진 호환 경로용.",
                "one_line": {
                    "core_t1": {"grade": "A", "action": "확장(Augment) → 결과 보고 제왕/에센스"},
                    "core_t2": {"grade": "B", "action": "확장(Augment) 후 재평가"},
                    "other": {"grade": "C", "action": "버림/상점행"},
                },
                "two_lines": {
                    "combo_t1_t1_or_t1_t2": {"grade": "S", "action": "제왕(매직→희귀) 또는 에센스"},
                    "core_t1_plus_live": {"grade": "A", "action": "에센스(매직→희귀) 또는 제왕"},
                    "core_t1_plus_dead": {"grade": "B", "action": "제왕 후 재평가(1엑잘 미만이면 버림)"},
                    "other": {"grade": "C", "action": "버림/상점행"},
                },
                "standalone_s": {"grade": "S", "action": "판매/제왕 후보"},
            },
            "rare": {
                "s": "점수제 총점 70+ (상위 엔드게임 베이스 게이트 통과)",
                "a": "점수제 총점 55~69",
                "b": "점수제 총점 30~54 또는 단일 코어 B 예외표(T1~T2) 해당",
                "c": "점수제 총점 30 미만 (예외 해당 없음) / 코어 부재",
                "dead_option": "코어·보조 패밀리 어디에도 속하지 않는 옵션(예: 시야 반경, 허약한 부가 옵션)",
                "legacy_note": "옛 코어 조합 T1+T1 = S 기준은 2026-12-19 v0.2에서 폐기 — 점수제 룰이 꺼진 호환 경로에서만 기존 등급 규칙을 참고한다.",
            },
            "ilvl_gate": {
                "note": "ilvl 게이트는 핵심 패밀리 T1/T2가 열리는 최소 아이템 레벨(core_t1/core_t2). 개별 패밀리 최소 ilvl은 families.tiers[].ilvl 에 그대로 들어 있음.",
                "below_cut": "core_t2 미만이면 상위 티어 조합 불가 → 상한 B (점수제 등급 기준, 내리기만 함)",
            },
            "normal_rarity": {
                "top_base": {"grade": "B", "action": "상위 베이스 보관(에센스/매직 제작용)"},
                "other": {"grade": "C", "action": "버림/상점행"},
            },
        },
    }

    rules["class_index"] = OrderedDict()
    rules["classes"] = OrderedDict()

    for canonical, (kr, category, variant_slugs, aliases) in CLASS_DEFS.items():
        scoring = dict(SCORING[category])
        # 별칭은 순서 유지 중복 제거 — CLASS_DEFS 별칭에 이미 kr이 있어
        # 그대로 붙이면 한국어 별칭이 두 번 들어간다(감사 17차).
        alias_list = list(dict.fromkeys(aliases + [canonical, kr]))
        rules["class_index"][canonical] = {
            "name_kr": kr,
            "category": category,
            "variants": variant_slugs,
            "aliases": alias_list,
        }
        # 변형 전체의 패밀리 합집합으로 이 클래스에 실제로 존재하는 패밀리만 남긴다.
        union = set()
        for slug in variant_slugs:
            union |= set(classes[slug]["families"].keys())
        core_fams = [f for f in scoring["core_families"] if f in union]
        support_fams = [f for f in scoring.get("support_families", []) if f in union]
        combos = []
        for c in scoring.get("combos", []):
            reqs = []
            ok = True
            for req in c["families"]:
                if isinstance(req, list):
                    opts = [o for o in req if o in union]
                    if not opts:
                        ok = False
                        break
                    reqs.append(opts if len(opts) > 1 else opts[0])
                else:
                    if req not in union:
                        ok = False
                        break
                    reqs.append(req)
            if ok:
                combos.append({"name": c["name"], "families": reqs})
        standalone_s = [s for s in scoring.get("standalone_s", []) if s["family"] in union]
        dead_fams = [f for f in scoring.get("dead_families", []) if f in union]

        cls = {
            "name_kr": kr,
            "category": category,
            "aliases": list(alias_list),
            "core_families": core_fams,
            "support_families": support_fams,
            "combos": combos,
            "standalone_s": standalone_s,
            "dead_families": dead_fams,
            "variants": OrderedDict(),
        }
        for slug in variant_slugs:
            rec = classes[slug]
            fam_rules = build_family_rules(rec)
            cut = compute_ilvl_cut(fam_rules, {"core_families": core_fams})
            bases = top_bases_for(canonical, slug, rec)
            base_map = {}
            for b in rec["bases"]:
                if _is_junk_base(b):
                    continue
                if b.get("name_kr"):
                    base_map[b["name_kr"]] = {"slug": b["slug"], "name_en": b.get("name_en")}
                if b.get("name_en"):
                    base_map[b["name_en"]] = {"slug": b["slug"], "name_en": b.get("name_en")}
            cls["variants"][slug] = {
                "name_kr": rec["name_kr"],
                "ilvl_cut": cut,
                "core_families": [f for f in core_fams if f in fam_rules],
                "top_bases": bases,
                "base_names": base_map,
                "families": fam_rules,
            }
        # 에센스 제안(그룹 공통)
        offers = []
        for eslug, family, note in ESSENCE_BY_CATEGORY.get(category, []):
            e = ess_by_slug.get(eslug)
            if e and family in union:
                mods = e["mods"][1:2]
                if category == "trap":
                    # 덫은 에센스 문구의 두 번째 대상 줄('양손 근접 무기, 덫 또는 석궁')을 쓴다.
                    trap_lines = [m for m in e["mods"][1:] if "덫" in m]
                    if trap_lines:
                        mods = trap_lines[:1]
                offers.append(
                    {
                        "slug": eslug,
                        "name_kr": e["name_kr"],
                        "family": family,
                        "note": note,
                        "mods": mods,
                    }
                )
        cls["essence_offers"] = offers
        rules["classes"][canonical] = cls

    rules["essences_note"] = (
        "에센스: 일반/상위 에센스는 매직→희귀 승급 시 확정 옵션 1개 추가, '완벽한' 에센스는 희귀 아이템의 무작위 옵션 1개를 제거하고 확정 옵션으로 보강. "
        "전체 목록은 data/essences.json (poe2db /kr/Essence, 82종)."
    )
    rules["essences"] = essences

    os.makedirs(os.path.dirname(OUT_RULES), exist_ok=True)
    with open(OUT_RULES, "w", encoding="utf-8") as f:
        json.dump(rules, f, ensure_ascii=False, indent=1)
    print("rules written:", OUT_RULES, os.path.getsize(OUT_RULES), "bytes")

    build_doc(rules, classes)
    print("doc written:", OUT_DOC)


# ---------------------------------------------------------------------------
# 문서 생성
# ---------------------------------------------------------------------------
def fmt_range_text(s):
    return s.replace("(", "(").replace(")", ")").strip()


def tier_cell(t):
    if not t:
        return "-"
    return "iLvl %s · %s" % (t["ilvl"], t["kr"] if "kr" in t else t["text"])


def build_doc(rules, classes):
    L = []
    L.append("# PoE2 1.0 전 직업·전 부위 아이템 등급 기준 — 1단계 초안")
    L.append("")
    L.append("- **목적**: 전 직업·전 부위 **범용 엔드게임 가치 기준**으로 매직/희귀 아이템을 S/A/B/C/+타락으로 판정하는 `poe2-item-grader`의 1단계 기준표.")
    L.append("- **데이터 출처**: `poe2db.tw/kr` 1.0 각 클래스 페이지의 `ModsView` 데이터를 2026-12-19에 조회해 `raw/`에 스냅샷, `data/classes/<slug>.json`으로 추출. 영문 표기는 같은 시점 `poe2db.tw/us` 페이지.")
    L.append("- **티어 규칙(poe2db와 동일)**: 같은 (접두/접미 + ModFamily) 그룹 안에서 필요 아이템 레벨(`Level`)을 내림차순 정렬해 **인덱스가 0이면 T1**. 따라서 T1 = 그 그룹의 최고 `ilvl` 요구치, `tiers[].ilvl` = 그 티어가 뜨기 시작하는 **최소 아이템 레벨**.")
    L.append("- **범위**: 무기 16종(활·쇠뇌·창·육척봉·한손/양손 검·도끼·철퇴·클로·단검·도리깨·마법봉·지팡이·셉터) · 1.0 신규 무기 계열 2종(덫 Traps / 부적 Talismans) · 보조장비 6종(화살통·거대 방패·타지·버클러·문양 방패·집중구) · 방어구 4부위×능력치 변형 25종(장갑·장화·갑옷·투구) · 장신구 3종(목걸이·반지·허리띠).")
    L.append("- **미확인**: 이 문서의 수치·티어·ilvl은 전부 poe2db 추출값이다. 시세(1엑잘 기준)·메타 가중치·실거래가는 확인하지 않았으므로 문서에 쓰지 않았다(미확인).")
    L.append("")
    L.append("## 0. 공통 판정 규칙 (연속식 60% 점수제 v0.2, 2026-12-19 셋톡 합의)")
    L.append("")
    L.append("판정 순서: **① 타락/분열 차단 → ② 점수제(코어·서포트 기여점 + 저항 상한 + 단일 코어 예외) → ③ 상한·베이스 게이트 → ④ 추천 행동**.")
    L.append("")
    L.append("정본은 **연속식 60% 점수제 v0.2**(`docs/scoring-exceptions-v0.2.md`): 코어/서포트 기여점 합산으로 S 70+ / A 55+ / B 30+ / 미만 C. 옛 '코어 조합 T1+T1 = S' 기준은 폐기. 저항군 합산 기여점은 30점 상한, 단일 코어 B 예외표(이동 속도·+스킬 레벨·고물리% 등 T1~T2)는 30점 미만이어도 B로 승격, 상한(필수옵 누락·iLvl 컷·불확정 티어)은 최대 B.")
    L.append("")
    L.append("| 등급 | 조건 | 추천 행동 |")
    L.append("|---|---|---|")
    L.append("| **X · 타락함/분열** | `타락함`(Corrupted) 또는 `분열`(Fractured) — 최우선 차단 | 제작 추천 끔. 판매/보관/사용 가치만 |")
    L.append("| **S** | 점수제 총점 **70+** + 상위 엔드게임 베이스 게이트 통과 | 시세 검색 후보 — 시세 확인 후 판매 / 엑잘 제작 판단 |")
    L.append("| **A** | 점수제 총점 **55~69** | 시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인 |")
    L.append("| **B** | 점수제 총점 **30~54** 또는 단일 코어 B 예외표(T1~T2) 해당 | 애매·보류 — 시세 확인 후 패스 판단 |")
    L.append("| **C** | 점수제 총점 **30 미만**(예외 해당 없음) · 코어 부재 | 패스 — 버림/상점행 |")
    L.append("")
    L.append("**매직 1줄/2줄 분기 (점수제 룰이 꺼진 호환 경로)**")
    L.append("")
    L.append("| 매직 | 판정 | 행동 |")
    L.append("|---|---|---|")
    L.append("| 1줄 | 코어 **T1** | **확장(Augment)** → 결과 보고 제왕/에센스 (A, 투자 각) |")
    L.append("| 1줄 | 코어 T2 | 확장 후 재평가 (B) |")
    L.append("| 1줄 | 그 외 | 버림 (C) |")
    L.append("| 2줄 | 코어 조합 T1+T1 / T1+T2 | **제왕(매직→희귀) 또는 에센스** (S) |")
    L.append("| 2줄 | 코어 T1 + 살아있는 2줄 | **에센스(매직→희귀) 또는 제왕** (A) |")
    L.append("| 2줄 | 코어 T1 + 죽은 옵션 | 제왕 후 재평가, 1엑잘 미만이면 버림 (B) |")
    L.append("")
    L.append("**단독 S급(초저확률) 예외 (호환 경로 — 점수제 v0.2에서는 총점 70+와 단일 코어 B 예외표가 우선)**: 아래 단독 옵션 T1은 호환 경로에서 S로 띄운다 — 마법봉·지팡이 `+주문 스킬 레벨 T1`, 셉터 `+소환수 스킬 레벨 T1`, 목걸이 `+스킬 레벨 T1`·`정신력 T1`, 반지 `시전 속도 T1`(weight 1), 화살통 `추가 화살 T1`(weight 1), 허리띠 `플라스크 충전 T1`(weight 1), 방패 `모든 원소 저항 최대치 T1`, 장화 `이동 속도 35% T1` 등 각 부위 표 참조.")
    L.append("")
    L.append("**에센스/제왕 참고**: poe2db `/kr/Essence` 82종 기준 — 일반·상위 에센스는 매직→희귀 승급 + 확정 옵션 1개, **완벽한 에센스**는 희귀의 무작위 옵션 1개를 제거하고 확정 옵션으로 보강(예: 완벽한 마술의 에센스 → 마법봉 모든 주문 스킬 +2 / 지팡이 +3).")
    L.append("")

    order_groups = [
        ("무기", ["Bows", "Crossbows", "Spears", "Quarterstaves", "One Hand Swords", "Two Hand Swords", "One Hand Axes", "Two Hand Axes", "One Hand Maces", "Two Hand Maces", "Claws", "Daggers", "Flails", "Wands", "Staves", "Sceptres"]),
        ("1.0 신규 무기 계열 (덫·부적)", ["Traps", "Talismans"]),
        ("보조 장비", ["Quivers", "Tower Shields", "Targes", "Bucklers", "Crest Shields", "Foci"]),
        ("방어구", ["Helmets", "Body Armours", "Gloves", "Boots"]),
        ("장신구", ["Amulets", "Rings", "Belts"]),
    ]

    sec = 0
    for gname, keys in order_groups:
        L.append("---")
        L.append("")
        L.append("# %s" % gname)
        L.append("")
        for canonical in keys:
            sec += 1
            cls = rules["classes"][canonical]
            variants = cls["variants"]
            L.append("## %d. %s (%s)" % (sec, cls["name_kr"], canonical))
            L.append("")
            # ilvl 컷 요약(변형 공통 or 변형별)
            cuts = []
            for slug, v in variants.items():
                c = v["ilvl_cut"]
                cuts.append((v["name_kr"], c["core_t1"], c["core_t2"]))
            uniq_cuts = set((a, b) for _, a, b in cuts)
            if len(uniq_cuts) == 1:
                a, b = next(iter(uniq_cuts))
                L.append("- **ilvl 컷**: 핵심 T1 **iLvl %s+**, 핵심 T2 **iLvl %s+** (핵심 패밀리 기준 최대 요구치)." % (a, b))
            else:
                L.append("- **ilvl 컷(변형별)**: " + " / ".join("%s T1 %s+·T2 %s+" % (n, a, b) for n, a, b in cuts))
            # top bases
            if len(variants) == 1:
                slug, v = next(iter(variants.items()))
                L.append("")
                L.append("**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)")
                L.append("")
                L.append("| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |")
                L.append("|---|---|---|---|")
                for b in v["top_bases"]:
                    stat = "; ".join(b["properties"]) if b.get("properties") else (b.get("implicit") or "-")
                    if b.get("implicit") and b.get("properties"):
                        stat += " / " + b["implicit"]
                    L.append("| %s | %s | %s | %s |" % (b["name_kr"], b.get("name_en") or b["slug"].replace("_", " "), b["req_level"], stat[:120]))
            else:
                L.append("")
                L.append("**최상위 엔드게임 베이스 (변형별 상위)**")
                L.append("")
                L.append("| 변형 | 한글명 | English | 요구 레벨 | 기본 성능 |")
                L.append("|---|---|---|---|---|")
                for slug, v in variants.items():
                    for b in v["top_bases"][:3]:
                        stat = "; ".join(b["properties"]) if b.get("properties") else (b.get("implicit") or "-")
                        L.append("| %s | %s | %s | %s | %s |" % (v["name_kr"], b["name_kr"], b.get("name_en") or b["slug"].replace("_", " "), b["req_level"], stat[:100]))
            L.append("")
            # 코어 조합
            L.append("**코어 유효 옵션 조합**")
            L.append("")
            for c in cls["combos"]:
                fams = []
                for x in c["families"]:
                    if isinstance(x, list):
                        fams.append(" or ".join(x))
                    else:
                        fams.append(x)
                L.append("- %s: `%s`" % (c["name"], " + ".join(fams)))
            L.append("")
            # 단독 S
            if cls["standalone_s"]:
                L.append("**단독 S급 후보 (T1 기준)**")
                L.append("")
                for s in cls["standalone_s"]:
                    fam = s["family"]
                    want_tier = int(s.get("tier", 1))
                    t1 = None
                    for slug, v in variants.items():
                        fr = v["families"].get(fam)
                        if fr and fr["tiers"]:
                            t1 = next((x for x in fr["tiers"] if x["tier"] == want_tier), fr["tiers"][0])
                            break
                    if t1:
                        L.append("- %s — T%d iLvl %s, `%s` (weight %s) · %s" % (fam, t1["tier"], t1["ilvl"], t1["kr"], t1["weight"], s["note"]))
                    else:
                        L.append("- %s — %s" % (fam, s["note"]))
                L.append("")
            # 매직 분기(부위별 핵심 T1 예시)
            L.append("**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**")
            L.append("")
            ex_t1 = []
            for fam in cls["core_families"]:
                for slug, v in variants.items():
                    fr = v["families"].get(fam)
                    if fr and fr["tiers"] and fr["tiers"][0]["tier"] == 1:
                        ex_t1.append("%s T1: %s (iLvl %s)" % (fam, fr["tiers"][0]["kr"], fr["tiers"][0]["ilvl"]))
                        break
                if len(ex_t1) >= 6:
                    break
            L.append("- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).")
            L.append("- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.")
            L.append("- 이 부위 코어 T1 예: " + " / ".join(ex_t1))
            L.append("")
            # 패밀리 표(전체 주요 패밀리: core+support, 상위 티어)
            L.append("**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**")
            L.append("")
            shown = set()
            # 변형 공통/차이 표시를 위해 slug 순으로 출력(변형 1개면 그냥)
            for fam in cls["core_families"] + cls.get("support_families", []):
                if fam in shown:
                    continue
                # 변형별 tier1/tier2 가져오기(가장 흔한 값 or 변형별 나열)
                rows = []
                for slug, v in variants.items():
                    fr = v["families"].get(fam)
                    if fr and fr["tiers"]:
                        rows.append((slug, fr["tiers"]))
                if not rows:
                    continue
                shown.add(fam)
                if len(rows) == 1:
                    slug, tiers = rows[0]
                    t1 = tiers[0] if tiers[0]["tier"] == 1 else None
                    t2 = next((t for t in tiers if t["tier"] == 2), None)
                    L.append("- **%s** (%s) — T1: %s · T2: %s" % (fam, "접두" if _gen_of(cls, variants[slug], fam) == "prefix" else "접미", _fmt_tier(t1, tiers), _fmt_tier(t2, tiers)))
                else:
                    descs = []
                    for slug, tiers in rows:
                        t1 = tiers[0] if tiers[0]["tier"] == 1 else None
                        t2 = next((t for t in tiers if t["tier"] == 2), None)
                        descs.append((slug, _fmt_tier(t1, tiers), _fmt_tier(t2, tiers)))
                    # 모두 같으면 합쳐 표기
                    if len(set((a, b) for _, a, b in descs)) == 1:
                        _, a, b = descs[0]
                        L.append("- **%s** (공통) — T1: %s · T2: %s" % (fam, a, b))
                    else:
                        L.append("- **%s** (변형별) — " % fam + " ; ".join("%s: %s / %s" % (s, a, b) for s, a, b in descs))
            L.append("")

    L.append("---")
    L.append("")
    L.append("## 부록 A. 범용 패밀리 기준 메모")
    L.append("")
    L.append("- 원소 저항 T1(41~45%)은 **iLvl 82**, T2(36~40%)는 iLvl 71. 카오스 저항 T1(24~27%)은 **iLvl 81**, T2(20~23%)는 68. 모든 원소 저항 T1(17~18%)은 iLvl 80(반지 15~16%는 68).")
    L.append("- 장화 이동 속도: T1 **35% (iLvl 82)**, T2 30% (iLvl 65).")
    L.append("- 물리 무기 `LocalPhysicalDamagePercent`: T1 170~179% (iLvl 82), T2 155~169% (iLvl 75) — 모든 물리 무기 공통.")
    L.append("- 무기 공격 속도(근접 창/육척봉/검/도끼/철퇴): T1 26~28% (iLvl 77, weight 1~400) / 원거리 활·석궁: T1 17~19% (iLvl 37, weight 400).")
    L.append("- 주문 무기 시전 속도: 지팡이 T1 43~48% (iLvl 80), 마법봉 T1 28~30% (iLvl 80).")
    L.append("- `IncreaseSocketedGemLevel` 티어는 같은 패밀리(예: 모든 주문 스킬 +n / 모든 화염 주문 +n)를 poe2db와 같은 규칙으로 합산 정렬한 값이다 — 마법봉 T1=원소 주문 +4(iLvl 75)·모든 주문 +3은 T2(iLvl 60), 지팡이 T1=모든 주문 +4/원소 +5(iLvl 78), 셉터 T1=모든 소환수 +4(iLvl 78), 목걸이 T1=모든 주문·소환수·근접·투사체 +3(iLvl 75).")
    L.append("- `모든 원소 저항 최대치 +2%`(방패 T1, iLvl 81) 와 `카오스 저항 최대치 +3%`(방패 T1, iLvl 81) — 방패 단독 S.")
    L.append("- **티어 밴드 겹침 주의**: `PhysicalDamage`(추가 물리 피해) 패밀리는 인접 티어 수치 범위가 일부 겹친다(예: Bows T1 26~39 / 44~66, T2 21~31 / 36~53). 같은 수치가 두 티어로 읽힐 수 있어 가이더는 더 좋은 티어로 표시하고 경고를 따로 남긴다. 나머지 패밀리는 밴드가 겹치지 않는다.")
    L.append("")
    L.append("## 부록 B. 미확인으로 남긴 항목")
    L.append("")
    L.append("- 실제 거래 시세(1엑잘 기준 컷, 디바인 가격대): **미확인** — 확인하지 않음.")
    L.append("- 특정 직업·빌드별 메타 가중치: **미확인** — 범용 기준만 작성, 빌드 편향 배제.")
    L.append("- 고유 아이템·주얼·플라스크·호신부·방어구 품질(퀄리티) 옵션: **이번 범위 아님(미확인)**.")
    L.append("- 룬벼림(Runeforged)/룬숙련(Runemastered) 베이스의 정확한 생성 규칙·가치: 데이터에는 이름/수치만 있고 생성 조건은 **미확인**.")
    L.append("")

    os.makedirs(os.path.dirname(OUT_DOC), exist_ok=True)
    with open(OUT_DOC, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def _gen_of(cls, variant, fam):
    for s, v in cls["variants"].items():
        fr = v["families"].get(fam)
        if fr:
            return fr["gen"]
    return "prefix"


def _fmt_tier(t, tiers=None):
    """티어 하나를 표시. 같은 티어 번호에 문구가 여러 개(예: IncreaseSocketedGemLevel)면 모두 나열."""
    if not t:
        return "-"
    same = []
    if tiers:
        same = [x for x in tiers if x["tier"] == t["tier"]]
    if len(same) > 1:
        txt = " / ".join(x["kr"] for x in same)
        return "iLvl %s · %s" % (t["ilvl"], txt)
    return "iLvl %s · %s" % (t["ilvl"], t["kr"])


if __name__ == "__main__":
    main()
