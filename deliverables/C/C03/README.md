# C03 · 일반·응집 전문 LLM 답변 수집 기능

> `publication_manifest.json`의 `code_patch_applied_runtime_evidence_pending`은 11/30 당시 배포 상태임. 해당 manifest·해시를 보존하며, 12/2 후속 실행 증빙 확보로 C03 업무는 완료 처리됨. [검토 결과](REVIEW.md) 참조.

- 담당: 허재영. 제출 접수: 11/30. **완료**.
- 12/2 추가 확인: 수정 코드 커밋 `068b1a6eec0415019693e3f767ced80e6c88b532`로 접근통제 2회와 L04 개발 문항 A/B/C 12건을 재실행함. 일반 문항 12건 모두 `app_commit`·코드 해시가 기록되었고 형식 실패·호출 실패·재시도는 0건임.
- C03 완료는 답변 수집 실행기와 접근통제 증빙의 완료를 뜻함. L04 심사위원 실행 검증과 L06 최종 평가 승인을 뜻하지 않음.
- [검토 결과 및 보완사항](REVIEW.md). 기존 파일 보존·JSON 형식 판정 보완을 로컬 테스트로 확인. 11/30에는 보완본 실행 증빙이 미확보였으며 12/2 확인함.
- C02 기준 commit: `a780d88d30e07d7c6d7444aef95d89464dfdeb3d`. C01·C02는 보존하며, 이 폴더는 C02에 적용하는 변경분.
- 운영 앱: 문헌 dose/pH 근거 분류, 실험 pH 관측 우선값·공동 후보 표시. 평가 실행기: A 자료 없음 / B 일반 조회 / C 일반 조회+응집 전문 도구.
- 최종 평가 문항 실행 결과 없음. 제출 기록은 개발 실행이며, L04·L05·C05 및 최종 실행 승인과 구분.

## 파일과 실행 경로

- 운영 변경분: `app/app.py`, `app/logic.py`, `app/literature_sources.json`.
- 평가 실행기: `app/eval_runner/runner.py`. 개발 테스트: 같은 폴더의 `test_runner.py`, `test_fixture.py`, `test_index.py`와 `app/fixtures/synthetic_jar.csv`.
- [제출 원본 명세](submission_manifest.json)는 첨부 ZIP의 원본 해시·제출자 보고를 보존한 기록. 공개용 README는 별도 작성했으므로 원본 README 해시와 다름. 내부 전용 파일은 공개본에 없음.
- [공개 파일 명세](publication_manifest.json)는 실제 공개 파일 해시와 제외 범위 기록.
- C02 실행 복사본에 이 폴더의 `app/` 변경분 적용. 의존성·기본 시작 방법은 [C02 실행 방법](../C02/README.md)·[의존성](../C02/requirements.txt) 참조. 테스트에는 `pytest` 추가 필요.
- 운영용 `app/data/jar_conditions.csv`는 [D02 기준본](../../D/D02/jar_conditions.csv) 사용. 운영 PDF·원본 Excel·문헌 색인·API 자격정보는 허가된 내부 환경에서 준비.
- 평가용 `app/eval_runner/corpus/`에는 `jar_conditions.csv`, `data_dictionary.csv`, `S021.pdf`, `S022.pdf`만 배치. [L02 허용자료](../../L/L02/corpus_manifest.json)와 해시 일치 필요. 운영용 추가 논문·캐시·정답·테스트 자료는 후보 입력에서 제외.
- 앱 실행: C02와 통합한 `app/`에서 `python -m streamlit run app.py --server.port 8503 --server.address 127.0.0.1`.
- 실행 승인 후 평가 담당자 실행: `python app/eval_runner/runner.py --variant B --question <현재_문항_JSON>`.
- `check_access.py`는 고유 표식 파일을 배타적으로 생성하고 직접 만든 파일만 정리하도록 보완. 실제 시험 로그는 내부 전용.
- 실행기 재현 테스트: 내부 허용자료 준비 후 `python -m pytest app/eval_runner -q`. API를 직접 호출하는 접근통제 시험과 구분.

## 인계 조건

- 문헌 PDF 원문·페이지 대조 및 실제 API 재실행은 이번 검토에서 수행하지 못함. 제출된 회귀 기록과 실제 실행 로그를 확인한 범위만 [검토 결과](REVIEW.md)에 명시.
- 개발 문항 일부가 최종 평가와 같은 실측값을 사용한 이력 있음. 문항 교체만으로 독립 평가가 입증되는 것은 아니며, L04/L06에서 사용 이력·평가 범위 판단 필요.
- 평가 실행기의 fallback은 비활성화. 운영 앱의 별도 호출 경로에는 fallback이 남아 있으므로 운영 앱 호출을 A/B/C 평가 실행으로 대체하지 않음.
- 11/30 인계 시점에 C04는 미완료였음. 후속 [C04 완료 기록](../C04/README.md) 참조. C03 제출 앱의 기존 탄소 계수·전력환산을 검증 완료된 C04 결과로 사용하지 않음.
- 제출물은 업무 기간 내 BTS 카카오톡 단체방 공유. 김선우가 형식 준수 및 진행 상황을 확인하여 GitHub 업데이트.

- 보완 코드 commit: `068b1a6eec0415019693e3f767ced80e6c88b532`. `app/eval_runner/release.json` 반영 후 프로세스 재시작 필요. `index/pages.json.gz`는 공개 금지·내부 공유만 허용.
