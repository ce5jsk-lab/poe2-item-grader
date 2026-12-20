#!/usr/bin/env python3
"""Apply Sherry's v0.1 archetypes (Attack / Spell / Minion) and enable scoring in rules/rules-draft.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "rules" / "rules-draft.json"
SCORING_RULES_PATH = ROOT / "rules" / "rules-scoring.json"

COMMON_CORE = [
    "IncreasedLife", "MaximumLifeIncreasePercent", "MovementVelocity", "DefencesPercent",
    "BaseLocalDefences", "BaseLocalDefencesAndLife", "BaseLocalDefencesAndDefencePercent",
    "BaseLocalDefencesAndMana", "FireResistance", "ColdResistance", "LightningResistance",
    "ChaosResistance", "AllResistances", "MaximumResistances", "MaximumChaosResistance",
    "MaximumFireResist", "MaximumColdResist", "MaximumLightningResistance",
    "IncreasedShieldBlockPercentage", "ReducedPhysicalDamageTaken",
    "ArmourAppliesToElementalDamage", "EvasionAppliesToDeflection",
    "EnergyShieldRegeneration", "BaseSpirit", "IncreaseSocketedGemLevel",
]

COMMON_SUPPORT = [
    "Strength", "Dexterity", "Intelligence", "AllAttributes", "IncreasedMana",
    "MaximumManaIncreasePercent", "ManaRegeneration", "LifeRegeneration", "StunThreshold",
    "IncreasedEnergyShield", "EnergyShieldPercent", "EvasionRatingPercent",
    "IncreasedEvasionRating", "BeltFlaskChargesGained",
    "BeltCharmChargesGained", "BeltFlaskChargesUsed", "BeltCharmChargesUsed",
    "BeltFlaskRecoveryRate", "FlaskChargeGeneration", "BeltCharmDuration",
    "IncreasedPhysicalDamageReductionRating",
    "IncreasedPhysicalDamageReductionRatingPercent",
    "DefencesPercentAndStunThreshold", "ReducedExtraDamageFromCrits",
]

COMMON_DEAD = [
    "LightRadiusAndAccuracy", "LightRadiusAndManaRegeneration", "LifeGainPerTarget",
    "Thorns", "LocalAttributeRequirements", "MovementVelocityPenalty",
    "LifeGainedFromEnemyDeath", "ManaGainedFromEnemyDeath",
    "ReducedAilmentDuration", "StunDamageIncrease",
    "ItemFoundRarityIncrease", "ItemFoundRarityIncreasePrefix",
]

ATTACK_CORE = [
    "LocalPhysicalDamagePercent", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
    "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
    "IncreasedWeaponElementalDamagePercent", "IncreasedAttackSpeed",
    "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier",
    "DamageWithWeaponTypeSkill", "AdditionalArrows", "ChanceToPierce",
    "AdditionalAmmo", "AdditionalShadeLimit", "AftershockChance",
    "WarcriesExertAnAdditionalAttack",
    # 1.0 신규 무기 계열: 덫(Traps)·부적(Talismans)
    "TrapCooldownRecoveryWeapon", "TrapGlobalLimit", "DruidShapeshiftEffect",
]

ATTACK_SUPPORT = [
    "IncreasedAccuracy", "ProjectileSpeed", "LifeLeech", "ManaLeech",
    "AilmentEffect",
    "ArmourBreak", "MaximumRage", "GloryGeneration",
    "PercentDamageGoesToMana", "DamageTakenGainedAsLife",
    "AdditionalChargeChance", "GrenadeCooldownUse", "FissureChance", "MaximumDarkness",
]

SPELL_CORE = [
    "WeaponCasterDamagePrefix", "SpellDamage", "SpellDamageAndMana",
    "IncreasedCastSpeed", "SpellCriticalStrikeChanceIncrease",
    "CriticalStrikeMultiplier", "IncreasedChaosDamage",
    "FireDamagePercentage", "ColdDamagePercentage", "LightningDamagePercentage",
    "SpellsFire2AdditionalProjectileChance", "IncreasedDecay", "WitheredEffect",
]

SPELL_SUPPORT = [
    "FreezeDamageIncrease", "IgniteChanceIncrease", "ShockChanceIncrease",
    "CurseEffectiveness", "ExposureEffect", "ElementalInfusion",
]

MINION_CORE = [
    "MinionLife", "AllDamage", "LocalIncreasedSpiritPercent",
    "LocalIncreasedSpiritAndMana",
    "PresenceRadius", "IncreasedCastSpeed",
]

MINION_SUPPORT = [
    "IncreasedAttackSpeed", "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier",
]


def build_archetype_common() -> dict:
    """전 군 공통 유효옵. rules에는 한 번만 저장한다."""
    return {
        "core_families": list(COMMON_CORE),
        "support_families": list(COMMON_SUPPORT),
        "dead_families": list(COMMON_DEAD),
    }


def build_archetypes() -> dict:
    """군별 오버레이만 반환한다. 판정 시 archetype_common과 합쳐진다."""
    return {
        "attack": {
            "name": "공격",
            "tag": "공격",
            "core_families": list(ATTACK_CORE),
            "support_families": list(ATTACK_SUPPORT),
            "dead_families": [
                "WeaponCasterDamagePrefix", "SpellDamage", "SpellDamageAndMana",
                "IncreasedCastSpeed", "MinionLife",
            ],
        },
        "spell": {
            "name": "주문",
            "tag": "주문",
            "core_families": list(SPELL_CORE),
            "support_families": list(SPELL_SUPPORT),
            "dead_families": [
                "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
                "IncreasedAttackSpeed", "IncreasedAccuracy", "MinionLife",
            ],
        },
        "minion": {
            "name": "소환",
            "tag": "소환",
            "core_families": list(MINION_CORE),
            "support_families": list(MINION_SUPPORT),
            "dead_families": [
                "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
                "SpellDamage", "WeaponCasterDamagePrefix",
            ],
        },
    }


def main() -> None:
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    scoring = data.setdefault("grading", {}).setdefault("scoring", {})
    # 재생성 시 기존 rules-scoring.json에만 있는 채점 표(가중치·슬롯 컷 등)를
    # 잃지 않는다(감사 17차). 이 도구가 직접 쓰는 키는 아래에서 덮어쓴다.
    if SCORING_RULES_PATH.exists():
        prev = json.loads(SCORING_RULES_PATH.read_text(encoding="utf-8"))
        for key, value in ((prev.get("grading") or {}).get("scoring") or {}).items():
            scoring.setdefault(key, value)
    scoring["enabled"] = True
    scoring["cuts"] = {"S": 70, "A": 55, "B": 30}
    scoring["resistance_cap"] = 30
    scoring["resistance_families"] = [
        "FireResistance", "ColdResistance", "LightningResistance",
        "ChaosResistance", "AllResistances",
    ]
    # 카오스 저항은 원소 저항 상한에서 분리(2026-12-19 주인님 승인): 상한 대상은 원소만,
    # 카오스는 티어 점수 그대로. resistance_families(카오스 포함)는 S 게이트 계산용 유지.
    scoring["resistance_cap_families"] = [
        "FireResistance", "ColdResistance", "LightningResistance", "AllResistances",
    ]
    # 방어 이중 계산 축소(2026-12-19 셋톡 #253~#263): 방어군(ES·회피·방어도·하이브리드 전체 합산) 최고 1줄만
    # 풀점수, 나머지 0.5배 감쇠 후 합산 상한 45.
    scoring["defence_decay"] = 0.5
    scoring["defence_cap"] = 45
    scoring["defence_families"] = [
        "BaseLocalDefences", "BaseLocalDefencesAndLife", "BaseLocalDefencesAndDefencePercent",
        "BaseLocalDefencesAndMana", "DefencesPercent", "DefencesPercentAndStunThreshold",
        "EnergyShieldPercent", "EvasionRatingPercent", "IncreasedEnergyShield", "IncreasedEvasionRating",
        "IncreasedPhysicalDamageReductionRating", "IncreasedPhysicalDamageReductionRatingPercent",
    ]
    # 저항 스택 보너스: 룬 제외·인챈트 포함 원소 저항 합계 2단계(140/100→+10, 160/110→+20). 카오스 제외(이중 보상 방지).
    # S 상한 게이트: 보너스 제외 코어가 A컷(55) 이상 = 저항 외 코어 25 이상이어야 S 허용.
    scoring["resistance_stack_bonus"] = {
        "enabled": True,
        "exclude_runes": True,
        "include_enchant": True,
        "tiers": [
            {"tier": 2, "min_total": 160, "min_single": 110, "bonus": 20},
            {"tier": 1, "min_total": 140, "min_single": 100, "bonus": 10},
        ],
        "s_min_non_resistance_core": 25,
    }
    scoring["single_core_b_allowlist"] = {
        "MovementVelocity": 1,
        "BaseSpirit": 1,
        "IncreaseSocketedGemLevel": 2,
    }
    scoring["paired_core_gates"] = {
        "MovementVelocity": {
            "apply_from_tier": 2,
            "requires_any": ["IncreasedLife", "FireResistance", "ColdResistance", "LightningResistance",
                             "ChaosResistance", "AllResistances", "BaseLocalDefences", "DefencesPercent",
                             "BaseLocalDefencesAndLife", "BaseLocalDefencesAndDefencePercent",
                             "IncreasedEnergyShield", "EnergyShieldPercent"],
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
            # 정신력 직접 짝(BaseSpirit · LocalIncreasedSpiritAndMana)만 허용. 일반 좋은 옵(시속/미니언생명 등)은 이중 혜택 방지를 위해 제외.
            "requires_any": [
                "BaseSpirit",
                "LocalIncreasedSpiritAndMana",
            ],
            "min_score": 30,
        },
    }

    # Remove legacy grade text from global_rules so scoring is the single source of truth
    gr = data.get("grading", {}).get("global_rules", {})
    if "score_engine_v0_2" in gr:
        gr["score_engine_v0_2"]["single_core_b_allowlist"] = scoring["single_core_b_allowlist"]
        gr["score_engine_v0_2"]["paired_core_gates"] = scoring["paired_core_gates"]
        gr["score_engine_v0_2"]["defence_decay"] = scoring["defence_decay"]
        gr["score_engine_v0_2"]["defence_cap"] = scoring["defence_cap"]
        gr["score_engine_v0_2"]["defence_families"] = scoring["defence_families"]
        gr["score_engine_v0_2"]["resistance_stack_bonus"] = scoring["resistance_stack_bonus"]
        gr["score_engine_v0_2"]["explanation"] = (
            "저항군 상한 30점 + 저항 스택 2단계(룬 제외·인챈트 포함 총합 140/단일 100→+10, 총합 160/단일 110→+20; "
            "보너스로 S가 되려면 저항 외 코어 25 이상). 방어군(ES·회피·방어도·하이브리드 전체 합산)은 최고 1줄만 풀점수, "
            "나머지 0.5배 감쇠 후 합산 상한 45. 단독 B 예외는 MovementVelocity T1 / BaseSpirit T1 / "
            "IncreaseSocketedGemLevel T1~T2만 허용. 이속 T2·물리% T2·주문% T2·스피릿% 전체는 짝 옵션+30점 이상일 때만 B."
        )
    gr.pop("magic_branch", None)
    if "rare" in gr:
        gr["rare"].pop("legacy_note", None)
    scoring["archetype_common"] = build_archetype_common()
    data.setdefault("meta", {})["guide_valid_options"] = {
        "version": "2026-12-20",
        "date": "2026-12-20",
        "source": "docs/guide-valid-options.md",
    }
    archetypes = build_archetypes()
    for cdata in data["classes"].values():
        cdata["archetypes"] = archetypes
    # Clean legacy Sceptres combos/standalone_s that paired LocalIncreasedSpiritPercent with non-spirit mods
    if "Sceptres" in data["classes"]:
        data["classes"]["Sceptres"]["combos"] = [
            {"name": "정신력% + 정신력/마나", "families": ["LocalIncreasedSpiritPercent", "LocalIncreasedSpiritAndMana"]},
            {"name": "소환수 스킬 레벨 + 동료 피해%", "families": ["IncreaseSocketedGemLevel", "AllDamage"]},
            {"name": "동료 피해% + 소환수 생명력%", "families": ["AllDamage", "MinionLife"]},
        ]
        data["classes"]["Sceptres"]["standalone_s"] = [
            s for s in data["classes"]["Sceptres"].get("standalone_s", [])
            if s.get("family") != "LocalIncreasedSpiritPercent"
        ]
    SCORING_RULES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {SCORING_RULES_PATH} ({len(data['classes'])} classes, Sherry v0.1 archetypes, scoring enabled).")


if __name__ == "__main__":
    main()
