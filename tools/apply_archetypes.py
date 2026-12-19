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
    "IncreasedEvasionRating", "ReducedAilmentDuration", "BeltFlaskChargesGained",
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
    "LifeGainedFromEnemyDeath", "ManaGainedFromEnemyDeath", "AilmentEffect",
    "StunDamageIncrease", "ArmourBreak", "MaximumRage", "GloryGeneration",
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
        "MovementVelocity": 2,
        "IncreaseSocketedGemLevel": 2,
        "LocalPhysicalDamagePercent": 2,
        "LocalIncreasedPhysicalDamagePercentAndAccuracyRating": 2,
        "WeaponCasterDamagePrefix": 2,
        "SpellDamage": 2,
        "BaseSpirit": 2,
        "LocalIncreasedSpiritPercent": 2,
    }
    archetypes = build_archetypes()
    for cdata in data["classes"].values():
        cdata["archetypes"] = archetypes
    SCORING_RULES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {SCORING_RULES_PATH} ({len(data['classes'])} classes, Sherry v0.1 archetypes, scoring enabled).")


if __name__ == "__main__":
    main()
