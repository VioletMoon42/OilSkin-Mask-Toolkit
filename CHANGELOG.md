# OilSkin 마스크 툴킷 변경 내역 · Changelog

창 제목과 `Apply_OilSkin_Mod.py --version`에서 지금 쓰는 버전을 확인할 수 있습니다.
The window title and `Apply_OilSkin_Mod.py --version` show the version in use.

## 3.4.1 · 2026-12-17

### 한국어

- **모든 생성 DDS를 블록 압축으로 통일했습니다.** 캐릭터 슬롯 이름표 그림(`OilSkin_Name_*.dds`, `394×52`)도 무압축 BGRA 대신 `BC7_UNORM` 블록 압축으로 저장해 나히다 데스크탑 등의 비압축 DDS 경고가 뜨지 않습니다.
- **광택 마스크는 기본 절반 해상도(`BC4_UNORM`, 최대 2048px)로 더 가볍게 저장되고, 잔결 노말은 원본 해상도를 그대로 유지합니다.** ‘광택 + 잔결 노말’을 함께 만들 때도 잔결 노말에는 축소 전 원본 해상도 마스크가 전달되어 원본 노말 품질을 해치지 않습니다.

### English

- **Every generated DDS is now block-compressed.** Panel name pictures (`OilSkin_Name_*.dds`, `394×52`) are encoded as `BC7_UNORM` instead of uncompressed BGRA, avoiding uncompressed-DDS warnings in mod managers.
- **Shine masks default to half-resolution `BC4_UNORM` (capped at 2048px) while skin-detail normals retain full native resolution.** Combined Shine + skin detail installs still feed full-resolution coverage into normal-detail generation.

## 3.4.0 · 2026-12-17

### 한국어

- **모드별 INI 호출과 마스크 DDS가 훨씬 가벼워졌습니다.** 연속된 피부 부위와 피부만 들어 있는 토글(`if / elif / else / endif`)을 한 번의 `Begin / End` 구간과 캐릭터 슬롯으로 묶어 프레임당 중복 호출을 크게 줄였습니다. 마스크 DDS는 단일 채널 선형 `BC4_UNORM`(기본 최대 2048px, 직사각형·비정형 비율 유지)으로 저장되어 용량과 VRAM 사용량이 기존 대비 최대 85~97% 줄고 반투명 그라데이션 감마 왜곡도 사라졌습니다.
- **기존에 개조한 모드를 새 양식으로 업데이트할 수 있습니다.** 창 아래의 **기존 연결 최적화** 버튼으로 열려 있는 모드를 바로 업데이트하거나, 창 위쪽의 **폴더 전체 점검…** 버튼(명령줄 `--optimize`)으로 `Mods` 폴더 전체의 변경 예정 미리보기 표를 확인한 뒤 원하는 모드만 골라 일괄 업데이트할 수 있습니다.
- **호환성과 원본을 지킵니다.** 업데이트 전 기존 모드는 모드 폴더 안에 INI만 `.bak`으로 백업하고, 이미 저장된 캐릭터별 광택 설정·이름표·잔결 노말·복구 기록을 그대로 이어받습니다. 제작자가 손으로 연결했거나 `Begin / End`를 별도 조건문으로 감싼 INI는 원본을 건드리지 않습니다.
- `.pre-oilskin-mask.bak`이 빠진 배포본 모드에서도 ‘이 INI 복구…’(`--undo --keep-edits`)로 툴킷이 넣은 줄만 지울 수 있고, Windows 정션으로 연결된 `Mods` 폴더도 권한 오류 없이 읽습니다.

### English

- **Lighter per-mod INI hooks and mask DDS files.** Consecutive skin draws and pure-skin toggle branches (`if / elif / else / endif`) now coalesce into a single `Begin / End` span and hoisted character slot. Mask DDS files use single-channel linear `BC4_UNORM` (2048px cap by default, preserving aspect ratios), cutting mask size and VRAM use by up to 85–97% without sRGB gamma drift on soft gradients.
- **Upgrade earlier installations in place.** Use **Optimize existing hook** at the bottom of the window for the current mod, or **Scan Mods folder…** in the header (`--optimize` on the command line) to inspect a folder-wide preview table of planned hook and DDS changes before applying selected updates.
- **Compatibility and original files stay intact.** Before updating, only the existing INI is backed up inside the mod folder as `.bak`. Saved per-character panel looks, name pictures, skin-detail normals, and undo records carry over; hand-wired or custom-guarded INIs are left untouched.
- Mods distributed without `.pre-oilskin-mask.bak` can now remove just the toolkit's lines via Restore (`--undo --keep-edits`), and Windows junction `Mods` folders open without permission errors.

## 3.3.3 · 2026-12-13

### 한국어

- **편집한 마스크가 다른 텍스처에 쓰이지 않습니다.** 텍스처 하나의 마스크를 직접 편집한 뒤 다른 텍스처로 바꿔 체크하면 앞 마스크가 그대로 쓰였습니다. 이제 텍스처마다 따로 보관합니다.
- 이미 광택이 연결된 INI에서 목록으로 부위를 체크해도 그 텍스처의 마스크를 따라갑니다. 아직 광택이 없는 텍스처면 새 마스크를 만듭니다.
- INI가 읽기 전용이면 그렇다고 알려 주고, 모드 폴더에 임시 파일을 남기지 않습니다.
- 적용 중에 마스크나 설치 기록을 저장하지 못하면 INI와 새로 만든 파일을 적용 전으로 되돌립니다.
- 텍스처를 여러 개 골랐을 때 동작하지 않던 ‘잔결 노말만 미리보기’를 숨기고 이유를 알려 줍니다.
- 언어를 바꿔도 편집기의 다른 탭에서 오류가 나지 않고, 부위 목록의 ‘광택 연결됨’ 표시가 남습니다. 칸 번호 안내도 화면 언어로 나옵니다.
- 명령줄: 두 번째 텍스처의 마스크를 다시 적용하면 ‘이미 설치됨’으로 나오고, `--gate-dds`에 읽을 수 없는 DDS를 주면 짧게 안내합니다.

### English

- **An edited mask is no longer used for another texture.** If you edited the mask of one texture and then checked a different one, the first mask was used for it. Each texture now keeps its own.
- On an INI that already has shine, checking parts in the list follows the mask of their texture too. A texture without shine starts a new mask.
- A read-only INI is reported as such, and no temporary file is left in the mod folder.
- If a mask or the installation record cannot be saved while applying, the INI and the new files are put back as they were.
- With several textures checked, “Preview skin detail only” did nothing useful. It is hidden now, with the reason.
- Switching the language no longer breaks the other tabs of the mask editor or removes the shine mark from the part list. Wrong cell numbers are explained in the window's language.
- Command line: applying the mask of a second texture again reports “Already installed”, and `--gate-dds` explains a DDS it cannot read.

## 3.3.2 · 2026-12-06

### 한국어

- **XXMI-Tools 1.8 이후로 만든 모드도 읽습니다.** 텍스처를 `ps-t… = ref` 대신 필터 슬롯(`ps-t[FilterXDiffuse]`, `ps-t[FilterXNormalMap]`)으로 연결하는 모드는 1번 탭에 텍스처 카드가 나오지 않았습니다. 이제 필터 슬롯도 읽어 텍스처 카드와 부위 묶음이 나오고, 잔결 노말도 필터로 연결된 노말맵을 찾아 원본과 같은 색 공간으로 만듭니다.
- 내부 정리: INI 폴더 순회·백업·표시 줄 처리를 한곳으로 모으고, 텍스처 비교와 마스크 디코드 결과를 재사용해 창 반응이 빨라졌습니다. 마스크 편집기의 실행 취소도 가벼워졌습니다. 적용·복구 동작은 3.3.1과 같습니다.

### English

- **Mods made with XXMI-Tools 1.8 and later are read.** Mods that bind textures through filter slots (`ps-t[FilterXDiffuse]`, `ps-t[FilterXNormalMap]`) showed no texture cards in tab 1. Filter slots now count, so their cards and part groups appear, and skin detail finds the filter-bound normal map and keeps its color space.
- Internal tidy-up: one place for INI folder walks, backups and marker lines; texture comparisons and mask decodes are reused, so the window reacts faster, and undo in the mask editor is lighter. Apply and restore work as in 3.3.1.

## 3.3.1 · 2026-11-23

### 한국어

- **1번 탭의 텍스처를 섬네일 카드로 보여 줍니다.** 텍스처마다 정사각형 그림이 붙어 한 줄에 6개까지 나오고, 카드 아래에 이름·부위 수·피부 후보 표시가 붙습니다. 같은 그림의 사본이 더 있으면 `+N`으로 알려 줍니다. 이름만으로 고르기 어렵던 텍스처를 눈으로 보고 고를 수 있습니다.
- 카드가 들어갈 수 있게 창 크기를 980×760으로 늘렸습니다.

### English

- **Tab 1 shows textures as picture cards.** Each texture gets a square picture, up to six in a row, with its name, part count and skin-candidate mark below. Copies of the same picture are shown as `+N`. You can pick textures by looking at them instead of reading names.
- The window is 980×760 so the cards fit.

## 3.3.0 · 2026-11-23

3.2.1은 따로 배포하지 않고 3.3.0에 들어 있습니다. · 3.2.1 was not released on its own; it is part of 3.3.0.

### 한국어

- **텍스처 여러 개를 한 번에 연결합니다.** 1번 탭의 텍스처 버튼이 체크 버튼이 되었습니다. 상체·하체처럼 피부가 여러 텍스처에 나뉜 모드는 텍스처를 모두 체크하면 텍스처마다 마스크를 만들어 한 번에 적용하고, ‘이 INI 복구…’ 한 번에 모두 되돌아갑니다.
- **피부 후보를 미리 체크합니다.** 광택이 없는 INI를 열면 이름이 Body·Torso·Legs 같고 피부 제안으로 피부가 4분의 1 이상(부위 3개 이상)인 텍스처를 **피부 후보**로 표시하고 체크해 둡니다. 신발·가방·코르셋처럼 이름만 Body인 텍스처는 빠집니다. 이미 광택이 있는 텍스처에는 **광택 있음**이 붙습니다.
- **마스크 편집기에 텍스처 탭이 생겼습니다.** 텍스처마다 피부 후보가 미리 칠해져 있고, 탭을 바꿔 가며 고친 뒤 **마스크 N개 사용**을 누릅니다. 미리보기는 마스크를 나란히 보여 줍니다.
- **같은 그림의 텍스처는 마스크 하나로.** 이름만 다른 같은 그림은 저절로 한 마스크로 묶고, 배치가 대부분 같으면 **같은 아틀라스 배치면 마스크 하나로**를 켜 둡니다(끄면 따로 만듭니다). 마스크가 하나면 ‘광택 + 잔결 노말’도 그대로 쓸 수 있습니다.
- **하나 끝내면 다음을 알려 줍니다.** 적용 뒤 아직 광택이 없는 피부 텍스처가 있으면 체크해 두고 이어서 하라고 안내합니다.
- **색 바꾸기 키가 있는 모드에도 잔결 노말이 들어갑니다.** `if $Color == 0 … else …`처럼 키에 따라 노말맵이 바뀌면 갈래마다 잔결 노말을 만들고, 게임에서 지금 쓰는 쪽만 바꿉니다. 노말이 JPG면 그렇다고 알려 줍니다.
- 일부 DDS 형식(BC1 sRGB)이 있는 모드를 열 때 창이 멈추던 문제를 막았습니다(3.3 개발 중 발견).

### English

- **Several textures at once.** The texture buttons on tab 1 are check buttons. For mods whose skin is split across textures (upper and lower body, say), check them all: each texture gets its own mask, they are applied together, and one Restore this INI… undoes them all.
- **Skin candidates start checked.** On an INI without shine, textures named like Body, Torso or Legs that the skin suggestion finds at least a quarter skin (three or more parts) are marked **skin candidate** and checked. Textures that are only called Body (boots, bags, a corset) are left out. Textures with shine are marked **has shine**.
- **Texture tabs in the mask editor**, each with the skin suggestion painted in. Correct each tab, then click **Use N masks**. The preview shows the masks side by side.
- **One mask for the same picture.** Textures that are one picture under two names share a mask by themselves; a mostly shared layout turns on **One mask for all** (turn it off for a mask each). With one mask, Shine + skin detail works as before.
- **After one, the next.** After an apply, skin textures still without shine are checked and you are told to continue.
- **Skin detail for color keys.** When a key picks the normal map (`if $Color == 0 … else …`), each choice gets a detail normal and the toggle swaps whichever is in use. JPG normals are named as the reason.
- Opening a mod with some DDS formats (BC1 sRGB) no longer stops the window (found during 3.3 work).

## 3.2.1 · 2026-11-22 (3.3.0에 포함 · included in 3.3.0)

### 한국어

- **상체·하체처럼 피부가 다른 텍스처에 나뉜 모드를 지원합니다.** 이미 광택을 연결한 INI에서 다른 텍스처 버튼을 누르면 그 텍스처의 마스크를 새로 만들어 같은 INI에 더합니다. 두 번째 마스크는 `OilSkin_Body_Mask_2.dds`로 저장되고, 연결된 텍스처의 부위는 그 텍스처의 마스크로 추가됩니다. ‘이 INI 복구…’ 한 번에 모든 마스크와 연결이 원래대로 돌아가고, 캐릭터 슬롯도 모든 마스크의 부위를 감쌉니다.
- 새 마스크를 더할 때는 ‘광택만’으로 적용하세요. ‘광택 + 잔결 노말’로는 새 마스크를 더하지 않습니다.
- **잔결 노말까지 넣은 INI**에도 부위와 새 마스크를 바로 더할 수 있습니다. 잔결은 그대로 남고, ‘이 INI 복구…’는 전처럼 잔결 → 광택 순서로 원래대로 돌아갑니다.
- 마스크가 하나인 INI는 3.2.0과 한 글자도 다르지 않게 씁니다.

### English

- **Mods whose skin is split across textures** (upper and lower body, say) are supported. In an INI that already has shine, click another texture to make a mask for it; it joins the same INI as `OilSkin_Body_Mask_2.dds`, and more parts of a connected texture reuse that texture's mask. One Restore this INI… undoes every mask, and the character slot wraps the parts of every mask.
- Add a new mask with Shine only. Shine + skin detail does not add a new mask.
- **INIs with skin detail** can take more parts and new masks directly. The skin detail stays, and Restore this INI… still undoes detail, then shine, back to the original.
- An INI with one mask is written exactly as in 3.2.0.

## 3.2.0 · 2026-11-21

### 한국어

- **캐릭터마다 다른 광택을 저장합니다.** 새로 연결한 캐릭터 모드는 OilSkin 패널의 ‘적용 대상’에서 고를 수 있습니다. 캐릭터를 고른 상태에서 카드·강도·퀵슬롯·효과 끄기를 바꾸면 그 캐릭터 모드 안에만 저장되고, 다른 캐릭터는 공통 광택을 따릅니다. 공용 FX 3.2(`KatMatcapFX_v12 + ZZZOilSkin 3.2`)가 필요합니다.
- **패널에 표시할 이름**을 1번 탭에서 정합니다. 기본값은 모드 폴더 이름이며, 툴킷이 INI 옆에 이름표 그림(`OilSkin_Name_*.dds`)을 만듭니다. 복구하면 함께 지워집니다.
- **이미 연결한 모드**는 1번 탭의 ‘캐릭터 슬롯 추가’로 슬롯만 덧붙입니다. 광택 연결은 그대로이고, ‘이 INI 복구…’도 그대로 동작합니다.
- **직접 연결했거나 적용 뒤 고친 INI**에도 ‘캐릭터 슬롯 추가’가 됩니다. OilSkin 줄이 있는 INI면 툴킷 설치 기록이 없어도 슬롯을 넣고, 넣기 전 INI를 `.pre-oilskin-slot.bak`으로 보관합니다.
- 캐릭터 번호는 INI가 있는 폴더(하위 폴더 포함)와 그 위 폴더에 바로 있는 INI에서만 이어받습니다. 여러 모드를 담은 폴더를 열어도 모드마다 번호가 따로 붙습니다.
- 명령줄: `--panel-name`, `--no-slot`, `--add-slot`.

### English

- **Each character can keep its own look.** A newly connected character mod appears under Apply to in the OilSkin panel. With it selected, styles, strength, quick slots and Off are saved inside that mod only; other characters follow the shared look. Needs shared FX 3.2 (`KatMatcapFX_v12 + ZZZOilSkin 3.2`).
- **Name in the panel** is set on tab 1, the mod folder name by default. The toolkit writes a name picture (`OilSkin_Name_*.dds`) beside the INI and removes it on restore.
- **Mods connected earlier** get their slot from Add character slot on tab 1. Their gloss stays as it is, and Restore this INI… still works.
- **INIs connected by hand or edited after applying** can also use Add character slot. Any INI with OilSkin lines gets the slot without a toolkit record, and the INI before the change is kept as `.pre-oilskin-slot.bak`.
- A character number is reused only from INIs in the INI's folder (and below) or directly in the folders above it. Mods side by side in an opened collection folder get numbers of their own.
- Command line: `--panel-name`, `--no-slot`, `--add-slot`.

## 3.1.0 · 2026-11-19

### 한국어

- **수정한 INI도 복구됩니다.** 적용한 뒤 INI를 직접 고쳤거나 마스크 DDS가 바뀌었어도 ‘이 INI 복구…’가 툴킷이 넣은 줄만 지웁니다. 직접 고친 내용과 바뀐 DDS는 그대로 두고, 지우기 전 INI는 `.before-oilskin-undo.bak`으로 보관합니다.
- **부위를 자동으로 고릅니다.** 1번 탭 맨 위의 텍스처 버튼을 누르면 그 텍스처로 그리는 부위가 모두 체크되고(부위 목록은 ‘목록에서 직접 고르기’를 켜면 펼쳐집니다), 마스크 편집기도 그 텍스처로 열립니다. 토글이 많은 모드처럼 부위가 하위 CommandList에 있어도 읽습니다.
- **하위 CommandList의 부위에도 잔결 노말을 넣습니다.** 노말을 상위 섹션에서 지정하고 부위는 다른 목록에서 그리는 모드를 지원합니다.
- **부위를 나중에 추가할 수 있습니다.** 이미 광택이 연결된 INI를 열면 연결된 부위에 ‘광택 연결됨’이 표시되고, 다른 부위를 체크하면 같은 마스크로 추가됩니다.
- **예상하지 못한 오류를 알려 줍니다.** 오류 내용과 기록 파일(`error.log`) 위치를 창으로 보여 줍니다. 문의할 때 이 파일을 보내 주세요.
- **Python 3.15에서 실행됩니다.** 3.15에서 삭제된 `Path.is_reserved()` 호출을 바꿨습니다.
- **Pillow·numpy를 대신 설치합니다.** 없으면 처음 열 때 설치할지 묻습니다. Python이 없는 PC를 위한 안내 `RQMT.md`와 `requirements.txt`를 넣었습니다.
- **중국어 화면을 추가했습니다.** 오른쪽 위 버튼이 한국어 → English → 中文 순서로 바뀝니다. 처음 열 때는 Windows 표시 언어를 따릅니다.
- **중국어·일본어로 저장된 INI를 읽습니다.** GBK, Big5, Shift-JIS INI의 부위 이름을 읽고, 일부 글자 때문에 적용이 막히던 문제를 고쳤습니다.
- **잔결 노말을 만들 수 없을 때 체크를 지우지 않습니다.** 고른 부위 모두 원본 노말을 확인할 수 없으면 사유를 창으로 알리고 체크는 그대로 둡니다. ‘광택 + 잔결’이었다면 ‘광택만’으로 바꿔 미리 볼지 묻습니다.
- **가이드를 3.1 화면으로 다시 만들었습니다.** 중국어 가이드는 중국어 화면으로 찍었고, Python이 없는 PC에서 시작하는 그림 안내(`Docs/Guide/<언어>/00_Start.png`)를 추가했습니다.
- **마스크 편집기**가 저장하지 않은 작업이 있으면 닫기 전에 묻고, ‘기존 마스크 불러오기…’로 저장한 마스크를 이어서 고칠 수 있습니다.

### English

- **Restore works after you edit the INI.** If the INI or the mask DDS changed after installation, Restore this INI… removes only the toolkit's lines, keeps your edits and the changed DDS, and saves the previous INI as `.before-oilskin-undo.bak`.
- **Parts are selected for you.** Click a texture button at the top of tab 1 to check every part drawn with it (turn on Choose in the list to see the part list); the mask editor opens on that texture. Parts drawn from nested command lists are read too.
- **Skin detail works for parts in nested command lists**, where a parent section assigns the normal map.
- **Add parts later.** Connected parts are marked in the list; checking more parts adds them with the same mask.
- **Unexpected errors are reported** in a dialog with the path of `error.log`. Attach that file when you ask for help.
- **Runs on Python 3.15** (no more `Path.is_reserved()`).
- **Offers to install Pillow and numpy** on first start when they are missing. `RQMT.md` and `requirements.txt` cover a PC without Python.
- **Chinese interface.** The top-right button cycles 한국어 → English → 中文. The first start follows the Windows display language.
- **Reads INIs saved in GBK, Big5 or Shift-JIS**, and no longer refuses some of them.
- **Checks are kept when skin detail cannot be made.** If none of the selected parts has an identifiable normal, a dialog gives the reason and your selection stays. With Shine + skin detail it offers to preview Shine only.
- **Guides redone for 3.1.** The Chinese guide shows the Chinese interface, and a new first-start page (`Docs/Guide/<language>/00_Start.png`) covers a PC without Python.
- **Mask editor** asks before closing with unsaved work and can load an existing mask to keep editing.

## 3.0 · 2026-11-18

이전 배포판 · Previous release.
