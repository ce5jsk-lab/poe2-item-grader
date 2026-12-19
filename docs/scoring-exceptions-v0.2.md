# 점수제 예외·상한·누락 패밀리 기준표 (v0.3 — #171~#175 확정 반영)

정본: **연속식 60% 점수제 단일 기준** (`S 70+ / A 55+ / B 30+ / 미만 C`, 옛 `코어 조합 T1+T1 = S` 및 `magic_branch` 분기 폐기)

## 1. 저항군 합산 상한 (`resistance_cap: 30`)
- 대상: `FireResistance`, `ColdResistance`, `LightningResistance`, `ChaosResistance`, `AllResistances`
- 규칙: 저항군 합산 기여 점수는 최대 **30점**(코어 T1 1줄 수준)으로 제한한다. 저항 3줄만으로는 B(30점)에 머물고, 생명력·피해 등 다른 코어가 함께 붙어야 A(55점+)로 올라간다.

## 2. 단일 코어 예외 (단독 경로 vs 짝 조건 경로 분리)

### A. 단독 B 예외 (`single_core_b_allowlist` — 점수 무관 B)
그 옵션 1줄만 보고도 단독 시세 검색/제작 가치가 확실한 경우만 허용한다.
| Family | 허용 티어 | 대상 부위 | 사유 |
| --- | --- | --- | --- |
| `MovementVelocity` | **T1만** | 장화 | 최고 이속 단독 제작/시세 가치 |
| `BaseSpirit` | **T1만** | 셉터·목걸이·갑옷 | 최고 스피릿 단독 빌드 문턱 |
| `IncreaseSocketedGemLevel` | **T2 이하 (T1~T2)** | 무기·목걸이·투구 등 | 스킬 레벨은 T2도 단독 핵심 스탯 |

### B. 짝 조건 경로 (`paired_core_gates` — 짝 존재 + 합산 30점 이상일 때만 B)
짝 옵션 없이 단독으로만 붙거나, 짝이 있어도 합산 30점 미만이면 **C**로 막는다.
| Family | 대상 티어 | 필수 짝 옵션 | 사유 |
| --- | --- | --- | --- |
| `MovementVelocity` | **T2** | 생명력 또는 저항 서포트 1줄+ | T2 이속 단독은 과탐, 생존/저항 짝+30점 이상일 때만 B |
| `LocalPhysicalDamagePercent` | **T2** | 플랫 물리 / 공속 / 치명타 1줄+ | 곱할 짝 없는 물리% T2 단독 제외 |
| `LocalIncreasedPhysicalDamagePercentAndAccuracyRating` | **T2** | 플랫 물리 / 공속 / 치명타 1줄+ | 곱할 짝 없는 물리% T2 단독 제외 |
| `SpellDamage` | **T2** | 시전속도 / 주문치명 / 스킬레벨 1줄+ | 곱할 짝 없는 주문% T2 단독 제외 |
| `WeaponCasterDamagePrefix` | **T2** | 시전속도 / 주문치명 / 스킬레벨 1줄+ | 곱할 짝 없는 주문% T2 단독 제외 |
| `LocalIncreasedSpiritPercent` | **전체(T1 포함)** | `BaseSpirit` 등 스피릿 짝 | 베이스 스피릿 없으면 T1 단독도 30점 미만/이상 무관 C |

*(저항·생명력·방어% 단독은 전부 탈락 — 코어 2줄 이상 또는 코어+서포트 30점 이상 필요)*

## 3. 빠진 family 분류 (`#159` 검수 반영)
### 코어 추가 (빌드 메커니즘·공격 횟수 직접 개방)
- `AdditionalAmmo` (공격 코어): 쇠뇌 탄약 수 증가는 딜 사이클 자체를 여는 핵심 스탯
- `AdditionalShadeLimit` (공격 코어): 단검 특수 메커니즘 상한 개방
- `AftershockChance` (공격 코어): 철퇴 여진 발동 확률은 빌드 주력 딜 트리거
- `WarcriesExertAnAdditionalAttack` (공격 코어): 철퇴 함성 증폭 횟수 직접 증가
- `WitheredEffect` (주문 코어): 카오스/위축 빌드의 핵심 증폭 옵션

### 서포트 추가 (유틸·쿨타임·방어 보강)
- `AdditionalChargeChance` (공격 서포트): 충전 수급 보조
- `GrenadeCooldownUse` (공격 서포트): 수류탄 쿨타임 유틸 보조
- `FissureChance` (공격 서포트): 조건부 추가 타격 보조
- `MaximumDarkness` (공격 서포트): 특수 자원 상한 보강
- `IncreasedPhysicalDamageReductionRatingPercent` (공통 서포트): 목걸이 물리 방어 수치 보강
- `DefencesPercentAndStunThreshold` (공통 서포트): 장화/방패 방어·기절 보강
- `ReducedExtraDamageFromCrits` (공통 서포트): 타지 치명타 피해 감소 방어 특화
