# E03 통합 검토 | 2026-11-30

11/30 제출 패키지의 원본 manifest 및 verify_E03.py는 원본 ZIP 전용임. 승인된 내부 저장소의 원본 ZIP 전체는 이번 검토에서 미검증임. 12/5 공지가 추가된 공개 파일은 scripts/verify_e03_public.py로 검증함. M04의 과거 pending 기록은 당시 상태이며 현행 E02는 confirmed_partial임.

> **12/5 후속 현황:** 아래 내용은 당시 인계 검토 범위임. 현행 E04 완료와 [C06 완료 요약](../../C/C06/README.md)을 함께 적용하며, 449건·FAIL 0은 제출 보고값으로 구분함. 미확보 입력·선택적 서명·실측 절감 미검증은 유지함.

## 검토 결과
- 기존 v0.2 및 수현 v0.3의 manifest 등록 파일 10+6개 해시 일치. 수현 신규 7개 파일 원본 그대로 보존. 01 및 기존 비교표/기술표/관측 CSV 유지. 03 PDF·DOCX, README, 필드 명세만 갱신하고 통합 PDF 추가.
- 관측 2행: D02 현행 GitHub 행 15/9, pH·dose·초기/5분/30분 탁도·제거율 일치. E01 현행 관련 계수 ID와 값(0.4173, 0.336804, 0.985464) 대조. E02 현행 mapping DOSE_LEVEL_04/02 및 COMMON_RAPID/SLOW/PH/PUMP 대조. M04는 GitHub에서 여전히 pending.
- 기준/추천 시약 질량, 49.85% dose 감소 재검산. 네 가정 쌍 8개 조건에서 교반 30×31/60/1000/6 kWh, 계수 적용, 수화물 환산, 부분합·원단위·차이·비율 재계산 일치. CSV/JSON 10행 핵심 값 및 null/비교 부적격 확인.
- 부분합 차이율: AN-PK 0.616509%, AN-OX 1.761895%, HY-PK 0.371807%, HY-OX 1.072475%. 전체 감축률 아님.
- 127개 필드 중복 0. `chemical_mass_kg`를 배열, `item_status`를 객체로 수정. 추가 결과 및 시나리오 구조는 C06 제안, 실제 API 검증 완료 아님.
- 02 PDF 5페이지 및 갱신 03 PDF 2페이지 시각 검토, 합본 9페이지 및 ID 확인. 편집 원본 01/02는 입력 원본 그대로 유지.

## XLSX 저장 구조/오류 셀 검사
- 수현 원본 단위 변환!B12의 #NAME? 오류는 등호로 시작한 단위 설명의 수식 인식 때문임. C06용 사본에서 텍스트로 정정하고 원본 보존. 산식·계수 변경 없음.
- E03_탄소증빙_데이터대응표.xlsx: 7개 시트 (제도별 계산 대응, 활동자료와 증빙, 기준 및 출처, 수식 F01-F07, 단위 변환, 상태 코드, GitHub ID 연결) / 오류 셀 1 (보존 원본: 단위 변환 B12 #NAME?; C06 수정 사본 사용)
- E03_탄소증빙_데이터대응표_C06.xlsx: 7개 시트 (제도별 계산 대응, 활동자료와 증빙, 기준 및 출처, 수식 F01-F07, 단위 변환, 상태 코드, GitHub ID 연결) / 오류 셀 0
- framework_comparison.xlsx: 2개 시트 (제도별 활용 비교, 출처 및 확인 범위) / 오류 셀 0
- received_evidence_mapping.xlsx: 3개 시트 (제도별 계산 대응, 활동자료와 증빙, 기준 및 출처) / 오류 셀 0
- reliability_technology.xlsx: 1개 시트 (기술 검토) / 오류 셀 0

## 미완료·후속 조치
- E02 M04 및 COMMON_RAPID/SLOW, RATED_30W_6JAR 관련 주석의 6개 비커 확인 반영은 GitHub 변경 승인 후 진행. 실제 정격 및 모터 구성은 미확인 유지. 새 확인 ID는 GitHub 미등록.
- C06 구현자에게 필드 자료형·시나리오 경로·PDF 출력 검증 요청. E04 별도 검산 필요. 담당자 공동 승인 미확인.
- 원본 실험 Excel, GitHub 최신 원본 바이트 SHA-256 및 유료 ISO 전문/신고 포털 검증 미실시. 패키지 자체 해시와 upstream 기록 해시는 구별.

## 대조한 저장소
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/D/D02/jar_conditions.csv
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E01/energy_factors.csv
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E02/condition_energy_mapping.csv
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/E/E02/missing_inputs.csv
