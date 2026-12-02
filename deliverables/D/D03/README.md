# D03 v1.1 | 언양·굴화 비교 (2026-11-30)

- 핵심 제출물: regional_comparison.csv, figures/ (기존 15개 PNG 원본 재사용 + 비교용 신규 PNG 3개), regional_interpretation.docx.
- residual_ntu.csv / removal_efficiency.csv: 지표 분리 표. regional_summary.csv: 지역별 기술통계. matched_conditions.csv: 목표 pH×실제 dose 동일 조건 12쌍의 굴화−언양 차이. figure_guide.csv: 그림별 관찰·한계·해시. facility_context.csv: 공식 시설 정보(실험 관측과 분리).
- 24행은 조건당 1회 Jar 관측, 5/30분은 동일 비커. source_row는 원본 Jar Test 행, source_sha256은 원본 Excel 해시. 실제 dose는 기록상 시약 질량, 명목 수준은 설계 ID용. 제거율은 조건별 계산값, ΔNTU는 30−5분, Δ제거율 단위 %p. 증가/감소/동일은 ΔNTU 기준. 평균은 조건별 산술평균.
- 현행 D02 관측 필드 24행 대조 및 48개 제거율 재계산; 원본 PNG 15개 D01 해시 일치. 원본 Excel 내장 사본 및 jar_original.csv 해시 일치. D02 전체 파일 바이트 해시는 미검증. source/d02_selected_fields_20261130.csv와 source/d01_figure_hashes_20261130.csv는 11/30 GitHub 조회의 선택 필드 발췌본(원본 전체 바이트 아님)임. 신규 그림은 동일 데이터의 설명용 시각화, 새로운 측정 또는 모델 결과 아님.
- 시설 통계 기준 2026-01-01; 언양 시설 설명 발행연도 미확인, 굴화 관거 고시는 2012년 과거 계획자료이며 현행 처리구역 아님. 시설 맥락 원문 일부 접속 오류로 검색 결과 수준 확인에 한정; 주소는 지도 입력 후보, 좌표 및 채수점 미검증. 산업시설/아파트 예시는 원수 구성 검증이 아님. D04/C08에서 별도 시설 레이어 사용. 현장 절감·인과·전국 전이 주장 금지.
- TS/VS는 굴화만 존재, 5/26 물리 기준 충족. 보정 없음, 운영 추천 제외. 운영 자료이며 평가 입력 허용 범위 변경 금지.
- G04에서 포스터 그림 최종 확정. GitHub 업데이트는 별도.

## 출처
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/docs/TEAM_TASKS.md
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/D/D02/jar_conditions.csv
- https://github.com/2026neuraldata/2026-BTS-Research/blob/main/deliverables/D/D01/figure_index.csv
- https://drive.google.com/file/d/1VRyarPqxo694Dz2hN_xKQUfOpadlfUXa/view
- https://ulsan.go.kr/u/envi/contents.ulsan?mId=001004007005002000
- https://www.ulsan.go.kr/u/envi/contents.ulsan?mId=001004004000000000
- https://ulsan.go.kr/u/rep/transfer/notice/16210.ulsan?gosiGbn=N&mId=001004002000000000

## v1.1 보완 및 재검증
- R01/R02: Fig12 동일 명목 dose의 서로 다른 pH, Fig13 LOOCV MAE 및 외부검증 한계 명시. 기존 18개 그림 및 원본 관측값 유지.
- R03: regional_summary.csv에 중앙값과 증감 비율 추가; settling_sensitivity.csv에 특이사항 조건 제외 전후 비교 추가. 기본 분석은 24조건 유지.
- R04: regional_comparison.csv에 D02 부피·실험일·채수일·QC·교반·산염기 stock 및 확인 출처 추가. 미확인 날짜는 공란, 산염기 실제 사용량은 미확인.
- R05: 시설 통계 기준연도와 맥락자료 발행연도·자료 유형·접근 범위 분리.
- R06: `python verify_D03.py`로 패키지 및 발췌본 비교; `python verify_D03.py --archive /path/BTS_VS_Original_Reanalysis_1123.zip`으로 원본 Excel·CSV·기존 15개 PNG 검증(openpyxl 필요). `--d01 /path/figure_index.csv --d02 /path/jar_conditions.csv`로 외부 GitHub 원본과 직접 대조(별도 다운로드 필요). 검증 코드는 해석의 과학적 타당성을 자동 보증하지 않음.
