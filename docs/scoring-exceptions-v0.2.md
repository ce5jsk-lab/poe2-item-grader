# 점수제 예외·상한·누락 패밀리 기준표 (v0.6 — 슬롯 컷·전용 판정 반영)

정본: **연속식 60% 점수제** (기본 컷 `S 70+ / A 55+ / B 30+ / 미만 C`, 단 슬롯별 컷이 우선한다 — 무기 S80/A60, 보조·목걸이 S75/A55, 투구·갑옷·장갑 S70/A55, 장화·허리띠·반지 S65/A55, B컷 공통 30. 주얼·플라스크·호신부·경로석·서판은 전용 판정 컷 S80/A60/B35)

## 1. 원소 저항 합산 상한 (`resistance_cap: 30`) — 카오스 분리 (2026-12-19 주인님 승인)
- 대상(`resistance_cap_families`): `FireResistance`, `ColdResistance`, `LightningResistance`, `AllResistances` (원소만)
- 규칙: 원소 저항 합산 기여 점수는 최대 **30점**(코어 T1 1줄 수준)으로 제한한다. 원소 저항 3줄만으로는 B(30점)에 머물고, 생명력·피해 등 다른 코어가 함께 붙어야 A(55점+)로 올라간다.
- **카오스 저항은 상한 밖에서 티어 점수 그대로 기여한다.** 카오스 1티어는 24~27%로 원소 1티어(41~45%)보다 수치가 낮고 붙을 확률이 원소의 1/4이라 희귀한데, 상한에 같이 묶이면 원소 저항에 묻혀 깎였다(창고 정리 중 주인님 발견). `resistance_families`(카오스 포함)는 S 게이트의 "저항 외 코어" 계산용으로 유지한다 — 카오스 풀점수로 게이트를 우회하지 못한다.
- 반올림 표시: 상한 적용 시 최대잔여법으로 정수 배분해 **원소 저항 기여 표시 합 = 상한 후 합계(30)** 가 되도록 맞춘다(표시 합이 29/31로 새지 않음). 카오스 기여는 `resistance_cap.chaos_excluded_points`로 따로 기록한다.
- 실측: 이동30+생명력T1+화염45/냉기45+카오스27 장화 = 분리 전 82점 S(카오스 30→10으로 깎임) → 분리 후 **112점 S**(카오스 30 풀점수). 평범한 장화(이동20+화염26/냉기26+카오스11)는 분리 전후 모두 **37점 B** — 과탐 없음.

### 1-A. 저항 스택 2단계 보너스 (`resistance_stack_bonus`) — 2026-12-19 셋톡 #253~#263 확정
- 계산 기준: **룬 줄 제외 · 인챈트 줄 포함**(일반/프랙처/데세크레이트/제작 저항 줄 + 인챈트 저항). 룬은 교체 가능해 매물 자체 가치가 아니므로 임계치 계산에서 뺀다. 화면 표시용 `total_resistances`는 기존대로 룬 포함이며, 스택 판정용은 `resistance_stack_totals`(룬 제외)로 분리한다.
- 단계 (총합은 **원소 저항합** 화염+냉기+번개만 — 카오스 제외, 2026-12-19 카오스 분리 때 변경):
  - **2단계**: 원소 저항합 `>= 160%` 또는 단일 원소(화염/냉기/번개) `>= 110%` → **+20**
  - **1단계**: 원소 저항합 `>= 140%` 또는 단일 원소 `>= 100%` → **+10**
  - 그 미만(일반 매물): **0** (`resistance_cap: 30` 그대로)
- 보너스는 원소 저항 상한(30)과 별개로 총점에 가산한다. 카오스는 상한 밖에서 티어 점수를 그대로 받으므로 스택 총합에도 넣으면 같은 줄이 이중 보상받는다. 임계치 140/160도 원소 3줄(45×3=135 일반, 47×3=141 경계) 기준으로 잡힌 값이라 원소 합계로 분리했다. 카오스 포함 총합은 `grand_total`로 표시만 한다.
- **S 상한 게이트 (`s_min_non_resistance_core: 25`)**: 보너스로 S가 되려면 보너스 제외 코어가 A컷(55) 이상이어야 한다 = **저항 외 코어 25 이상**(원소 저항 상한 30을 뺀 나머지). 저항 외 코어가 약하면 `resistance_stack_s_gate` 상한으로 **최대 A**(S 불가). 저항만으로 S로 새지 않게 막는다.
- 실측: 199디바인 마법사 레깅스 = 룬 제외 총합 168%/냉기 108% → 2단계 +20 → **58점 A → 78점 S**(저항 외 코어 26 = MovementVelocity T2 22 + DefencesPercent T6 4).
- 경계: 일반 3저항 고롤 47×3=141%(+10) + 생명력 T1 30 = **60점 A → 70점 S**(저항 외 코어 30). 저항 스택 +20이 붙어도 저항 외 코어가 22(이동 T2 하나)뿐이면 **72점 A 상한**.

## 1-B. 방어 이중 계산 축소 (`defence_decay: 0.5` + `defence_cap: 45`) — 2026-12-19 셋톡 #253~#263 확정
- 대상(`defence_families`, 종류별 분리 없이 **방어군 전체 합산**): `BaseLocalDefences`, `BaseLocalDefencesAndLife`, `BaseLocalDefencesAndDefencePercent`, `BaseLocalDefencesAndMana`, `DefencesPercent`, `DefencesPercentAndStunThreshold`, `EnergyShieldPercent`, `EvasionRatingPercent`, `IncreasedEnergyShield`, `IncreasedEvasionRating`, `IncreasedPhysicalDamageReductionRating`, `IncreasedPhysicalDamageReductionRatingPercent` (ES·회피·방어도 플랫/퍼센트/하이브리드 방어군 전체).
- 규칙:
  - 방어군 매칭 줄 중 **최고 점수 1줄만 풀점수(1.0x)**, 나머지 방어군 줄은 **0.5배 감쇠**(동점이면 낮은 티어 → family 이름순).
  - 감쇠 후 방어군 합산이 **45**를 넘으면 **45로 상한(`defence_cap: 45`)**. 상한 배분은 최대잔여법(정수)으로 합계 = 45, 표시 합이 새지 않는다.
  - `score.defence_decay` / `score.defence_cap`와 기여 레코드(`raw_points`, `defence_decay_factor`, `capped_by: defence_cap`, `uncapped_points`), 이유·출력 줄에 내역을 표시한다.
- 실측·검증:
  - 60디바인 모래맹세 샌들: BaseLocalDefences T1 30 + DefencesPercent T1 30×0.5=15 → 방어 45, 총점 **112 → 97점 S** 유지
  - 120디바인 축성 장화: DefencesPercent T1 30 + BaseLocalDefences T2 22×0.5=11 → 방어 41, 총점 **112 → 101점 S**
  - 방어 3줄 T1 도배(30+15+15=60) → 상한 45(23/11/11) + 생명력 T1 30 = 75점 S

## 2. 단일 코어 예외 (단독 경로 vs 짝 조건 경로 분리)

### A. 단독 B 예외 (`single_core_b_allowlist` — 점수 무관 B)
그 옵션 1줄만 보고도 단독 시세 검색/제작 가치가 확실한 경우만 허용한다.
| Family | 허용 티어 | 대상 부위 | 사유 |
| --- | --- | --- | --- |
| `MovementVelocity` | **T1만** | 장화 | 최고 이속 단독 제작/시세 가치 |
| `BaseSpirit` | **T1만** | 셉터·목걸이·갑옷 | 최고 스피릿 단독 빌드 문턱 |
| `IncreaseSocketedGemLevel` | **T2 이하 (T1~T2)** | 무기·목걸이·투구 등 | 스킬 레벨은 T2도 단독 핵심 스탯 |

### B. 짝 조건 경로 (`paired_core_gates` — 짝 존재 + 합산 30점 이상, 또는 나머지 코어만으로 30점 이상이면 통과)
짝 옵션 없이 단독으로만 붙거나, 짝이 있어도 합산 30점 미만이면 **C**로 막는다. 단, 게이트 패밀리를 뺀 나머지 코어만으로 B컷 30점에 닿으면 독립 가치가 있어 짝 없이도 통과한다(감사 27차, `independent_pass`).
| Family | 대상 티어 | 필수 짝 옵션 | 사유 |
| --- | --- | --- | --- |
| `MovementVelocity` | **T2** | 생명력·저항·방어 계열(`BaseLocalDefences`·`DefencesPercent`·하이브리드 방어·ES) 1줄+ | T2 이속 단독은 과탐, 생존/저항/방어 짝+30점 이상일 때만 B |
| `LocalPhysicalDamagePercent` | **T2** | 플랫 물리 / 공속 / 치명타 1줄+ | 곱할 짝 없는 물리% T2 단독 제외 |
| `LocalIncreasedPhysicalDamagePercentAndAccuracyRating` | **T2** | 플랫 물리 / 공속 / 치명타 1줄+ | 곱할 짝 없는 물리% T2 단독 제외 |
| `SpellDamage` | **T2** | 시전속도 / 주문치명 / 스킬레벨 1줄+ | 곱할 짝 없는 주문% T2 단독 제외 |
| `WeaponCasterDamagePrefix` | **T2** | 시전속도 / 주문치명 / 스킬레벨 1줄+ | 곱할 짝 없는 주문% T2 단독 제외 |
| `LocalIncreasedSpiritPercent` | **전체(T1 포함)** | 정신력 직접 짝 `BaseSpirit` 또는 `LocalIncreasedSpiritAndMana`만 | 짝 없으면 T1(30점)이어도 C · 짝 있으면 총점대로 B/A/S. `PresenceRadius`·`MinionLife`·`IncreaseSocketedGemLevel`·`IncreasedCastSpeed`·`AllDamage`는 짝이 아니다 |

*(저항·생명력·방어% 단독은 전부 탈락 — 코어 2줄 이상 또는 코어+서포트 30점 이상 필요)*
*(물리%·물리%+정확도·주문%·`SpellDamage`·`WeaponCasterDamagePrefix` T1 단독은 `apply_from_tier: 2` 라 게이트 대상이 아니라 일반 점수 판정(30점=B)이고, 단독 예외표에는 없다)*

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

## 4. 엔진 반영 메모 (2026-12-19, 톰 — `af33ba2` 이후 룰 스키마 기준)
- `overlay/poe2_grader.py` `compute_score` / `grade_with_allowlist`: `rules-scoring.json` 의 `grading.scoring.single_core_b_allowlist` 와 `paired_core_gates` 를 그대로 읽는다. 단독 예외는 코어 기여 레코드가 정확히 1개이고 허용 티어 이하면 C→B 승격, 짝 조건 게이트는 `apply_from_tier` 이상 티어의 패밀리가 코어일 때 `requires_any` 중 하나가 짝으로 기여(`credited>0`)하고 합산이 `min_score`(30) 이상이거나, 게이트 패밀리를 뺀 나머지 코어만으로 30점 이상(`independent_pass`, 감사 27차)이면 통과한다. 미통과는 `paired_gate_block` 으로 남기고 등급을 C로 막는다(별도 B 하한이 걸리면 최종 등급은 B 유지).
- 원소 저항 상한·방어군 감쇠/상한·코어 저티어 상한·서포트 인정점 배분은 최대잔여법으로 정수 배분해 **기여점수 표시 합이 `score.total`·`resistance_cap.total`·`defence_cap.total` 과 정확히 일치**한다(저항 스택 보너스는 총점에 따로 가산).
- 서포트 단독 경계 돌파 금지(`support_no_breakthrough_*`)는 `코어 + 저항 스택 보너스`를 코어 측 점수로 비교한다. 추가로 1-A의 `resistance_stack_s_gate`(보너스 제외 코어 < A컷 → 최대 A) 상한을 씌운다.
- 실측 픽스처 전/후(`overlay/tests/test_poe2_grader.py`, 당시 총 98개 통과 — 현재 전체 467개):
- 실측 픽스처 전/후(`overlay/tests/test_poe2_grader.py`, 당시 총 98개 통과 — 현재 전체 467개):

| 픽스처 | 전(af33ba2) | 후 | 비고 |
| --- | --- | --- | --- |
| 60디바인 모래맹세 샌들 | S 112 | **S 97** | 방어 감쇠 30 + 15 = 45 (상한 45 도달) |
| 120디바인 축성 장화 | S 112 | **S 101** | 방어 감쇠 30 + 22×0.5 = 41 |
| 199디바인 마법사 레깅스 | A 58 | **S 78** | 저항 스택 2단계 +20 (룬 제외 168/냉기 108) |
| 일반 3저항 T1(45×3=135) | B 30 / A 60 | **B 30 / A 60** | 보너스 0 (<140), 불변 |
| 저항 5줄 아뮬렛(172%) | B 30 | **B 50** | 2단계 +20, 저항 상한 30 유지로 B |
| 방어 3줄 T1 갑옷 + 생명력 T1 | — | **S 75** | 감쇠 60 → 상한 45(23/11/11) + 30 |
| 일반 3저항 고롤 47×3=141 + 생명력 T1 | — | **S 70** | 1단계 +10, 60 A → 70 S |
| 약코어(이동 T2 22) + 저항 스택 +20 | — | **A 72** | `resistance_stack_s_gate` 최대 A (S 불가) |
- `Traps`(베이스 22·패밀리 23)·`Talismans`(베이스 31·패밀리 27) 아키타입 분류(공격 아키타입 전 패밀리 커버): Traps core 13 / support 7 / dead 3, Talismans core 13 / support 11 / dead 3.

## 5. 패밀리별 가치 가중치 + 방어 부위 기초 상한 (2026-12-20 주인님 지적)
- 지적: "아무리 T1이라도 일률적으로 그런식으로 줘버리는건 말이 안되지 않아?" — 코어 T1=30 일률 배점이라
  생명력 없는 4옵션 투구(방어 flat T1·생명력 재생 T1·번개저항 T3·방어도 원소적용 T4, iLvl 65)가
  70점 S구간 → iLvl 상한 B였다. 주인님 판단은 C(버림).
- `family_weights`(추정 가중치, 실거래 검증값 아님): 티어 배점에 곱한다.
  방어 flat(`BaseLocalDefences` 등) 0.5(T1 30→15), 방어% 0.85, 생명력 재생 0.4(서포트 T1 15→6),
  기절 한계치 0.4, 정확도 0.6 등. 생명력·젬 레벨·추가 화살처럼 가격을 만드는 옵션은 1.0 유지.
- `role_demotions`: 방어도 원소 적용·회피 굴절 적용·생명력 재생·기절 한계치·정확도는
  코어 목록에 있어도 서포트로 내린다(서포트 인정점 상한 코어×0.6 안에 묶임).
- `armour_foundation`: 투구·갑옷·장갑·신발·벨트·방패류 희귀에서 생명력도 강한 ES도 없고
  저항 총합 70% 미만이며 standout 코어(가중 후 22점+)도 없으면 최대 B, 옵션 4칸 이하면 최대 C.
  생명력/ES/저항 스택/standout 중 하나라도 있으면 상한 없음 — ES 전용 빌드와
  빈 칸 엑잘 제작 여지(기존 옵션이 강할 때)를 죽이지 않기 위한 구분이다.
- 결과: 위 투구 70점 B → **39점 C**. 경매장 샘플 5개는 등급 유지, 점수만 조정
  (활 B35→B33, 목걸이 S77, 화살통 S82→S80, 갑옷 B66→B59, 반지 B54).
  고가 장화 픽스처도 등급 유지(120디바인 S101→S91, 60디바인 ES S97→S85, 199디바인 S78→S76).
  위 1-B·4절의 방어 점수 수치는 가중치 도입 전 값이다.

## 6. 슬롯 게이트 (`slot_affix_gate`) — 2026-12-20 셰리·투들스 승인
- 대상: `overlay/poe2_grader.py` 파서·채점 앞단. `grade_item` 이 아이템 슬롯을 확정한 뒤
  `match_mod_lines` 앞에서 `slot_affix_gate(slot, mod_lines, mod_line_meta)` 를 호출한다.
  제외된 줄은 `unmatched_mods`·점수 기여·`key_summary`(시세 검색 핵심 옵션)에 들어가지 않으며,
  결과 JSON `slot_affix_gate` 에 `{enabled, slot, excluded, provisional_families}` 로 기록되고, 희귀/매직 점수 경로에서는 채택 조합 정보인 `combo`·`badges`·`combo_excluded_families`도 함께 붙는다.
- **상한은 필수 조건이 아니다.** 상한을 넘는 표기만 게이트에서 거른다. 상한 미달(+1, +2 등)은
  탈락이 아니라 기존 티어·감점 체계로 정상 채점한다(새 점수·감점 숫자를 만들지 않는다).
- **무효 옵션은 그 줄만 제외**하고 아이템의 나머지 유효 옵션은 그대로 채점한다.

| 슬롯 | 유효 스킬 레벨 / 상한 | 초과 표기 |
| --- | --- | --- |
| 집중구 `Foci` | `모든 주문 스킬 레벨 +1` (상한 +1), 아마나무(모독) `모든 소환수 스킬 레벨 +1` (상한 +1) | 개별 속성(화염·냉기·번개·카오스·물리) 주문 스킬 레벨은 슬롯상 붙지 않아 그 줄만 제외(`slot_incompatible`). +2 이상은 상한 초과 제외(`slot_cap_exceeded`) |
| 마법봉 `Wands` | `모든 주문 스킬 레벨` 상한 +3 / 특정 속성 주문 스킬 레벨 상한 +4 | 상한 초과만 제외, 이하(+1·+2·+3·+4)는 정상 티어·채점 |
| 지팡이 `Staves` | `모든 주문 스킬 레벨` 상한 +4 / 특정 속성 주문 스킬 레벨 상한 +5 | 상한 초과만 제외, 이하는 정상 티어·채점 |
| 화살통 `Quivers` | `모든 투사체 스킬 레벨` 상한 +1 | +2 이상만 제외. 추가 화살 계열(`AdditionalArrows`·`AdditionalArrowFlat`)은 옵션 자체는 인식(매칭 유지)하되 확정 고득점에서 제외 — 코어/서포트 채점과 `standalone_s` 단독 승격에서 뺀다(`role: other`, 기여 0). 단 T1이면 B 하한, T2는 다른 점수 15점 이상일 때만 B 하한(`provisional_floor`, 감사 8차) |

- 집중구의 아마나무 `모든 소환수 스킬 레벨 +1` 은 룰셋 JSON(`rules-scoring.json`)에
  명시돼 있고, 코드 쪽 매처 보완은 제거됐다(`ddadaa8`).
- 추가 화살 계열 제외의 여파: 경매장 샘플 `명예의 바늘`(맹독성 화살통)은 `활 공격 시 화살 1개 추가 발사` 가
  확정 고득점에서 빠져 **S80 → B50** 이 됐고, 이후 화살통 슬롯 가중치 반영으로 현재는 **B43**이다(옵션은 매칭에 남고 나머지 옵션으로 B).

### 대표 케이스 6건 — 전부 실제 assertion으로 검증 (2026-12-20 `10fa3df` 이후)
| # | 케이스 | 구분 | 상태 |
| --- | --- | --- | --- |
| 1 | 근접 물리 무기 + 원소 추가 피해 | 게이트 통과 | 조합별 분리 계산·최고 1조합 채택 구현. 감사 4차에서 활·부적·덫까지 같은 분리를 확장(물리+원소 3종 합산 금지) |
| 2 | 집중구 속성별 주문 스킬 레벨 제외 · 모든 주문 +1 / 아마나무 모든 소환수 +1 | 게이트 통과 | `SlotAffixGateTests` 실제 assertion 통과. 주문/소환수 조합 분리도 구현(한쪽만 있어도 조합 태그 부여) |
| 3 | 화살통 투사체 +1 허용 / +2 차단 · 추가 투사체 초과 확률 확정 고득점 제외 | 게이트 통과 | `SlotAffixGateTests` 실제 assertion 통과 |
| 4 | 생명력 + 에너지 보호막 마법 장비 최고 1조합만 선택 | 게이트 통과 | 생명력+ES / ES 전용(생명력 무효) 분리 구현. 카오스 저항 유무와 무관하게 갈리고, 방어도·회피 플랫은 ES로 치지 않음 |
| 5 | 방패의 벽 — 방패 방어도 베이스 배지 · 몸통 무효 · 무기 물리 DPS 비필수 | 게이트 통과 | `shield_armour_base` 배지·몸통 옵션 무효 구현 |
| 6 | 소이 사격 석궁 + 냉기·번개 추가 피해 무효 | 게이트 통과 | 소이 사격(물리·화염) 조합에서 냉기·번개 제외 구현. 냉기 조합은 영구 결빙 볼트로 따로 표기 |

