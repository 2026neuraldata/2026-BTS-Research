# E03 · 02 탄소 계산 근거서 및 데이터 대응표 v0.3

11/30 제출 패키지의 원본 manifest 및 verify_E03.py는 원본 ZIP 전용임. 승인된 내부 저장소의 원본 ZIP 전체는 이번 검토에서 미검증임. 12/5 공지가 추가된 공개 파일은 scripts/verify_e03_public.py로 검증함. M04의 과거 pending 기록은 당시 상태이며 현행 E02는 confirmed_partial임.

> **12/5 후속 현황:** 이 문서의 C06 미실행 표현은 11/30 인계 당시 기록임. 현행 E04 완료와 [C06 완료 요약](../../C/C06/README.md)을 함께 참조함. C06 제출 검증 수치는 독립 재현으로 해석하지 않으며 미확보 입력·실측 절감 미검증은 유지함.

- 작성 기준일: 2026-11-29 / 수정일: 2026-11-30 (KST)
- 공통 report_id: `BTS-E03-DEMO-20261129-001` (선우 v0.2와 동일)
- 용도: E03 공동 통합 및 C06 구현 인계용 연구 예시. 공식 인증·신고서 또는 현장 감축 실적이 아님.

## 구성

| 파일 | 용도 |
|---|---|
| E03_탄소증빙_데이터대응표.xlsx | 기존 3개 시트 유지, 활동자료 C06 연결 필드 및 F11 오기 수정, 산식·단위·상태 코드 시트 추가 |
| 02_carbon_calculation_basis.pdf | 제출용 02 계산 근거서 |
| 02_carbon_calculation_basis.docx | PDF와 동일한 편집 원본 |
| 02_calculation_annex.json | 기준/추천/비교 객체 및 별도 가정 시나리오 4종 |
| 02_calculation_annex.csv | 위 자료의 조건별 평탄화 표 (10행, 공란은 null) |
| manifest_02.json | 제출 파일 SHA-256 목록 (manifest 자체 제외) |
| README_02.md | 제출 및 구현 참고 |

## 공통 조건과 결론

기준 `Eonyang_pH5_D80` (D02 행 15), 추천 `Eonyang_pH5_D40` (행 9). 언양, 목표 pH 5, 30분 잔류 탁도 2 NTU 이하(연구용 가상 목표). 동일 목표를 충족한 관측 조건 중 최소 기록상 dose 선정; 기준은 비교용 관측값이다. 단일 Jar 0.5 L, 기능단위 1 m³. 관측값의 시약 투입량 차이는 39.96 mg/L (49.85%)이며 탄소 감축률이 아니다. 산·염기·펌프 및 실제 교반전력·공급품 계수 등 미확보로 관측 기반 총량 및 감축량은 null이다. 4종 가정 부분합 차이는 0.37–1.76%이며 전체 감축량이 아니다.

## v0.2 변경 및 C06 연결

- 관측 비교는 `energy_results.baseline`, `energy_results.recommended`, `energy_results.comparison`에 저장한다. 가정 비교는 `energy_results.scenarios`의 독립 비교쌍에 저장한다. `scenario_id`와 `comparison_id`를 함께 보존한다.
- `item_status`는 available/missing/not_used/excluded, 수치의 출처는 `observed_or_predicted`(observed/calculated_from_observed/predicted/assumed)로 구분한다. CSV의 공란은 null이며 숫자 0으로 치환하지 않는다.
- 펌프 경계 미확인 시 `energy_grid_kWh`, `carbon_grid_kgCO2e`는 null. 전체 약품 제조 및 탄소 총량·원단위도 null. `comparison_eligible=false`인 모든 비교에서 `delta_energy_kWh`, `delta_carbon_kgCO2e`, `carbon_equivalent_kWh`는 null.
- 가정 교반 배출량(`carbon_mix_kgCO2e`), FeCl3 제조분(`carbon_FeCl3_kgCO2e`), 부분합 및 부분합 차이를 별도 보존한다. `assumed_mixing_energy_difference_kWh=0`은 동일 가정에서의 교반분에만 해당한다. 전체 절감량으로 해석하지 않는다. CSV에서 비교쌍 값은 두 역할 행에 반복되므로 합산 금지.
- `energy_results.scenarios` 및 위 추가 결과 필드는 C06 구현 협의용 확장안이다. JSON은 실제 앱에서 실행·검증된 최종 스키마가 아니다. 실제 앱 commit/timestamp는 null 유지.
- 대응표 F열의 10개 행은 선우 v0.2 `C06_report_fields.csv` 필드명을 기준으로 대조했다. 산·염기 계수 ID는 HCL30_TUCSON / NAOH50_TUCSON이며 실제 계산에 미적용했다. INCOPA 계수는 액상 제품의 활성성분 환산 대리계수이다.

## 출처·검산·미확인 사항

- E01 [산식](https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E01/formulas.md), [계수](https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E01/energy_factors.csv), E02 [누락 목록](https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E02/missing_inputs.csv), D02 [조건](https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/D/D02/jar_conditions.csv), 선우 첨부 v0.2 README·필드 명세·관측 예시를 기준으로 작성했다.
- 네 가정 비교쌍의 교반 에너지, 배출계수 곱, 부분합, 정규화, 차이 및 비율을 Python으로 독립 검산했다. 기존 계산값 유지.
- E01/E02/D02 해시는 v0.1 인계 기록이며 최신 GitHub 원본 바이트 해시로 재확인하지 못했다. 최신 원본을 내려받아 재해시할 경우 출처 버전을 함께 갱신할 것. 선우 첨부 3종의 해시 및 이번 제출 파일 해시는 실제 바이트 기준 재계산했다.
- 실험일은 담당자가 알고 있으나 구체 날짜 미전달(D02 해당 행 공란), 실제 전력·제품 자료는 미확보 유지. 실제 현장 검증 및 C06 앱 통합 검증은 후속 단계에서 수행한다.

## v0.3 담당자 확인 및 현재 GitHub main 연결 (2026-11-30)

- 6구 장비와 비커 6개 동시 사용을 확인값으로 변경. `jar_capacity=6`, `jar_count=6`, provenance=observed(담당자 확인). 기존 `jars_assumed=6`은 E02 시나리오 호환용 필드명만 유지하며 값의 출처는 observed. 30 W 실제 정격 및 장비 전체/개별 범위, 모델, 모터 구성, 실제 소비전력은 미확인. 30 W 전체 일정 소비와 균등배분은 가정 유지. M04는 부분 확인 상태이며 전체 해결 아님.
- HCl·NaOH 1 M 및 응집보조제 미사용 재확인. 개별 산·염기 투입 부피 기록 없음 → null 유지. FeCl3 형태·순도·공급품 배출계수, 펌프 사용 여부 미확인. 실험일 구체 날짜 미전달 → null.
- GitHub main의 D02 `jar_conditions.csv`, E01 `formulas.md`/`energy_factors.csv`, E02 `condition_energy_mapping.csv`/`energy_inputs.csv`/`energy_scenarios.csv`/`missing_inputs.csv`, `templates/REPORT_FIELDS.csv`의 관련 항목 재대조. 데이터 대응표의 **GitHub ID 연결** 시트 및 JSON `upstream_links`에 연결 ID 명시. D80 → DOSE_LEVEL_04, D40 → DOSE_LEVEL_02; COMMON_RAPID, COMMON_SLOW, COMMON_PH, COMMON_PUMP 공통. 전력 참조 시나리오 RATED_30W_6JAR. FE_SITE/HCL_SITE/NAOH_SITE/AID_SITE는 미확정 계수 참조 ID(실제 적용 계수 아님). E03 SCN-02-* 및 CMP-*는 자체 예시 비교 ID이며 GitHub E02 ID가 아니다.
- E03_USER_20261130은 이번 확인을 기록한 신규 로컬 증빙 ID이며 GitHub에 등록된 ID가 아니다. E02 원본에는 여전히 비커 수 미확인 문구가 있으므로 energy_inputs.csv의 COMMON_RAPID/SLOW, energy_scenarios.csv의 RATED_30W_6JAR 주석, missing_inputs.csv의 M04를 팀 검토 후 갱신할 것. 기존 3/1 Jar는 별도 민감도 예시로 유지 가능. 이번 패키지는 E03만 수정했으며 GitHub에 직접 반영하지 않았다.
- 원본 바이트 해시·최신 commit 미확보. GitHub ID/내용 검토와 파일 해시 검증은 별개. 신규 연결/확인 필드는 C06 합의 전 확장안으로 실제 앱 검증은 미실시. 기존 부분합 수치 불변.
