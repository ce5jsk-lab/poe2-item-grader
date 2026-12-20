# PoE2 1.0 전 직업·전 부위 아이템 등급 기준 — 1단계 초안

> **상태: 2026-12-19 1단계 초안(역사 기록).** 등급 컷은 슬롯별로 분리됐고(무기 S80/A60 등), 주얼·플라스크·호신부·경로석·서판 전용 판정이 추가됐다. 아래 공통 판정 규칙과 범위 서술은 작성 시점 기준이며 현재 정본은 `docs/scoring-exceptions-v0.2.md`와 `docs/guide-valid-options.md`다.


- **목적**: 전 직업·전 부위 **범용 엔드게임 가치 기준**으로 매직/희귀 아이템을 S/A/B/C/+타락으로 판정하는 `poe2-item-grader`의 1단계 기준표.
- **데이터 출처**: `poe2db.tw/kr` 1.0 각 클래스 페이지의 `ModsView` 데이터를 2026-12-19에 조회해 `raw/`에 스냅샷, `data/classes/<slug>.json`으로 추출. 영문 표기는 같은 시점 `poe2db.tw/us` 페이지.
- **티어 규칙(poe2db와 동일)**: 같은 (접두/접미 + ModFamily) 그룹 안에서 필요 아이템 레벨(`Level`)을 내림차순 정렬해 **인덱스가 0이면 T1**. 따라서 T1 = 그 그룹의 최고 `ilvl` 요구치, `tiers[].ilvl` = 그 티어가 뜨기 시작하는 **최소 아이템 레벨**.
- **범위**: 무기 16종(활·쇠뇌·창·육척봉·한손/양손 검·도끼·철퇴·클로·단검·도리깨·마법봉·지팡이·셉터) · 1.0 신규 무기 계열 2종(덫 Traps / 부적 Talismans) · 보조장비 6종(화살통·거대 방패·타지·버클러·문양 방패·집중구) · 방어구 4부위×능력치 변형 25종(장갑·장화·갑옷·투구) · 장신구 3종(목걸이·반지·허리띠).
- **미확인**: 이 문서의 수치·티어·ilvl은 전부 poe2db 추출값이다. 시세(1엑잘 기준)·메타 가중치·실거래가는 확인하지 않았으므로 문서에 쓰지 않았다(미확인).

## 0. 공통 판정 규칙 (연속식 60% 점수제 v0.2, 2026-12-19 셋톡 합의)

판정 순서: **① 타락/분열 차단 → ② 점수제(코어·서포트 기여점 + 저항 상한 + 단일 코어 예외) → ③ 상한·베이스 게이트 → ④ 추천 행동**.

정본은 **연속식 60% 점수제 v0.2**(`docs/scoring-exceptions-v0.2.md`): 코어/서포트 기여점 합산으로 S 70+ / A 55+ / B 30+ / 미만 C. 옛 '코어 조합 T1+T1 = S' 기준은 폐기. 저항군 합산 기여점은 30점 상한, 단일 코어 B 예외표(이동 속도·+스킬 레벨·고물리% 등 T1~T2)는 30점 미만이어도 B로 승격, 상한(필수옵 누락·iLvl 컷·불확정 티어)은 최대 B.

| 등급 | 조건 | 추천 행동 |
|---|---|---|
| **X · 타락함/분열** | `타락함`(Corrupted) 또는 `분열`(Fractured) — 최우선 차단 | 제작 추천 끔. 판매/보관/사용 가치만 |
| **S** | 점수제 총점 **70+** + 상위 엔드게임 베이스 게이트 통과 | 시세 검색 후보 — 시세 확인 후 판매 / 엑잘 제작 판단 |
| **A** | 점수제 총점 **55~69** | 시세 검색 후보 — 엑잘/완벽한 에센스 제작 판단 · 판매 시세 확인 |
| **B** | 점수제 총점 **30~54** 또는 단일 코어 B 예외표(T1~T2) 해당 | 애매·보류 — 시세 확인 후 패스 판단 |
| **C** | 점수제 총점 **30 미만**(예외 해당 없음) · 코어 부재 | 패스 — 버림/상점행 |

**매직 1줄/2줄 분기 (점수제 룰이 꺼진 호환 경로)**

| 매직 | 판정 | 행동 |
|---|---|---|
| 1줄 | 코어 **T1** | **확장(Augment)** → 결과 보고 제왕/에센스 (A, 투자 각) |
| 1줄 | 코어 T2 | 확장 후 재평가 (B) |
| 1줄 | 그 외 | 버림 (C) |
| 2줄 | 코어 조합 T1+T1 / T1+T2 | **제왕(매직→희귀) 또는 에센스** (S) |
| 2줄 | 코어 T1 + 살아있는 2줄 | **에센스(매직→희귀) 또는 제왕** (A) |
| 2줄 | 코어 T1 + 죽은 옵션 | 제왕 후 재평가, 1엑잘 미만이면 버림 (B) |

**단독 S급(초저확률) 예외 (호환 경로 — 점수제 v0.2에서는 총점 70+와 단일 코어 B 예외표가 우선)**: 아래 단독 옵션 T1은 호환 경로에서 S로 띄운다 — 마법봉·지팡이 `+주문 스킬 레벨 T1`, 셉터 `+소환수 스킬 레벨 T1`, 목걸이 `+스킬 레벨 T1`·`정신력 T1`, 반지 `시전 속도 T1`(weight 1), 화살통 `추가 화살 T1`(weight 1), 허리띠 `플라스크 충전 T1`(weight 1), 방패 `모든 원소 저항 최대치 T1`, 장화 `이동 속도 35% T1` 등 각 부위 표 참조.

**에센스/제왕 참고**: poe2db `/kr/Essence` 82종 기준 — 일반·상위 에센스는 매직→희귀 승급 + 확정 옵션 1개, **완벽한 에센스**는 희귀의 무작위 옵션 1개를 제거하고 확정 옵션으로 보강(예: 완벽한 마술의 에센스 → 마법봉 모든 주문 스킬 +2 / 지팡이 +3).

---

# 무기

## 1. 활 (Bows)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 광신도 활 | Fanatic Bow | 79 | 물리 피해: 45-75; 치명타 명중 확률: 6.5%; 초당 공격 횟수: 1.2 |
| 쌍둥이자리 활 | Gemini Bow | 78 | 물리 피해: 39-72; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.15 / 활 공격 시 추가 투사체를 발사할 초과 확률 +50% |
| 절멸자 활 | Obliterator Bow | 78 | 물리 피해: 49-91; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.15 / 활 비 스킬이 발사하는 투사체 개수 50% 증가 |
| 수호자 활 | Guardian Bow | 77 | 물리 피해: 53-88; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.15 / 투사체 공격 시 (25—35)% 확률로 연쇄 |
| 전쟁광 활 | Warmonger Bow | 77 | 물리 피해: 56-84; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2 |
| 부족장 활 | Chieftain Bow | 76 | 물리 피해: 38-79; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.15 / 대상이 동시에 영향을 받을 수 있는 플레이어의 중독 효과 개수 +1 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 투사체 스킬 레벨 +4` (weight 100) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 37 · 공격 속도 (17—19)% 증가 · T2: iLvl 30 · 공격 속도 (14—16)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 투사체 스킬 레벨 +4 · T2: iLvl 55 · 모든 투사체 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 82 · 정확도 +(551—650) · T2: iLvl 76 · 정확도 +(451—550)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가

## 2. 쇠뇌 (Crossbows)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 사치스러운 석궁 | Extravagant Crossbow | 79 | 물리 피해: 37-111; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.4; 재장전 시간: 0.95 / (15—20)% 확률로 합쳐지는 스킬의 투사체 2배 |
| 공성 석궁 | Siege Crossbow | 79 | 물리 피해: 24-114; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 재장전 시간: 0.75 / 유탄 스킬이 투사체 1개 추가 발사 |
| 우아한 석궁 | Elegant Crossbow | 78 | 물리 피해: 24-111; 치명타 명중 확률: 8.5%; 초당 공격 횟수: 1.55; 재장전 시간: 0.85 / 볼트가 추가 대상 1마리 관통 |
| 쌍둥이자리 석궁 | Gemini Crossbow | 78 | 물리 피해: 29-118; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 재장전 시간: 0.8 / 비 스킬이 투사체 1개 추가 발사 |
| 지옥불 석궁 | Infernal Crossbow | 77 | 물리 피해: 18.85-106.6; 화염 피해: 10.15-57.4; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 재장전 시간: 0.85 |
| 황량한 석궁 | Desolate Crossbow | 75 | 물리 피해: 28-113; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 재장전 시간: 1 / 재사용 대기시간 회복 속도 (15—25)% 증가 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 투사체 스킬 레벨 +5` (weight 100) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 37 · 공격 속도 (17—19)% 증가 · T2: iLvl 30 · 공격 속도 (14—16)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 투사체 스킬 레벨 +5 · T2: iLvl 55 · 모든 투사체 스킬 레벨 +4
- **IncreasedAccuracy** (접두) — T1: iLvl 82 · 정확도 +(551—650) · T2: iLvl 76 · 정확도 +(451—550)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가

## 3. 창 (Spears)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 우수한 창 | Grand Spear | 79 | 물리 피해: 56-84; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.4; 무기 범위: 1.5 / 스킬 부여: 창 투척 |
| 아코야의 창 | Akoyan Spear | 78 | 물리 피해: 37-69; 치명타 명중 확률: 7.5%; 초당 공격 횟수: 1.55; 무기 범위: 1.5 / 스킬 부여: 창 투척 |
| 비행 창 | Flying Spear | 78 | 물리 피해: 47-79; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.5 / 스킬 부여: 창 투척 |
| 가시 창 | Spiked Spear | 77 | 물리 피해: 41-77; 치명타 명중 확률: 6%; 초당 공격 횟수: 1.5; 무기 범위: 1.5 / 스킬 부여: 창 투척 |
| 뒤를 쫓는 창 | Stalking Spear | 77 | 물리 피해: 47-79; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.5 / 스킬 부여: 창 투척 |
| 사원 창 | Temple Spear | 76 | 물리 피해: 17-67.5; 번개 피해: 17-67.5; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.5 / 스킬 부여: 창 투척 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 50) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 / 모든 투사체 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3 / 모든 투사체 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가

## 4. 육척봉 (Quarterstaves)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 비호 육척봉 | Aegis Quarterstaff | 79 | 물리 피해: 63-104; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.3; 무기 범위: 1.4 / 막기 확률 +(12—18)% |
| 번갯불의 육척봉 | Bolting Quarterstaff | 78 | 물리 피해: 23-93; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.35; 무기 범위: 1.4 |
| 몽환의 육척봉 | Dreaming Quarterstaff | 78 | 물리 피해: 97-131; 치명타 명중 확률: 0%; 초당 공격 횟수: 1.4; 무기 범위: 1.4 / 무너진 태세 강도 50% 증가 |
| 면도날 육척봉 | Razor Quarterstaff | 77 | 물리 피해: 62-104; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.35; 무기 범위: 1.4 / 균열이 100%의 초과 확률로 1회 추가 파생 |
| 타격하는 육척봉 | Striking Quarterstaff | 77 | 물리 피해: 51-107; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.35; 무기 범위: 1.4 / 이 무기 사용 시 근접 타격 범위 16% 증가 |
| 경건한 육척봉 | Pious Quarterstaff | 76 | 물리 피해: 59-98; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.3; 무기 범위: 1.4 / 정신력 (10—12)% 증가 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +5` (weight 100) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +5 · T2: iLvl 55 · 모든 근접 스킬 레벨 +4
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가

## 5. 한손 검 (One Hand Swords)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 녹아내린 절단도 | Molten Shortsword | 79 | 물리 피해: 43.4-79.8; 화염 피해: 18.6-34.2; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 / 스킬 부여: 흘려보내기 |
| 제국 검 | Imperial Sword | 78 | 물리 피해: 55-74; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 / 스킬 부여: 흘려보내기 |
| 메서 | Messer | 77 | 물리 피해: 52-78; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 무기 범위: 1.3 / 스킬 부여: 흘려보내기 |
| 시간의 칼날 | Temporal Blade | 76 | 물리 피해: 47-78; 치명타 명중 확률: 7%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 / 스킬 속도 (8—12)% 증가 |
| 흡혈 검 | Vampiric Sword | 76 | 물리 피해: 43-64; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 / 스킬 부여: 흘려보내기 |
| 마체테 | Machete | 75 | 물리 피해: 58-87; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.35; 무기 범위: 1.3 / 스킬 부여: 흘려보내기 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **ArmourBreak** (접미) — T1: iLvl 70 · 파괴되는 방어구 (76—100)% 증가 · T2: iLvl 55 · 파괴되는 방어구 (50—75)% 증가
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가
- **MaximumRage** (접미) — T1: iLvl 75 · 격노 최대치 +(9—12) · T2: iLvl 55 · 격노 최대치 +(5—8)
- **GloryGeneration** (접미) — T1: iLvl 75 · 적 처치 시 영광 2 생성 · T2: iLvl 45 · 적 처치 시 영광 1 생성

## 6. 양손 검 (Two Hand Swords)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 태고의 칼날 | Primordial Blade | 90 | 물리 피해: 64-119; 치명타 명중 확률: 7%; 초당 공격 횟수: 1.25; 무기 범위: 1.6 / 보석 박힘 |
| 균형 잡힌 장검 | Balanced Longsword | 79 | 물리 피해: 92-124; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.6 / 스킬 부여: 흘려보내기 |
| 폭군 칼날 | Tyrant Blade | 78 | 물리 피해: 66-138; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.6 / 처치 시 접근해 있는 적 위협 |
| 칸다 | Khanda | 77 | 물리 피해: 72-133; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.6 / 명중 시 방어구 (100—150) 파괴 |
| 선대의 검 | Ancestral Sword | 76 | 물리 피해: 59-110; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.25; 무기 범위: 1.6 / 매장된 칼날이 선대의 힘으로 증폭 |
| 상서로운 장검 | Holy Longsword | 75 | 물리 피해: 79-131; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.25; 무기 범위: 1.6 / 최후의 일격 시 정화 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +5` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +5 · T2: iLvl 55 · 모든 근접 스킬 레벨 +4
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **ArmourBreak** (접미) — T1: iLvl 70 · 파괴되는 방어구 (76—100)% 증가 · T2: iLvl 55 · 파괴되는 방어구 (50—75)% 증가
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가
- **MaximumRage** (접미) — T1: iLvl 75 · 격노 최대치 +(13—18) · T2: iLvl 55 · 격노 최대치 +(8—12)
- **GloryGeneration** (접미) — T1: iLvl 75 · 적 처치 시 영광 2 생성 · T2: iLvl 45 · 적 처치 시 영광 1 생성

## 7. 한손 도끼 (One Hand Axes)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 공포 손도끼 | Dread Hatchet | 61 | 물리 피해: 32-74; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 무기 범위: 1.3 |
| 부정한 가로날도끼 | Profane Cleaver | 57 | 물리 피해: 28-73; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 무기 범위: 1.3 |
| 전투용 도끼 | Battle Axe | 54 | 물리 피해: 29-67; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 무기 범위: 1.3 |
| 광분 가로날도끼 | Fury Cleaver | 48 | 물리 피해: 30-62; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.3 / 받는 피해 10% 증가 |
| 선상 손도끼 | Boarding Hatchet | 45 | 물리 피해: 24-55; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.3 |
| 희생의 도끼 | Sacrificial Axe | 37 | 물리 피해: 20-42; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.5; 무기 범위: 1.3 / 처치한 적 하나당 마나 (28—35) 획득 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가

## 8. 양손 도끼 (Two Hand Axes)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 끔찍한 대도끼 | Vile Greataxe | 61 | 물리 피해: 51-134; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 |
| 기념비 대도끼 | Monument Greataxe | 58 | 물리 피해: 44-133; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 |
| 의식용 미늘창 | Ceremonial Halberd | 54 | 물리 피해: 50-116; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 / 투사체 공격 사용 불가 |
| 잉걸불 대도끼 | Ember Greataxe | 50 | 화염 피해: 53-141; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 |
| 강탈자 글레이브 | Reaver Glaive | 45 | 물리 피해: 39-103; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 |
| 삐죽삐죽한 대도끼 | Jagged Greataxe | 40 | 물리 피해: 39-91; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.15; 무기 범위: 1.5 / 명중 시 (15—25)%의 확률로 출혈 유발 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +5` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +5 · T2: iLvl 55 · 모든 근접 스킬 레벨 +4
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가

## 9. 한손 철퇴 (One Hand Maces)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 견고한 망치 | Fortified Hammer | 79 | 물리 피해: 70-86; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.3; 무기 범위: 1.3 / 강타 스킬이 25% 확률로 요철 지대 생성 |
| 아코야의 곤봉 | Akoyan Club | 78 | 물리 피해: 50-83; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 / 적 처치 시 영광 1 생성 |
| 투쟁 곡괭이 | Strife Pick | 78 | 물리 피해: 51-69; 치명타 명중 확률: 7%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 / 치명타 피해 보너스 +(5—10)% |
| 약탈하는 철퇴 | Marauding Mace | 77 | 물리 피해: 45-74; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 / 명중 시 방어구 (150—250) 파괴 |
| 녹아내린 망치 | Molten Hammer | 77 | 물리 피해: 37-61.5; 화염 피해: 37-61.5; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 |
| 왕관 철퇴 | Crown Mace | 72 | 물리 피해: 41-84; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.35; 무기 범위: 1.3 / 강화된 강타가 (20—25)%의 초과 확률로 여진 유발 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 100) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **ArmourBreak** (접미) — T1: iLvl 70 · 파괴되는 방어구 (76—100)% 증가 · T2: iLvl 55 · 파괴되는 방어구 (50—75)% 증가
- **MaximumRage** (접미) — T1: iLvl 75 · 격노 최대치 +(9—12) · T2: iLvl 55 · 격노 최대치 +(5—8)
- **GloryGeneration** (접미) — T1: iLvl 75 · 적 처치 시 영광 2 생성 · T2: iLvl 45 · 적 처치 시 영광 1 생성

## 10. 양손 철퇴 (Two Hand Maces)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 폐허의 대형 망치 | Ruination Maul | 79 | 물리 피해: 95-116; 치명타 명중 확률: 8%; 초당 공격 횟수: 1.1; 무기 범위: 1.5 / 치명타 처치 시 적이 폭발하여 생명력의 10%를 물리 피해로 줌 |
| 광신도 대망치 | Fanatic Greathammer | 78 | 물리 피해: 92-125; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.05; 무기 범위: 1.5 / 타격이 방사 피해를 줌 |
| 타호아의 대곤봉 | Tawhoan Greatclub | 78 | 물리 피해: 103-140; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.1; 무기 범위: 1.5 / 함성이 공격 1회 추가로 강화 |
| 철목 대망치 | Ironwood Greathammer | 77 | 물리 피해: 90-168; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.05; 무기 범위: 1.5 / 유발하는 기절 축적 (30—50)% 증가 |
| 거대한 대망치 | Massive Greathammer | 77 | 물리 피해: 109-147; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.1; 무기 범위: 1.5 |
| 신성한 대형 망치 | Sacred Maul | 72 | 물리 피해: 69-144; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.2; 무기 범위: 1.5 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +5` (weight 100) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +5 · T2: iLvl 55 · 모든 근접 스킬 레벨 +4
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **ArmourBreak** (접미) — T1: iLvl 70 · 파괴되는 방어구 (76—100)% 증가 · T2: iLvl 55 · 파괴되는 방어구 (50—75)% 증가
- **MaximumRage** (접미) — T1: iLvl 75 · 격노 최대치 +(13—18) · T2: iLvl 55 · 격노 최대치 +(8—12)
- **GloryGeneration** (접미) — T1: iLvl 75 · 적 처치 시 영광 2 생성 · T2: iLvl 45 · 적 처치 시 영광 1 생성

## 11. 클로 (Claws)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 발톱 클로 | Talon Claw | 65 | 물리 피해: 23-79; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.65; 무기 범위: 1.1 |
| 관통 클로 | Piercing Claw | 55 | 물리 피해: 23-68; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.6; 무기 범위: 1.1 |
| 장갑을 두른 클로 | Armoured Claw | 52 | 물리 피해: 27-63; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.1 |
| 상어이빨 클로 | Sharktooth Claw | 49 | 물리 피해: 25-52; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.7; 무기 범위: 1.1 |
| 면도날유리 클로 | Razorglass Claw | 45 | 물리 피해: 23-54; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.6; 무기 범위: 1.1 |
| 갈고리에 걸린 클로 | Hooked Claw | 36 | 물리 피해: 16-49; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.55; 무기 범위: 1.1 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가

## 12. 단검 (Daggers)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 초승달 단검 | Crescent Dagger | 79 | 물리 피해: 22-50; 치명타 명중 확률: 15%; 초당 공격 횟수: 1.8; 무기 범위: 1.4 / 매복 타격이 루나리스의 힘으로 증폭 |
| 의식 단검 | Ritual Dagger | 78 | 물리 피해: 20-53; 치명타 명중 확률: 16%; 초당 공격 횟수: 1.7; 무기 범위: 1.4 / 이 무기의 매복 명중이 준 피해의 (21—37)%와 동일한 / 타락한 피를 명중 시 유발 |
| 화려한 단도 | Ornate Knife | 77 | 물리 피해: 17-68; 치명타 명중 확률: 15%; 초당 공격 횟수: 1.6; 무기 범위: 1.4 / 이 무기로 주는 매복 명중 피해에 행운 적용 |
| 폭풍 단검 | Storm Dagger | 77 | 물리 피해: 10.5-60.2; 번개 피해: 4.5-25.8; 치명타 명중 확률: 15%; 초당 공격 횟수: 1.7; 무기 범위: 1.4 |
| 영체 크리스 | Spectral Kris | 76 | 물리 피해: 18-55; 치명타 명중 확률: 15%; 초당 공격 횟수: 1.75; 무기 범위: 1.4 / 어둠 최대치 +(5—7) |
| 판금 관통검 | Plate Piercer | 75 | 물리 피해: 24-50; 치명타 명중 확률: 15%; 초당 공격 횟수: 1.8; 무기 범위: 1.4 / 이 무기로 매복 명중 시 방어구 (1500—2000) 파괴 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **AilmentEffect** (접미) — T1: iLvl 70 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (31—45)% 증가 · T2: iLvl 55 · 플레이어가 유발하는 피해를 주는 상태 이상의 강도 (20—30)% 증가

## 13. 도리깨 (Flails)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 심연의 도리깨 | Abyssal Flail | 61 | 물리 피해: 34-63; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 |
| 거대 도리깨 | Great Flail | 57 | 물리 피해: 35-58; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 |
| 찢는 도리깨 | Tearing Flail | 54 | 물리 피해: 28-58; 치명타 명중 확률: 12.5%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 |
| 고드름 도리깨 | Icicle Flail | 47 | 냉기 피해: 24-55; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 |
| 보호받는 도리깨 | Guarded Flail | 45 | 물리 피해: 31-57; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.4; 무기 범위: 1.3 |
| 고리 도리깨 | Ring Flail | 38 | 물리 피해: 23-44; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.45; 무기 범위: 1.3 |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 물리% + 치명타 피해: `LocalPhysicalDamagePercent + CriticalStrikeMultiplier`
- 플랫 물리 + 공격 속도: `PhysicalDamage + IncreasedAttackSpeed`
- 원소 피해% + 공격 속도: `IncreasedWeaponElementalDamagePercent + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +4` (weight 1) · 무기 +스킬 레벨 T1(모든 투사체/근접 스킬 레벨 +4~5) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 1) · 물리 피해 170~179% T1 — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (26—39)~(44—66) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (87—100)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (88—101)~(133—154) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (72—81)~(110—123) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (26—39)~(44—66) 추가 · T2: iLvl 65 · 물리 피해 (21—31)~(36—53) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (87—100)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (73—86)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (88—101)~(133—154) 추가 · T2: iLvl 75 · 화염 피해 (62—85)~(101—129) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (72—81)~(110—123) 추가 · T2: iLvl 75 · 냉기 피해 (55—69)~(83—106) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—12)~(202—234) 추가 · T2: iLvl 75 · 번개 피해 (1—10)~(157—196) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +4 · T2: iLvl 55 · 모든 근접 스킬 레벨 +3
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가

## 14. 마법봉 (Wands)

- **ilvl 컷**: 핵심 T1 **iLvl 80+**, 핵심 T2 **iLvl 70+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 룬 쇠스랑 | Runic Fork | 65 | - |
| 뒤틀린 마법봉 | Twisted Wand | 65 | 스킬 부여: 똬리를 트는 볼트 |
| 결투 마법봉 | Dueling Wand | 61 | 스킬 부여: 주문투척 |
| 태고의 마법봉 | Primordial Wand | 57 | 스킬 부여: 위축 |
| 치명적인 마법봉 | Critical Wand | 54 | 스킬 부여: 카오스 화살 |
| 고문 마법봉 | Torture Wand | 49 | 스킬 부여: 카오스 화살 |

**코어 유효 옵션 조합**

- 주문 피해 증폭 + 시전 속도: `WeaponCasterDamagePrefix + IncreasedCastSpeed`
- 주문 피해 증폭 + 주문 치명타 확률: `WeaponCasterDamagePrefix + SpellCriticalStrikeChanceIncrease`
- 주문 피해 증폭 + 주문 치명타 피해: `WeaponCasterDamagePrefix + CriticalStrikeMultiplier`
- 시전 속도 + 주문 치명타 확률: `IncreasedCastSpeed + SpellCriticalStrikeChanceIncrease`
- 주문 피해(하이브리드) + 시전 속도: `SpellDamageAndMana + IncreasedCastSpeed`
- +주문 스킬 레벨 + 시전 속도: `IncreaseSocketedGemLevel + IncreasedCastSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 75, `모든 화염 주문 스킬 레벨 +4` (weight 1) · 주문 +스킬 레벨 T1(마법봉 원소 주문 +4@75 / 지팡이 모든 주문 +4·원소 +5@78) — 단독 S급
- IncreaseSocketedGemLevel — T2 iLvl 60, `모든 주문 스킬 레벨 +3` (weight 1) · 모든 주문 스킬 레벨 +3 T2(마법봉 @60 / 지팡이 @55, weight 1) — 실사용 가치는 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: WeaponCasterDamagePrefix T1: 주문 피해 (52—57)% 증폭 (iLvl 80) / SpellDamageAndMana T1: 주문 피해 (25—28)% 증폭 / 마나 최대치 +(42—45) (iLvl 80) / IncreasedCastSpeed T1: 시전 속도 (28—30)% 증가 (iLvl 80) / SpellCriticalStrikeChanceIncrease T1: 주문 치명타 명중 확률 (60—73)% 증가 (iLvl 76) / CriticalStrikeMultiplier T1: 주문 치명타 피해 보너스 (35—39)% 증가 (iLvl 73) / IncreaseSocketedGemLevel T1: 모든 화염 주문 스킬 레벨 +4 (iLvl 75)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **WeaponCasterDamagePrefix** (접두) — T1: iLvl 80 · 주문 피해 (52—57)% 증폭 · T2: iLvl 70 · 주문 피해 (47—51)% 증폭
- **SpellDamageAndMana** (접두) — T1: iLvl 80 · 주문 피해 (25—28)% 증폭 / 마나 최대치 +(42—45) · T2: iLvl 60 · 주문 피해 (22—24)% 증폭 / 마나 최대치 +(38—41)
- **IncreasedCastSpeed** (접미) — T1: iLvl 80 · 시전 속도 (28—30)% 증가 · T2: iLvl 70 · 시전 속도 (25—27)% 증가
- **SpellCriticalStrikeChanceIncrease** (접미) — T1: iLvl 76 · 주문 치명타 명중 확률 (60—73)% 증가 · T2: iLvl 59 · 주문 치명타 명중 확률 (54—59)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 주문 치명타 피해 보너스 (35—39)% 증가 · T2: iLvl 59 · 주문 치명타 피해 보너스 (30—34)% 증가
- **IncreaseSocketedGemLevel** (접두) — T1: iLvl 75 · 모든 화염 주문 스킬 레벨 +4 / 모든 냉기 주문 스킬 레벨 +4 / 모든 번개 주문 스킬 레벨 +4 / 모든 카오스 주문 스킬 레벨 +4 / 모든 물리 주문 스킬 레벨 +4 · T2: iLvl 60 · 모든 주문 스킬 레벨 +3
- **IncreasedMana** (접두) — T1: iLvl 70 · 마나 최대치 +(150—164) · T2: iLvl 65 · 마나 최대치 +(125—149)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (60—69)% 증가 · T2: iLvl 55 · 마나 재생 속도 (50—59)% 증가
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **FreezeDamageIncrease** (접미) — T1: iLvl 75 · 동결 축적 (71—80)% 증가 · T2: iLvl 60 · 동결 축적 (61—70)% 증가
- **IgniteChanceIncrease** (접미) — T1: iLvl 75 · 인화성 강도 (91—100)% 증가 · T2: iLvl 60 · 인화성 강도 (81—90)% 증가
- **ShockChanceIncrease** (접미) — T1: iLvl 75 · 감전 확률 (91—100)% 증가 · T2: iLvl 60 · 감전 확률 (81—90)% 증가
- **CurseEffectiveness** (접미) — T1: iLvl 75 · 저주 강도 (19—25)% 증가 · T2: iLvl 45 · 저주 강도 (13—18)% 증가
- **ExposureEffect** (접미) — T1: iLvl 70 · 노출 효과 (41—55)% 증가 · T2: iLvl 40 · 노출 효과 (25—40)% 증가
- **ElementalInfusion** (접미) — T1: iLvl 79 · 원소 주입 수치 최대치 +2 · T2: iLvl 65 · 원소 주입 수치 최대치 +1

## 15. 지팡이 (Staves)

- **ilvl 컷**: 핵심 T1 **iLvl 80+**, 핵심 T2 **iLvl 70+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 만년설 지팡이 | Permafrost Staff | 75 | 스킬 부여: 얼음의 심장 |
| 투영하는 지팡이 | Reflecting Staff | 70 | 스킬 부여: 굴절의 거울 |
| [DNT-UNUSED] Unused Staff | DNT-UNUSED Unused Staff | 65 | 스킬 부여: 화염 화살 |
| 홰 지팡이 | Perching Staff | 65 | 스킬 부여: 고조되는 음모 |
| 굶주린 지팡이 | Ravenous Staff | 65 | 스킬 부여: 육체의 연회 |
| 썩은 나무 노 | Rotwood Oar | 65 | 스킬 부여: 심연의 맹약 |

**코어 유효 옵션 조합**

- 주문 피해 증폭 + 시전 속도: `WeaponCasterDamagePrefix + IncreasedCastSpeed`
- 주문 피해 증폭 + 주문 치명타 확률: `WeaponCasterDamagePrefix + SpellCriticalStrikeChanceIncrease`
- 주문 피해 증폭 + 주문 치명타 피해: `WeaponCasterDamagePrefix + CriticalStrikeMultiplier`
- 시전 속도 + 주문 치명타 확률: `IncreasedCastSpeed + SpellCriticalStrikeChanceIncrease`
- 주문 피해(하이브리드) + 시전 속도: `SpellDamageAndMana + IncreasedCastSpeed`
- +주문 스킬 레벨 + 시전 속도: `IncreaseSocketedGemLevel + IncreasedCastSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 78, `모든 주문 스킬 레벨 +4` (weight 1) · 주문 +스킬 레벨 T1(마법봉 원소 주문 +4@75 / 지팡이 모든 주문 +4·원소 +5@78) — 단독 S급
- IncreaseSocketedGemLevel — T2 iLvl 55, `모든 주문 스킬 레벨 +3` (weight 1) · 모든 주문 스킬 레벨 +3 T2(마법봉 @60 / 지팡이 @55, weight 1) — 실사용 가치는 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: WeaponCasterDamagePrefix T1: 주문 피해 (88—99)% 증폭 (iLvl 80) / SpellDamageAndMana T1: 주문 피해 (35—40)% 증폭 / 마나 최대치 +(83—90) (iLvl 79) / IncreasedCastSpeed T1: 시전 속도 (43—48)% 증가 (iLvl 80) / SpellCriticalStrikeChanceIncrease T1: 주문 치명타 명중 확률 (90—109)% 증가 (iLvl 76) / CriticalStrikeMultiplier T1: 주문 치명타 피해 보너스 (53—59)% 증가 (iLvl 73) / IncreaseSocketedGemLevel T1: 모든 주문 스킬 레벨 +4 (iLvl 78)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **WeaponCasterDamagePrefix** (접두) — T1: iLvl 80 · 주문 피해 (88—99)% 증폭 · T2: iLvl 70 · 주문 피해 (77—87)% 증폭
- **SpellDamageAndMana** (접두) — T1: iLvl 79 · 주문 피해 (35—40)% 증폭 / 마나 최대치 +(83—90) · T2: iLvl 63 · 주문 피해 (31—34)% 증폭 / 마나 최대치 +(75—82)
- **IncreasedCastSpeed** (접미) — T1: iLvl 80 · 시전 속도 (43—48)% 증가 · T2: iLvl 70 · 시전 속도 (38—42)% 증가
- **SpellCriticalStrikeChanceIncrease** (접미) — T1: iLvl 76 · 주문 치명타 명중 확률 (90—109)% 증가 · T2: iLvl 59 · 주문 치명타 명중 확률 (80—89)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 주문 치명타 피해 보너스 (53—59)% 증가 · T2: iLvl 59 · 주문 치명타 피해 보너스 (45—51)% 증가
- **IncreaseSocketedGemLevel** (접두) — T1: iLvl 78 · 모든 주문 스킬 레벨 +4 / 모든 화염 주문 스킬 레벨 +5 / 모든 냉기 주문 스킬 레벨 +5 / 모든 번개 주문 스킬 레벨 +5 / 모든 카오스 주문 스킬 레벨 +5 / 모든 물리 주문 스킬 레벨 +5 · T2: iLvl 55 · 모든 주문 스킬 레벨 +3 / 모든 화염 주문 스킬 레벨 +4 / 모든 냉기 주문 스킬 레벨 +4 / 모든 번개 주문 스킬 레벨 +4 / 모든 카오스 주문 스킬 레벨 +4 / 모든 물리 주문 스킬 레벨 +4
- **IncreasedMana** (접두) — T1: iLvl 70 · 마나 최대치 +(299—328) · T2: iLvl 65 · 마나 최대치 +(249—298)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (90—104)% 증가 · T2: iLvl 55 · 마나 재생 속도 (75—89)% 증가
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **FreezeDamageIncrease** (접미) — T1: iLvl 75 · 동결 축적 (71—80)% 증가 · T2: iLvl 60 · 동결 축적 (61—70)% 증가
- **IgniteChanceIncrease** (접미) — T1: iLvl 75 · 인화성 강도 (91—100)% 증가 · T2: iLvl 60 · 인화성 강도 (81—90)% 증가
- **ShockChanceIncrease** (접미) — T1: iLvl 75 · 감전 확률 (91—100)% 증가 · T2: iLvl 60 · 감전 확률 (81—90)% 증가
- **CurseEffectiveness** (접미) — T1: iLvl 75 · 저주 강도 (19—25)% 증가 · T2: iLvl 45 · 저주 강도 (13—18)% 증가
- **ExposureEffect** (접미) — T1: iLvl 70 · 노출 효과 (41—55)% 증가 · T2: iLvl 40 · 노출 효과 (25—40)% 증가
- **ElementalInfusion** (접미) — T1: iLvl 79 · 원소 주입 수치 최대치 +2 · T2: iLvl 65 · 원소 주입 수치 최대치 +1

## 16. 셉터 (Sceptres)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 거룩한 셉터 | Hallowed Sceptre | 61 | 정신력: 100 / 스킬 부여: 해골 전사 |
| 시간 셉터 | Chronal Sceptre | 58 | 정신력: 100 / 스킬 부여: 덧없음 |
| 방향 셉터 | Aromatic Sceptre | 54 | 정신력: 100 / 스킬 부여: 해골 전사 |
| 진노 셉터 | Wrath Sceptre | 49 | 정신력: 100 / 스킬 부여: 노호 |
| 헌신의 셉터 | Devotional Sceptre | 45 | 정신력: 100 / 스킬 부여: 해골 전사 |
| 움켜잡는 셉터 | Clasped Sceptre | 36 | 정신력: 100 / 스킬 부여: 얼음의 심장 |

**코어 유효 옵션 조합**

- 정신력% + 동료 피해%: `LocalIncreasedSpiritPercent + AllDamage`
- 소환수 스킬 레벨 + 동료 피해%: `IncreaseSocketedGemLevel + AllDamage`
- 정신력% + 소환수 스킬 레벨: `LocalIncreasedSpiritPercent + IncreaseSocketedGemLevel`
- 정신력% + 소환수 생명력%: `LocalIncreasedSpiritPercent + MinionLife`
- 동료 피해% + 소환수 생명력%: `AllDamage + MinionLife`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 78, `모든 소환수 스킬 레벨 +4` (weight 1) · 모든 소환수 스킬 레벨 +4 (T1, ilvl78) — 단독 S급
- LocalIncreasedSpiritPercent — T1 iLvl 82, `정신력 (61—65)% 증가` (weight 50) · 정신력 61~65% 증가 T1 — 단독으로도 최상급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalIncreasedSpiritPercent T1: 정신력 (61—65)% 증가 (iLvl 82) / AllDamage T1: 접근해 있는 동료가 주는 피해 (105—119)% 증가 (iLvl 82) / MinionLife T1: 소환수 최대 생명력 (46—50)% 증가 (iLvl 80) / IncreaseSocketedGemLevel T1: 모든 소환수 스킬 레벨 +4 (iLvl 78) / IncreasedCastSpeed T1: 접근해 있는 동료들의 시전 속도 (17—20)% 증가 (iLvl 56) / IncreasedAttackSpeed T1: 접근해 있는 동료들의 공격 속도 (14—16)% 증가 (iLvl 55)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalIncreasedSpiritPercent** (접두) — T1: iLvl 82 · 정신력 (61—65)% 증가 · T2: iLvl 75 · 정신력 (56—60)% 증가
- **AllDamage** (접두) — T1: iLvl 82 · 접근해 있는 동료가 주는 피해 (105—119)% 증가 · T2: iLvl 70 · 접근해 있는 동료가 주는 피해 (90—104)% 증가
- **MinionLife** (접미) — T1: iLvl 80 · 소환수 최대 생명력 (46—50)% 증가 · T2: iLvl 64 · 소환수 최대 생명력 (41—45)% 증가
- **IncreaseSocketedGemLevel** (접두) — T1: iLvl 78 · 모든 소환수 스킬 레벨 +4 · T2: iLvl 55 · 모든 소환수 스킬 레벨 +3
- **IncreasedCastSpeed** (접미) — T1: iLvl 56 · 접근해 있는 동료들의 시전 속도 (17—20)% 증가 · T2: iLvl 36 · 접근해 있는 동료들의 시전 속도 (13—16)% 증가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 55 · 접근해 있는 동료들의 공격 속도 (14—16)% 증가 · T2: iLvl 35 · 접근해 있는 동료들의 공격 속도 (11—13)% 증가
- **PresenceRadius** (접미) — T1: iLvl 72 · 접근 효과 범위 (66—80)% 증가 · T2: iLvl 56 · 접근 효과 범위 (56—65)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 76 · 접근해 있는 동료들의 치명타 확률 (35—38)% 증가 · T2: iLvl 59 · 접근해 있는 동료들의 치명타 확률 (30—34)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 접근해 있는 동료들의 치명타 피해 보너스 (35—39)% 증가 · T2: iLvl 59 · 접근해 있는 동료들의 치명타 피해 보너스 (30—34)% 증가
- **IncreasedMana** (접두) — T1: iLvl 70 · 마나 최대치 +(150—164) · T2: iLvl 65 · 마나 최대치 +(125—149)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (60—69)% 증가 · T2: iLvl 55 · 마나 재생 속도 (50—59)% 증가
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **LifeRegeneration** (접미) — T1: iLvl 75 · 접근해 있는 동료들이 1초마다 생명력 (29.1—33) 재생 · T2: iLvl 68 · 접근해 있는 동료들이 1초마다 생명력 (23.1—29) 재생
- **AllResistances** (접미) — T1: iLvl 80 · 접근해 있는 동료들의 모든 원소 저항 +(17—18)% · T2: iLvl 68 · 접근해 있는 동료들의 모든 원소 저항 +(15—16)%
- **LocalIncreasedSpiritAndMana** (접두) — T1: iLvl 70 · 정신력 (35—38)% 증가 / 마나 최대치 +(42—45) · T2: iLvl 58 · 정신력 (31—34)% 증가 / 마나 최대치 +(38—41)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 접근해 있는 동료들이 주는 공격 물리 피해 (12—19)~(22—32) 추가 · T2: iLvl 65 · 접근해 있는 동료들이 주는 공격 물리 피해 (10—15)~(18—26) 추가
- **FireDamage** (접두) — T1: iLvl 75 · 접근해 있는 동료들이 주는 공격 화염 피해 (25—29)~(39—45) 추가 · T2: iLvl 65 · 접근해 있는 동료들이 주는 공격 화염 피해 (20—24)~(31—38) 추가
- **ColdDamage** (접두) — T1: iLvl 75 · 접근해 있는 동료들이 주는 공격 냉기 피해 (21—24)~(32—37) 추가 · T2: iLvl 65 · 접근해 있는 동료들이 주는 공격 냉기 피해 (16—20)~(25—31) 추가
- **LightningDamage** (접두) — T1: iLvl 75 · 접근해 있는 동료들이 주는 공격 번개 피해 (1—4)~(60—71) 추가 · T2: iLvl 65 · 접근해 있는 동료들이 주는 공격 번개 피해 (1—3)~(48—59) 추가

---

# 1.0 신규 무기 계열 (덫·부적)

## 17. 덫 (Traps)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 기계식 덫 | Mechanised Trap | 79 | 물리 피해: 41-75; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.75 / 스킬 부여: 파편 덫 |
| 걸작 덫 | Masterwork Trap | 78 | 물리 피해: 43-71; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.7 / 스킬 부여: 파편 덫 |
| 전도성 덫 | Voltaic Trap | 78 | 물리 피해: 25.5-76.5; 번개 피해: 8.5-25.5; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.75 / 스킬 부여: 파편 덫 |
| 묵직한 덫 | Heavy Trap | 77 | 물리 피해: 59-88; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.5 / 스킬 부여: 파편 덫 |
| 갈고리 덫 | Hook Trap | 76 | 물리 피해: 40-67; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.7 / 스킬 부여: 파편 덫 |
| 방화범의 덫 | Arsonists Trap | 75 | 물리 피해: 38.35-63.7; 화염 피해: 20.65-34.3; 치명타 명중 확률: 10%; 초당 공격 횟수: 1.65 / 스킬 부여: 파편 덫 |

**코어 유효 옵션 조합**

- 덫 스킬 레벨 + 덫 쿨타임 회복: `IncreaseSocketedGemLevel + TrapCooldownRecoveryWeapon`
- 덫 스킬 레벨 + 덫 제한: `IncreaseSocketedGemLevel + TrapGlobalLimit`
- 덫 쿨타임 회복 + 덫 제한: `TrapCooldownRecoveryWeapon + TrapGlobalLimit`
- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 덫 스킬 레벨 +5` (weight 1) · 모든 덫 스킬 레벨 +5 (T1, ilvl81, weight 1) — 단독 S급
- TrapGlobalLimit — T1 iLvl 70, `덫 제한 +2` (weight 1) · 덫 제한 +2 (T1, ilvl70, weight 1) — 단독 S급
- TrapCooldownRecoveryWeapon — T1 iLvl 80, `덫 투척에 대한 재사용 대기시간 회복 속도 (32—38)% 증가` (weight 1) · 덫 투척 재사용 대기시간 회복 속도 32~38% (T1, ilvl80, weight 1) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 37 · 공격 속도 (17—19)% 증가 · T2: iLvl 30 · 공격 속도 (14—16)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 덫 스킬 레벨 +5 · T2: iLvl 55 · 모든 덫 스킬 레벨 +4
- **TrapCooldownRecoveryWeapon** (접미) — T1: iLvl 80 · 덫 투척에 대한 재사용 대기시간 회복 속도 (32—38)% 증가 · T2: iLvl 66 · 덫 투척에 대한 재사용 대기시간 회복 속도 (24—31)% 증가
- **TrapGlobalLimit** (접미) — T1: iLvl 70 · 덫 제한 +2 · T2: iLvl 50 · 덫 제한 +1
- **IncreasedAccuracy** (접두) — T1: iLvl 82 · 정확도 +(551—650) · T2: iLvl 76 · 정확도 +(451—550)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득

## 18. 부적 (Talismans)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 마지 부적 | Maji Talisman | 79 | 물리 피해: 62-115; 치명타 명중 확률: 8%; 초당 공격 횟수: 1.2; 무기 범위: 1.2 / 격노 최대치 +(7—10) |
| 버섯 부적 | Fungal Talisman | 78 | 물리 피해: 70-117; 치명타 명중 확률: 8%; 초당 공격 횟수: 1.3; 무기 범위: 1.2 |
| 비취 부적 | Jade Talisman | 78 | 물리 피해: 92-138; 치명타 명중 확률: 5%; 초당 공격 횟수: 1.1; 무기 범위: 1.2 |
| 송곳니 부적 | Fang Talisman | 77 | 물리 피해: 74-124; 치명타 명중 확률: 8%; 초당 공격 횟수: 1.2; 무기 범위: 1.2 / 소환수가 주는 피해 (30—50)% 증가 |
| 천둥 부적 | Thunder Talisman | 77 | 물리 피해: 27.3-155.4; 번개 피해: 11.7-66.6; 치명타 명중 확률: 8%; 초당 공격 횟수: 1.2; 무기 범위: 1.2 |
| 우두머리 부적 | Alpha Talisman | 75 | 물리 피해: 71-107; 치명타 명중 확률: 9%; 초당 공격 횟수: 1.25; 무기 범위: 1.2 / 막기 확률 +(14—18)% |

**코어 유효 옵션 조합**

- 물리 핵심 2종(물리% + 플랫 물리): `LocalPhysicalDamagePercent + PhysicalDamage`
- 물리 하이브리드(물리%+정확도 + 플랫 물리): `LocalIncreasedPhysicalDamagePercentAndAccuracyRating + PhysicalDamage`
- 원소 공격(원소 피해% + 원소 플랫): `IncreasedWeaponElementalDamagePercent + FireDamage or ColdDamage or LightningDamage`
- 물리% + 공격 속도: `LocalPhysicalDamagePercent + IncreasedAttackSpeed`
- 물리% + 치명타 확률: `LocalPhysicalDamagePercent + CriticalStrikeChanceIncrease`
- 근접 스킬 레벨 + 공격 속도: `IncreaseSocketedGemLevel + IncreasedAttackSpeed`
- 형태 변환 보너스% + 공격 속도: `DruidShapeshiftEffect + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 81, `모든 근접 스킬 레벨 +5` (weight 100) · 모든 근접 스킬 레벨 +5 (T1, ilvl81, weight 100) — 단독 S급
- LocalPhysicalDamagePercent — T1 iLvl 82, `물리 피해 (170—179)% 증가` (weight 25) · 물리 피해 170~179% T1 (weight 25) — 단독으로도 판매 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: LocalPhysicalDamagePercent T1: 물리 피해 (170—179)% 증가 (iLvl 82) / LocalIncreasedPhysicalDamagePercentAndAccuracyRating T1: 물리 피해 (75—79)% 증가 / 정확도 +(175—200) (iLvl 81) / PhysicalDamage T1: 물리 피해 (34—51)~(58—86) 추가 (iLvl 75) / IncreasedWeaponElementalDamagePercent T1: 공격 스킬의 원소 피해 (120—139)% 증가 (iLvl 81) / FireDamage T1: 화염 피해 (123—143)~(187—216) 추가 (iLvl 81) / ColdDamage T1: 냉기 피해 (102—114)~(154—173) 추가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **LocalPhysicalDamagePercent** (접두) — T1: iLvl 82 · 물리 피해 (170—179)% 증가 · T2: iLvl 75 · 물리 피해 (155—169)% 증가
- **LocalIncreasedPhysicalDamagePercentAndAccuracyRating** (접두) — T1: iLvl 81 · 물리 피해 (75—79)% 증가 / 정확도 +(175—200) · T2: iLvl 70 · 물리 피해 (65—74)% 증가 / 정확도 +(150—174)
- **PhysicalDamage** (접두) — T1: iLvl 75 · 물리 피해 (34—51)~(58—86) 추가 · T2: iLvl 65 · 물리 피해 (27—41)~(46—69) 추가
- **IncreasedWeaponElementalDamagePercent** (접두) — T1: iLvl 81 · 공격 스킬의 원소 피해 (120—139)% 증가 · T2: iLvl 60 · 공격 스킬의 원소 피해 (100—119)% 증가
- **FireDamage** (접두) — T1: iLvl 81 · 화염 피해 (123—143)~(187—216) 추가 · T2: iLvl 75 · 화염 피해 (93—119)~(142—182) 추가
- **ColdDamage** (접두) — T1: iLvl 81 · 냉기 피해 (102—114)~(154—173) 추가 · T2: iLvl 75 · 냉기 피해 (77—98)~(115—148) 추가
- **LightningDamage** (접두) — T1: iLvl 81 · 번개 피해 (1—18)~(283—328) 추가 · T2: iLvl 75 · 번개 피해 (1—15)~(219—275) 추가
- **IncreasedAttackSpeed** (접미) — T1: iLvl 77 · 공격 속도 (26—28)% 증가 · T2: iLvl 60 · 공격 속도 (23—25)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 73 · 치명타 확률 (57—66)% 증가 · T2: iLvl 59 · 치명타 확률 (47—56)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 73 · 치명타 피해 보너스 +(23—25)% · T2: iLvl 59 · 치명타 피해 보너스 +(20—22)%
- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 81 · 모든 근접 스킬 레벨 +5 · T2: iLvl 55 · 모든 근접 스킬 레벨 +4
- **WarcriesExertAnAdditionalAttack** (접미) — T1: iLvl 45 · 함성이 공격 1회 추가로 강화 · T2: -
- **DruidShapeshiftEffect** (접미) — T1: iLvl 75 · 형태 변환 형상으로 받는 보너스 (20—30)% 증가 · T2: iLvl 55 · 형태 변환 형상으로 받는 보너스 (10—19)% 증가
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 77 · 처치한 적 하나당 생명력 (69—84) 획득 · T2: iLvl 66 · 처치한 적 하나당 생명력 (54—68) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 78 · 처치한 적 하나당 마나 (36—45) 획득 · T2: iLvl 67 · 처치한 적 하나당 마나 (28—35) 획득
- **StunDamageIncrease** (접미) — T1: iLvl 74 · 유발하는 기절 축적 (71—80)% 증가 · T2: iLvl 58 · 유발하는 기절 축적 (61—70)% 증가
- **MaximumRage** (접미) — T1: iLvl 75 · 격노 최대치 +(13—18) · T2: iLvl 55 · 격노 최대치 +(8—12)
- **GloryGeneration** (접미) — T1: iLvl 75 · 적 처치 시 영광 2 생성 · T2: iLvl 45 · 적 처치 시 영광 1 생성
- **AdditionalChargeChance** (접미) — T1: iLvl 50 · 인내 충전 획득 시 (30—50)% 확률로 인내 충전 1개 추가 획득 / 권능 충전 획득 시 (30—50)% 확률로 권능 충전 1개 추가 획득 · T2: -

---

# 보조 장비

## 19. 화살통 (Quivers)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 65+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 본능적인 화살통 | Visceral Quiver | 61 | 공격 치명타 명중 확률 (20—30)% 증가 |
| 관통 화살통 | Penetrating Quiver | 54 | 대상을 관통할 초과 확률 +100% |
| 준비된 화살통 | Primed Quiver | 51 | 공격 속도 (7—10)% 증가 |
| 기민한 화살통 | Volant Quiver | 58 | 화살 속도 (20—30)% 증가 |
| 쌍촉 화살통 | Two-Point Quiver | 24 | 일반 정확도 (20—30)% 증가 |
| 톱니 화살통 | Serrated Quiver | 44 | 공격 명중 시 (15—20)%의 확률로 힘줄 절단 |
| 맹독성 화살통 | Toxic Quiver | 39 | 플레이어가 유발하는 중독의 강도 (15—25)% 증가 |
| 넓은 촉 화살통 | Broadhead Quiver | None | 공격 시 물리 피해 1~3 추가 |

**코어 유효 옵션 조합**

- 활 스킬 피해% + 추가 화살: `DamageWithWeaponTypeSkill + AdditionalArrows`
- 활 스킬 피해% + 공격 속도: `DamageWithWeaponTypeSkill + IncreasedAttackSpeed`
- 활 스킬 피해% + 치명타 확률: `DamageWithWeaponTypeSkill + CriticalStrikeChanceIncrease`
- 활 스킬 피해% + 치명타 피해: `DamageWithWeaponTypeSkill + CriticalStrikeMultiplier`
- 활 스킬 피해% + 플랫 물리: `DamageWithWeaponTypeSkill + PhysicalDamage`
- 추가 화살 + 공격 속도: `AdditionalArrows + IncreasedAttackSpeed`

**단독 S급 후보 (T1 기준)**

- AdditionalArrows — T1 iLvl 80, `활 공격 시 추가 투사체를 발사할 초과 확률 +(41—60)%` (weight 1) · 추가 투사체 확률 +41~60% (T1, ilvl80, weight 1) — 초저확률 단독 S급
- DamageWithWeaponTypeSkill — T1 iLvl 81, `활 스킬로 주는 피해 (41—45)% 증가` (weight 500) · 활 스킬로 주는 피해 41~45% 증가 T1(ilvl81) — 단독으로도 S

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: DamageWithWeaponTypeSkill T1: 활 스킬로 주는 피해 (41—45)% 증가 (iLvl 81) / AdditionalArrows T1: 활 공격 시 추가 투사체를 발사할 초과 확률 +(41—60)% (iLvl 80) / IncreasedAttackSpeed T1: 공격 속도 (14—16)% 증가 (iLvl 60) / CriticalStrikeChanceIncrease T1: 공격 치명타 명중 확률 (35—38)% 증가 (iLvl 72) / CriticalStrikeMultiplier T1: 공격 피해의 치명타 피해 보너스 (35—39)% 증가 (iLvl 74) / PhysicalDamage T1: 공격 시 물리 피해 (12—19)~(22—32) 추가 (iLvl 75)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **DamageWithWeaponTypeSkill** (접두) — T1: iLvl 81 · 활 스킬로 주는 피해 (41—45)% 증가 · T2: iLvl 60 · 활 스킬로 주는 피해 (36—40)% 증가
- **AdditionalArrows** (접미) — T1: iLvl 80 · 활 공격 시 추가 투사체를 발사할 초과 확률 +(41—60)% · T2: iLvl 46 · 활 공격 시 추가 투사체를 발사할 초과 확률 +(25—40)%
- **IncreasedAttackSpeed** (접미) — T1: iLvl 60 · 공격 속도 (14—16)% 증가 · T2: iLvl 37 · 공격 속도 (11—13)% 증가
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 72 · 공격 치명타 명중 확률 (35—38)% 증가 · T2: iLvl 58 · 공격 치명타 명중 확률 (30—34)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 74 · 공격 피해의 치명타 피해 보너스 (35—39)% 증가 · T2: iLvl 59 · 공격 피해의 치명타 피해 보너스 (30—34)% 증가
- **PhysicalDamage** (접두) — T1: iLvl 75 · 공격 시 물리 피해 (12—19)~(22—32) 추가 · T2: iLvl 65 · 공격 시 물리 피해 (10—15)~(18—26) 추가
- **FireDamage** (접두) — T1: iLvl 65 · 공격 시 화염 피해 (20—24)~(33—36) 추가 · T2: iLvl 60 · 공격 시 화염 피해 (13—19)~(27—32) 추가
- **ColdDamage** (접두) — T1: iLvl 65 · 공격 시 냉기 피해 (16—20)~(25—31) 추가 · T2: iLvl 60 · 공격 시 냉기 피해 (14—15)~(22—24) 추가
- **LightningDamage** (접두) — T1: iLvl 65 · 공격 시 번개 피해 (1—3)~(48—59) 추가 · T2: iLvl 60 · 공격 시 번개 피해 (1—2)~(41—47) 추가
- **ChanceToPierce** (접미) — T1: iLvl 77 · 대상을 관통할 초과 확률 +(24—26)% · T2: iLvl 61 · 대상을 관통할 초과 확률 +(21—23)%
- **ProjectileSpeed** (접두) — T1: iLvl 82 · 투사체 속도 (36—40)% 증가 · T2: iLvl 55 · 투사체 속도 (31—35)% 증가
- **IncreasedAccuracy** (접두) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **LifeGainedFromEnemyDeath** (접미) — T1: iLvl 55 · 처치한 적 하나당 생명력 (41—53) 획득 · T2: iLvl 44 · 처치한 적 하나당 생명력 (29—40) 획득
- **ManaGainedFromEnemyDeath** (접미) — T1: iLvl 56 · 처치한 적 하나당 마나 (21—27) 획득 · T2: iLvl 45 · 처치한 적 하나당 마나 (15—20) 획득

## 20. 거대 방패 (Tower Shields)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 타호아의 거대 방패 | Tawhoan Tower Shield | 80 | 막기 확률: 26%; 방어도: 264; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |
| 바알 거대 방패 | Vaal Tower Shield | 75 | 막기 확률: 26%; 방어도: 244; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |
| 요새 거대 방패 | Fortress Tower Shield | 70 | 막기 확률: 26%; 방어도: 223; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |
| 빙하 요새 | Glacial Fortress | 70 | 막기 확률: 26%; 방어도: 223; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |
| 왕실 거대 방패 | Royal Tower Shield | 65 | 막기 확률: 26%; 방어도: 203; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |
| 검은강철 거대 방패 | Blacksteel Tower Shield | 61 | 막기 확률: 26%; 방어도: 192; Base Movement Speed: -0.03 / 스킬 부여: 방패 들기 |

**코어 유효 옵션 조합**

- 생명력 + 막기 확률: `IncreasedLife + IncreasedShieldBlockPercentage`
- 생명력 + 저항 최대치: `IncreasedLife + MaximumResistances`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 막기 확률 + 저항 최대치: `IncreasedShieldBlockPercentage + MaximumResistances`
- 생명력 + 받는 물리 피해 감소: `IncreasedLife + ReducedPhysicalDamageTaken`

**단독 S급 후보 (T1 기준)**

- MaximumResistances — T1 iLvl 81, `모든 원소 저항 최대치 +2%` (weight 1) · 모든 원소 저항 최대치 +2% (T1, ilvl81) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(180—199) (iLvl 70) / DefencesPercent T1: 방어도 (101—110)% 증가 (iLvl 75) / BaseLocalDefences T1: 방어도 +(249—277) (iLvl 75) / IncreasedShieldBlockPercentage T1: 막기 확률 (25—30)% 증가 (iLvl 65) / MaximumResistances T1: 모든 원소 저항 최대치 +2% (iLvl 81) / MaximumChaosResistance T1: 카오스 저항 최대치 +3% (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 70 · 생명력 최대치 +(180—199) · T2: iLvl 65 · 생명력 최대치 +(160—179)
- **DefencesPercent** (접두) — T1: iLvl 75 · 방어도 (101—110)% 증가 · T2: iLvl 65 · 방어도 (92—100)% 증가
- **BaseLocalDefences** (접두) — T1: iLvl 75 · 방어도 +(249—277) · T2: iLvl 65 · 방어도 +(222—248)
- **IncreasedShieldBlockPercentage** (접두) — T1: iLvl 65 · 막기 확률 (25—30)% 증가 · T2: iLvl 33 · 막기 확률 (20—24)% 증가
- **MaximumResistances** (접미) — T1: iLvl 81 · 모든 원소 저항 최대치 +2% · T2: iLvl 75 · 모든 원소 저항 최대치 +1%
- **MaximumChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 최대치 +3% · T2: iLvl 75 · 카오스 저항 최대치 +2%
- **MaximumFireResist** (접미) — T1: iLvl 81 · 화염 저항 최대치 +3% · T2: iLvl 75 · 화염 저항 최대치 +2%
- **MaximumColdResist** (접미) — T1: iLvl 81 · 냉기 저항 최대치 +3% · T2: iLvl 75 · 냉기 저항 최대치 +2%
- **MaximumLightningResistance** (접미) — T1: iLvl 81 · 번개 저항 최대치 +3% · T2: iLvl 75 · 번개 저항 최대치 +2%
- **ReducedPhysicalDamageTaken** (접미) — T1: iLvl 77 · 받는 물리 피해 8% 추가 감소 · T2: iLvl 66 · 받는 물리 피해 7% 추가 감소
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **ArmourAppliesToElementalDamage** (접미) — T1: iLvl 81 · 방어도의 +(44—50)%가 원소 피해에도 적용 · T2: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **StunThreshold** (접미) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)

## 21. 타지 (Targes)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 금색 타지 | Golden Targe | 80 | 막기 확률: 25%; 방어도: 145; 회피: 132; Base Movement Speed: -0.015 / 스킬 부여: 흘려보내기 |
| 솟구치는 타지 | Soaring Targe | 75 | 막기 확률: 25%; 방어도: 134; 회피: 122; Base Movement Speed: -0.015 / 스킬 부여: 흘려보내기 |
| 바로크 타지 | Baroque Targe | 70 | 막기 확률: 25%; 방어도: 123; 회피: 112; Base Movement Speed: -0.015 / 스킬 부여: 흘려보내기 |
| 매머드 타지 | Mammoth Targe | 65 | 막기 확률: 25%; 방어도: 112; 회피: 102; Base Movement Speed: -0.015 / 스킬 부여: 흘려보내기 |
| 새의 타지 | Avian Targe | 62 | 막기 확률: 25%; 방어도: 107; 회피: 97; Base Movement Speed: -0.015 / 스킬 부여: 흘려보내기 |
| [DNT-UNUSED] Venerable Defender | DNT-UNUSED Venerable Defender | 62 | 막기 확률: 25%; 방어도: 107; 회피: 97; Base Movement Speed: -0.015; 룬 수호: 51 / 스킬 부여: 흘려보내기 |

**코어 유효 옵션 조합**

- 생명력 + 막기 확률: `IncreasedLife + IncreasedShieldBlockPercentage`
- 생명력 + 저항 최대치: `IncreasedLife + MaximumResistances`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 막기 확률 + 저항 최대치: `IncreasedShieldBlockPercentage + MaximumResistances`

**단독 S급 후보 (T1 기준)**

- MaximumResistances — T1 iLvl 81, `모든 원소 저항 최대치 +2%` (weight 1) · 모든 원소 저항 최대치 +2% (T1, ilvl81) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(180—199) (iLvl 70) / DefencesPercent T1: 방어도 및 회피 (101—110)% 증가 (iLvl 75) / BaseLocalDefences T1: 방어도 +(128—149) / 회피 +(120—141) (iLvl 65) / IncreasedShieldBlockPercentage T1: 막기 확률 (25—30)% 증가 (iLvl 65) / MaximumResistances T1: 모든 원소 저항 최대치 +2% (iLvl 81) / MaximumChaosResistance T1: 카오스 저항 최대치 +3% (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 70 · 생명력 최대치 +(180—199) · T2: iLvl 65 · 생명력 최대치 +(160—179)
- **DefencesPercent** (접두) — T1: iLvl 75 · 방어도 및 회피 (101—110)% 증가 · T2: iLvl 65 · 방어도 및 회피 (92—100)% 증가
- **BaseLocalDefences** (접두) — T1: iLvl 65 · 방어도 +(128—149) / 회피 +(120—141) · T2: iLvl 60 · 방어도 +(103—127) / 회피 +(95—119)
- **IncreasedShieldBlockPercentage** (접두) — T1: iLvl 65 · 막기 확률 (25—30)% 증가 · T2: iLvl 33 · 막기 확률 (20—24)% 증가
- **MaximumResistances** (접미) — T1: iLvl 81 · 모든 원소 저항 최대치 +2% · T2: iLvl 75 · 모든 원소 저항 최대치 +1%
- **MaximumChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 최대치 +3% · T2: iLvl 75 · 카오스 저항 최대치 +2%
- **MaximumFireResist** (접미) — T1: iLvl 81 · 화염 저항 최대치 +3% · T2: iLvl 75 · 화염 저항 최대치 +2%
- **MaximumColdResist** (접미) — T1: iLvl 81 · 냉기 저항 최대치 +3% · T2: iLvl 75 · 냉기 저항 최대치 +2%
- **MaximumLightningResistance** (접미) — T1: iLvl 81 · 번개 저항 최대치 +3% · T2: iLvl 75 · 번개 저항 최대치 +2%
- **ReducedExtraDamageFromCrits** (접미) — T1: iLvl 81 · 플레이어에 대한 명중의 치명타 피해 보너스 (48—54)% 감소 · T2: iLvl 69 · 플레이어에 대한 명중의 치명타 피해 보너스 (42—47)% 감소
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **ArmourAppliesToElementalDamage** (접미) — T1: iLvl 81 · 방어도의 +(44—50)%가 원소 피해에도 적용 · T2: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용
- **EvasionAppliesToDeflection** (접미) — T1: iLvl 81 · 회피의 (24—26)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **StunThreshold** (접미) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)

## 22. 버클러 (Bucklers)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 사막 버클러 | Desert Buckler | 80 | 막기 확률: 20%; 회피: 192 / 스킬 부여: 흘려보내기 |
| 고대의 버클러 | Ancient Buckler | 75 | 막기 확률: 20%; 회피: 178 / 스킬 부여: 흘려보내기 |
| 복부가시 버클러 | Gutspike Buckler | 70 | 막기 확률: 20%; 회피: 163 / 스킬 부여: 흘려보내기 |
| 비호 버클러 | Aegis Buckler | 61 | 막기 확률: 20%; 회피: 139 / 스킬 부여: 흘려보내기 |
| 칼날보호대 버클러 | Bladeguard Buckler | 61 | 막기 확률: 20%; 회피: 139 / 스킬 부여: 흘려보내기 |
| 배열 버클러 | Array Buckler | 59 | 막기 확률: 20%; 회피: 135 / 스킬 부여: 흘려보내기 |

**코어 유효 옵션 조합**

- 생명력 + 막기 확률: `IncreasedLife + IncreasedShieldBlockPercentage`
- 생명력 + 저항 최대치: `IncreasedLife + MaximumResistances`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 막기 확률 + 저항 최대치: `IncreasedShieldBlockPercentage + MaximumResistances`

**단독 S급 후보 (T1 기준)**

- MaximumResistances — T1 iLvl 81, `모든 원소 저항 최대치 +2%` (weight 125) · 모든 원소 저항 최대치 +2% (T1, ilvl81) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(180—199) (iLvl 70) / DefencesPercent T1: 회피 (101—110)% 증가 (iLvl 75) / BaseLocalDefences T1: 회피 +(235—261) (iLvl 75) / IncreasedShieldBlockPercentage T1: 막기 확률 (25—30)% 증가 (iLvl 65) / MaximumResistances T1: 모든 원소 저항 최대치 +2% (iLvl 81) / MaximumChaosResistance T1: 카오스 저항 최대치 +3% (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 70 · 생명력 최대치 +(180—199) · T2: iLvl 65 · 생명력 최대치 +(160—179)
- **DefencesPercent** (접두) — T1: iLvl 75 · 회피 (101—110)% 증가 · T2: iLvl 65 · 회피 (92—100)% 증가
- **BaseLocalDefences** (접두) — T1: iLvl 75 · 회피 +(235—261) · T2: iLvl 65 · 회피 +(208—234)
- **IncreasedShieldBlockPercentage** (접두) — T1: iLvl 65 · 막기 확률 (25—30)% 증가 · T2: iLvl 33 · 막기 확률 (20—24)% 증가
- **MaximumResistances** (접미) — T1: iLvl 81 · 모든 원소 저항 최대치 +2% · T2: iLvl 75 · 모든 원소 저항 최대치 +1%
- **MaximumChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 최대치 +3% · T2: iLvl 75 · 카오스 저항 최대치 +2%
- **MaximumFireResist** (접미) — T1: iLvl 81 · 화염 저항 최대치 +3% · T2: iLvl 75 · 화염 저항 최대치 +2%
- **MaximumColdResist** (접미) — T1: iLvl 81 · 냉기 저항 최대치 +3% · T2: iLvl 75 · 냉기 저항 최대치 +2%
- **MaximumLightningResistance** (접미) — T1: iLvl 81 · 번개 저항 최대치 +3% · T2: iLvl 75 · 번개 저항 최대치 +2%
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **EvasionAppliesToDeflection** (접미) — T1: iLvl 81 · 회피의 (24—26)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **StunThreshold** (접미) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)

## 23. 문양 방패 (Crest Shields)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 검은강철 문양 방패 | Blacksteel Crest Shield | 80 | 막기 확률: 25%; 방어도: 145; 에너지 보호막: 40; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |
| 바알 문양 방패 | Vaal Crest Shield | 75 | 막기 확률: 25%; 방어도: 134; 에너지 보호막: 37; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |
| 세케마의 문양 방패 | Sekheman Crest Shield | 70 | 막기 확률: 25%; 방어도: 123; 에너지 보호막: 34; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |
| 복잡한 문양 방패 | Intricate Crest Shield | 65 | 막기 확률: 25%; 방어도: 112; 에너지 보호막: 31; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |
| 험한 눈빛의 문양 방패 | Glowering Crest Shield | 62 | 막기 확률: 25%; 방어도: 107; 에너지 보호막: 30; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |
| 신격화된 문양 방패 | Deified Crest Shield | 61 | 막기 확률: 25%; 방어도: 105; 에너지 보호막: 29; Base Movement Speed: -0.015 / 스킬 부여: 방패 들기 |

**코어 유효 옵션 조합**

- 생명력 + 막기 확률: `IncreasedLife + IncreasedShieldBlockPercentage`
- 생명력 + 저항 최대치: `IncreasedLife + MaximumResistances`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance or AllResistances`
- 막기 확률 + 저항 최대치: `IncreasedShieldBlockPercentage + MaximumResistances`

**단독 S급 후보 (T1 기준)**

- MaximumResistances — T1 iLvl 81, `모든 원소 저항 최대치 +2%` (weight 1) · 모든 원소 저항 최대치 +2% (T1, ilvl81) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(180—199) (iLvl 70) / DefencesPercent T1: 방어도 및 에너지 보호막 (101—110)% 증가 (iLvl 75) / BaseLocalDefences T1: 방어도 +(128—149) / 에너지 보호막 최대치 +(37—42) (iLvl 65) / IncreasedShieldBlockPercentage T1: 막기 확률 (25—30)% 증가 (iLvl 65) / MaximumResistances T1: 모든 원소 저항 최대치 +2% (iLvl 81) / MaximumChaosResistance T1: 카오스 저항 최대치 +3% (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 70 · 생명력 최대치 +(180—199) · T2: iLvl 65 · 생명력 최대치 +(160—179)
- **DefencesPercent** (접두) — T1: iLvl 75 · 방어도 및 에너지 보호막 (101—110)% 증가 · T2: iLvl 65 · 방어도 및 에너지 보호막 (92—100)% 증가
- **BaseLocalDefences** (접두) — T1: iLvl 65 · 방어도 +(128—149) / 에너지 보호막 최대치 +(37—42) · T2: iLvl 60 · 방어도 +(103—127) / 에너지 보호막 최대치 +(30—36)
- **IncreasedShieldBlockPercentage** (접두) — T1: iLvl 65 · 막기 확률 (25—30)% 증가 · T2: iLvl 33 · 막기 확률 (20—24)% 증가
- **MaximumResistances** (접미) — T1: iLvl 81 · 모든 원소 저항 최대치 +2% · T2: iLvl 75 · 모든 원소 저항 최대치 +1%
- **MaximumChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 최대치 +3% · T2: iLvl 75 · 카오스 저항 최대치 +2%
- **MaximumFireResist** (접미) — T1: iLvl 81 · 화염 저항 최대치 +3% · T2: iLvl 75 · 화염 저항 최대치 +2%
- **MaximumColdResist** (접미) — T1: iLvl 81 · 냉기 저항 최대치 +3% · T2: iLvl 75 · 냉기 저항 최대치 +2%
- **MaximumLightningResistance** (접미) — T1: iLvl 81 · 번개 저항 최대치 +3% · T2: iLvl 75 · 번개 저항 최대치 +2%
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **AllResistances** (접미) — T1: iLvl 80 · 모든 원소 저항 +(17—18)% · T2: iLvl 68 · 모든 원소 저항 +(15—16)%
- **ArmourAppliesToElementalDamage** (접미) — T1: iLvl 81 · 방어도의 +(44—50)%가 원소 피해에도 적용 · T2: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용
- **EnergyShieldRegeneration** (접미) — T1: iLvl 81 · 에너지 보호막 재충전 속도 (24—27)% 증가 · T2: iLvl 66 · 에너지 보호막 재충전 속도 (20—23)% 증가
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **StunThreshold** (접미) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)

## 24. 집중구 (Foci)

- **ilvl 컷**: 핵심 T1 **iLvl 78+**, 핵심 T2 **iLvl 65+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 타살리오의 집중구 | Tasalian Focus | 80 | 에너지 보호막: 91 |
| 성스러운 집중구 | Sacred Focus | 75 | 에너지 보호막: 81 |
| 지맥 집중구 | Leyline Focus | 70 | 에너지 보호막: 71 |
| 드루이드 집중구 | Druidic Focus | 65 | 에너지 보호막: 62 |
| 거룩한 집중구 | Hallowed Focus | 61 | 에너지 보호막: 57 |
| 신탁의 집중구 | Oracular Focus | 61 | 에너지 보호막: 54 |

**코어 유효 옵션 조합**

- ES% + ES 최대치: `DefencesPercent + BaseLocalDefences`
- ES% + 시전 속도: `DefencesPercent + IncreasedCastSpeed`
- 시전 속도 + 주문 치명타 확률: `IncreasedCastSpeed + SpellCriticalStrikeChanceIncrease`
- 주문 치명타 확률 + 치명타 피해: `SpellCriticalStrikeChanceIncrease + CriticalStrikeMultiplier`
- ES% + 주문 피해 증폭: `DefencesPercent + WeaponCasterDamagePrefix`

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: DefencesPercent T1: 에너지 보호막 (92—100)% 증가 (iLvl 65) / BaseLocalDefences T1: 에너지 보호막 최대치 +(81—90) (iLvl 70) / BaseLocalDefencesAndMana T1: 에너지 보호막 (39—42)% 증가 / 마나 최대치 +(33—39) (iLvl 78) / IncreasedCastSpeed T1: 시전 속도 (25—27)% 증가 (iLvl 70) / SpellCriticalStrikeChanceIncrease T1: 주문 치명타 명중 확률 (54—59)% 증가 (iLvl 59) / CriticalStrikeMultiplier T1: 주문 치명타 피해 보너스 (30—34)% 증가 (iLvl 59)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **DefencesPercent** (접두) — T1: iLvl 65 · 에너지 보호막 (92—100)% 증가 · T2: iLvl 60 · 에너지 보호막 (80—91)% 증가
- **BaseLocalDefences** (접두) — T1: iLvl 70 · 에너지 보호막 최대치 +(81—90) · T2: iLvl 65 · 에너지 보호막 최대치 +(74—80)
- **BaseLocalDefencesAndMana** (접두) — T1: iLvl 78 · 에너지 보호막 (39—42)% 증가 / 마나 최대치 +(33—39) · T2: iLvl 60 · 에너지 보호막 (33—38)% 증가 / 마나 최대치 +(27—32)
- **IncreasedCastSpeed** (접미) — T1: iLvl 70 · 시전 속도 (25—27)% 증가 · T2: iLvl 60 · 시전 속도 (22—24)% 증가
- **SpellCriticalStrikeChanceIncrease** (접미) — T1: iLvl 59 · 주문 치명타 명중 확률 (54—59)% 증가 · T2: iLvl 41 · 주문 치명타 명중 확률 (47—53)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 59 · 주문 치명타 피해 보너스 (30—34)% 증가 · T2: iLvl 44 · 주문 치명타 피해 보너스 (25—29)% 증가
- **IncreasedMana** (접두) — T1: iLvl 70 · 마나 최대치 +(150—164) · T2: iLvl 65 · 마나 최대치 +(125—149)
- **IncreaseSocketedGemLevel** (접두) — T1: iLvl 33 · 모든 주문 스킬 레벨 +1 · T2: -
- **WeaponCasterDamagePrefix** (접두) — T1: iLvl 55 · 주문 피해 (20—21)% 증폭 · T2: iLvl 40 · 주문 피해 (18—19)% 증폭
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (60—69)% 증가 · T2: iLvl 55 · 마나 재생 속도 (50—59)% 증가
- **EnergyShieldRegeneration** (접미) — T1: iLvl 81 · 에너지 보호막 재충전 속도 (24—27)% 증가 · T2: iLvl 66 · 에너지 보호막 재충전 속도 (20—23)% 증가

---

# 방어구

## 25. 투구 (Helmets)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 71+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스 (변형별 상위)**

| 변형 | 한글명 | English | 요구 레벨 | 기본 성능 |
|---|---|---|---|---|
| 투구(힘) | 제국의 대헬름 | Imperial Greathelm | 80 | 방어도: 374 |
| 투구(힘) | 모범 대헬름 | Paragon Greathelm | 75 | 방어도: 357 |
| 투구(힘) | 가면 쓴 대헬름 | Masked Greathelm | 70 | 방어도: 341 |
| 투구(민첩) | 무뢰한 모자 | Freebooter Cap | 80 | 회피: 340 |
| 투구(민첩) | 덫사냥꾼 두건 | Trapper Hood | 75 | 회피: 326 |
| 투구(민첩) | 사막 모자 | Desert Cap | 70 | 회피: 311 |
| 투구(지능) | 선대의 티아라 | Ancestral Tiara | 80 | 에너지 보호막: 109 |
| 투구(지능) | 카마사의 티아라 | Kamasan Tiara | 75 | 에너지 보호막: 103 |
| 투구(지능) | 악령술의 티아라 | Sorcerous Tiara | 70 | 에너지 보호막: 97 |
| 투구(힘/민첩) | 검투사 헬름 | Gladiatorial Helm | 80 | 방어도: 206; 회피: 187 |
| 투구(힘/민첩) | 용사 헬름 | Champion Helm | 75 | 방어도: 197; 회피: 179 |
| 투구(힘/민첩) | 난해한 헬름 | Cryptic Helm | 70 | 방어도: 188; 회피: 171 |
| 투구(힘/지능) | 난해한 왕관 | Cryptic Crown | 80 | 방어도: 206; 에너지 보호막: 57 |
| 투구(힘/지능) | 신성한 왕관 | Divine Crown | 75 | 방어도: 197; 에너지 보호막: 55 |
| 투구(힘/지능) | 성인 왕관 | Saintly Crown | 70 | 방어도: 188; 에너지 보호막: 52 |
| 투구(민첩/지능) | 웃는 가면 | Grinning Mask | 80 | 회피: 187; 에너지 보호막: 57 |
| 투구(민첩/지능) | 솟구치는 가면 | Soaring Mask | 75 | 회피: 179; 에너지 보호막: 55 |
| 투구(민첩/지능) | 파리둔 가면 | Faridun Mask | 70 | 회피: 171; 에너지 보호막: 52 |

**코어 유효 옵션 조합**

- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 생명력 + 방어%: `IncreasedLife + DefencesPercent`
- 생명력 + 방어도/회피/ES: `IncreasedLife + BaseLocalDefences`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 치명타 확률: `IncreasedLife + CriticalStrikeChanceIncrease`
- 방어% + 생명력(하이브리드): `DefencesPercent + BaseLocalDefencesAndLife`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 41, `모든 소환수 스킬 레벨 +2` (weight 250) · 모든 소환수 스킬 레벨 +2 (T1, ilvl41) — 단독으로는 낮은 확률의 부가 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(160—179) (iLvl 65) / DefencesPercent T1: 방어도 (92—100)% 증가 (iLvl 65) / BaseLocalDefences T1: 방어도 +(191—221) (iLvl 60) / BaseLocalDefencesAndLife T1: 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) (iLvl 78) / BaseLocalDefencesAndMana T1: 방어도 (39—42)% 증가 / 마나 최대치 +(33—39) (iLvl 78) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (공통) — T1: iLvl 65 · 생명력 최대치 +(160—179) · T2: iLvl 60 · 생명력 최대치 +(140—159)
- **DefencesPercent** (변형별) — Helmets_str: iLvl 65 · 방어도 (92—100)% 증가 / iLvl 60 · 방어도 (80—91)% 증가 ; Helmets_dex: iLvl 65 · 회피 (92—100)% 증가 / iLvl 60 · 회피 (80—91)% 증가 ; Helmets_int: iLvl 65 · 에너지 보호막 (92—100)% 증가 / iLvl 60 · 에너지 보호막 (80—91)% 증가 ; Helmets_str_dex: iLvl 65 · 방어도 및 회피 (92—100)% 증가 / iLvl 60 · 방어도 및 회피 (80—91)% 증가 ; Helmets_str_int: iLvl 65 · 방어도 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 방어도 및 에너지 보호막 (80—91)% 증가 ; Helmets_dex_int: iLvl 65 · 회피 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 회피 및 에너지 보호막 (80—91)% 증가
- **BaseLocalDefences** (변형별) — Helmets_str: iLvl 60 · 방어도 +(191—221) / iLvl 54 · 방어도 +(160—190) ; Helmets_dex: iLvl 60 · 회피 +(177—207) / iLvl 54 · 회피 +(147—176) ; Helmets_int: iLvl 60 · 에너지 보호막 최대치 +(61—73) / iLvl 54 · 에너지 보호막 최대치 +(48—60) ; Helmets_str_dex: iLvl 54 · 방어도 +(86—102) / 회피 +(79—94) / iLvl 46 · 방어도 +(72—85) / 회피 +(65—78) ; Helmets_str_int: iLvl 54 · 방어도 +(86—102) / 에너지 보호막 최대치 +(26—29) / iLvl 46 · 방어도 +(72—85) / 에너지 보호막 최대치 +(22—25) ; Helmets_dex_int: iLvl 54 · 회피 +(79—94) / 에너지 보호막 최대치 +(26—29) / iLvl 46 · 회피 +(65—78) / 에너지 보호막 최대치 +(22—25)
- **BaseLocalDefencesAndLife** (변형별) — Helmets_str: iLvl 78 · 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Helmets_dex: iLvl 78 · 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Helmets_int: iLvl 78 · 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Helmets_str_dex: iLvl 78 · 방어도 및 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Helmets_str_int: iLvl 78 · 방어도 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Helmets_dex_int: iLvl 78 · 회피 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41)
- **BaseLocalDefencesAndMana** (변형별) — Helmets_str: iLvl 78 · 방어도 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 방어도 (33—38)% 증가 / 마나 최대치 +(27—32) ; Helmets_dex: iLvl 78 · 회피 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 회피 (33—38)% 증가 / 마나 최대치 +(27—32) ; Helmets_int: iLvl 78 · 에너지 보호막 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 에너지 보호막 (33—38)% 증가 / 마나 최대치 +(27—32) ; Helmets_str_dex: iLvl 78 · 방어도 및 회피 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 방어도 및 회피 (33—38)% 증가 / 마나 최대치 +(27—32) ; Helmets_str_int: iLvl 78 · 방어도 및 에너지 보호막 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 방어도 및 에너지 보호막 (33—38)% 증가 / 마나 최대치 +(27—32) ; Helmets_dex_int: iLvl 78 · 회피 및 에너지 보호막 (39—42)% 증가 / 마나 최대치 +(33—39) / iLvl 60 · 회피 및 에너지 보호막 (33—38)% 증가 / 마나 최대치 +(27—32)
- **FireResistance** (공통) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (공통) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (공통) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (공통) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **ArmourAppliesToElementalDamage** (공통) — T1: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용 · T2: iLvl 48 · 방어도의 +(32—37)%가 원소 피해에도 적용
- **EvasionAppliesToDeflection** (공통) — T1: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 48 · 회피의 (18—20)%와 동일한 튕겨내기 평점 획득
- **EnergyShieldRegeneration** (공통) — T1: iLvl 48 · 에너지 보호막 재충전 속도 (16—19)% 증가 · T2: -
- **IncreaseSocketedGemLevel** (공통) — T1: iLvl 41 · 모든 소환수 스킬 레벨 +2 · T2: iLvl 5 · 모든 소환수 스킬 레벨 +1
- **CriticalStrikeChanceIncrease** (공통) — T1: iLvl 58 · 치명타 확률 (30—34)% 증가 · T2: iLvl 44 · 치명타 확률 (25—29)% 증가
- **IncreasedAccuracy** (공통) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **Strength** (공통) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (공통) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (공통) — T1: iLvl 81 · 지능 +(34—36) · T2: iLvl 74 · 지능 +(31—33)
- **LifeRegeneration** (공통) — T1: iLvl 58 · 1초마다 생명력 (18.1—23) 재생 · T2: iLvl 47 · 1초마다 생명력 (13.1—18) 재생
- **IncreasedMana** (공통) — T1: iLvl 65 · 마나 최대치 +(125—149) · T2: iLvl 60 · 마나 최대치 +(105—124)

## 26. 갑옷 (Body Armours)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스 (변형별 상위)**

| 변형 | 한글명 | English | 요구 레벨 | 기본 성능 |
|---|---|---|---|---|
| 갑옷(힘) | 전쟁군주 흉갑 | Warlord Cuirass | 80 | 방어도: 496; Base Movement Speed: -0.05 |
| 갑옷(힘) | 웃자알 흉갑 | Utzaal Cuirass | 75 | 방어도: 496; Base Movement Speed: -0.05 |
| 갑옷(힘) | 심연의 흉갑 | Abyssal Cuirass | 73 | 방어도: 570; Base Movement Speed: -0.05 |
| 갑옷(민첩) | 해적 외투 | Corsair Coat | 80 | 회피: 451; Base Movement Speed: -0.03 |
| 갑옷(민첩) | 아룡 비늘 외투 | Wyrmscale Coat | 75 | 회피: 451; Base Movement Speed: -0.03 |
| 갑옷(민첩) | 치장된 외투 | Adorned Coat | 73 | 회피: 451; Base Movement Speed: -0.03 |
| 갑옷(지능) | 깃털 의복 | Feathered Raiment | 80 | 에너지 보호막: 153; Base Movement Speed: -0.03 |
| 갑옷(지능) | 성찬의 로브 | Sacramental Robe | 75 | 에너지 보호막: 153; Base Movement Speed: -0.03 |
| 갑옷(지능) | 계몽의 로브 | Enlightened Robe | 73 | 에너지 보호막: 138; Base Movement Speed: -0.03 |
| 갑옷(힘/민첩) | 테인 사슬옷 | Thane Mail | 80 | 방어도: 273; 회피: 248; Base Movement Speed: -0.04 |
| 갑옷(힘/민첩) | 죽음의 사슬옷 | Death Mail | 75 | 방어도: 313; 회피: 285; Base Movement Speed: -0.04 |
| 갑옷(힘/민첩) | 과중한 방어구 | Overclad Armour | 73 | 방어도: 273; 회피: 248; Base Movement Speed: -0.04 |
| 갑옷(힘/지능) | 바다폭풍 외투 | Seastorm Mantle | 80 | 방어도: 273; 에너지 보호막: 76; Base Movement Speed: -0.04 |
| 갑옷(힘/지능) | 죽음의 외투 | Death Mantle | 75 | 방어도: 273; 에너지 보호막: 76; Base Movement Speed: -0.04 |
| 갑옷(힘/지능) | 북극성 법의 | Zenith Vestments | 73 | 방어도: 313; 에너지 보호막: 87; Base Movement Speed: -0.04 |
| 갑옷(민첩/지능) | 금욕적인 의복 | Austere Garb | 80 | 회피: 248; 에너지 보호막: 76; Base Movement Speed: -0.03 |
| 갑옷(민첩/지능) | 매 조련사의 재킷 | Falconer's Jacket | 75 | 회피: 248; 에너지 보호막: 76; Base Movement Speed: -0.03 |
| 갑옷(민첩/지능) | 암살자 의복 | Assassin Garb | 73 | 회피: 285; 에너지 보호막: 87; Base Movement Speed: -0.03 |
| 갑옷(힘/민첩/지능) | 우수한 예복 | Grand Regalia | 65 | 방어도: 182; 회피: 165; 에너지 보호막: 50; Base Movement Speed: -0.04 |
| 갑옷(힘/민첩/지능) | 탐욕스러운 사슬옷 | Grasping Mail | 65 | 방어도: 182; 회피: 165; 에너지 보호막: 50; Base Movement Speed: -0.04 |
| 갑옷(힘/민첩/지능) | 희생의 예복 | Sacrificial Regalia | 65 | 방어도: 273; 회피: 248; 에너지 보호막: 76; Base Movement Speed: -0.03 |

**코어 유효 옵션 조합**

- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 생명력 + 방어%: `IncreasedLife + DefencesPercent`
- 생명력 + 방어도/회피/ES: `IncreasedLife + BaseLocalDefences`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 정신력: `IncreasedLife + BaseSpirit`
- 방어% + 생명력(하이브리드): `DefencesPercent + BaseLocalDefencesAndLife`
- 방어% + 방어도/회피/ES(하이브리드): `DefencesPercent + BaseLocalDefencesAndDefencePercent`

**단독 S급 후보 (T1 기준)**

- BaseSpirit — T1 iLvl 78, `정신력 +(57—61)` (weight 100) · 정신력 +57~61 (T1, ilvl78) — 갑옷 정신력은 1.0에서 고가

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(225—250) (iLvl 80) / DefencesPercent T1: 방어도 (101—110)% 증가 (iLvl 75) / BaseLocalDefences T1: 방어도 +(278—310) (iLvl 79) / BaseLocalDefencesAndDefencePercent T1: 방어도 +(76—95) / 방어도 (39—42)% 증가 (iLvl 78) / BaseLocalDefencesAndLife T1: 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) (iLvl 78) / BaseSpirit T1: 정신력 +(57—61) (iLvl 78)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (공통) — T1: iLvl 80 · 생명력 최대치 +(225—250) · T2: iLvl 75 · 생명력 최대치 +(200—224)
- **DefencesPercent** (변형별) — Body_Armours_str: iLvl 75 · 방어도 (101—110)% 증가 / iLvl 65 · 방어도 (92—100)% 증가 ; Body_Armours_dex: iLvl 75 · 회피 (101—110)% 증가 / iLvl 65 · 회피 (92—100)% 증가 ; Body_Armours_int: iLvl 75 · 에너지 보호막 (101—110)% 증가 / iLvl 65 · 에너지 보호막 (92—100)% 증가 ; Body_Armours_str_dex: iLvl 75 · 방어도 및 회피 (101—110)% 증가 / iLvl 65 · 방어도 및 회피 (92—100)% 증가 ; Body_Armours_str_int: iLvl 75 · 방어도 및 에너지 보호막 (101—110)% 증가 / iLvl 65 · 방어도 및 에너지 보호막 (92—100)% 증가 ; Body_Armours_dex_int: iLvl 75 · 회피 및 에너지 보호막 (101—110)% 증가 / iLvl 65 · 회피 및 에너지 보호막 (92—100)% 증가 ; Body_Armours_str_dex_int: iLvl 75 · 방어도, 회피, 에너지 보호막 (101—110)% 증가 / iLvl 65 · 방어도, 회피, 에너지 보호막 (92—100)% 증가
- **BaseLocalDefences** (변형별) — Body_Armours_str: iLvl 79 · 방어도 +(278—310) / iLvl 75 · 방어도 +(249—277) ; Body_Armours_dex: iLvl 79 · 회피 +(262—300) / iLvl 75 · 회피 +(235—261) ; Body_Armours_int: iLvl 79 · 에너지 보호막 최대치 +(91—96) / iLvl 70 · 에너지 보호막 최대치 +(81—90) ; Body_Armours_str_dex: iLvl 75 · 방어도 +(150—170) / 회피 +(142—161) / iLvl 65 · 방어도 +(128—149) / 회피 +(120—141) ; Body_Armours_str_int: iLvl 75 · 방어도 +(150—170) / 에너지 보호막 최대치 +(43—48) / iLvl 65 · 방어도 +(128—149) / 에너지 보호막 최대치 +(37—42) ; Body_Armours_dex_int: iLvl 75 · 회피 +(142—161) / 에너지 보호막 최대치 +(43—48) / iLvl 65 · 회피 +(120—141) / 에너지 보호막 최대치 +(37—42) ; Body_Armours_str_dex_int: iLvl 79 · 방어도 +(278—310) / 회피 +(262—300) / 에너지 보호막 최대치 +(91—96) / iLvl 75 · 방어도 +(249—277) / 회피 +(235—261) / 방어도 +(150—170) / 회피 +(142—161) / 방어도 +(150—170) / 에너지 보호막 최대치 +(43—48) / 회피 +(142—161) / 에너지 보호막 최대치 +(43—48)
- **BaseLocalDefencesAndDefencePercent** (변형별) — Body_Armours_str: iLvl 78 · 방어도 +(76—95) / 방어도 (39—42)% 증가 / iLvl 60 · 방어도 +(58—75) / 방어도 (33—38)% 증가 ; Body_Armours_dex: iLvl 78 · 회피 +(71—90) / 회피 (39—42)% 증가 / iLvl 60 · 회피 +(54—70) / 회피 (33—38)% 증가 ; Body_Armours_int: iLvl 78 · 에너지 보호막 최대치 +(26—30) / 에너지 보호막 (39—42)% 증가 / iLvl 60 · 에너지 보호막 최대치 +(21—25) / 에너지 보호막 (33—38)% 증가 ; Body_Armours_str_dex: iLvl 78 · 방어도 +(42—52) / 회피 +(40—50) / 방어도 및 회피 (39—42)% 증가 / iLvl 60 · 방어도 +(33—41) / 회피 +(30—39) / 방어도 및 회피 (33—38)% 증가 ; Body_Armours_str_int: iLvl 78 · 방어도 +(42—52) / 에너지 보호막 최대치 +(13—15) / 방어도 및 에너지 보호막 (39—42)% 증가 / iLvl 60 · 방어도 +(33—41) / 에너지 보호막 최대치 +(11—12) / 방어도 및 에너지 보호막 (33—38)% 증가 ; Body_Armours_dex_int: iLvl 78 · 회피 +(40—50) / 에너지 보호막 최대치 +(13—15) / 회피 및 에너지 보호막 (39—42)% 증가 / iLvl 60 · 회피 +(30—39) / 에너지 보호막 최대치 +(11—12) / 회피 및 에너지 보호막 (33—38)% 증가
- **BaseLocalDefencesAndLife** (변형별) — Body_Armours_str: iLvl 78 · 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Body_Armours_dex: iLvl 78 · 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Body_Armours_int: iLvl 78 · 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Body_Armours_str_dex: iLvl 78 · 방어도 및 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Body_Armours_str_int: iLvl 78 · 방어도 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Body_Armours_dex_int: iLvl 78 · 회피 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41)
- **BaseSpirit** (공통) — T1: iLvl 78 · 정신력 +(57—61) · T2: iLvl 65 · 정신력 +(54—56)
- **FireResistance** (공통) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (공통) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (공통) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (공통) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **ArmourAppliesToElementalDamage** (공통) — T1: iLvl 81 · 방어도의 +(44—50)%가 원소 피해에도 적용 · T2: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용
- **EvasionAppliesToDeflection** (공통) — T1: iLvl 81 · 회피의 (24—26)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득
- **EnergyShieldRegeneration** (공통) — T1: iLvl 81 · 에너지 보호막 재충전 속도 (24—27)% 증가 · T2: iLvl 66 · 에너지 보호막 재충전 속도 (20—23)% 증가
- **LifeRegeneration** (공통) — T1: iLvl 81 · 1초마다 생명력 (33.1—36) 재생 · T2: iLvl 75 · 1초마다 생명력 (29.1—33) 재생
- **Strength** (공통) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (공통) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (공통) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **StunThreshold** (공통) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)
- **ReducedAilmentDuration** (공통) — T1: iLvl 76 · 플레이어에게 적용되는 출혈 지속시간 (60—56)% 감소 / 플레이어에게 적용되는 중독 지속시간 (60—56)% 감소 / 플레이어에게 적용되는 점화 지속시간 (56—60)% 감소 · T2: iLvl 64 · 플레이어에게 적용되는 출혈 지속시간 (55—51)% 감소 / 플레이어에게 적용되는 중독 지속시간 (55—51)% 감소 / 플레이어에게 적용되는 점화 지속시간 (51—55)% 감소
- **Thorns** (공통) — T1: iLvl 74 · (101—151)~(152—220) 물리 가시 피해 · T2: iLvl 63 · (64—97)~(98—145) 물리 가시 피해

## 27. 장갑 (Gloves)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 71+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스 (변형별 상위)**

| 변형 | 한글명 | English | 요구 레벨 | 기본 성능 |
|---|---|---|---|---|
| 장갑(힘) | 거대한 미트 | Massive Mitts | 80 | 방어도: 187 |
| 장갑(힘) | 바알 미트 | Vaal Mitts | 75 | 방어도: 179 |
| 장갑(힘) | 화려한 미트 | Ornate Mitts | 70 | 방어도: 171 |
| 장갑(민첩) | 광택 나는 팔보호구 | Polished Bracers | 80 | 회피: 170 |
| 장갑(민첩) | 가시 돋친 팔보호구 | Barbed Bracers | 75 | 회피: 163 |
| 장갑(민첩) | 우수한 팔보호구 | Grand Bracers | 70 | 회피: 155 |
| 장갑(지능) | 사이렌비늘 장갑 | Sirenscale Gloves | 80 | 에너지 보호막: 54 |
| 장갑(지능) | 바알 장갑 | Vaal Gloves | 75 | 에너지 보호막: 51 |
| 장갑(지능) | 호화로운 장갑 | Opulent Gloves | 70 | 에너지 보호막: 48 |
| 장갑(힘/민첩) | 검은강철 건틀릿 | Blacksteel Gauntlets | 80 | 방어도: 103; 회피: 94 |
| 장갑(힘/민첩) | 광신자 건틀릿 | Cultist Gauntlets | 75 | 방어도: 98; 회피: 90 |
| 장갑(힘/민첩) | 고대 건틀릿 | Ancient Gauntlets | 70 | 방어도: 89; 회피: 81 |
| 장갑(힘/지능) | 지지자 수갑 | Adherent Cuffs | 80 | 방어도: 98; 에너지 보호막: 27 |
| 장갑(힘/지능) | 번뜩이는 수갑 | Gleaming Cuffs | 75 | 방어도: 94; 에너지 보호막: 26 |
| 장갑(힘/지능) | 고대의 수갑 | Ancient Cuffs | 70 | 방어도: 89; 에너지 보호막: 25 |
| 장갑(민첩/지능) | 고정된 싸개 | Secured Wraps | 80 | 회피: 94; 에너지 보호막: 29 |
| 장갑(민첩/지능) | 바알 싸개 | Vaal Wraps | 75 | 회피: 90; 에너지 보호막: 27 |
| 장갑(민첩/지능) | 우아한 싸개 | Elegant Wraps | 70 | 회피: 85; 에너지 보호막: 26 |

**코어 유효 옵션 조합**

- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 생명력 + 방어%: `IncreasedLife + DefencesPercent`
- 생명력 + 공격 속도: `IncreasedLife + IncreasedAttackSpeed`
- 공격 속도 + 치명타 확률: `IncreasedAttackSpeed + CriticalStrikeChanceIncrease`
- 방어% + 방어도/회피/ES: `DefencesPercent + BaseLocalDefences`
- 생명력 + 방어도/회피/ES: `IncreasedLife + BaseLocalDefences`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 41, `모든 근접 스킬 레벨 +2` (weight 250) · 모든 근접 스킬 레벨 +2 (T1, ilvl41) — 부가 가치

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(140—159) (iLvl 60) / DefencesPercent T1: 방어도 (92—100)% 증가 (iLvl 65) / BaseLocalDefences T1: 방어도 +(160—190) (iLvl 54) / BaseLocalDefencesAndLife T1: 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) (iLvl 78) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82) / ColdResistance T1: 냉기 저항 +(41—45)% (iLvl 82)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (공통) — T1: iLvl 60 · 생명력 최대치 +(140—159) · T2: iLvl 54 · 생명력 최대치 +(120—139)
- **DefencesPercent** (변형별) — Gloves_str: iLvl 65 · 방어도 (92—100)% 증가 / iLvl 60 · 방어도 (80—91)% 증가 ; Gloves_dex: iLvl 65 · 회피 (92—100)% 증가 / iLvl 60 · 회피 (80—91)% 증가 ; Gloves_int: iLvl 65 · 에너지 보호막 (92—100)% 증가 / iLvl 60 · 에너지 보호막 (80—91)% 증가 ; Gloves_str_dex: iLvl 65 · 방어도 및 회피 (92—100)% 증가 / iLvl 60 · 방어도 및 회피 (80—91)% 증가 ; Gloves_str_int: iLvl 65 · 방어도 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 방어도 및 에너지 보호막 (80—91)% 증가 ; Gloves_dex_int: iLvl 65 · 회피 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 회피 및 에너지 보호막 (80—91)% 증가
- **BaseLocalDefences** (변형별) — Gloves_str: iLvl 54 · 방어도 +(160—190) / iLvl 46 · 방어도 +(128—159) ; Gloves_dex: iLvl 54 · 회피 +(147—176) / iLvl 46 · 회피 +(117—146) ; Gloves_int: iLvl 54 · 에너지 보호막 최대치 +(48—60) / iLvl 46 · 에너지 보호막 최대치 +(42—47) ; Gloves_str_dex: iLvl 46 · 방어도 +(72—85) / 회피 +(65—78) / iLvl 33 · 방어도 +(47—71) / 회피 +(42—64) ; Gloves_str_int: iLvl 46 · 방어도 +(72—85) / 에너지 보호막 최대치 +(22—25) / iLvl 33 · 방어도 +(47—71) / 에너지 보호막 최대치 +(16—21) ; Gloves_dex_int: iLvl 46 · 회피 +(65—78) / 에너지 보호막 최대치 +(22—25) / iLvl 33 · 회피 +(42—64) / 에너지 보호막 최대치 +(16—21)
- **BaseLocalDefencesAndLife** (변형별) — Gloves_str: iLvl 78 · 방어도 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Gloves_dex: iLvl 78 · 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Gloves_int: iLvl 78 · 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Gloves_str_dex: iLvl 78 · 방어도 및 회피 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 회피 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Gloves_str_int: iLvl 78 · 방어도 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 방어도 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41) ; Gloves_dex_int: iLvl 78 · 회피 및 에너지 보호막 (39—42)% 증가 / 생명력 최대치 +(42—49) / iLvl 60 · 회피 및 에너지 보호막 (33—38)% 증가 / 생명력 최대치 +(33—41)
- **FireResistance** (공통) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (공통) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (공통) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (공통) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **ArmourAppliesToElementalDamage** (공통) — T1: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용 · T2: iLvl 48 · 방어도의 +(32—37)%가 원소 피해에도 적용
- **EvasionAppliesToDeflection** (공통) — T1: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 48 · 회피의 (18—20)%와 동일한 튕겨내기 평점 획득
- **EnergyShieldRegeneration** (공통) — T1: iLvl 48 · 에너지 보호막 재충전 속도 (16—19)% 증가 · T2: -
- **IncreasedAttackSpeed** (공통) — T1: iLvl 60 · 공격 속도 (14—16)% 증가 · T2: iLvl 37 · 공격 속도 (11—13)% 증가
- **CriticalStrikeChanceIncrease** (공통) — T1: iLvl 58 · 치명타 확률 (30—34)% 증가 · T2: iLvl 44 · 치명타 확률 (25—29)% 증가
- **IncreasedAccuracy** (공통) — T1: iLvl 76 · 정확도 +(451—550) · T2: iLvl 67 · 정확도 +(347—450)
- **IncreaseSocketedGemLevel** (공통) — T1: iLvl 41 · 모든 근접 스킬 레벨 +2 · T2: iLvl 5 · 모든 근접 스킬 레벨 +1
- **Strength** (공통) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (공통) — T1: iLvl 81 · 민첩 +(34—36) · T2: iLvl 74 · 민첩 +(31—33)
- **Intelligence** (공통) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **LifeLeech** (공통) — T1: iLvl 65 · 물리 공격 피해의 (9—9.9)%를 생명력으로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (8—8.9)%를 생명력으로 흡수
- **ManaLeech** (공통) — T1: iLvl 65 · 물리 공격 피해의 (8—8.9)%를 마나로 흡수 · T2: iLvl 54 · 물리 공격 피해의 (7—7.9)%를 마나로 흡수
- **PhysicalDamage** (공통) — T1: iLvl 75 · 공격 시 물리 피해 (12—19)~(22—32) 추가 · T2: iLvl 65 · 공격 시 물리 피해 (10—15)~(18—26) 추가
- **FireDamage** (공통) — T1: iLvl 75 · 공격 시 화염 피해 (25—29)~(37—45) 추가 · T2: iLvl 65 · 공격 시 화염 피해 (20—24)~(33—36) 추가
- **ColdDamage** (공통) — T1: iLvl 75 · 공격 시 냉기 피해 (21—24)~(32—37) 추가 · T2: iLvl 65 · 공격 시 냉기 피해 (16—20)~(25—31) 추가
- **LightningDamage** (공통) — T1: iLvl 75 · 공격 시 번개 피해 (1—4)~(60—71) 추가 · T2: iLvl 65 · 공격 시 번개 피해 (1—3)~(48—59) 추가

## 28. 장화 (Boots)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 72+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스 (변형별 상위)**

| 변형 | 한글명 | English | 요구 레벨 | 기본 성능 |
|---|---|---|---|---|
| 장화(힘) | 타살리오의 각반 | Tasalian Greaves | 80 | 방어도: 280 |
| 장화(힘) | 바알 각반 | Vaal Greaves | 75 | 방어도: 268 |
| 장화(힘) | 화려한 각반 | Ornate Greaves | 70 | 방어도: 256 |
| 장화(민첩) | 비룡가죽 장화 | Drakeskin Boots | 80 | 회피: 255 |
| 장화(민첩) | 용 비늘 장화 | Dragonscale Boots | 75 | 회피: 244 |
| 장화(민첩) | 기병대 장화 | Cavalry Boots | 70 | 회피: 233 |
| 장화(지능) | 세케마 샌들 | Sekhema Sandals | 80 | 에너지 보호막: 83 |
| 장화(지능) | 모래맹세 샌들 | Sandsworn Sandals | 75 | 에너지 보호막: 78 |
| 장화(지능) | 호화로운 슬리퍼 | Luxurious Slippers | 70 | 에너지 보호막: 73 |
| 장화(힘/민첩) | 검은강철 발 덮개 | Blacksteel Sabatons | 80 | 방어도: 154; 회피: 140 |
| 장화(힘/민첩) | 요새 발 덮개 | Fortress Sabatons | 75 | 방어도: 147; 회피: 134 |
| 장화(힘/민첩) | 귀족 발 덮개 | Noble Sabatons | 70 | 방어도: 141; 회피: 128 |
| 장화(힘/지능) | 난해한 레깅스 | Cryptic Leggings | 80 | 방어도: 134; 에너지 보호막: 37 |
| 장화(힘/지능) | 마법사 레깅스 | Warlock Leggings | 75 | 방어도: 134; 에너지 보호막: 37 |
| 장화(힘/지능) | 사도 레깅스 | Apostle Leggings | 70 | 방어도: 134; 에너지 보호막: 37 |
| 장화(민첩/지능) | 단검발 신발 | Daggerfoot Shoes | 80 | 회피: 140; 에너지 보호막: 43 |
| 장화(민첩/지능) | 빠른 미끄러짐 신발 | Quickslip Shoes | 75 | 회피: 134; 에너지 보호막: 41 |
| 장화(민첩/지능) | 홀린 신발 | Charmed Shoes | 70 | 회피: 128; 에너지 보호막: 39 |

**코어 유효 옵션 조합**

- 이동 속도 + 생명력: `MovementVelocity + IncreasedLife`
- 이동 속도 + 원소 저항: `MovementVelocity + FireResistance or ColdResistance or LightningResistance`
- 이동 속도 + 방어%: `MovementVelocity + DefencesPercent`
- 이동 속도 + 방어도/회피/ES: `MovementVelocity + BaseLocalDefences`
- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`

**단독 S급 후보 (T1 기준)**

- MovementVelocity — T1 iLvl 82, `이동 속도 35% 증가` (weight 1000) · 이동 속도 35% 증가 (T1, ilvl82) — 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: MovementVelocity T1: 이동 속도 35% 증가 (iLvl 82) / IncreasedLife T1: 생명력 최대치 +(140—159) (iLvl 60) / DefencesPercent T1: 방어도 (92—100)% 증가 (iLvl 65) / BaseLocalDefences T1: 방어도 +(160—190) (iLvl 54) / DefencesPercentAndStunThreshold T1: 방어도 (39—42)% 증가 / 기절 한계치 +(95—136) (iLvl 74) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **MovementVelocity** (공통) — T1: iLvl 82 · 이동 속도 35% 증가 · T2: iLvl 65 · 이동 속도 30% 증가
- **IncreasedLife** (공통) — T1: iLvl 60 · 생명력 최대치 +(140—159) · T2: iLvl 54 · 생명력 최대치 +(120—139)
- **DefencesPercent** (변형별) — Boots_str: iLvl 65 · 방어도 (92—100)% 증가 / iLvl 60 · 방어도 (80—91)% 증가 ; Boots_dex: iLvl 65 · 회피 (92—100)% 증가 / iLvl 60 · 회피 (80—91)% 증가 ; Boots_int: iLvl 65 · 에너지 보호막 (92—100)% 증가 / iLvl 60 · 에너지 보호막 (80—91)% 증가 ; Boots_str_dex: iLvl 65 · 방어도 및 회피 (92—100)% 증가 / iLvl 60 · 방어도 및 회피 (80—91)% 증가 ; Boots_str_int: iLvl 65 · 방어도 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 방어도 및 에너지 보호막 (80—91)% 증가 ; Boots_dex_int: iLvl 65 · 회피 및 에너지 보호막 (92—100)% 증가 / iLvl 60 · 회피 및 에너지 보호막 (80—91)% 증가
- **BaseLocalDefences** (변형별) — Boots_str: iLvl 54 · 방어도 +(160—190) / iLvl 46 · 방어도 +(128—159) ; Boots_dex: iLvl 54 · 회피 +(147—176) / iLvl 46 · 회피 +(117—146) ; Boots_int: iLvl 54 · 에너지 보호막 최대치 +(48—60) / iLvl 46 · 에너지 보호막 최대치 +(42—47) ; Boots_str_dex: iLvl 46 · 방어도 +(72—85) / 회피 +(65—78) / iLvl 33 · 방어도 +(47—71) / 회피 +(42—64) ; Boots_str_int: iLvl 46 · 방어도 +(72—85) / 에너지 보호막 최대치 +(22—25) / iLvl 33 · 방어도 +(47—71) / 에너지 보호막 최대치 +(16—21) ; Boots_dex_int: iLvl 46 · 회피 +(65—78) / 에너지 보호막 최대치 +(22—25) / iLvl 33 · 회피 +(42—64) / 에너지 보호막 최대치 +(16—21)
- **DefencesPercentAndStunThreshold** (변형별) — Boots_str: iLvl 74 · 방어도 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 방어도 (33—38)% 증가 / 기절 한계치 +(64—94) ; Boots_dex: iLvl 74 · 회피 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 회피 (33—38)% 증가 / 기절 한계치 +(64—94) ; Boots_int: iLvl 74 · 에너지 보호막 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 에너지 보호막 (33—38)% 증가 / 기절 한계치 +(64—94) ; Boots_str_dex: iLvl 74 · 방어도 및 회피 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 방어도 및 회피 (33—38)% 증가 / 기절 한계치 +(64—94) ; Boots_str_int: iLvl 74 · 방어도 및 에너지 보호막 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 방어도 및 에너지 보호막 (33—38)% 증가 / 기절 한계치 +(64—94) ; Boots_dex_int: iLvl 74 · 회피 및 에너지 보호막 (39—42)% 증가 / 기절 한계치 +(95—136) / iLvl 63 · 회피 및 에너지 보호막 (33—38)% 증가 / 기절 한계치 +(64—94)
- **FireResistance** (공통) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (공통) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (공통) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (공통) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **StunThreshold** (공통) — T1: iLvl 80 · 기절 한계치 +(305—352) · T2: iLvl 72 · 기절 한계치 +(254—304)
- **ArmourAppliesToElementalDamage** (공통) — T1: iLvl 66 · 방어도의 +(38—43)%가 원소 피해에도 적용 · T2: iLvl 48 · 방어도의 +(32—37)%가 원소 피해에도 적용
- **EvasionAppliesToDeflection** (공통) — T1: iLvl 66 · 회피의 (21—23)%와 동일한 튕겨내기 평점 획득 · T2: iLvl 48 · 회피의 (18—20)%와 동일한 튕겨내기 평점 획득
- **EnergyShieldRegeneration** (공통) — T1: iLvl 48 · 에너지 보호막 재충전 속도 (16—19)% 증가 · T2: -
- **LifeRegeneration** (공통) — T1: iLvl 58 · 1초마다 생명력 (18.1—23) 재생 · T2: iLvl 47 · 1초마다 생명력 (13.1—18) 재생
- **Strength** (공통) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (공통) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (공통) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **IncreasedMana** (공통) — T1: iLvl 60 · 마나 최대치 +(105—124) · T2: iLvl 54 · 마나 최대치 +(90—104)
- **ReducedAilmentDuration** (공통) — T1: iLvl 75 · 플레이어에게 적용되는 감전 지속시간 (56—60)% 감소 / 플레이어에게 적용되는 냉각 지속시간 (56—60)% 감소 / 플레이어에게 적용되는 동결 지속시간 (56—60)% 감소 · T2: iLvl 63 · 플레이어에게 적용되는 감전 지속시간 (51—55)% 감소 / 플레이어에게 적용되는 냉각 지속시간 (51—55)% 감소 / 플레이어에게 적용되는 동결 지속시간 (51—55)% 감소

---

# 장신구

## 29. 목걸이 (Amulets)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 75+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 별의 목걸이 | Stellar Amulet | 25 | 모든 능력치 +(5—7) |
| 태양의 목걸이 | Solar Amulet | 30 | 정신력 +(10—15) |
| 진홍색 목걸이 | Crimson Amulet | None | 1초마다 생명력 (2—4) 재생 |
| 진줏빛 목걸이 | Pearlescent Amulet | 8 | 모든 원소 저항 +(7—10)% |
| 현실 합치 사슬 | Veridical Chain | 52 | 최대 룬 수호 +(30—40) |
| 황혼 목걸이 | Dusk Amulet | None | 접두어 속성 부여의 최대 개수 +1개 / 접미어 속성 부여의 최대 개수 -1개 |
| 석양 목걸이 | Gloam Amulet | None | 접두어 속성 부여의 최대 개수 -1개 / 접미어 속성 부여의 최대 개수 +1개 |
| 황금 목걸이 | Gold Amulet | 35 | 발견하는 아이템 희귀도 (12—20)% 증가 |
| 혈석 목걸이 | Bloodstone Amulet | 18 | 생명력 최대치 +(30—40) |
| 달의 목걸이 | Lunar Amulet | 14 | 에너지 보호막 최대치 +(20—30) |

**코어 유효 옵션 조합**

- +스킬 레벨 + 정신력: `IncreaseSocketedGemLevel + BaseSpirit`
- +스킬 레벨 + 생명력: `IncreaseSocketedGemLevel + IncreasedLife`
- +스킬 레벨 + 모든 원소 저항: `IncreaseSocketedGemLevel + AllResistances`
- +스킬 레벨 + 치명타 피해: `IncreaseSocketedGemLevel + CriticalStrikeMultiplier`
- 정신력 + 생명력: `BaseSpirit + IncreasedLife`
- 정신력 + 모든 원소 저항: `BaseSpirit + AllResistances`
- 생명력 + 모든 원소 저항: `IncreasedLife + AllResistances`
- 생명력% + 모든 원소 저항: `MaximumLifeIncreasePercent + AllResistances`
- 시전 속도 + 주문 피해: `IncreasedCastSpeed + SpellDamage`
- 치명타 확률 + 치명타 피해: `CriticalStrikeChanceIncrease + CriticalStrikeMultiplier`

**단독 S급 후보 (T1 기준)**

- IncreaseSocketedGemLevel — T1 iLvl 75, `모든 주문 스킬 레벨 +3` (weight 100) · 모든 주문/소환수/근접/투사체 스킬 레벨 +3 (T1, ilvl75) — 단독 S급
- BaseSpirit — T1 iLvl 54, `정신력 +(47—50)` (weight 400) · 정신력 +47~50 (T1, ilvl54) — 단독 S급(고수치 정신력)

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreaseSocketedGemLevel T1: 모든 주문 스킬 레벨 +3 (iLvl 75) / BaseSpirit T1: 정신력 +(47—50) (iLvl 54) / IncreasedLife T1: 생명력 최대치 +(140—159) (iLvl 60) / AllResistances T1: 모든 원소 저항 +(17—18)% (iLvl 80) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82) / ColdResistance T1: 냉기 저항 +(41—45)% (iLvl 82)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreaseSocketedGemLevel** (접미) — T1: iLvl 75 · 모든 주문 스킬 레벨 +3 / 모든 소환수 스킬 레벨 +3 / 모든 덫 스킬 레벨 +3 / 모든 근접 스킬 레벨 +3 / 모든 투사체 스킬 레벨 +3 · T2: iLvl 41 · 모든 주문 스킬 레벨 +2 / 모든 소환수 스킬 레벨 +2 / 모든 덫 스킬 레벨 +2 / 모든 근접 스킬 레벨 +2 / 모든 투사체 스킬 레벨 +2
- **BaseSpirit** (접두) — T1: iLvl 54 · 정신력 +(47—50) · T2: iLvl 46 · 정신력 +(43—46)
- **IncreasedLife** (접두) — T1: iLvl 60 · 생명력 최대치 +(140—159) · T2: iLvl 54 · 생명력 최대치 +(120—139)
- **AllResistances** (접미) — T1: iLvl 80 · 모든 원소 저항 +(17—18)% · T2: iLvl 68 · 모든 원소 저항 +(15—16)%
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **CriticalStrikeChanceIncrease** (접미) — T1: iLvl 72 · 치명타 확률 (35—40)% 증가 · T2: iLvl 58 · 치명타 확률 (30—34)% 증가
- **CriticalStrikeMultiplier** (접미) — T1: iLvl 74 · 치명타 피해 보너스 (35—39)% 증가 · T2: iLvl 59 · 치명타 피해 보너스 (30—34)% 증가
- **IncreasedCastSpeed** (접미) — T1: iLvl 66 · 시전 속도 (21—24)% 증가 · T2: iLvl 60 · 시전 속도 (19—20)% 증가
- **SpellDamage** (접두) — T1: iLvl 75 · 주문 피해 (39—45)% 증가 · T2: iLvl 60 · 주문 피해 (33—38)% 증가
- **MaximumLifeIncreasePercent** (접두) — T1: iLvl 75 · 최대 생명력 (7—8)% 증가 · T2: iLvl 60 · 최대 생명력 (5—6)% 증가
- **MaximumManaIncreasePercent** (접두) — T1: iLvl 75 · 최대 마나 (7—8)% 증가 · T2: iLvl 60 · 최대 마나 (5—6)% 증가
- **AllAttributes** (접미) — T1: iLvl 82 · 모든 능력치 +(23—24) · T2: iLvl 75 · 모든 능력치 +(21—22)
- **IncreasedEnergyShield** (접두) — T1: iLvl 80 · 에너지 보호막 최대치 +(80—89) · T2: iLvl 70 · 에너지 보호막 최대치 +(71—79)
- **EnergyShieldPercent** (접두) — T1: iLvl 75 · 에너지 보호막 최대치 (45—50)% 증가 · T2: iLvl 65 · 에너지 보호막 최대치 (39—44)% 증가
- **EvasionRatingPercent** (접두) — T1: iLvl 77 · 회피 (45—50)% 증가 · T2: iLvl 70 · 회피 (39—44)% 증가
- **IncreasedPhysicalDamageReductionRatingPercent** (접두) — T1: iLvl 75 · 방어도 (45—50)% 증가 · T2: iLvl 65 · 방어도 (39—44)% 증가
- **PercentDamageGoesToMana** (접미) — T1: iLvl 80 · 받은 피해의 (22—24)%를 마나로 회생 · T2: iLvl 69 · 받은 피해의 (19—21)%를 마나로 회생
- **DamageTakenGainedAsLife** (접미) — T1: iLvl 79 · 받은 피해의 (22—24)%를 생명력으로 회생 · T2: iLvl 68 · 받은 피해의 (19—21)%를 생명력으로 회생
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **IncreasedMana** (접두) — T1: iLvl 82 · 마나 최대치 +(180—189) · T2: iLvl 75 · 마나 최대치 +(165—179)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (60—69)% 증가 · T2: iLvl 55 · 마나 재생 속도 (50—59)% 증가
- **LifeRegeneration** (접미) — T1: iLvl 75 · 1초마다 생명력 (29.1—33) 재생 · T2: iLvl 68 · 1초마다 생명력 (23.1—29) 재생
- **IncreasedAccuracy** (접두) — T1: iLvl 67 · 정확도 +(347—450) · T2: iLvl 58 · 정확도 +(237—346)
- **ItemFoundRarityIncreasePrefix** (접두) — T1: iLvl 47 · 발견하는 아이템 희귀도 (16—19)% 증가 · T2: iLvl 29 · 발견하는 아이템 희귀도 (12—15)% 증가
- **ItemFoundRarityIncrease** (접미) — T1: iLvl 40 · 발견하는 아이템 희귀도 (15—18)% 증가 · T2: iLvl 24 · 발견하는 아이템 희귀도 (11—14)% 증가

## 30. 반지 (Rings)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 71+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 활력 반지 | Vitalic Ring | 40 | 최대 생명력 (4—6)% 증가 |
| 진주 반지 | Pearl Ring | 32 | 시전 속도 (7—10)% 증가 |
| 자수정 반지 | Amethyst Ring | 20 | 카오스 저항 +(7—13)% |
| 분광 반지 | Prismatic Ring | 35 | 모든 원소 저항 +(7—10)% |
| 쌍보석 반지 | Two-Stone Ring | 35 | 화염 및 냉기 저항 +(12—16)% |
| 황금 고리 | Golden Hoop | 12 | 모든 능력치 +(8—12) |
| 에메랄드 반지 | Emerald Ring | 26 | 정확도 +(120—160) |
| 역학 반지 | Kinetic Ring | 40 | 공격 시 물리 피해 (6—9)~(11—15) 추가 |
| 몽상 반지 | Oneiric Ring | 47 | 카오스 피해 (11—23)% 증가 |
| 무보석 반지 | Unset Ring | 44 | 스킬 슬롯 1개 추가 |
| 생물정역학 반지 | Biostatic Ring | 52 | 모든 저항 최대치 +1% |
| 제련된 균열 반지 | Refined Breach Ring | 40 | 최대 퀄리티 +25% |
| 균열 반지 | Breach Ring | 40 | 최대 퀄리티 +20% |

**코어 유효 옵션 조합**

- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 생명력 + 카오스 저항: `IncreasedLife + ChaosResistance`
- 생명력 + 모든 원소 저항: `IncreasedLife + AllResistances`
- 원소 저항 + 모든 원소 저항: `FireResistance or ColdResistance or LightningResistance + AllResistances`
- 시전 속도 + 생명력/마나: `IncreasedCastSpeed + IncreasedMana or IncreasedLife`
- 시전 속도 + 번개 플랫: `IncreasedCastSpeed + LightningDamage`
- 화염 피해% + 화염 플랫: `FireDamagePercentage + FireDamage`
- 냉기 피해% + 냉기 플랫: `ColdDamagePercentage + ColdDamage`
- 번개 피해% + 번개 플랫: `LightningDamagePercentage + LightningDamage`
- 속성 + 생명력: `Dexterity or Intelligence or Strength or AllAttributes + IncreasedLife`

**단독 S급 후보 (T1 기준)**

- IncreasedCastSpeed — T1 iLvl 60, `시전 속도 (19—20)% 증가` (weight 1) · 시전 속도 19~20% (T1, ilvl60, weight 1) — 초저확률 단독 S급
- ChaosResistance — T1 iLvl 81, `카오스 저항 +(24—27)%` (weight 250) · 카오스 저항 +24~27% (T1, ilvl81) — 단독으로도 고가

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(120—139) (iLvl 54) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82) / ColdResistance T1: 냉기 저항 +(41—45)% (iLvl 82) / LightningResistance T1: 번개 저항 +(41—45)% (iLvl 82) / ChaosResistance T1: 카오스 저항 +(24—27)% (iLvl 81) / AllResistances T1: 모든 원소 저항 +(15—16)% (iLvl 68)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 54 · 생명력 최대치 +(120—139) · T2: iLvl 46 · 생명력 최대치 +(100—119)
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **AllResistances** (접미) — T1: iLvl 68 · 모든 원소 저항 +(15—16)% · T2: iLvl 54 · 모든 원소 저항 +(12—14)%
- **IncreasedCastSpeed** (접미) — T1: iLvl 60 · 시전 속도 (19—20)% 증가 · T2: iLvl 51 · 시전 속도 (17—18)% 증가
- **PhysicalDamage** (접두) — T1: iLvl 75 · 공격 시 물리 피해 (12—19)~(22—32) 추가 · T2: iLvl 65 · 공격 시 물리 피해 (10—15)~(18—26) 추가
- **FireDamage** (접두) — T1: iLvl 75 · 공격 시 화염 피해 (25—29)~(37—45) 추가 · T2: iLvl 65 · 공격 시 화염 피해 (20—24)~(33—36) 추가
- **ColdDamage** (접두) — T1: iLvl 75 · 공격 시 냉기 피해 (21—24)~(32—37) 추가 · T2: iLvl 65 · 공격 시 냉기 피해 (16—20)~(25—31) 추가
- **LightningDamage** (접두) — T1: iLvl 75 · 공격 시 번개 피해 (1—4)~(60—71) 추가 · T2: iLvl 65 · 공격 시 번개 피해 (1—3)~(48—59) 추가
- **FireDamagePercentage** (접두) — T1: iLvl 75 · 화염 피해 (35—40)% 증가 · T2: iLvl 65 · 화염 피해 (29—34)% 증가
- **ColdDamagePercentage** (접두) — T1: iLvl 75 · 냉기 피해 (35—40)% 증가 · T2: iLvl 65 · 냉기 피해 (29—34)% 증가
- **LightningDamagePercentage** (접두) — T1: iLvl 75 · 번개 피해 (35—40)% 증가 · T2: iLvl 65 · 번개 피해 (29—34)% 증가
- **IncreasedChaosDamage** (접두) — T1: iLvl 75 · 카오스 피해 (35—40)% 증가 · T2: iLvl 65 · 카오스 피해 (29—34)% 증가
- **IncreasedAccuracy** (접두) — T1: iLvl 67 · 정확도 +(347—450) · T2: iLvl 58 · 정확도 +(237—346)
- **Dexterity** (접미) — T1: iLvl 74 · 민첩 +(31—33) · T2: iLvl 66 · 민첩 +(28—30)
- **Intelligence** (접미) — T1: iLvl 74 · 지능 +(31—33) · T2: iLvl 66 · 지능 +(28—30)
- **Strength** (접미) — T1: iLvl 74 · 힘 +(31—33) · T2: iLvl 66 · 힘 +(28—30)
- **AllAttributes** (접미) — T1: iLvl 33 · 모든 능력치 +(11—13) · T2: iLvl 22 · 모든 능력치 +(8—10)
- **IncreasedMana** (접두) — T1: iLvl 75 · 마나 최대치 +(165—179) · T2: iLvl 70 · 마나 최대치 +(150—164)
- **ManaRegeneration** (접미) — T1: iLvl 79 · 마나 재생 속도 (60—69)% 증가 · T2: iLvl 55 · 마나 재생 속도 (50—59)% 증가
- **IncreasedEvasionRating** (접두) — T1: iLvl 70 · 회피 +(203—233) · T2: iLvl 65 · 회피 +(175—202)
- **LifeRegeneration** (접미) — T1: iLvl 47 · 1초마다 생명력 (13.1—18) 재생 · T2: iLvl 35 · 1초마다 생명력 (9.1—13) 재생
- **ItemFoundRarityIncreasePrefix** (접두) — T1: iLvl 47 · 발견하는 아이템 희귀도 (16—19)% 증가 · T2: iLvl 29 · 발견하는 아이템 희귀도 (12—15)% 증가
- **ItemFoundRarityIncrease** (접미) — T1: iLvl 40 · 발견하는 아이템 희귀도 (15—18)% 증가 · T2: iLvl 24 · 발견하는 아이템 희귀도 (11—14)% 증가
- **LifeLeech** (접미) — T1: iLvl 38 · 물리 공격 피해의 (7—7.9)%를 생명력으로 흡수 · T2: iLvl 21 · 물리 공격 피해의 (6—6.9)%를 생명력으로 흡수
- **ManaLeech** (접미) — T1: iLvl 38 · 물리 공격 피해의 (6—6.9)%를 마나로 흡수 · T2: iLvl 21 · 물리 공격 피해의 (5—5.9)%를 마나로 흡수

## 31. 허리띠 (Belts)

- **ilvl 컷**: 핵심 T1 **iLvl 82+**, 핵심 T2 **iLvl 74+** (핵심 패밀리 기준 최대 요구치).

**최상위 엔드게임 베이스** (요구 레벨 상위, 룬벼림·룬숙련 제외)

| 한글명 | English | 요구 레벨 | 기본 성능 / 고정 옵션 |
|---|---|---|---|
| 섬세한 허리띠 | Fine Belt | 61 | 호신부 슬롯 (1—3)개 보유 |
| 추 허리띠 | Loaded Belt | 60 | 호신부 슬롯 (1—3)개 보유 |
| 특수 허리띠 | Utility Belt | 54 | 호신부 슬롯 (1—3)개 보유 |
| 무거운 허리띠 | Heavy Belt | 50 | 호신부 슬롯 (1—3)개 보유 |
| 뒤를 쫓는 허리띠 | Stalking Belt | 50 | 호신부 슬롯 (1—3)개 보유 |
| 사슬 허리띠 | Mail Belt | 40 | 호신부 슬롯 (1—3)개 보유 |
| 이중 허리띠 | Double Belt | 44 | 호신부 슬롯 (1—3)개 보유 |

**코어 유효 옵션 조합**

- 생명력 + 원소 저항: `IncreasedLife + FireResistance or ColdResistance or LightningResistance`
- 생명력 + 카오스 저항: `IncreasedLife + ChaosResistance`
- 생명력 + 호신부 충전량: `IncreasedLife + BeltCharmChargesGained`
- 생명력 + 플라스크 충전량: `IncreasedLife + BeltFlaskChargesGained`
- 생명력 + 플라스크 회복 속도: `IncreasedLife + BeltFlaskRecoveryRate`
- 플라스크 충전 생성 + 플라스크 회복 속도: `FlaskChargeGeneration + BeltFlaskRecoveryRate`
- 생명력 + 힘: `IncreasedLife + Strength`

**단독 S급 후보 (T1 기준)**

- FlaskChargeGeneration — T1 iLvl 75, `플라스크가 1초마다 충전 (0.57—0.62) 획득` (weight 1) · 플라스크가 1초마다 충전 (0.57~0.62) (T1, ilvl75, weight 1) — 초저확률 단독 S급

**매직 1줄/2줄 분기 기준 (점수제 룰이 꺼진 호환 경로 — 기본 룰셋은 점수제 v0.2가 우선)**

- [호환 경로] 1줄: 위 코어 T1 중 하나면 **확장(Augment) → 재평가(A)**, T2면 확장 후 보류(B), 그 외 버림(C).
- [호환 경로] 2줄: 코어 조합 2옵션이 T1+T1/T1+T2면 **제왕/에센스(S)**, 코어 T1 + 살아있는 옵션이면 **에센스 또는 제왕(A)**, 코어 T1 + 죽은 옵션이면 제왕 후 재평가(B). 점수제 v0.2 적용 시에는 코어·서포트 기여점 합산으로 판정한다.
- 이 부위 코어 T1 예: IncreasedLife T1: 생명력 최대치 +(160—179) (iLvl 65) / FireResistance T1: 화염 저항 +(41—45)% (iLvl 82) / ColdResistance T1: 냉기 저항 +(41—45)% (iLvl 82) / LightningResistance T1: 번개 저항 +(41—45)% (iLvl 82) / ChaosResistance T1: 카오스 저항 +(24—27)% (iLvl 81) / BeltFlaskChargesGained T1: 플라스크 충전량 (35—40)% 증가 (iLvl 81)

**핵심·보조 패밀리 T1~T2 (poe2db 1.0 실측)**

- **IncreasedLife** (접두) — T1: iLvl 65 · 생명력 최대치 +(160—179) · T2: iLvl 60 · 생명력 최대치 +(140—159)
- **FireResistance** (접미) — T1: iLvl 82 · 화염 저항 +(41—45)% · T2: iLvl 71 · 화염 저항 +(36—40)%
- **ColdResistance** (접미) — T1: iLvl 82 · 냉기 저항 +(41—45)% · T2: iLvl 71 · 냉기 저항 +(36—40)%
- **LightningResistance** (접미) — T1: iLvl 82 · 번개 저항 +(41—45)% · T2: iLvl 71 · 번개 저항 +(36—40)%
- **ChaosResistance** (접미) — T1: iLvl 81 · 카오스 저항 +(24—27)% · T2: iLvl 68 · 카오스 저항 +(20—23)%
- **BeltFlaskChargesGained** (접미) — T1: iLvl 81 · 플라스크 충전량 (35—40)% 증가 · T2: iLvl 70 · 플라스크 충전량 (29—34)% 증가
- **BeltCharmChargesGained** (접미) — T1: iLvl 81 · 호신부 충전량 (35—40)% 증가 · T2: iLvl 70 · 호신부 충전량 (29—34)% 증가
- **BeltFlaskChargesUsed** (접미) — T1: iLvl 81 · 플라스크 충전 소모량 (25—23)% 감소 · T2: iLvl 72 · 플라스크 충전 소모량 (22—20)% 감소
- **BeltCharmChargesUsed** (접미) — T1: iLvl 81 · 호신부 충전 소모량 (25—23)% 감소 · T2: iLvl 72 · 호신부 충전 소모량 (22—20)% 감소
- **BeltFlaskRecoveryRate** (접두) — T1: iLvl 75 · 플라스크로 얻는 생명력 회복 속도 (35—40)% 증가 · T2: iLvl 63 · 플라스크로 얻는 마나 회복 속도 (35—40)% 증가
- **FlaskChargeGeneration** (접두) — T1: iLvl 75 · 플라스크가 1초마다 충전 (0.57—0.62) 획득 · T2: iLvl 55 · 플라스크가 1초마다 충전 (0.5—0.55) 획득
- **BeltCharmDuration** (접두) — T1: iLvl 75 · 호신부 효과 지속시간 (28—33)% 증가 · T2: iLvl 60 · 호신부 효과 지속시간 (22—27)% 증가
- **IncreasedPhysicalDamageReductionRating** (접두) — T1: iLvl 80 · 방어도 +(312—351) · T2: iLvl 70 · 방어도 +(268—311)
- **StunThreshold** (접미) — T1: iLvl 72 · 기절 한계치 +(254—304) · T2: iLvl 63 · 기절 한계치 +(207—253)
- **Strength** (접미) — T1: iLvl 81 · 힘 +(34—36) · T2: iLvl 74 · 힘 +(31—33)
- **IncreasedMana** (접두) — T1: iLvl 60 · 마나 최대치 +(105—124) · T2: iLvl 54 · 마나 최대치 +(90—104)
- **LifeRegeneration** (접미) — T1: iLvl 68 · 1초마다 생명력 (23.1—29) 재생 · T2: iLvl 58 · 1초마다 생명력 (18.1—23) 재생
- **Thorns** (접두) — T1: iLvl 74 · (101—151)~(152—220) 물리 가시 피해 · T2: iLvl 63 · (64—97)~(98—145) 물리 가시 피해

---

## 부록 A. 범용 패밀리 기준 메모

- 원소 저항 T1(41~45%)은 **iLvl 82**, T2(36~40%)는 iLvl 71. 카오스 저항 T1(24~27%)은 **iLvl 81**, T2(20~23%)는 68. 모든 원소 저항 T1(17~18%)은 iLvl 80(반지 15~16%는 68).
- 장화 이동 속도: T1 **35% (iLvl 82)**, T2 30% (iLvl 65).
- 물리 무기 `LocalPhysicalDamagePercent`: T1 170~179% (iLvl 82), T2 155~169% (iLvl 75) — 모든 물리 무기 공통.
- 무기 공격 속도(근접 창/육척봉/검/도끼/철퇴): T1 26~28% (iLvl 77, weight 1~400) / 원거리 활·석궁: T1 17~19% (iLvl 37, weight 400).
- 주문 무기 시전 속도: 지팡이 T1 43~48% (iLvl 80), 마법봉 T1 28~30% (iLvl 80).
- `IncreaseSocketedGemLevel` 티어는 같은 패밀리(예: 모든 주문 스킬 +n / 모든 화염 주문 +n)를 poe2db와 같은 규칙으로 합산 정렬한 값이다 — 마법봉 T1=원소 주문 +4(iLvl 75)·모든 주문 +3은 T2(iLvl 60), 지팡이 T1=모든 주문 +4/원소 +5(iLvl 78), 셉터 T1=모든 소환수 +4(iLvl 78), 목걸이 T1=모든 주문·소환수·근접·투사체 +3(iLvl 75).
- `모든 원소 저항 최대치 +2%`(방패 T1, iLvl 81) 와 `카오스 저항 최대치 +3%`(방패 T1, iLvl 81) — 방패 단독 S.
- **티어 밴드 겹침 주의**: `PhysicalDamage`(추가 물리 피해) 패밀리는 인접 티어 수치 범위가 일부 겹친다(예: Bows T1 26~39 / 44~66, T2 21~31 / 36~53). 같은 수치가 두 티어로 읽힐 수 있어 가이더는 더 좋은 티어로 표시하고 경고를 따로 남긴다. 나머지 패밀리는 밴드가 겹치지 않는다.

## 부록 B. 미확인으로 남긴 항목

- 실제 거래 시세(1엑잘 기준 컷, 디바인 가격대): **미확인** — 확인하지 않음.
- 특정 직업·빌드별 메타 가중치: **미확인** — 범용 기준만 작성, 빌드 편향 배제.
- 고유 아이템·주얼·플라스크·호신부·방어구 품질(퀄리티) 옵션: **이번 범위 아님(미확인)**.
- 룬벼림(Runeforged)/룬숙련(Runemastered) 베이스의 정확한 생성 규칙·가치: 데이터에는 이름/수치만 있고 생성 조건은 **미확인**.

