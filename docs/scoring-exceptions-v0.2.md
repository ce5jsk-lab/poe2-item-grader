# 점수제 예외·상한·누락 패밀리 기준표 (v0.2 초안)

정본: **연속식 60% 점수제** (`S 70+ / A 55+ / B 30+ / 미만 C`, 옛 `코어 조합 T1+T1 = S` 기준은 폐기)

## 1. 저항군 합산 상한 (`resistance_cap: 30`)
- 대상: `FireResistance`, `ColdResistance`, `LightningResistance`, `ChaosResistance`, `AllResistances`
- 규칙: 저항군 합산 기여 점수는 최대 **30점**(코어 T1 1줄 수준)으로 제한한다. 저항 3줄만으로는 B(30점)에 머물고, 생명력·피해 등 다른 코어가 함께 붙어야 A(55점+)로 올라간다.

## 2. 단일 코어 B 예외표 (`single_core_b_allowlist`)
- 원칙: **그 옵션 1줄만 보고도 단독 시세 검색 가치가 있는 것**만 허용. 저항·생명력·방어% 단독은 탈락(코어 2줄 이상 또는 코어+서포트 조합 필요).
| Family | 최소 티어 | 대상 부위 | 사유 |
| --- | --- | --- | --- |
| `MovementVelocity` | T2 이하 (T1~T2) | 장화 | 고이속 장화는 단독 제작/시세 가치 있음 |
| `IncreaseSocketedGemLevel` | T2 이하 (T1~T2) | 무기·목걸이·투구 등 | 스킬 레벨은 단독 빌드 핵심 스탯 |
| `LocalPhysicalDamagePercent` | T2 이하 (T1~T2) | 물리 무기 | 고물리%는 에센스/엑잘 제작 베이스 |
| `LocalIncreasedPhysicalDamagePercentAndAccuracyRating` | T2 이하 (T1~T2) | 물리 무기 | 고물리% 하이브리드 제작 베이스 |
| `WeaponCasterDamagePrefix` | T2 이하 (T1~T2) | 주문 무기 | 고주문% 제작 베이스 |
| `SpellDamage` | T2 이하 (T1~T2) | 주문 무기·집중구 | 고주문 피해 제작 베이스 |
| `BaseSpirit` / `LocalIncreasedSpiritPercent` | T2 이하 (T1~T2) | 셉터·목걸이·갑옷 | 고스피릿은 단독 채용/제작 가치 있음 |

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
