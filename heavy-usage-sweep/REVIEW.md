# review sweep — heavy-usage

Accumulated across passes. Deduped by file+line+claim.

## pass 2026-12-06 1바퀴 (+36)
- ✅ 처리됨(2026-12-06) **medium** `Source/create_oilskin_body_mask.py:1`: [구조] CLI 스크립트가 사실상 공용 라이브러리 허브 역할을 함 — dds_bytes·read_ini·write_new·dds_resources를 oilskin_draw_mask:12, make_seed_oilskin_mask:16, oilskin_install_ui:12, oilskin_mask_editor:118, oilskin_mod_install:15, 테스트·가이드 스크립트가 CLI 모듈에서 가져옴. dds_bytes는 이미 oilskin_mask_dds에 있음 → read_ini·write_new·dds_resources를 공용 모듈(oilskin_ini_patch / 작은 io 헬퍼)로 옮겨 의존 방향을 한쪽으로
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_draw_mask.py:38`: [단순화] 'disabled*' 폴더·심볼릭 링크를 건너뛰는 INI 폴더 순회가 4벌 — ini_paths(draw_mask:38), dds_resources(create_oilskin_body_mask:81-88), _siblings(oilskin_ini_patch:231-236), oilskin_slot._ini_files. 게다가 oilskin_normal.build_normal_plan은 root.rglob('*.ini')로 disabled 폴더까지 내려가 다 읽은 뒤에 이름으로 거름 → 순회기 하나로 통일
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_install_files.py:598`: [단순화] commit_normal 안의 DDS 쓰기 루프가 _publish()(621행) 복사본 — mkdir→_verify_mask→_claim→_write→FileExistsError면 _release 경합 처리까지 그대로 두 벌. 한쪽만 고치면 어긋남 → _publish(ini, outputs) 호출로 교체
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_install_files.py:152`: [단순화] 번호 붙은 백업 경로 찾기가 4벌 — ini_backup_path, _save_edited, _restore_legacy(491), add_slot_to_ini(919)가 같은 symlink·비파일·digest 일치·FileExistsError 처리를 반복 → suffix와 bytes를 받는 헬퍼 하나로
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_install_files.py:481`: [구조] 설치 계층이 언어별 메시지를 직접 분기 — _legacy_changed·_restore_legacy(483, 506행)가 `language != 'ko'`로 한/영 문자열을 만듦. 다른 곳은 전부 oilskin_i18n의 tr() 표를 씀, 중국어도 빠짐
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_i18n.py:98`: [구조] install_warning이 영어 예외 문구를 접두어로 파싱해 안내문을 고름 (~100줄) — 'Another DDS exists at ...' 같은 raise 문구를 바꾸면 안내가 조용히 깨짐. i18n 모듈이 엔진 메시지 문구에 묶임 → 필드를 가진 예외 타입(oilskin_errors)으로 바꾸거나 쓰는 UI 옆으로
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_ini_patch.py:78`: [단순화] 'Begin 줄 찾고 80줄 안에서 drawindexed, 그다음 End' 창 스캔이 3벌 — hooked_lines, hooked_masks, plan_ini(411-424)가 멈춤 조건만 조금씩 달리 재구현 → (begin, number, draw, end)를 내는 제너레이터 하나로
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_slot.py:65`: [단순화] 마커 쌍(begin <토큰> / end <토큰>) 파싱이 4벌 — _mask_token·slot_info(oilskin_slot), _drop_mask·_drop_slot(oilskin_unpatch 32-43, 55-69). find_block(lines, mark) → (first, last, token) 하나로 '줄이 바뀜' 오류 처리도 한곳에
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_install_ui.py:832`: [효율] similarity()가 매번 두 텍스처를 96x96으로 다시 줄여 비교, 캐시 없음 — 체크박스 한 번에 split_jobs/texture_jobs가 4번쯤 돌고 그때마다 same_picture→similarity. picture()별 96x96 배열이나 경로 쌍 결과를 메모해 두면 반복 numpy 작업이 사라짐
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_install_ui.py:1206`: [효율] 같은 마스크 DDS를 BC7 디코드를 최대 3번 반복 — show_plan(1210, 1213), show_normal_comparison(1263), expand_mask(1280, 1283)가 각각 read_coverage(plan.payload)와 plan.masks() 전부를 다시 디코드. 플랜 만들 때 이미 픽셀을 앎 → plan이나 창에 디코드 결과를 캐시
- ✅ 처리됨(2026-12-06) **medium** `Source/oilskin_mask_editor.py:913`: [효율] undo가 빈 마스크부터 남은 편집을 전부 다시 적용 — 색 선택·연결 선택 편집은 매번 전체 해상도 아틀라스에 color_selection/connected_selection을 다시 돌림 → 편집 수에 비례하는 무거운 취소. 주기적 스냅샷이나 직전 마스크 보관이면 마지막 단계 취소가 거의 공짜
- ✅ 처리됨(2026-12-06) **medium** `tests/test_oilskin_gui.py:22`: [효율] Gui·EditorGui의 setUp이 같고, 테스트마다 tk.Tk()·모드 만들기·마스크 CLI 하위 프로세스를 새로 돌림 — 공용 베이스 클래스 + setUpClass에서 Mask.dds를 한 번만 만들고 복사하면 테스트 시간이 줄어듦
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_bc7.py:281`: [단순화] encode_dds()는 호출하는 곳이 없는 죽은 코드 — 호출부는 모두 dds_header/encode_blocks를 직접 씀 (grep 확인)
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_files.py:538`: [단순화] undo_pair = undo_install 별칭은 쓰는 곳 없음 — 저장소 전체 grep 결과 정의 줄 하나뿐
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_normal.py:268`: [단순화] _make_detail = make_detail 별칭은 쓰는 곳 없음 — 저장소 전체 grep 결과 정의 줄 하나뿐
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_files.py:809`: [단순화] 함수 안의 `from oilskin_unpatch import strip_hooks`는 중복 — 17행에서 이미 모듈 맨 위에 import 함
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_ui.py:1146`: [단순화] preview()의 두 번째 skipped = set()은 불필요 — 1128행에서 이미 초기화, 사이에 바꾸는 곳 없음
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_ui.py:990`: [효율] selection_changed가 update_mode() 뒤에 invalidate()를 또 부름, load_draws도 update_mode를 두 번 거침 — update_mode가 첫 줄에서 이미 invalidate() → 선택·INI 로드마다 texture_jobs 재계산이 2번 이상 — **중복 invalidate만 제거, load_draws의 첫 update_mode는 빈 상태 초기화라 유지**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_ui.py:1018`: [단순화] edit_mask()와 edit_masks()가 거의 같은 select_mask 래퍼 — 같은 except 튜플·오류 처리, edit_masks의 len==1 분기는 edit_mask와 동일 → 하나로 합치면 ~20줄 감소
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_ui.py:672`: [구조] load_draws가 hooked_masks 경로 정규화·hooked 집합 계산을 UI 클래스 안에서 함 — INI 패치 규칙이 화면 코드에 있음 → oilskin_ini_patch에 {draw id: 마스크 경로}를 돌려주는 함수로
- ⏭ 건너뜀(2026-12-06) **low** `Source/oilskin_mask_editor.py:653`: [단순화] 편집기의 pan·zoom·fit·queue_render 배선이 install_ui의 MaskViewer(107-157)와 중복 — 둘 다 AtlasViewport 위 얇은 래퍼 → oilskin_viewport에 공용 믹스인 — **겹치는 건 메서드마다 3~4줄, 편집기는 붓질·버튼 확인이 더 붙어 믹스인이 오히려 복잡**
- ⏭ 건너뜀(2026-12-06) **low** `Source/oilskin_mask_editor.py:117`: [효율] save_mask가 방금 인코딩한 DDS를 PNG 미리보기만 위해 다시 BC7 디코드 — dds_bytes 후 read_coverage. 미리보기는 mask.convert('L')에서 바로 저장 가능 — **잘못 짚음: PNG 미리보기는 BC7 압축 뒤 게임에서 보일 모습을 보여 주려고 일부러 디코드**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_files.py:205`: [단순화] sha256 정규식·상대 경로(.., 절대 경로, .dds) 검증이 _record와 _normal_record에 두 벌 — _is_hash(x), _valid_rel(name) 헬퍼로
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_install_files.py:323`: [단순화] _undo가 같은 인자로 _undo_kept(...)를 세 번 호출하며 [(dds, hash), *_extras(...)]를 매번 다시 만듦 — 출력 목록을 한 번 만들어 재사용
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_ini_patch.py:190`: [단순화] if/else/elif/endif 정규식 분류가 _flow와 _branch_lines에 두 벌 — 한 줄을 'if'/'else'/'endif'/None으로 분류하는 헬퍼 하나로 — **oilskin_flow의 세 번째 사본까지 _conditional 하나로**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_ini_patch.py:395`: [효율] plan_ini가 소스를 디코드한 뒤 block_masks(source)가 또 디코드·분할, _siblings는 매번 형제 INI 전부 다시 읽음 — block_masks가 이미 나눈 줄을 받게 하고 형제 스캔은 mod_root별 캐시 — **디코드 재사용만, _siblings 캐시는 안 함: 미리보기 뒤 바뀐 INI를 잡는 검사라 매번 읽어야 함**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_mod_install.py:163`: [효율] _draws_in이 호출마다 current·base INI 전체를 다시 파싱 — Plan.apply·make_plan이 부위마다 부름 → 여러 부위 플랜에서 같은 바이트를 N번 파싱. bytes별 캐시
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_mod_install.py:284`: [단순화] '파일 내용 == 이 바이트인가' 비교가 3가지 형태로 따로 구현 — 284행·321-326행은 file_digest, _same_bytes(186)는 read_bytes. _matches(path, data) 하나로
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_slot.py:125`: [단순화] 들여쓰기 추출·줄바꿈 감지 한 줄짜리가 여러 파일에 복사 — 들여쓰기: oilskin_slot 125·233, oilskin_normal 594, oilskin_ini_patch 454. 줄바꿈: oilskin_slot 111·171, oilskin_normal 591 → _indent/_newline 헬퍼
- ⏭ 건너뜀(2026-12-06) **low** `Source/oilskin_slot.py:297`: [효율] name_picture가 글자 크기를 줄일 때마다 _font()로 후보 목록 재검색·TTF 다시 로드 — 폰트 경로를 한 번 찾고 크기별 truetype만 — **설치 때 한 번, 글꼴 파일을 최대 6번 읽는 정도라 효과 없음**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_slot.py:203`: [효율] add_manual_slot의 이중 for가 같은 줄에 _code()·kind() 정규식을 반복 — 줄마다 한 번 미리 계산
- ✅ 처리됨(2026-12-06) **low** `Source/make_seed_oilskin_mask.py:83`: [단순화] paint()가 oilskin_draw_mask.bake_draws(268-271)의 UV→픽셀·polygon 루프를 반복 — paint_triangles(image, tris, fill) 헬퍼로
- ✅ 처리됨(2026-12-06) **low** `Source/create_oilskin_body_mask.py:345`: [효율] run()이 mesh_profile 확인 전에 dds_resources(root)로 모든 INI를 훑음 — 프로필이 맞으면 결과를 안 씀(--inspect만 필요) → 필요할 때로 미루기. 같은 함수 92행은 파일마다 resolve()를 두 번
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_flow.py:123`: [효율] analyze()가 도달 못 한 목록에 mod.run()을 한 번 더 돌리고 줄 전체를 any()로 재스캔 — 주 진입 실행에 합칠 수 있음. record()도 안쪽 루프에서 리소스 dict 재조회 — **안 쓰는 변수·조회 순서·조건문 분류 정리, 두 번째 실행은 도달 못 한 목록을 찾는 데 필요해 유지**
- ⏭ 건너뜀(2026-12-06) **low** `Source/oilskin_draw_mask.py:290`: [효율] intersect_channels가 규칙마다 256칸 LUT를 다시 만들고 .point/.resize 재적용 — 같은 채널 규칙은 LUT 하나로, DDS 밴드는 한 번만 디코드. 규칙이 많을 때만 의미 있음 — **명령줄 --gate 전용·규칙 한두 개, DDS는 이미 한 번만 열림**
- ✅ 처리됨(2026-12-06) **low** `Source/oilskin_ui_style.py:61`: [단순화] configure_window에 폰트·팔레트 hex가 style.configure마다 리터럴로 반복 — 팔레트·폰트 상수나 표 기반 루프로 줄이고 색 일관성 유지
