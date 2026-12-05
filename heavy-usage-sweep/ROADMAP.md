# roadmap sweep — heavy-usage

Accumulated across passes. Deduped by file+line+claim.

## pass 2026-12-06 1바퀴 (+21)
- `Source/oilskin_bc7.py`: [0단계 · 3.3.2 정리] 작업 폴더에 남아 있는 정리 변경 23개 파일을 테스트 후 커밋 — BOM 통일과 죽은 코드 삭제(encode_dds, undo_pair, _make_detail)가 커밋되지 않은 채 있음. 이후 단계가 전부 이 위에 쌓이므로 먼저 마무리
- `RQMT.md:3`: [0단계 · 3.3.2 정리] 문서의 버전 표기를 실제 버전과 맞추기 — 코드는 3.3.1인데 RQMT.md:3과 Docs/Details_KO.md:1·Details_EN.md:1은 아직 3.2, 창 제목 예시도 v3.2.0. 버전은 oilskin_i18n.__version__ 한곳에서만 관리하고 문서는 릴리스 때 자동 검사(3단계 릴리스 스크립트와 연결)
- `heavy-usage-sweep/REVIEW.md`: [0단계 · 3.3.2 정리] REVIEW.md의 low 항목 중 한 줄짜리(중복 import, 불필요한 초기화, 같은 호출 3번)를 한 번에 반영 — 동작이 안 바뀌는 안전한 정리라 릴리스 위험 없이 묶어 처리 가능. oilskin_install_files.py:809, oilskin_install_ui.py:1146, oilskin_install_files.py:323 등
- `Source/oilskin_install_ui.py:721`: [1단계 · 3.4 막히는 곳 줄이기] 1번 탭 텍스처 카드의 6개 제한 풀기 — self.groups[:6]로 잘라 텍스처 묶음이 7개 이상인 모드는 7번째부터 카드가 안 보이고, 피부 후보 판정(856행)에서도 빠짐. 여러 줄 또는 스크롤로 전부 표시
- `Source/oilskin_install_ui.py:669`: [1단계 · 3.4 막히는 곳 줄이기] 텍스처 묶음을 못 만든 이유를 알려 주기 — 실사용 Mods 조사(reports/20261122_toolkit_3.3/scan_mods.txt)에서 INI 89개 중 10개가 부위는 있는데 묶음이 비어 '텍스처 연결을 읽지 못했습니다' 한 줄만 나옴. 예외를 삼키고 빈 목록으로 두는 대신 oilskin_flow.analyze가 사유(게임 기본 텍스처 사용, 다른 INI에서 지정 등)를 돌려주게
- `Source/oilskin_install_ui.py:665`: [1단계 · 3.4 막히는 곳 줄이기] 캐릭터 INI가 아닌 파일을 열었을 때 같은 폴더의 맞는 INI를 제안 — 같은 조사에서 89개 중 13개가 '연결 가능한 고정 draw가 없습니다'로 끝남(소품·유틸 INI). '다른 INI를 선택하세요'만 말하지 말고 부위가 있는 INI를 버튼으로 제시
- `Source/oilskin_ini_patch.py:15`: [1단계 · 3.4 막히는 곳 줄이기] 게임 쪽 공용 FX 점검 넣기 — 툴킷은 Mods 폴더에 KatMatcapFX + ZZZOilSkin이 있는지, 두 벌 켜져 있는지, 캐릭터 슬롯에 필요한 3.2 이상인지 확인하지 않음. README 문제 해결표의 '안 번들거림', '두 번 겹침'이 모두 이 원인이라 적용 직후 자동 점검으로 줄일 수 있음
- `Source/oilskin_i18n.py:98`: [1단계 · 3.4 막히는 곳 줄이기] 오류 안내를 문구 접두어가 아니라 예외 종류로 고르기 — install_warning이 영어 예외 문구 앞부분을 비교해 안내문을 고름(약 60줄). raise 문구를 손보면 안내가 조용히 일반 문구로 떨어짐. oilskin_errors에 필드를 가진 예외 타입을 두면 안내가 안 깨지고 테스트로 고정 가능 (REVIEW medium)
- `Source/create_oilskin_body_mask.py:1`: [2단계 · 3.5 구조 정리] 명령줄 스크립트에 들어 있는 공용 함수를 공용 모듈로 옮기기 — read_ini·write_new·dds_resources를 5개 모듈과 테스트가 CLI 스크립트에서 가져옴. 의존 방향을 한쪽으로 정리해야 이후 분리·패키징(4단계)이 쉬워짐 (REVIEW medium)
- `Source/oilskin_install_files.py:152`: [2단계 · 3.5 구조 정리] 설치·복구 경로의 4벌 중복 4종을 하나씩으로 합치기 — 번호 붙은 백업 경로 찾기, INI 폴더 순회(oilskin_draw_mask.py:38), Begin~End 창 스캔(oilskin_ini_patch.py:78), 마커 쌍 파싱(oilskin_slot.py:65)이 각각 3~4벌. 사용자 파일을 바꾸는 경로라 한쪽만 고치면 복구가 어긋날 위험이 가장 큼 (REVIEW medium 4건)
- `Source/oilskin_install_files.py:598`: [2단계 · 3.5 구조 정리] commit_normal의 DDS 쓰기 루프를 _publish 호출로 교체 — 같은 검증·경합 처리가 두 벌이라 한쪽만 고치면 잔결 설치와 광택 설치의 동작이 달라짐 (REVIEW medium)
- `Source/oilskin_install_files.py:481`: [2단계 · 3.5 구조 정리] 설치 계층의 한/영 직접 분기를 번역 표로 옮기기 — _legacy_changed·_restore_legacy가 language != 'ko'로 문자열을 직접 만들어 중국어 사용자에게 영어가 나옴. 다른 곳은 전부 tr() 표(영·중 298개씩 짝 맞음)를 씀
- `Source/oilskin_install_ui.py:781`: [2단계 · 3.5 구조 정리] 1,406줄 화면 파일에서 텍스처 판단 로직을 화면 밖으로 분리 — 그림 비교(similarity), 피부 후보(skin_groups), 마스크 묶기(split_jobs·texture_jobs), 연결 상태 계산(load_draws 672행)이 창 클래스 안에 있어 창을 띄워야만 테스트됨. 순수 함수 모듈로 빼면 빠른 테스트가 가능하고 조사 스크립트와도 공유
- `tests/test_oilskin_gui.py:22`: [3단계 · 3.6 안전망] 테스트를 빠르게 하고 자동 실행 붙이기 — 71개에 187초(reports/20261122_toolkit_3.3/test_331.txt). Gui·EditorGui가 테스트마다 창과 모드를 새로 만듦 → setUpClass 공유. 저장소에 자동 실행 설정이 없어 커밋마다 손으로 돌려야 함 → 창이 필요 없는 테스트는 GitHub Actions(Windows)로
- `reports/20261122_toolkit_3.3/scan_mods.py`: [3단계 · 3.6 안전망] 실사용 Mods 조사 스크립트를 릴리스 전 필수 점검으로 올리기 — INI 89개를 읽기 전용으로 훑어 묶음·피부 후보·광택/잔결 계획을 기록하는 좋은 회귀 도구인데 버전 보고서 폴더에 묻혀 있음. tools/로 옮기고 직전 버전 결과와 달라진 INI만 보여 주게 하면 '어떤 모드가 새로 깨졌나'를 바로 앎
- `reports/20261122_toolkit_3.3/build_release_331.py`: [3단계 · 3.6 안전망] 릴리스 스크립트를 하나로 만들고 사전 검사 넣기 — build_release.py와 build_release_331.py가 버전마다 복사본이고 출력 경로·폴더 이름이 박혀 있음. __version__을 읽는 스크립트 하나로 합치고 문서 버전 표기, CHANGELOG 항목, 번역 키 짝, 테스트 통과를 묶어 검사
- `Source/oilskin_install_ui.py:832`: [3단계 · 3.6 안전망] 큰 텍스처에서 느려지는 세 곳에 캐시 넣기 — 체크 한 번에 그림 비교를 여러 번 다시 계산(832행), 같은 마스크 DDS를 BC7 디코드 최대 3번(1206행), 편집기 실행 취소가 처음부터 전부 다시 적용(oilskin_mask_editor.py:913). 4096 이상 아틀라스에서 창이 멈춘 듯 보이는 원인 후보 (REVIEW 효율 medium 3건)
- `RQMT.md:14`: [4단계 · 4.0 설치 없이 쓰기] Python 설치 없이 실행되는 배포본 만들기 — RQMT.md 전체와 oilskin_launcher.py의 상당 부분이 Python·Tcl/Tk·pip 설치 안내와 대행. 처음 쓰는 사람이 툴킷을 열기도 전에 가장 많이 막히는 구간이고, 현재 실행 파일 묶음 관련 코드·문서는 없음. 폴더째 실행되는 배포본을 기본으로, 소스 실행은 고급 사용자용으로
- `Source/oilskin_install_ui.py:165`: [4단계 · 4.0 설치 없이 쓰기] 첫 실행 길잡이와 연습 모드 — 지금은 화면 아래 메시지 한 줄과 README 그림 14장에 의존. 대상→마스크→미리보기 3단계에서 '지금 할 일'을 화면 안에 보여 주고, guide_artwork/practice에 이미 있는 연습용 모드를 '연습해 보기'로 연결하면 문서를 안 읽어도 한 번 끝까지 가 볼 수 있음
- `Source/oilskin_install_files.py:206`: [4단계 · 4.0 설치 없이 쓰기] 4.0 기준선: 설치 기록 형식과 구버전 호환 코드 정리 시점 정하기 — 설치 기록은 version이 1이 아니면 바로 거부하고(206·423행), 3.0 이전 설치를 위한 _restore_legacy 경로가 따로 있음. 4.0에서 기록 형식을 바꾸려면 v1 읽기 유지 → 안내 → 제거 순서를 미리 정해야 사용자의 기존 설치가 복구 불가가 되지 않음
- `guide_artwork/capture_ui.py`: [4단계 · 4.0 설치 없이 쓰기] 가이드 그림 저장 방식 가볍게 — 화면 캡처가 버전마다 통째로 추적됨(captures32 66장, captures33 75장)이라 .git이 이미 63MB. 최신 캡처만 저장소에 두고 예전 것은 릴리스 자산으로 빼면 내려받기·복제가 가벼워지고 3개 언어 가이드 갱신도 단순해짐

## pass 2026-12-06 2바퀴 (FEATURES 반영) (+9)
- `reports/20261122_toolkit_3.3/scan_mods.py:1`: [0단계 · 3.3.2 정리 · 2바퀴 조정] 3.3.2는 '전체 테스트 + 실사용 Mods 조사 결과 비교'를 통과한 뒤에 커밋·릴리스 — 1바퀴 때는 BOM 통일과 죽은 코드 삭제 정도였던 미커밋 정리가, 지금은 공용 모듈 신설(oilskin_mod_files.py), 백업·폴더 순회·마커 파싱 통합, 캐시 3종까지 넓어져 설치·복구 파일을 직접 고침. INI 89개를 읽기 전용으로 훑는 조사 스크립트의 결과가 3.3.1 때 기록(scan_mods.txt)과 같은지 비교하는 것이 가장 싼 회귀 확인이라, 3단계에 두었던 '조사 스크립트 올리기'를 3.3.2의 관문으로 앞당김
- `Source/oilskin_install_ui.py:1093`: [1단계 · 3.4 막히는 곳 줄이기 · 2바퀴 추가] 적용한 마스크를 편집기에서 열어 고친 뒤 그대로 교체 — 3.4의 첫 항목 — FEATURES.md high. 게임에서 보고 '옷까지 번들거린다'를 고치는 것이 가장 흔한 반복인데, 지금은 이미 연결된 부위를 다시 적용하면 '기존 효과 유지' 아니면 '복구 후 처음부터'만 나옴. 처음 쓰는 사람이 한 번에 맞추기 어려운 작업이라 3.4의 다른 안내 개선보다 체감이 큼
- `Source/oilskin_mask_editor.py:247`: [1단계 · 3.4 막히는 곳 줄이기 · 2바퀴 추가] 판정할 텍스처 자동 고르기, 그리고 편집기에 부위 정보를 넘기는 길 만들기 — FEATURES.md high. 3.3부터 텍스처 탭마다 피부 후보를 미리 칠해 주는데 판정 텍스처가 비어 있어 색상만으로 제안함 → 첫 화면 품질이 바로 오름. select_mask는 지금 폴더와 텍스처 목록만 받으므로, 이때 '이 탭의 부위'를 함께 넘기게 해 두면 3.7의 UV 겹쳐 보기가 같은 길을 그대로 씀
- `Source/oilskin_mask_editor.py:585`: [1단계 · 3.4 막히는 곳 줄이기 · 2바퀴 추가] PNG·TGA 흑백 그림을 마스크로 불러오기 — FEATURES.md medium. 다른 그림 편집기를 쓰는 사람이 DDS 내보내기에서 막히는 것을 없앰. 텍스처 열기가 이미 같은 형식을 읽으므로 변경이 작아 3.4에 얹기 좋음
- `Source/oilskin_mask_editor.py:439`: [2단계 · 3.5 · 2바퀴 조정] 3.5의 중심을 '편집기 조작감'으로: 단축키, 붓 크기 미리보기와 실시간 표시, 방금 찍은 색 선택의 허용차 다시 조절, 겹쳐 보기 색·경계선 — 1바퀴에서 3.5에 둔 구조 정리 5개 중 4개(공용 함수 옮기기, 중복 통합, _publish, 한/영 분기)가 작업 폴더에서 이미 끝나 3.5의 자리가 비었음. 이 네 가지는 모두 편집기 파일 안에서 끝나고 마스크 결과물은 바꾸지 않는 변경이라 한 릴리스로 묶기 안전함. 3.5에 남는 구조 작업은 화면 파일 분리 하나
- `tests/test_oilskin_gui.py`: [3단계 · 3.6 안전망 · 2바퀴 추가] 편집기 계산 함수의 단위 테스트를 먼저 만들기 — color_selection, connected_selection, brush_stroke, 아틀라스 칸 계산은 창 없이 돌릴 수 있는 함수인데 직접 부르는 테스트가 없고, 편집기 창 테스트(EditorGui)는 4개뿐. 3.7에서 편집기를 크게 고치기 전에 지금 동작을 고정해 두어야 다듬기·부드러운 붓을 넣다가 기존 선택 결과가 바뀌는 것을 잡을 수 있음
- `Source/oilskin_mask_editor.py:900`: [3.7 · 편집기 강화 (새 단계, 3.6과 4.0 사이)] 고르기 정확도 묶음: 선택 다듬기 → 색조로 고르기 → 올가미 → 제안 민감도 순서로 — FEATURES.md의 high 1개, medium 2개, low 1개. 모두 편집기의 편집 단위(Edit.apply)에 새 종류를 더하는 일이라 실행 취소·탭 구조를 그대로 씀. 다듬기(구멍 메우기·잡티 지우기)가 색 선택의 뒷정리를 가장 많이 줄이므로 맨 앞
- `Source/oilskin_mask_editor.py:696`: [3.7 · 편집기 강화] 체크한 부위의 UV 영역 겹쳐 보기와 'UV 밖 지우기' — FEATURES.md high. 빈 UV·머리·옷 칸에 칠해지는 오탐을 한 번에 없애는 가장 큰 한 방. 3.4에서 만든 부위 정보 전달 길과 oilskin_draw_mask.bake_draws를 그대로 쓰므로 그 뒤에 와야 함
- `Source/oilskin_mask_editor.py:63`: [3.7 · 편집기 강화] 세기를 고르는 부드러운 붓(중간값 마스크) — 3.7의 마지막 항목 — FEATURES.md high. 저장(dds_bytes의 감마 변환)과 잔결 노말(make_detail이 마스크를 가중치로 씀)은 중간값을 이미 처리하므로 편집기만 바꾸면 됨. 다만 '흰색 = 광택'이라는 안내 문구와 3개 언어 가이드 그림을 함께 고쳐야 하는 유일한 개념 변화라, 다듬기와 UV 표시가 자리 잡은 뒤에 넣는 순서가 안전함

## 진행 상황 (2026-12-06 02:54 기준, 손으로 적음)

위 항목의 줄 번호는 각 바퀴를 쓴 시점 기준이다. 같은 날 다른 세션이 `REVIEW.md` 정리를 진행하면서 `Source/` 파일이 계속 바뀌고 있어 번호는 어긋날 수 있다. 아래 상태는 모두 작업 폴더 기준이고 아직 커밋되지 않았다.

**끝남 또는 작업 폴더에 반영됨**

- 0단계 · 문서 버전 표기 — `RQMT.md`, `Docs/Details_KO.md`·`Details_EN.md`·`Details_ZH-CN.md` 7줄을 3.3 / v3.3.1로 맞춤.
- 2단계 · 공용 함수 옮기기 — `Source/oilskin_mod_files.py`가 새로 생기고 `read_ini`·`dds_resources`·`write_new`가 옮겨짐.
- 2단계 · 4벌 중복 — 번호 붙은 백업 경로(`_numbered_backup`), INI 폴더 순회(`mod_files`), 마커 쌍 파싱(`marked_block`)이 하나씩으로 합쳐짐. Begin~End 창 스캔은 확인하지 못함.
- 2단계 · `commit_normal` → `_publish` — 1바퀴를 쓸 때 이미 반영돼 있던 변경이다. `REVIEW.md`에서 옮기며 현재 파일과 대조하지 않아 할 일로 잘못 적혔다.
- 2단계 · 설치 계층의 한/영 직접 분기 — `oilskin_install_files.py`에서 사라짐.
- 3단계 · 캐시 3종 — 그림 비교(`similarities`), 마스크 디코드(`coverages`), 편집기 실행 취소(`undo_snapshots`).

**일부만 됨**

- 1단계 · 오류 안내 — `install_warning`이 `oilskin_errors.py`로 옮겨졌지만 문구 접두어 비교가 5곳 남아 있음.
- 3단계 · 테스트 — 창을 띄우지 않고 돌리는 `tests/run_hidden.py`가 생김. 자동 실행 설정은 아직 없음.

**그대로 남음**

- 0단계 · 한 줄짜리 3곳(`oilskin_install_ui.py`의 중복 `skipped = set()`과 `update_mode()` 뒤 중복 `invalidate()`, `oilskin_install_files.py` `_undo`의 같은 호출 3번)과 전체 커밋.
- 1단계 · 텍스처 카드 6개 제한, 묶음 실패 이유 안내, 맞는 INI 제안, 공용 FX 점검, 그리고 2바퀴에서 더한 3개.
- 2단계 · 화면 파일 분리(`oilskin_install_ui.py`는 지금 1,423줄)와 2바퀴에서 바꾼 편집기 조작감 묶음.
- 3단계 · 조사 스크립트(0단계 관문으로 앞당김), 릴리스 스크립트, 편집기 단위 테스트.
- 3.7 · 편집기 강화 전부, 4단계 전부.
