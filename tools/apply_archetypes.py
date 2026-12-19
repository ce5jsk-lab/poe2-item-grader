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
    "EnergyShieldRegeneration", "BaseSpirit",
]

COMMON_SUPPORT = [
    "Strength", "Dexterity", "Intelligence", "AllAttributes", "IncreasedMana",
    "MaximumManaIncreasePercent", "ManaRegeneration", "LifeRegeneration", "StunThreshold",
    "IncreasedEnergyShield", "EnergyShieldPercent", "EvasionRatingPercent",
    "IncreasedEvasionRating", "BeltFlaskChargesGained",
    "BeltCharmChargesGained", "BeltFlaskChargesUsed", "BeltCharmChargesUsed",
    "BeltFlaskRecoveryRate", "FlaskChargeGeneration", "BeltCharmDuration",
    "IncreasedPhysicalDamageReductionRating", "ItemFoundRarityIncrease",
    "ItemFoundRarityIncreasePrefix",
    "IncreasedPhysicalDamageReductionRatingPercent",
    "DefencesPercentAndStunThreshold", "ReducedExtraDamageFromCrits",
]

COMMON_DEAD = [
    "LightRadiusAndAccuracy", "LightRadiusAndManaRegeneration", "LifeGainPerTarget",
    "Thorns", "LocalAttributeRequirements", "MovementVelocityPenalty",
    "LifeGainedFromEnemyDeath", "ManaGainedFromEnemyDeath",
    "ReducedAilmentDuration", "StunDamageIncrease",
]

ATTACK_CORE = [
    "LocalPhysicalDamagePercent", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating",
    "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
    "IncreasedWeaponElementalDamagePercent", "IncreasedAttackSpeed",
    "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier", "IncreaseSocketedGemLevel",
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
    "CriticalStrikeMultiplier", "IncreaseSocketedGemLevel", "IncreasedChaosDamage",
    "FireDamagePercentage", "ColdDamagePercentage", "LightningDamagePercentage",
    "SpellsFire2AdditionalProjectileChance", "IncreasedDecay", "WitheredEffect",
]

SPELL_SUPPORT = [
    "FreezeDamageIncrease", "IgniteChanceIncrease", "ShockChanceIncrease",
    "CurseEffectiveness", "ExposureEffect", "ElementalInfusion",
]

MINION_CORE = [
    "MinionLife", "AllDamage", "LocalIncreasedSpiritPercent",
    "LocalIncreasedSpiritAndMana", "IncreaseSocketedGemLevel",
    "PresenceRadius", "IncreasedCastSpeed",
]

MINION_SUPPORT = [
    "IncreasedAttackSpeed", "CriticalStrikeChanceIncrease", "CriticalStrikeMultiplier",
]


def build_archetypes() -> dict:
    return {
        "attack": {
            "name": "공격",
            "tag": "공격",
            "core_families": COMMON_CORE + ATTACK_CORE,
            "support_families": COMMON_SUPPORT + ATTACK_SUPPORT,
            "dead_families": COMMON_DEAD + [
                "WeaponCasterDamagePrefix", "SpellDamage", "SpellDamageAndMana",
                "IncreasedCastSpeed", "MinionLife",
            ],
        },
        "spell": {
            "name": "주문",
            "tag": "주문",
            "core_families": COMMON_CORE + SPELL_CORE,
            "support_families": COMMON_SUPPORT + SPELL_SUPPORT,
            "dead_families": COMMON_DEAD + [
                "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
                "IncreasedAttackSpeed", "IncreasedAccuracy", "MinionLife",
            ],
        },
        "minion": {
            "name": "소환",
            "tag": "소환",
            "core_families": COMMON_CORE + MINION_CORE,
            "support_families": COMMON_SUPPORT + MINION_SUPPORT,
            "dead_families": COMMON_DEAD + [
                "PhysicalDamage", "FireDamage", "ColdDamage", "LightningDamage",
                "SpellDamage", "WeaponCasterDamagePrefix",
            ],
        },
    }


def main() -> None:
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    scoring = data.setdefault("grading", {}).setdefault("scoring", {})
    scoring["enabled"] = True
    scoring["cuts"] = {"S": 70, "A": 55, "B": 30}
    scoring["resistance_cap"] = 30
    scoring["resistance_families"] = [
        "FireResistance", "ColdResistance", "LightningResistance",
        "ChaosResistance", "AllResistances",
    ]
    scoring["single_core_b_allowlist"] = {
        "MovementVelocity": 1,
        "BaseSpirit": 1,
        "IncreaseSocketedGemLevel": 2,
    }
    scoring["paired_core_gates"] = {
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
        gr["score_engine_v0_2"]["explanation"] = (
            "저항군 상한 30점. 단독 B 예외는 MovementVelocity T1 / BaseSpirit T1 / IncreaseSocketedGemLevel T1~T2만 허용. "
            "이속 T2·물리% T2·주문% T2·스피릿% 전체는 짝 옵션+30점 이상일 때만 B."
        )
    gr.pop("magic_branch", None)
    if "rare" in gr:
        gr["rare"].pop("legacy_note", None)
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
