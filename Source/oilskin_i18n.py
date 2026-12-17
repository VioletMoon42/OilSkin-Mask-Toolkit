"""Toolkit version, labels and the current user's desktop language preference."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


__version__ = "3.4.0"  # Shown in window titles, --version and error reports.


def _preference_path():
    base = os.environ.get("APPDATA" if os.name == "nt" else "XDG_CONFIG_HOME")
    if base:
        return Path(base) / "OilSkinMaskToolkit" / "language.txt"
    return Path.home() / ".config" / "OilSkinMaskToolkit" / "language.txt"


LANGUAGES = ("ko", "en", "zh")


def _system_language():
    """Korean and Chinese desktops start in their language. Everyone else starts in English."""
    try:
        if os.name == "nt":
            import ctypes
            primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff
            return {0x12: "ko", 0x04: "zh"}.get(primary, "en")
        tag = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").casefold()
        return "ko" if tag.startswith("ko") else "zh" if tag.startswith("zh") else "en"
    except Exception:
        return "en"


def _read_language():
    try:
        saved = _preference_path().read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, RuntimeError):
        return _system_language()
    return saved if saved in LANGUAGES else _system_language()


language = _read_language()


def set_language(code):
    """Update this process even if the user's settings folder cannot be written."""
    global language
    if code not in LANGUAGES:
        raise ValueError("Unsupported language: " + str(code))
    language = code
    temporary = None
    try:
        path = _preference_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", dir=path.parent, prefix=".language-", encoding="ascii", delete=False) as f:
            temporary = Path(f.name)
            f.write(code + "\n")
        temporary.replace(path)
    except (OSError, RuntimeError):
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def tr(key, **fields):
    if isinstance(key, Message):
        return tr(key.key, **key.fields)
    if language == "ko":
        pattern = key
    else:
        # A Chinese label that is still missing falls back to English, never to Korean.
        pattern = (CHINESE.get(key) if language == "zh" else None) or ENGLISH.get(key, key)
    if not fields:
        return pattern
    return pattern.format(**{k: tr(v) if isinstance(v, Message) else v for k, v in fields.items()})


def texture_error_text(error):
    detail = str(error)
    prefix = "BC7 textures for the game require a width and height divisible by 4; got "
    source, marker, size = detail.partition(prefix)
    if not marker or language == "en":
        return detail
    if language == "zh":
        return f"{source}游戏用的 BC7 DDS 的宽和高都必须是 4 的倍数。当前尺寸 {size.rstrip('.')}"
    return f"{source}게임용 BC7 DDS는 가로와 세로가 모두 4의 배수여야 합니다. 현재 크기 {size.rstrip('.')}"


class Message(str):
    """A normal string that retains its template for an open window's language switch."""
    def __new__(cls, key, **fields):
        value = super().__new__(cls, tr(key, **fields))
        value.key, value.fields = key, fields
        return value


ENGLISH = {
    "텍스처를 여러 개 골랐을 때는 잔결 노말만 만들 수 없습니다. 적용 부위로 돌아가 텍스처를 하나만 고르세요.":
        "Skin detail alone cannot be made for several textures at once. Go back to the parts and choose one texture.",
    "1~{last} 사이의 칸 번호를 입력하세요. 예: 1, 3-4": "Enter cell numbers from 1 to {last}, for example 1, 3-4.",
    "파일이 읽기 전용이라 바꿀 수 없습니다. 파일 속성에서 ‘읽기 전용’을 끈 뒤 다시 시도하세요.":
        "This file is read-only. Turn off Read-only in its file properties, then try again.",
    "INI 또는 복구 파일이 달라졌습니다. INI를 다시 열어 복구 가능 여부를 확인하세요.":
        "The INI or its rollback files changed. Reopen the INI before restoring.",
    "{backup}에서 {ini}를 복구했습니다. 직전 INI는 {saved}에 보관했습니다. DDS는 그대로입니다.":
        "Restored {ini} from {backup}. Previous INI saved as {saved}. DDS files kept.",
    "원본 노말을 하나로 확인할 수 없습니다.": "No unique original normal is bound.",
    "단일 노말 DDS를 지정하는 리소스가 아닙니다 ({resource}).": "This resource does not specify a single normal DDS ({resource}).",
    "노말 DDS 파일이 없습니다 ({file}).": "The normal DDS file is missing ({file}).",
    "선택한 {count}개 부위 모두 원본 노말을 확인할 수 없어 잔결 노말을 만들 수 없습니다.\n사유: {reason}\n\n체크한 부위는 그대로 두었습니다.":
        "Skin detail cannot be made: none of the {count} selected parts has an identifiable original normal.\nReason: {reason}\n\nYour checked parts are unchanged.",
    "효과를 ‘광택만’으로 바꿔서 미리 볼까요?": "Switch the effect to Shine only and preview?",
    "다른 부위를 고르거나 효과를 ‘광택만’으로 바꾸세요.": "Choose other parts, or switch the effect to Shine only.",
    "원본 노말을 확인할 수 없어 미리보기를 만들지 않았습니다. 체크한 부위는 그대로입니다.":
        "No preview was made because no original normal could be identified. Your checked parts are unchanged.",
    "원본 노말을 확인할 수 없어 {count}개 부위를 자동 해제했습니다. ID {ids}": "Automatically unchecked {count} part(s) without an identifiable original normal. IDs {ids}",
    "이미 피부 잔결 토글이 있습니다.": "A skin detail toggle is already present.",
    "선택한 부위에는 이미 피부광이 연결돼 있습니다.": "Skin shine is already connected to a selected part.",
    "선택한 부위에서 다른 효과가 같은 자리를 사용합니다.": "Another effect uses the same slot on a selected part.",
    "{file} · [{section}] · {line}행": "{file} · [{section}] · line {line}",
    "잔결 노말만 미리보기": "Preview skin detail only",
    "적용 부위 다시 선택": "Choose parts again",
    "현재 설치를 되돌리고 다시 시작하려면 ‘이 INI 복구…’를 누르세요.": "To start over, choose Restore this INI… to undo the last installation.",
    "기존 효과를 유지하려면 잔결 노말만 미리 보세요. 처음부터 다시 하려면 이 INI의 마지막 설치를 복구하세요.": "To keep the existing effect, preview skin detail only. To start over, restore the last installation for this INI.",
    "토글이 들어 있는 {file}을 ‘INI 열기…’로 열어 복구 가능 여부를 확인하세요.": "Open {file} with Open INI… to check whether its toggle can be restored.",
    "자동 복구에 쓸 설치 기록이나 확인된 백업이 없습니다. 처음부터 다시 하려면 직접 보관한 원본 INI를 사용하세요.": "No installation record or verified backup is available for automatic restore. To start over, use your own original INI.",
    "이번 미리보기에서는 파일을 변경하지 않았습니다.": "This preview has made no changes to your files.",
    "{backup}을 사용해 이전 광택 연결을 되돌릴까요?\n\n현재 INI도 별도로 보관하고 DDS는 그대로 둡니다.": "Restore the earlier shine setup from {backup}?\n\nA separate copy of the current INI will be kept. DDS files are preserved.",
    "마스크와 파일 정보 보기": "Show mask and file details",
    "노이즈 강도에 0~100 사이의 정수를 입력하세요.": "Enter a whole number from 0 to 100 for noise intensity.",
    "피부의 같은 위치를 비교합니다. 현재 강도로 적용할 수 있습니다.": "Both samples show the same skin area. Apply to save this intensity.",
    "파일에 적용하고 있습니다…": "Applying changes to the files…",
    "원본 노말이 바뀌었습니다. 미리보기를 다시 확인하세요.": "The original normal has changed. Preview it again.",
    "피부 마스크": "Skin mask",
    "{name}에 이미 같은 설정이 적용돼 있습니다.": "The same settings are already applied to {name}.",
    "노이즈 강도": "Noise intensity",
    "0 = 원본 · 예시 17–23": "0 = original · example 17–23",
    "원본 노말": "Original normal",
    "잔결 노말": "Detail normal",
    "같은 피부 위치 확대 · 노이즈 강도 {value}": "Same skin area, enlarged · Noise intensity {value}",
    "이 피부 마스크로 만들 효과": "Use this skin mask for",
    "광택만": "Shine only",
    "광택 + 잔결 노말": "Shine + skin detail",
    "잔결 노말만": "Skin detail only",
    "원본 ↔ 잔결 전환 키": "Original / detail toggle key",
    "마스크 안쪽에만 잔결을 만듭니다.": "Add fine texture inside the skin mask.",
    "{width} × {height} px   ·   부위 ID {ids}   ·   {ini}\n잔결 노말    {normals}\n원본 ↔ 잔결    {hotkey}":
        "{width} × {height} px   ·   Part IDs {ids}   ·   {ini}\nDetail normals    {normals}\nOriginal / detail    {hotkey}",
    "{width} × {height} px   ·   부위 ID {ids}   ·   {ini}\n잔결 노말    {normals}\n원본 ↔ 잔결    {hotkey}\n광택 마스크    {mask}":
        "{width} × {height} px   ·   Part IDs {ids}   ·   {ini}\nDetail normals    {normals}\nOriginal / detail    {hotkey}\nShine mask    {mask}",
    "{name}에 마지막으로 적용한 작업을 되돌릴까요?\n\n툴킷이 만든 DDS는 사용 중인 연결이 없어지면 정리됩니다.":
        "Undo the latest change to {name}?\n\nThe toolkit removes its generated DDS files when no installation still needs them.",
    "마스크 미리보기": "Mask preview",
    "적용할 부위": "Parts to apply",
    "{ini}  ·  선택한 부위 {count}개": "{ini}  ·  Selected parts: {count}",
    "마스크 준비 방법": "Choose a mask source",
    "직접 편집": "Edit a mask",
    "자동 생성": "Generate automatically",
    "피부 텍스처에서 광택을 줄 곳을 색상, 브러시 또는 아틀라스 칸으로 고릅니다.": "Select the skin by color, paint with a brush, or mark atlas cells on the texture.",
    "지원하는 모드에서는 텍스처나 메시로 마스크를 만듭니다. 결과는 다음 단계에서 확인하세요.": "Build a mask from the texture or mesh of a supported mod. Review the result in the next step.",
    "검색 결과가 없습니다.": "No matching parts.",
    "표시할 부위가 없습니다.": "No parts to show.",
    "INI를 열면 적용 가능한 부위가 여기에 표시됩니다.": "Open a character INI to see its available parts.",
    "OilSkin 마스크 툴킷": "OilSkin Mask Toolkit",
    "OilSkin 마스크 툴킷 · 캐릭터 연결": "OilSkin Mask Toolkit · Character Setup",
    "캐릭터 연결": "Character setup",
    "1  적용 부위": "1  Choose parts",
    "2  마스크": "2  Choose mask",
    "3  적용 전 확인": "3  Review changes",
    "모드 폴더": "Mod folder",
    "폴더 열기…": "Open folder…",
    "캐릭터 INI": "Character INI",
    "INI 열기…": "Open INI…",
    "어디에 광택을 줄까요?": "Which parts should shine?",
    "부위 검색": "Find parts",
    "같은 바디 텍스처를 쓰는 부위를 고르세요. 클릭 또는 Ctrl+클릭으로 추가·해제, Shift+클릭으로 범위 선택.": "Choose parts using the same body texture. Click or Ctrl+click to toggle a part. Shift+click selects a range.",
    "선택": "Use",
    "파츠 주석": "Part comment",
    "INI 섹션": "INI section",
    "개수 / 시작 / 기준": "Count / Start / Base",
    "줄": "Line",
    "이 INI 복구…": "Restore this INI…",
    "다음 · 마스크 선택": "Next · Choose mask",
    "피부 영역을 어떻게 정할까요?": "How do you want to mark the skin?",
    "직접 편집  ·  디퓨즈에서 피부색, 브러시 또는 아틀라스 칸으로 선택": "Edit a mask  ·  Pick a skin color, paint with a brush, or mark atlas cells.",
    "기존 DDS  ·  준비한 흑백 마스크 사용": "Use an existing DDS  ·  Select a grayscale mask you already have.",
    "자동 생성  ·  지원하는 모드의 텍스처와 메시에서 추출": "Generate automatically  ·  Use the textures or mesh of a supported mod.",
    "마스크 편집기 열기…": "Open mask editor…",
    "마스크 다시 편집…": "Edit mask again…",
    "DDS 찾기…": "Browse for DDS…",
    "INI 옆에 저장할 DDS 이름": "DDS filename to save beside the INI",
    "이전 · 적용 부위": "Back · Parts",
    "변경 미리보기": "Preview changes",
    "적용할 마스크와 파일": "Mask and files to apply",
    "마스크 크게 보기…": "Enlarge mask…",
    "이전 · 마스크": "Back · Mask",
    "DDS + INI 적용": "Apply DDS + INI",
    "INI 변경 내용": "INI changes",
    "편집한 마스크가 준비되었습니다.": "Your edited mask is ready.",
    "흰색 부분에 광택이 적용됩니다.": "White areas receive the shine.",
    "대상 부위와 UV가 같은 DDS를 고르세요. 빨강(R) 채널을 읽습니다.": "Select a DDS with the same UV layout as the target part. The red (R) channel supplies the mask.",
    "자동 판별이 되지 않으면 직접 편집하거나 기존 DDS를 선택하세요.": "If the mod is not recognized, edit a mask or select an existing DDS.",
    "캐릭터 모드 폴더 열기": "Open character mod folder",
    "캐릭터 INI 열기": "Open character INI",
    "비활성 INI입니다. 모드 폴더에서 사용할 INI를 선택하세요.": "This INI is disabled. Choose an active INI in the mod folder.",
    "이 폴더에는 활성 INI가 없습니다. 캐릭터 모드 폴더를 선택하세요.": "No active INI found. Choose the character mod folder.",
    "목록을 읽는 동안 INI가 변경됐습니다. 다시 여세요.": "The INI changed while its parts were being read. Open it again.",
    "방향키로 이동하고 Space로 체크하세요. Ctrl+Shift+클릭은 기존 선택에 범위를 더합니다.": "Use the arrow keys to move and Space to toggle. Ctrl+Shift+click adds a range to the current selection.",
    "연결 가능한 고정 draw가 없습니다. 다른 캐릭터 INI를 선택하세요.": "No supported fixed draw calls found. Choose another character INI.",
    "캐릭터 INI를 선택하세요.": "Choose a character INI.",
    "캐릭터 모드 폴더 또는 INI를 열어 시작하세요.": "Open a character mod folder or INI to begin.",
    "주석 없음": "No comment",
    "표시 {shown}/{total}   ·   선택 {selected}개": "Showing {shown}/{total}   ·   Selected: {selected}",
    "기존 피부 마스크 열기": "Open an existing skin mask",
    "DDS 마스크": "DDS mask",
    "파일을 읽거나 저장할 수 없습니다. 파일을 사용 중인 편집기를 닫고 폴더 권한을 확인하세요.": "The file could not be accessed. Close any editor using it and check the folder permissions.",
    "파일을 찾지 못했습니다. INI와 DDS가 있는 폴더를 확인한 뒤 다시 여세요.": "File not found. Check the folder containing the INI and DDS, then reopen the file.",
    "가로와 세로가 모두 4의 배수인 DDS를 선택한 뒤 다시 미리 보세요.": "Choose a DDS whose width and height are both multiples of four, then preview again.",
    "이 단축키를 이미 쓰고 있습니다. ‘2 마스크’의 ‘원본 ↔ 잔결 전환 키’에 다른 키를 입력하세요.": "That shortcut is already in use. In Choose mask, enter another Original / detail toggle key.",
    "설치 뒤 DDS 내용이 달라졌습니다. 현재 DDS를 따로 복사하고 설치 당시 DDS와 비교하세요.": "This DDS changed after installation. Save a separate copy and compare it with the version used during installation.",
    "출력할 DDS와 같은 이름의 다른 파일이 있습니다. 현재 파일을 보관하고 출력 이름과 설치 기록을 확인하세요.": "A different DDS already has the output name. Keep the current file and check the output name and installation record.",
    "설치 뒤 INI가 수정됐습니다. 현재 INI를 따로 복사하고 적용 전 백업과 비교하세요.": "This INI was edited after installation. Save a separate copy and compare it with the pre-installation backup.",
    "백업 파일을 확인할 수 없습니다. 현재 INI를 보관하고 이 설치의 원본 백업을 확인하세요.": "The backup could not be verified. Keep the current INI and check the original backup for this installation.",
    "설치 기록이나 DDS를 확인할 수 없습니다. 현재 모드 폴더를 따로 복사한 뒤 설치 당시 파일과 비교하세요.": "The installation record or DDS could not be verified. Copy your current mod folder and compare it with the files from installation.",
    "기존 설치가 있습니다. 같은 INI를 열고 ‘이 INI 복구…’로 마지막 작업부터 되돌리세요.": "A previous installation is recorded. Open the same INI and choose Restore this INI… to undo the latest change first.",
    "미리보기 뒤 입력 파일이 바뀌었습니다. INI를 다시 열고 부위를 선택한 뒤 ‘변경 미리보기’를 누르세요.": "An input file changed. Reopen the INI, select the parts again and click Preview changes.",
    "같은 이름의 잔결 DDS가 있습니다. 현재 파일을 따로 보관하고 이전 설치의 복구 여부를 확인하세요.": "A detail DDS already uses this name. Save a separate copy and check whether an earlier installation needs restoring.",
    "다른 적용 또는 복구 작업이 이 파일을 사용 중입니다. 그 작업이 끝난 뒤 다시 시도하세요.": "Another install or restore is using this file. Wait for it to finish, then try again.",
    "마스크 DDS를 읽을 수 없습니다. ‘기존 DDS 사용’에서 2D 피부 마스크를 다시 고르거나 ‘직접 편집’으로 만드세요.": "The mask DDS could not be read. Choose a 2D skin mask under Use existing DDS, or create one with Edit a mask.",
    "마스크에 선택된 피부가 없습니다. 편집기에서 피부를 추가하거나 흰색 피부 영역이 있는 DDS를 고르세요.": "The mask is empty. Add skin in the editor or choose a DDS with white areas marking the skin.",
    "현재 INI와 백업을 함께 보관하고 아래 내용을 확인하세요.": "Keep the current INI with its backup and check the details below.",
    "텍스처 경로와 형식을 확인한 뒤 마스크 편집기를 다시 여세요.": "Check the texture path and format, then reopen the mask editor.",
    "아래 내용을 확인하고 해당 설정을 고친 뒤 ‘변경 미리보기’를 다시 누르세요.": "Check the details below, adjust the relevant setting, then click Preview changes again.",
    "마스크 편집": "Edit mask",
    "같은 이름의 다른 DDS가 있습니다. 설치할 DDS 이름을 바꾸세요.": "A different DDS already uses that name. Choose another output name.",
    "폴더 경로 없이 확장자가 .dds인 파일 이름을 입력하세요.": "Enter a filename ending in .dds, without a folder path.",
    "목록을 연 뒤 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.": "The INI changed since you opened it. Select the parts again.",
    "미리보기를 준비하고 있습니다…": "Preparing the preview…",
    "편집을 마친 뒤 미리보기를 열 수 있습니다.": "Finish editing the mask to preview the changes.",
    "미리보기를 만드는 동안 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.": "The INI changed while building the preview. Select the parts again.",
    "아직 저장하지 않았습니다. 부위와 마스크가 맞으면 적용하세요.": "No changes saved yet. Check the parts and mask, then apply.",
    "미리보기": "Preview",
    "{ids} 외 {extra}개": "{ids} and {extra} more",
    "기존 DDS 사용": "Use existing DDS",
    "DDS 생성": "Create DDS",
    "{width} × {height} px   ·   흰색 = 광택   ·   부위 ID {ids}\n캐릭터 INI    {ini}\n{action}    {dds}\n원본 백업    {backup}": "{width} × {height} px   ·   White = shine   ·   Part IDs: {ids}\nCharacter INI    {ini}\n{action}    {dds}\nOriginal backup    {backup}",
    "INI 변경 없음": "No INI changes",
    "원본 마스크가 바뀌었습니다. 미리보기를 다시 확인하세요.": "The source mask changed. Preview it again.",
    "{name}에 이미 같은 마스크가 연결돼 있습니다.": "The same mask is already linked to {name}.",
    "{name}에 적용했습니다. 게임에서 F10으로 다시 불러오세요.": "Applied to {name}. Press F10 in the game to reload.",
    "적용 실패": "Could not apply changes",
    "설치 복구": "Restore installation",
    "{name}을 원래대로 복구할까요?\n\n도구가 만든 DDS는 마지막 연결을 해제할 때 정리됩니다.": "Restore the original {name}?\n\nA DDS created by the toolkit is removed when its last link is restored.",
    "{name}의 연결을 복구했습니다. 원본 INI 백업은 남아 있습니다.": "Restored {name}. The original INI backup was kept.",
    "이 INI의 설치 기록이 없습니다.": "This INI has no installation record.",
    "복구 중단": "Restore stopped",
    "{filename} · 흰색 = 광택": "{filename} · White = shine",
    "{width} × {height} px    ·    휠로 커서 위치 확대·축소    ·    드래그로 이동": "{width} × {height} px    ·    Scroll to zoom at the pointer    ·    Drag to pan",
    "전체 보기": "Fit",
    "닫기": "Close",
    "OilSkin 피부 마스크 편집기": "OilSkin Skin Mask Editor",
    "표시할 디퓨즈 / 아틀라스": "Display diffuse / atlas",
    "판정할 텍스처 (같은 UV)": "Selection texture (same UV)",
    "(표시 텍스처 사용)": "(Use display texture)",
    "찾기…": "Browse…",
    "텍스처 이미지 열기": "Open texture image",
    "텍스처 이미지": "Texture images",
    "모든 파일": "All files",
    "DDS 마스크 저장": "Save DDS mask",
    "아틀라스 칸": "Atlas cells",
    "연결된 색": "Connected color",
    "같은 색 전체": "All similar colors",
    "브러시": "Brush",
    "추가": "Add",
    "지우기": "Erase",
    "채널": "Channel",
    "색 허용차": "Color tolerance",
    "붓 반경 (원본 px)": "Brush radius (source px)",
    "가로 칸(열)": "Columns",
    "세로 칸(행)": "Rows",
    "칸 번호": "Cell IDs",
    "번호 적용": "Apply IDs",
    "예: 1, 3-4": "e.g. 1, 3–4",
    "피부 후보 제안": "Suggest skin",
    "판정 텍스처 보기": "Show selection texture",
    "선택 겹쳐 보기": "Mask overlay",
    "원본 보기": "Original",
    "흑백 마스크": "Grayscale mask",
    "실행 취소": "Undo",
    "다시 실행": "Redo",
    "손 이동": "Pan",
    "선택 도구": "Selection tools",
    "OilSkin 마스크 편집기": "OilSkin Mask Editor",
    "디퓨즈 열기…": "Open diffuse…",
    "휠 확대·축소  ·  Space + 드래그 이동": "Wheel to zoom  ·  Space + drag to pan",
    "이 마스크 사용": "Use this mask",
    "DDS 저장…": "Save DDS…",
    "PNG도 저장": "Also save PNG",
    "표시할 디퓨즈를 고르세요.": "Choose a diffuse texture to display.",
    "텍스처 변경": "Change texture",
    "현재 선택을 지우고 다른 텍스처를 열까요?": "Clear this selection and open another texture?",
    "텍스처 열기 실패": "Could not open texture",
    "{width} × {height} px · 피부를 클릭하거나 ‘아틀라스 칸’으로 영역을 고르세요.": "{width} × {height} px · Click the skin or choose regions with Atlas cells.",
    "선택한 텍스처로 제안하려면 먼저 ‘텍스처 열기’를 누르세요.": "Open the selected texture before generating a suggestion.",
    "현재 선택을 자동 제안으로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다.": "Replace the current selection with the suggestion? You can undo this in one step.",
    "후보 제안 실패": "Could not suggest skin",
    "‘찾기…’에서 바디 디퓨즈를 여세요.": "Click Browse… to open a body diffuse texture.",
    "왼쪽 위부터 1번입니다. 칸을 클릭하거나 칸 번호를 입력하세요.": "Cells are numbered from 1 at the top left. Click cells or enter their IDs.",
    "캔버스에서 드래그해 선택 영역을 더하거나 덜어내세요.": "Drag on the image to paint or erase the selection.",
    "클릭한 색과 비슷한 픽셀을 그림 전체에서 선택합니다.": "Click to select similar colors throughout the image.",
    "클릭한 색과 연결된 영역을 선택합니다.": "Click to select the connected region of similar color.",
    "가로·세로 칸 수를 정수로 입력하세요.": "Enter whole numbers for the column and row counts.",
    "가로는 1~{columns}칸, 세로는 1~{rows}칸을 지정하세요.": "Choose 1–{columns} columns and 1–{rows} rows.",
    "{columns}×{rows} 격자 · {count}개 칸 {verb} · Ctrl+Z로 되돌릴 수 있습니다.": "{columns}×{rows} grid · {verb}: {count} cells · Press Ctrl+Z to undo.",
    "선택한 아틀라스를 먼저 ‘텍스처 열기’로 여세요.": "Open the selected atlas first.",
    "칸 번호 확인": "Check cell IDs",
    "텍스처 선택이 바뀌었습니다. ‘텍스처 열기’를 누르세요.": "The selected texture changed. Open it before editing.",
    "격자 확인": "Check grid",
    "입력 범위": "Invalid value",
    "색 허용차는 0~255, 붓 반경은 1~8192 정수입니다.": "Enter a whole number: 0–255 for color tolerance or 1–8192 for brush radius.",
    "작업 {count}개 · 흑백 마스크에서 흰색 부분에 광택이 적용됩니다.": "Edits: {count} · White areas in the grayscale mask receive the shine.",
    "한 단계 취소 · 남은 작업 {count}개": "Undone · Remaining edits: {count}",
    "다시 실행 · 작업 {count}개": "Redone · Edits: {count}",
    "마스크 선택": "Select mask",
    "피부 영역을 선택하세요.": "Select a skin region first.",
    "저장 실패": "Could not save",
    "저장 완료": "Saved",
    "저장 완료 · {path}": "Saved · {path}",
    "PNG 경로의 확장자는 .png여야 합니다.": "The preview filename must end in .png.",
    "DDS 경로의 확장자는 .dds여야 합니다.": "The mask filename must end in .dds.",
    "이미 있는 파일입니다. 새 이름을 선택하세요.\n{path}": "This file already exists. Choose a new name.\n{path}",
    "현재 선택된 피부 영역이 없습니다.": "No skin region is selected.",
    "색상·재질": "Color and material",
    "디퓨즈 색상": "Diffuse color",
    "피부색 후보를 찾지 못했습니다. 스포이드로 피부를 직접 선택해 주세요.": "No likely skin pixels found. Click the skin to select it manually.",
    "{method} 후보 {percent:.1f}% · 옷·장식·빈 UV를 확인하고 빠진 피부를 보정해 주세요.": "{method} suggestion: {percent:.1f}% · Check clothing, accessories and empty UV space, and fill in any missing skin.",
    "검증된 자동 마스크가 없는 모드입니다. 피부색·아틀라스 편집 또는 기존 DDS를 선택하세요.": "This mod has no verified automatic mask. Edit the atlas or choose an existing DDS.",
    "테스트할 캐릭터 모드 폴더를 고르세요": "Choose the character mod folder",
    "마스크를 만들 캐릭터 모드 폴더를 선택하세요": "Choose the character mod folder to mask",
    "Python 3.12 이상으로 실행하세요. 현재 Python: {version}": "Run with Python 3.12 or newer. Current Python: {version}",
    "Windows용 Python 설치 프로그램의 수정 메뉴에서 Tcl/Tk를 설치한 뒤 다시 여세요.": "Enable Tcl/Tk in your Windows Python installer's Modify menu, then reopen the toolkit.",
    '명령 프롬프트에서 다음 명령을 실행한 뒤 다시 여세요.\n\n"{python}" -m pip install Pillow numpy\n\n{error}': 'Run this command in Command Prompt, then reopen the toolkit.\n\n"{python}" -m pip install Pillow numpy\n\n{error}',
    "캐릭터 모드 폴더 또는 {suffix} 파일을 선택하세요.\n{target}": "Choose a character mod folder or a {suffix} file.\n{target}",
    "마스크 저장 완료\n{output}": "Mask saved\n{output}",
    "구성 요소를 찾을 수 없습니다: {name}\n나히다에서 툴킷 폴더 전체를 다시 받아 두 실행 파일과 Source 폴더를 함께 두세요.": "Missing component: {name}\nDownload the whole toolkit folder from Nahida. Keep both launcher files beside the Source folder.",
    "도구 창을 열 수 없습니다. Tcl/Tk 설치와 Windows 바탕화면 환경을 확인하세요.\n{error}": "Could not open a toolkit window. Check Tcl/Tk and your Windows desktop session.\n{error}",
    "INI·백업 폴더": "INI / backup folder",
    "백업 폴더 열기": "Open backup folder",
    "백업 파일    {path}": "Backup file    {path}",
    "INI·백업 폴더    {path}": "INI / backup folder    {path}",
    "{summary}\n적용 직전 INI 백업    {backup}": "{summary}\nPre-install INI backup    {backup}",
    "{name} 적용 완료 · 백업 {backup}\n게임에서 F10을 누르세요. 되돌리려면 ‘이 INI 복구…’를 누르세요.":
        "Applied to {name} · Backup: {backup}\nPress F10 in game. To undo, choose “Restore this INI…”.",
    "{name}의 마지막 적용을 되돌릴까요?\n적용 직전 백업    {backup}\n\n툴킷이 만든 DDS 중 더 이상 쓰이지 않는 파일도 정리합니다.":
        "Undo the latest change to {name}?\nPre-install backup    {backup}\n\nGenerated DDS files will be removed if no installation still uses them.",
    "최근 적용을 되돌렸습니다. 백업 {backup} · 게임에서 F10을 누르세요.": "Restored the latest change. Backup: {backup} · Press F10 in game.",
    "적용한 뒤 INI나 DDS가 바뀌어서 적용 전 상태 그대로는 되돌릴 수 없습니다.\n\n툴킷이 넣은 줄만 지우고, 직접 고친 내용과 바뀐 DDS는 그대로 둘까요?\n지금 INI는 같은 폴더에 {name}.before-oilskin-undo.bak으로 보관합니다.":
        "The INI or a DDS changed after installation, so the exact pre-install state cannot be restored.\n\nRemove only the lines this toolkit added and keep your own edits and the changed DDS?\nThe current INI is saved beside it as {name}.before-oilskin-undo.bak.",
    "복구하지 않았습니다. INI와 DDS는 그대로입니다.": "Nothing was restored. The INI and DDS are unchanged.",
    "이미 광택이 연결된 INI입니다. 연결된 텍스처의 부위는 같은 마스크로 추가되고, 다른 텍스처 버튼을 누르면 그 텍스처의 마스크를 새로 만듭니다.":
        "This INI already has shine. Parts of a connected texture join with the same mask; click another texture to make a new mask for it.",
    "{name}에는 아직 광택이 없습니다. ‘다음 · 마스크 선택’에서 이 텍스처의 마스크를 새로 만드세요.":
        "{name} has no shine yet. Make a mask for this texture under Next · Choose mask.",
    "다른 텍스처에 광택을 더할 때는 먼저 ‘광택만’으로 적용한 뒤 잔결 노말을 따로 적용하세요.":
        "To add shine to another texture, apply Shine only first, then add skin detail separately.",
    "이미 광택이 연결된 INI입니다. 부위를 더 체크하면 같은 마스크로 추가합니다.":
        "This INI already has shine connected. Check more parts to add them with the same mask.",
    "광택 연결됨": "shine connected",
    "패널에 표시할 이름": "Name in the panel",
    "캐릭터 슬롯 추가": "Add character slot",
    "캐릭터 슬롯을 추가했습니다. OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.":
        "Character slot added. The OilSkin panel shows it as ‘{name}’ · Press F10 in game.",
    "캐릭터 슬롯을 추가했습니다. 원래 INI는 {backup}에 보관했습니다 · OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.":
        "Character slot added. The original INI is kept as {backup} · The OilSkin panel shows it as ‘{name}’ · Press F10 in game.",
    "광택을 줄 텍스처를 고르세요": "Choose the texture to shine",
    "목록에서 직접 고르기": "Choose in the list",
    "위에서 텍스처를 고르면 그 텍스처를 쓰는 부위가 모두 선택됩니다.": "Pick a texture above to select every part drawn with it.",
    "INI를 열면 이 모드의 텍스처가 여기에 표시됩니다.": "Open an INI to see this mod's textures here.",
    "광택과 잔결이 연결된 INI입니다. 부위나 다른 텍스처의 마스크는 ‘광택만’으로 더할 수 있고 잔결은 그대로 남습니다. 잔결을 바꾸려면 ‘이 INI 복구…’로 잔결부터 되돌리세요.":
        "This INI has shine and skin detail connected. Add parts or a mask for another texture with Shine only; the skin detail stays. To change the skin detail, undo it first with Restore this INI….",
    "텍스처를 고르면 그 텍스처를 쓰는 부위를 모두 체크합니다": "Pick a texture to check every part drawn with it",
    "텍스처 연결을 읽지 못했습니다. 아래 목록에서 직접 체크하세요.": "Texture links could not be read. Check parts in the list below.",
    "{name} 외 텍스처 {more}개 · 부위 {count}개": "{name} + {more} more textures · {count} part(s)",
    "{name} · 부위 {count}개": "{name} · {count} part(s)",
    "{name}을(를) 쓰는 부위 {count}개를 체크했습니다. 목록에서 빼거나 더할 수 있습니다.":
        "Checked the {count} parts drawn with {name}. Add or remove parts in the list.",
    "적용할 부위를 다시 선택하세요.": "Choose the parts to apply again.",
    "기존 마스크 불러오기…": "Load an existing mask…",
    "기존 마스크 불러오기": "Load an existing mask",
    "이어서 고칠 마스크 열기": "Open a mask to keep editing",
    "마스크를 불러오려면 먼저 ‘텍스처 열기’를 누르세요.": "Choose Open texture first, then load a mask.",
    "마스크를 불러왔습니다. 이어서 고친 뒤 저장하세요 · {name}": "Mask loaded. Keep editing, then save · {name}",
    "현재 선택을 불러온 마스크로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다.":
        "Replace the current selection with the loaded mask? Undo restores it.",
    "마스크 불러오기 실패": "Could not load the mask",
    "편집기 닫기": "Close the editor",
    "저장하지 않은 마스크가 있습니다. 저장하지 않고 닫을까요?": "The mask has unsaved changes. Close without saving?",
    "이 툴킷에는 Pillow와 numpy가 필요합니다.\n지금 이 Python에 설치할까요? 인터넷 연결이 필요하고 1~2분 걸립니다.\n\n{python}":
        "This toolkit needs Pillow and numpy.\nInstall them into this Python now? This needs an internet connection and takes a minute or two.\n\n{python}",
    "설치를 마쳤습니다. 툴킷을 다시 여세요.": "Installation finished. Open the toolkit again.",
    "툴킷이 넣은 줄만 지웠습니다. 직접 고친 내용은 그대로입니다 · 게임에서 F10을 누르세요.":
        "Removed only the toolkit's lines. Your own edits are kept · Press F10 in game.",
    "툴킷이 넣은 줄을 가려낼 수 없어 INI를 그대로 두었습니다. 같은 폴더의 적용 전 백업(.bak)과 비교해 직접 복구하세요.":
        "The toolkit's lines could not be told apart from later edits, so the INI was left as it is. Compare it with the pre-install backup (.bak) in the same folder.",
    "예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}":
        "An unexpected error occurred. Your files may be unchanged; reopen the INI to check.\n\n{error}",
    "예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}\n\n오류 기록 파일\n{path}\n\n제작자에게 문의할 때 이 파일을 함께 보내 주세요.":
        "An unexpected error occurred. Your files may be unchanged; reopen the INI to check.\n\n{error}\n\nError report file\n{path}\n\nPlease attach this file when you contact the author.",
    # 3.3: several textures, one mask each
    '마스크 {count}개 사용':
        'Use {count} masks',
    '{name}의 피부 영역을 선택하세요.':
        'Select the skin area of {name}.',
    '같은 아틀라스 배치면 마스크 하나로 (모든 텍스처에 같은 마스크)':
        'One mask for all (only if the textures share one atlas layout)',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아니면 체크를 해제하세요.':
        'Checked {count} textures that look like skin. Uncheck any that are not.',
    '광택 있음':
        'has shine',
    '피부 후보':
        'skin candidate',
    '텍스처를 여러 개 고를 수 있습니다. 텍스처마다 마스크를 따로 만듭니다':
        'You can check several textures. Each texture gets its own mask',
    '텍스처 {count}개를 골랐습니다. 텍스처마다 마스크를 만들어 한 번에 적용합니다. 같은 아틀라스 배치면 ‘마스크 하나로’를 체크하세요.':
        '{count} textures checked. Each gets its own mask, and they are applied together. If they share one atlas layout, check ‘One mask for all’.',
    '텍스처 {count}개의 마스크가 준비되었습니다.':
        'Masks for {count} textures are ready.',
    '텍스처 {count}개를 골랐습니다. 편집기에서 텍스처마다 탭을 바꿔 가며 광택을 줄 곳을 고릅니다. 피부 후보가 미리 칠해져 있습니다.':
        '{count} textures checked. In the editor, switch tabs to choose where each texture shines. Skin suggestions are painted in already.',
    '{hint}\n광택이 이미 있는 텍스처는 그 마스크를 그대로 씁니다.':
        '{hint}\nTextures that already shine keep their mask.',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 그림이 같아서 마스크 하나로 처리합니다.':
        'Checked {count} textures that look like skin. They hold the same picture, so they share one mask.',
    '그림이 같은 텍스처 {count}개라 마스크 하나로 처리합니다. 부위 {parts}개를 체크했습니다.':
        '{count} textures hold the same picture, so they share one mask. {parts} parts checked.',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.':
        'Checked {count} textures that look like skin. Their atlas layout is mostly the same, so ‘One mask for all’ is on. Turn it off for a mask each.',
    '체크한 텍스처들의 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.':
        'The checked textures mostly share one atlas layout, so ‘One mask for all’ is on. Turn it off for a mask each.',
    '노말맵이 DDS가 아니라서 잔결을 만들 수 없습니다 ({file}).':
        'The normal map is not a DDS, so skin detail cannot be made from it ({file}).',
    '{name} 적용 완료 · 게임에서 F10으로 확인하세요.\n아직 광택이 없는 피부 텍스처 {texture}을(를) 체크해 두었습니다. ‘다음 · 마스크 선택’으로 이어서 하세요.':
        '{name} applied · Press F10 in game to check it.\nSkin textures without gloss yet are checked: {texture}. Continue with ‘Next · Choose mask’.',
    '부위 {count}개':
        '{count} part(s)',
    # 3.4: span coalescing, BC4 mask optimization & batch upgrade preview table
    '수동 연결 (원본 유지)':
        'Manual hook (kept as is)',
    '수동 수정 감지 (보호)':
        'Edited by hand (protected)',
    '유지 ({count}쌍)':
        'Keep ({count} pair(s))',
    '마스크 {old_m}→{new_m}쌍 · 슬롯 {old_s}→{new_s}':
        'Mask {old_m}→{new_m} · Slot {old_s}→{new_s}',
    '유지 ({w}×{h} {fmt}, {mb})':
        'Keep ({w}×{h} {fmt}, {mb})',
    '{ow}×{oh} {ofmt} ({omb}) → {nw}×{nh} BC4 ({nmb})':
        '{ow}×{oh} {ofmt} ({omb}) → {nw}×{nh} BC4 ({nmb})',
    '최적화 예정 (INI+DDS)':
        'Will optimize (INI+DDS)',
    '최적화 예정 (INI 병합)':
        'Will optimize (INI merge)',
    '최적화 예정 (DDS만)':
        'Will optimize (DDS only)',
    '이미 최적 상태':
        'Already optimized',
    '수동 연결 (FX 가속 적용)':
        'Manual hook (FX-accelerated)',
    '수동 수정됨 (건너뜀)':
        'Edited by hand (skipped)',
    '연결된 OilSkin 모드를 찾지 못했습니다.':
        'No OilSkin-connected mods found.',
    '캐릭터 / 모드 INI':
        'Character / Mod INI',
    'INI 훅 변경 예정':
        'Planned INI hook change',
    '마스크 DDS 변경 예정':
        'Planned mask DDS change',
    '보존 항목':
        'Preserved',
    '상태 판정':
        'Status',
    '슬롯':
        'Slot',
    '잔결':
        'Detail',
    '점검 요약: 전체 {total}개 중 최적화 대상 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}':
        'Summary: {opt} of {total} to optimize · hooks {old_h}→{new_h} · mask VRAM saved {saved}',
    '점검 요약: 전체 {total}개 중 선택 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}':
        'Summary: {opt} of {total} selected · hooks {old_h}→{new_h} · mask VRAM saved {saved}',
    '폴더를 열면 기존 OilSkin 모드의 변경 예정 표가 여기에 표시됩니다.':
        'Open a folder to see the planned optimization table for existing OilSkin mods.',
    '전체 모드 최적화 점검':
        'Batch Mod Optimization Check',
    '점검 폴더':
        'Folder to scan',
    '폴더 바꾸기…':
        'Change folder…',
    '다시 점검':
        'Rescan',
    '전체 선택':
        'Select all',
    '전체 해제':
        'Clear all',
    '선택한 모드 업데이트':
        'Update selected mods',
    '점검할 모드 폴더 선택':
        'Choose Mods folder to scan',
    '선택한 {count}개 모드를 새 양식으로 최적화할까요?\n예상 마스크 VRAM 절감    {saved}\n\n적용 전 기존 INI만 각 모드 폴더 안에 .bak으로 백업합니다.':
        'Optimize the {count} selected mod(s) to the new format?\nEstimated mask VRAM saved    {saved}\n\nOnly each prior INI is backed up as .bak inside its mod folder.',
    '{count}개 모드를 새 양식으로 업데이트했습니다 · 마스크 VRAM {saved} 절감\n게임에서 F10을 누르세요.':
        'Updated {count} mod(s) to the new format · saved {saved} of mask VRAM\nPress F10 in game.',
    '폴더 전체 점검…':
        'Scan Mods folder…',
    '기존 연결 최적화':
        'Optimize existing hook',
    '{name}은(는) 이미 새 양식으로 최적화돼 있습니다.':
        '{name} is already optimized in the new format.',
    '{name}을(를) 새 양식으로 최적화할까요?\nINI 훅    {hooks}\n마스크 DDS    {dds}\n\n적용 전 기존 INI만 모드 폴더 안에 .bak으로 백업합니다.':
        'Optimize {name} to the new format?\nINI hooks    {hooks}\nMask DDS    {dds}\n\nOnly the prior INI is backed up as .bak inside the mod folder.',
    '{name} 최적화 완료 · INI 백업 {backup} · 마스크 {saved} 절감 · 게임에서 F10을 누르세요.':
        '{name} optimized · INI backup {backup} · mask saved {saved} · Press F10 in game.',
}


# Simplified Chinese. Keys are the Korean source labels, as in ENGLISH.
CHINESE = {
    "텍스처를 여러 개 골랐을 때는 잔결 노말만 만들 수 없습니다. 적용 부위로 돌아가 텍스처를 하나만 고르세요.":
        "选择多张贴图时无法只生成细纹法线。请返回应用部位，只选择一张贴图。",
    "1~{last} 사이의 칸 번호를 입력하세요. 예: 1, 3-4": "请输入 1~{last} 之间的格子编号，例如 1, 3-4。",
    "파일이 읽기 전용이라 바꿀 수 없습니다. 파일 속성에서 ‘읽기 전용’을 끈 뒤 다시 시도하세요.":
        "该文件为只读，无法修改。请在文件属性中取消“只读”，然后重试。",
    "INI 또는 복구 파일이 달라졌습니다. INI를 다시 열어 복구 가능 여부를 확인하세요.":
        "INI 或其恢复文件已更改。请重新打开 INI，确认能否恢复。",
    "{backup}에서 {ini}를 복구했습니다. 직전 INI는 {saved}에 보관했습니다. DDS는 그대로입니다.":
        "已从 {backup} 恢复 {ini}。之前的 INI 已保存为 {saved}。DDS 文件保持不变。",
    '원본 노말을 하나로 확인할 수 없습니다.':
        '无法确定唯一的原始法线。',
    '단일 노말 DDS를 지정하는 리소스가 아닙니다 ({resource}).':
        '该资源没有指定单张法线 DDS（{resource}）。',
    '노말 DDS 파일이 없습니다 ({file}).':
        '找不到法线 DDS 文件（{file}）。',
    '선택한 {count}개 부위 모두 원본 노말을 확인할 수 없어 잔결 노말을 만들 수 없습니다.\n사유: {reason}\n\n체크한 부위는 그대로 두었습니다.':
        '所选的 {count} 个部位都无法识别原始法线，无法生成细纹法线。\n原因：{reason}\n\n已勾选的部位保持不变。',
    '효과를 ‘광택만’으로 바꿔서 미리 볼까요?':
        '要把效果改为“仅光泽”并预览吗？',
    '다른 부위를 고르거나 효과를 ‘광택만’으로 바꾸세요.':
        '请选择其他部位，或把效果改为“仅光泽”。',
    '원본 노말을 확인할 수 없어 미리보기를 만들지 않았습니다. 체크한 부위는 그대로입니다.':
        '无法识别原始法线，没有生成预览。已勾选的部位保持不变。',
    '원본 노말을 확인할 수 없어 {count}개 부위를 자동 해제했습니다. ID {ids}':
        '有 {count} 个部位无法识别原始法线，已自动取消勾选。ID {ids}',
    '이미 피부 잔결 토글이 있습니다.':
        '已经存在皮肤细纹开关。',
    '선택한 부위에는 이미 피부광이 연결돼 있습니다.':
        '所选部位已经连接了皮肤光泽。',
    '선택한 부위에서 다른 효과가 같은 자리를 사용합니다.':
        '所选部位上有其他特效占用同一位置。',
    '{file} · [{section}] · {line}행':
        '{file} · [{section}] · 第 {line} 行',
    '잔결 노말만 미리보기':
        '仅预览细纹法线',
    '적용 부위 다시 선택':
        '重新选择应用部位',
    '현재 설치를 되돌리고 다시 시작하려면 ‘이 INI 복구…’를 누르세요.':
        '要撤销当前安装并重新开始，请点“还原此 INI…”。',
    '기존 효과를 유지하려면 잔결 노말만 미리 보세요. 처음부터 다시 하려면 이 INI의 마지막 설치를 복구하세요.':
        '想保留现有效果，请仅预览细纹法线。想从头再来，请还原此 INI 的最近一次安装。',
    '토글이 들어 있는 {file}을 ‘INI 열기…’로 열어 복구 가능 여부를 확인하세요.':
        '请用“打开 INI…”打开含有开关的 {file}，确认能否还原。',
    '자동 복구에 쓸 설치 기록이나 확인된 백업이 없습니다. 처음부터 다시 하려면 직접 보관한 원본 INI를 사용하세요.':
        '没有可用于自动还原的安装记录或已验证的备份。想从头再来，请使用自己保存的原始 INI。',
    '이번 미리보기에서는 파일을 변경하지 않았습니다.':
        '本次预览没有修改任何文件。',
    '{backup}을 사용해 이전 광택 연결을 되돌릴까요?\n\n현재 INI도 별도로 보관하고 DDS는 그대로 둡니다.':
        '要用 {backup} 还原之前的光泽连接吗？\n\n当前 INI 会另外保存，DDS 保持不变。',
    '마스크와 파일 정보 보기':
        '显示遮罩和文件信息',
    '노이즈 강도에 0~100 사이의 정수를 입력하세요.':
        '噪点强度请输入 0~100 之间的整数。',
    '피부의 같은 위치를 비교합니다. 현재 강도로 적용할 수 있습니다.':
        '对比的是皮肤的同一位置。可以按当前强度应用。',
    '파일에 적용하고 있습니다…':
        '正在应用到文件…',
    '원본 노말이 바뀌었습니다. 미리보기를 다시 확인하세요.':
        '原始法线已改变。请重新查看预览。',
    '피부 마스크':
        '皮肤遮罩',
    '{name}에 이미 같은 설정이 적용돼 있습니다.':
        '{name} 已经应用了相同的设置。',
    '노이즈 강도':
        '噪点强度',
    '0 = 원본 · 예시 17–23':
        '0 = 原图 · 参考 17–23',
    '원본 노말':
        '原始法线',
    '잔결 노말':
        '细纹法线',
    '같은 피부 위치 확대 · 노이즈 강도 {value}':
        '同一皮肤位置放大 · 噪点强度 {value}',
    '이 피부 마스크로 만들 효과':
        '用这张皮肤遮罩制作的效果',
    '광택만':
        '仅光泽',
    '광택 + 잔결 노말':
        '光泽 + 细纹法线',
    '잔결 노말만':
        '仅细纹法线',
    '원본 ↔ 잔결 전환 키':
        '原图 ↔ 细纹切换键',
    '마스크 안쪽에만 잔결을 만듭니다.':
        '只在遮罩内部生成细纹。',
    '{width} × {height} px   ·   부위 ID {ids}   ·   {ini}\n잔결 노말    {normals}\n원본 ↔ 잔결    {hotkey}':
        '{width} × {height} px   ·   部位 ID {ids}   ·   {ini}\n细纹法线    {normals}\n原图 ↔ 细纹    {hotkey}',
    '{width} × {height} px   ·   부위 ID {ids}   ·   {ini}\n잔결 노말    {normals}\n원본 ↔ 잔결    {hotkey}\n광택 마스크    {mask}':
        '{width} × {height} px   ·   部位 ID {ids}   ·   {ini}\n细纹法线    {normals}\n原图 ↔ 细纹    {hotkey}\n光泽遮罩    {mask}',
    '{name}에 마지막으로 적용한 작업을 되돌릴까요?\n\n툴킷이 만든 DDS는 사용 중인 연결이 없어지면 정리됩니다.':
        '要撤销对 {name} 的最近一次操作吗？\n\n工具生成的 DDS 在没有连接使用时会被清理。',
    '마스크 미리보기':
        '遮罩预览',
    '적용할 부위':
        '应用部位',
    '{ini}  ·  선택한 부위 {count}개':
        '{ini}  ·  已选 {count} 个部位',
    '마스크 준비 방법':
        '准备遮罩的方式',
    '직접 편집':
        '手动编辑',
    '자동 생성':
        '自动生成',
    '피부 텍스처에서 광택을 줄 곳을 색상, 브러시 또는 아틀라스 칸으로 고릅니다.':
        '在皮肤贴图上用颜色、画笔或图集格选出要加光泽的地方。',
    '지원하는 모드에서는 텍스처나 메시로 마스크를 만듭니다. 결과는 다음 단계에서 확인하세요.':
        '在支持的模组中用贴图或网格生成遮罩。请在下一步确认结果。',
    '검색 결과가 없습니다.':
        '没有搜索结果。',
    '표시할 부위가 없습니다.':
        '没有可显示的部位。',
    'INI를 열면 적용 가능한 부위가 여기에 표시됩니다.':
        '打开 INI 后，可应用的部位会显示在这里。',
    'OilSkin 마스크 툴킷':
        'OilSkin 遮罩工具',
    'OilSkin 마스크 툴킷 · 캐릭터 연결':
        'OilSkin 遮罩工具 · 连接角色',
    '캐릭터 연결':
        '连接角色',
    '1  적용 부위':
        '1  应用部位',
    '2  마스크':
        '2  遮罩',
    '3  적용 전 확인':
        '3  应用前确认',
    '모드 폴더':
        '模组文件夹',
    '폴더 열기…':
        '打开文件夹…',
    '캐릭터 INI':
        '角色 INI',
    'INI 열기…':
        '打开 INI…',
    '어디에 광택을 줄까요?':
        '要给哪里加光泽？',
    '부위 검색':
        '搜索部位',
    '같은 바디 텍스처를 쓰는 부위를 고르세요. 클릭 또는 Ctrl+클릭으로 추가·해제, Shift+클릭으로 범위 선택.':
        '请选择使用同一张身体贴图的部位。单击或 Ctrl+单击可勾选或取消，Shift+单击可选择范围。',
    '선택':
        '选择',
    '파츠 주석':
        '部件注释',
    'INI 섹션':
        'INI 节',
    '개수 / 시작 / 기준':
        '数量 / 起始 / 基准',
    '줄':
        '行',
    '이 INI 복구…':
        '还原此 INI…',
    '다음 · 마스크 선택':
        '下一步 · 选择遮罩',
    '피부 영역을 어떻게 정할까요?':
        '怎样确定皮肤区域？',
    '직접 편집  ·  디퓨즈에서 피부색, 브러시 또는 아틀라스 칸으로 선택':
        '手动编辑  ·  在漫反射贴图上用肤色、画笔或图集格选择',
    '기존 DDS  ·  준비한 흑백 마스크 사용':
        '已有 DDS  ·  使用准备好的黑白遮罩',
    '자동 생성  ·  지원하는 모드의 텍스처와 메시에서 추출':
        '自动生成  ·  从支持的模组的贴图和网格中提取',
    '마스크 편집기 열기…':
        '打开遮罩编辑器…',
    '마스크 다시 편집…':
        '重新编辑遮罩…',
    'DDS 찾기…':
        '查找 DDS…',
    'INI 옆에 저장할 DDS 이름':
        '保存在 INI 旁边的 DDS 名称',
    '이전 · 적용 부위':
        '上一步 · 应用部位',
    '변경 미리보기':
        '预览更改',
    '적용할 마스크와 파일':
        '要应用的遮罩和文件',
    '마스크 크게 보기…':
        '放大查看遮罩…',
    '이전 · 마스크':
        '上一步 · 遮罩',
    'DDS + INI 적용':
        '应用 DDS + INI',
    'INI 변경 내용':
        'INI 更改内容',
    '편집한 마스크가 준비되었습니다.':
        '编辑好的遮罩已准备就绪。',
    '흰색 부분에 광택이 적용됩니다.':
        '白色部分会加上光泽。',
    '대상 부위와 UV가 같은 DDS를 고르세요. 빨강(R) 채널을 읽습니다.':
        '请选择与目标部位 UV 相同的 DDS。读取红色（R）通道。',
    '자동 판별이 되지 않으면 직접 편집하거나 기존 DDS를 선택하세요.':
        '如果无法自动识别，请手动编辑或选择已有 DDS。',
    '캐릭터 모드 폴더 열기':
        '打开角色模组文件夹',
    '캐릭터 INI 열기':
        '打开角色 INI',
    '비활성 INI입니다. 모드 폴더에서 사용할 INI를 선택하세요.':
        '这是已停用的 INI。请在模组文件夹中选择要使用的 INI。',
    '이 폴더에는 활성 INI가 없습니다. 캐릭터 모드 폴더를 선택하세요.':
        '此文件夹中没有启用的 INI。请选择角色模组文件夹。',
    '목록을 읽는 동안 INI가 변경됐습니다. 다시 여세요.':
        '读取列表时 INI 被修改了。请重新打开。',
    '방향키로 이동하고 Space로 체크하세요. Ctrl+Shift+클릭은 기존 선택에 범위를 더합니다.':
        '用方向键移动，按空格勾选。Ctrl+Shift+单击可在已有选择上追加一段范围。',
    '연결 가능한 고정 draw가 없습니다. 다른 캐릭터 INI를 선택하세요.':
        '没有可连接的固定 draw。请选择其他角色 INI。',
    '캐릭터 INI를 선택하세요.':
        '请选择角色 INI。',
    '캐릭터 모드 폴더 또는 INI를 열어 시작하세요.':
        '请打开角色模组文件夹或 INI 开始。',
    '주석 없음':
        '无注释',
    '표시 {shown}/{total}   ·   선택 {selected}개':
        '显示 {shown}/{total}   ·   已选 {selected} 个',
    '기존 피부 마스크 열기':
        '打开已有皮肤遮罩',
    'DDS 마스크':
        'DDS 遮罩',
    '파일을 읽거나 저장할 수 없습니다. 파일을 사용 중인 편집기를 닫고 폴더 권한을 확인하세요.':
        '无法读取或保存文件。请关闭正在使用该文件的编辑器，并检查文件夹权限。',
    '파일을 찾지 못했습니다. INI와 DDS가 있는 폴더를 확인한 뒤 다시 여세요.':
        '找不到文件。请确认 INI 和 DDS 所在的文件夹后重新打开。',
    '가로와 세로가 모두 4의 배수인 DDS를 선택한 뒤 다시 미리 보세요.':
        '请选择宽和高都是 4 的倍数的 DDS，然后重新预览。',
    '이 단축키를 이미 쓰고 있습니다. ‘2 마스크’의 ‘원본 ↔ 잔결 전환 키’에 다른 키를 입력하세요.':
        '这个快捷键已被使用。请在“2 遮罩”的“原图 ↔ 细纹切换键”中输入其他按键。',
    '설치 뒤 DDS 내용이 달라졌습니다. 현재 DDS를 따로 복사하고 설치 당시 DDS와 비교하세요.':
        '安装后 DDS 的内容发生了变化。请另外复制当前 DDS，并与安装时的 DDS 比较。',
    '출력할 DDS와 같은 이름의 다른 파일이 있습니다. 현재 파일을 보관하고 출력 이름과 설치 기록을 확인하세요.':
        '已有与输出 DDS 同名的其他文件。请保留当前文件，并检查输出名称和安装记录。',
    '설치 뒤 INI가 수정됐습니다. 현재 INI를 따로 복사하고 적용 전 백업과 비교하세요.':
        '安装后 INI 被修改过。请另外复制当前 INI，并与应用前的备份比较。',
    '백업 파일을 확인할 수 없습니다. 현재 INI를 보관하고 이 설치의 원본 백업을 확인하세요.':
        '无法确认备份文件。请保留当前 INI，并检查这次安装的原始备份。',
    '설치 기록이나 DDS를 확인할 수 없습니다. 현재 모드 폴더를 따로 복사한 뒤 설치 당시 파일과 비교하세요.':
        '无法确认安装记录或 DDS。请另外复制当前模组文件夹，再与安装时的文件比较。',
    '기존 설치가 있습니다. 같은 INI를 열고 ‘이 INI 복구…’로 마지막 작업부터 되돌리세요.':
        '已有安装。请打开同一个 INI，用“还原此 INI…”从最近一次操作开始撤销。',
    '미리보기 뒤 입력 파일이 바뀌었습니다. INI를 다시 열고 부위를 선택한 뒤 ‘변경 미리보기’를 누르세요.':
        '预览后输入文件发生了变化。请重新打开 INI，选择部位后再点“预览更改”。',
    '같은 이름의 잔결 DDS가 있습니다. 현재 파일을 따로 보관하고 이전 설치의 복구 여부를 확인하세요.':
        '已有同名的细纹 DDS。请另外保留当前文件，并确认之前的安装是否已还原。',
    '다른 적용 또는 복구 작업이 이 파일을 사용 중입니다. 그 작업이 끝난 뒤 다시 시도하세요.':
        '其他应用或还原操作正在使用此文件。请等它完成后再试。',
    '마스크 DDS를 읽을 수 없습니다. ‘기존 DDS 사용’에서 2D 피부 마스크를 다시 고르거나 ‘직접 편집’으로 만드세요.':
        '无法读取遮罩 DDS。请在“使用已有 DDS”中重新选择 2D 皮肤遮罩，或用“手动编辑”制作。',
    '마스크에 선택된 피부가 없습니다. 편집기에서 피부를 추가하거나 흰색 피부 영역이 있는 DDS를 고르세요.':
        '遮罩中没有选中的皮肤。请在编辑器中添加皮肤，或选择带有白色皮肤区域的 DDS。',
    '현재 INI와 백업을 함께 보관하고 아래 내용을 확인하세요.':
        '请同时保留当前 INI 和备份，并查看下面的内容。',
    '텍스처 경로와 형식을 확인한 뒤 마스크 편집기를 다시 여세요.':
        '请确认贴图路径和格式后重新打开遮罩编辑器。',
    '아래 내용을 확인하고 해당 설정을 고친 뒤 ‘변경 미리보기’를 다시 누르세요.':
        '请查看下面的内容，修正相应设置后再点“预览更改”。',
    '마스크 편집':
        '编辑遮罩',
    '같은 이름의 다른 DDS가 있습니다. 설치할 DDS 이름을 바꾸세요.':
        '已有同名的其他 DDS。请更改要安装的 DDS 名称。',
    '폴더 경로 없이 확장자가 .dds인 파일 이름을 입력하세요.':
        '请输入不含文件夹路径、扩展名为 .dds 的文件名。',
    '목록을 연 뒤 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.':
        '打开列表后 INI 被修改了。请重新选择应用部位。',
    '미리보기를 준비하고 있습니다…':
        '正在准备预览…',
    '편집을 마친 뒤 미리보기를 열 수 있습니다.':
        '完成编辑后才能打开预览。',
    '미리보기를 만드는 동안 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.':
        '生成预览时 INI 被修改了。请重新选择应用部位。',
    '아직 저장하지 않았습니다. 부위와 마스크가 맞으면 적용하세요.':
        '尚未保存。部位和遮罩无误后请点应用。',
    '미리보기':
        '预览',
    '{ids} 외 {extra}개':
        '{ids} 等另外 {extra} 个',
    '기존 DDS 사용':
        '使用已有 DDS',
    'DDS 생성':
        '生成 DDS',
    '{width} × {height} px   ·   흰색 = 광택   ·   부위 ID {ids}\n캐릭터 INI    {ini}\n{action}    {dds}\n원본 백업    {backup}':
        '{width} × {height} px   ·   白色 = 光泽   ·   部位 ID {ids}\n角色 INI    {ini}\n{action}    {dds}\n原始备份    {backup}',
    'INI 변경 없음':
        'INI 无更改',
    '원본 마스크가 바뀌었습니다. 미리보기를 다시 확인하세요.':
        '原始遮罩已改变。请重新查看预览。',
    '{name}에 이미 같은 마스크가 연결돼 있습니다.':
        '{name} 已经连接了相同的遮罩。',
    '{name}에 적용했습니다. 게임에서 F10으로 다시 불러오세요.':
        '已应用到 {name}。请在游戏中按 F10 重新加载。',
    '적용 실패':
        '应用失败',
    '설치 복구':
        '还原安装',
    '{name}을 원래대로 복구할까요?\n\n도구가 만든 DDS는 마지막 연결을 해제할 때 정리됩니다.':
        '要把 {name} 还原为原样吗？\n\n工具生成的 DDS 会在解除最后一个连接时清理。',
    '{name}의 연결을 복구했습니다. 원본 INI 백업은 남아 있습니다.':
        '已还原 {name} 的连接。原始 INI 备份仍保留。',
    '이 INI의 설치 기록이 없습니다.':
        '此 INI 没有安装记录。',
    '복구 중단':
        '还原中止',
    '{filename} · 흰색 = 광택':
        '{filename} · 白色 = 光泽',
    '{width} × {height} px    ·    휠로 커서 위치 확대·축소    ·    드래그로 이동':
        '{width} × {height} px    ·    滚轮以光标为中心缩放    ·    拖动平移',
    '전체 보기':
        '查看全图',
    '닫기':
        '关闭',
    'OilSkin 피부 마스크 편집기':
        'OilSkin 皮肤遮罩编辑器',
    '표시할 디퓨즈 / 아틀라스':
        '显示用漫反射 / 图集',
    '판정할 텍스처 (같은 UV)':
        '判定用贴图（相同 UV）',
    '(표시 텍스처 사용)':
        '（使用显示贴图）',
    '찾기…':
        '查找…',
    '텍스처 이미지 열기':
        '打开贴图图像',
    '텍스처 이미지':
        '贴图图像',
    '모든 파일':
        '所有文件',
    'DDS 마스크 저장':
        '保存 DDS 遮罩',
    '아틀라스 칸':
        '图集格',
    '연결된 색':
        '相连颜色',
    '같은 색 전체':
        '全部相同颜色',
    '브러시':
        '画笔',
    '추가':
        '添加',
    '지우기':
        '擦除',
    '채널':
        '通道',
    '색 허용차':
        '颜色容差',
    '붓 반경 (원본 px)':
        '画笔半径（原图 px）',
    '가로 칸(열)':
        '横向格数（列）',
    '세로 칸(행)':
        '纵向格数（行）',
    '칸 번호':
        '格编号',
    '번호 적용':
        '应用编号',
    '예: 1, 3-4':
        '例：1, 3-4',
    '피부 후보 제안':
        '建议皮肤候选',
    '판정 텍스처 보기':
        '查看判定贴图',
    '선택 겹쳐 보기':
        '叠加显示选区',
    '원본 보기':
        '查看原图',
    '흑백 마스크':
        '黑白遮罩',
    '실행 취소':
        '撤销',
    '다시 실행':
        '重做',
    '손 이동':
        '手形平移',
    '선택 도구':
        '选择工具',
    'OilSkin 마스크 편집기':
        'OilSkin 遮罩编辑器',
    '디퓨즈 열기…':
        '打开漫反射…',
    '휠 확대·축소  ·  Space + 드래그 이동':
        '滚轮缩放  ·  空格 + 拖动平移',
    '이 마스크 사용':
        '使用此遮罩',
    'DDS 저장…':
        '保存 DDS…',
    'PNG도 저장':
        '同时保存 PNG',
    '표시할 디퓨즈를 고르세요.':
        '请选择要显示的漫反射贴图。',
    '텍스처 변경':
        '更换贴图',
    '현재 선택을 지우고 다른 텍스처를 열까요?':
        '要清除当前选区并打开其他贴图吗？',
    '텍스처 열기 실패':
        '打开贴图失败',
    '{width} × {height} px · 피부를 클릭하거나 ‘아틀라스 칸’으로 영역을 고르세요.':
        '{width} × {height} px · 请单击皮肤，或用“图集格”选择区域。',
    '선택한 텍스처로 제안하려면 먼저 ‘텍스처 열기’를 누르세요.':
        '要用所选贴图生成建议，请先点“打开贴图”。',
    '현재 선택을 자동 제안으로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다.':
        '要用自动建议替换当前选区吗？可以用撤销恢复。',
    '후보 제안 실패':
        '生成候选失败',
    '‘찾기…’에서 바디 디퓨즈를 여세요.':
        '请在“查找…”中打开身体漫反射贴图。',
    '왼쪽 위부터 1번입니다. 칸을 클릭하거나 칸 번호를 입력하세요.':
        '左上角为 1 号。请单击格子或输入格编号。',
    '캔버스에서 드래그해 선택 영역을 더하거나 덜어내세요.':
        '在画布上拖动以添加或减去选区。',
    '클릭한 색과 비슷한 픽셀을 그림 전체에서 선택합니다.':
        '在整张图中选择与单击颜色相近的像素。',
    '클릭한 색과 연결된 영역을 선택합니다.':
        '选择与单击颜色相连的区域。',
    '가로·세로 칸 수를 정수로 입력하세요.':
        '横向和纵向格数请输入整数。',
    '가로는 1~{columns}칸, 세로는 1~{rows}칸을 지정하세요.':
        '横向请指定 1~{columns} 格，纵向请指定 1~{rows} 格。',
    '{columns}×{rows} 격자 · {count}개 칸 {verb} · Ctrl+Z로 되돌릴 수 있습니다.':
        '{columns}×{rows} 网格 · {count} 个格已{verb} · 可按 Ctrl+Z 撤销。',
    '선택한 아틀라스를 먼저 ‘텍스처 열기’로 여세요.':
        '请先用“打开贴图”打开所选图集。',
    '칸 번호 확인':
        '确认格编号',
    '텍스처 선택이 바뀌었습니다. ‘텍스처 열기’를 누르세요.':
        '贴图选择已改变。请点“打开贴图”。',
    '격자 확인':
        '确认网格',
    '입력 범위':
        '输入范围',
    '색 허용차는 0~255, 붓 반경은 1~8192 정수입니다.':
        '颜色容差为 0~255，画笔半径为 1~8192 的整数。',
    '작업 {count}개 · 흑백 마스크에서 흰색 부분에 광택이 적용됩니다.':
        '{count} 步操作 · 黑白遮罩中白色部分会加上光泽。',
    '한 단계 취소 · 남은 작업 {count}개':
        '已撤销一步 · 剩余 {count} 步操作',
    '다시 실행 · 작업 {count}개':
        '已重做 · {count} 步操作',
    '마스크 선택':
        '选择遮罩',
    '피부 영역을 선택하세요.':
        '请选择皮肤区域。',
    '저장 실패':
        '保存失败',
    '저장 완료':
        '保存完成',
    '저장 완료 · {path}':
        '保存完成 · {path}',
    'PNG 경로의 확장자는 .png여야 합니다.':
        'PNG 路径的扩展名必须是 .png。',
    'DDS 경로의 확장자는 .dds여야 합니다.':
        'DDS 路径的扩展名必须是 .dds。',
    '이미 있는 파일입니다. 새 이름을 선택하세요.\n{path}':
        '文件已存在。请选择新名称。\n{path}',
    '현재 선택된 피부 영역이 없습니다.':
        '当前没有选中的皮肤区域。',
    '색상·재질':
        '颜色·材质',
    '디퓨즈 색상':
        '漫反射颜色',
    '피부색 후보를 찾지 못했습니다. 스포이드로 피부를 직접 선택해 주세요.':
        '没有找到肤色候选。请用吸管直接选择皮肤。',
    '{method} 후보 {percent:.1f}% · 옷·장식·빈 UV를 확인하고 빠진 피부를 보정해 주세요.':
        '{method}候选 {percent:.1f}% · 请检查衣服、饰品和空白 UV，并补上遗漏的皮肤。',
    '검증된 자동 마스크가 없는 모드입니다. 피부색·아틀라스 편집 또는 기존 DDS를 선택하세요.':
        '此模组没有经过验证的自动遮罩。请用肤色或图集格编辑，或选择已有 DDS。',
    '테스트할 캐릭터 모드 폴더를 고르세요':
        '请选择要测试的角色模组文件夹',
    '마스크를 만들 캐릭터 모드 폴더를 선택하세요':
        '请选择要制作遮罩的角色模组文件夹',
    'Python 3.12 이상으로 실행하세요. 현재 Python: {version}':
        '请使用 Python 3.12 或更高版本运行。当前 Python：{version}',
    'Windows용 Python 설치 프로그램의 수정 메뉴에서 Tcl/Tk를 설치한 뒤 다시 여세요.':
        '请在 Windows 版 Python 安装程序的“修改”中安装 Tcl/Tk，然后重新打开。',
    '명령 프롬프트에서 다음 명령을 실행한 뒤 다시 여세요.\n\n"{python}" -m pip install Pillow numpy\n\n{error}':
        '请在命令提示符中运行以下命令，然后重新打开。\n\n"{python}" -m pip install Pillow numpy\n\n{error}',
    '캐릭터 모드 폴더 또는 {suffix} 파일을 선택하세요.\n{target}':
        '请选择角色模组文件夹或 {suffix} 文件。\n{target}',
    '마스크 저장 완료\n{output}':
        '遮罩保存完成\n{output}',
    '구성 요소를 찾을 수 없습니다: {name}\n나히다에서 툴킷 폴더 전체를 다시 받아 두 실행 파일과 Source 폴더를 함께 두세요.':
        '找不到组件：{name}\n请从 Nahida 重新下载整个工具包文件夹，并把两个启动文件和 Source 文件夹放在一起。',
    '도구 창을 열 수 없습니다. Tcl/Tk 설치와 Windows 바탕화면 환경을 확인하세요.\n{error}':
        '无法打开工具窗口。请检查 Tcl/Tk 的安装和 Windows 桌面环境。\n{error}',
    'INI·백업 폴더':
        'INI·备份文件夹',
    '백업 폴더 열기':
        '打开备份文件夹',
    '백업 파일    {path}':
        '备份文件    {path}',
    'INI·백업 폴더    {path}':
        'INI·备份文件夹    {path}',
    '{summary}\n적용 직전 INI 백업    {backup}':
        '{summary}\n应用前的 INI 备份    {backup}',
    '{name} 적용 완료 · 백업 {backup}\n게임에서 F10을 누르세요. 되돌리려면 ‘이 INI 복구…’를 누르세요.':
        '{name} 应用完成 · 备份 {backup}\n请在游戏中按 F10。要撤销，请点“还原此 INI…”。',
    '{name}의 마지막 적용을 되돌릴까요?\n적용 직전 백업    {backup}\n\n툴킷이 만든 DDS 중 더 이상 쓰이지 않는 파일도 정리합니다.':
        '要撤销对 {name} 的最近一次应用吗？\n应用前的备份    {backup}\n\n工具生成的 DDS 中不再使用的文件也会被清理。',
    '최근 적용을 되돌렸습니다. 백업 {backup} · 게임에서 F10을 누르세요.':
        '已撤销最近一次应用。备份 {backup} · 请在游戏中按 F10。',
    '적용한 뒤 INI나 DDS가 바뀌어서 적용 전 상태 그대로는 되돌릴 수 없습니다.\n\n툴킷이 넣은 줄만 지우고, 직접 고친 내용과 바뀐 DDS는 그대로 둘까요?\n지금 INI는 같은 폴더에 {name}.before-oilskin-undo.bak으로 보관합니다.':
        '应用之后 INI 或 DDS 发生了变化，无法原样还原到应用前的状态。\n\n要只删除工具添加的行，并保留你自己的修改和已改变的 DDS 吗？\n当前 INI 会以 {name}.before-oilskin-undo.bak 保存在同一文件夹。',
    '복구하지 않았습니다. INI와 DDS는 그대로입니다.':
        '没有还原。INI 和 DDS 保持不变。',
    '이미 광택이 연결된 INI입니다. 연결된 텍스처의 부위는 같은 마스크로 추가되고, 다른 텍스처 버튼을 누르면 그 텍스처의 마스크를 새로 만듭니다.':
        '此 INI 已连接光泽。已连接贴图的部位会用同一遮罩添加；点其他贴图按钮会为该贴图新建遮罩。',
    '{name}에는 아직 광택이 없습니다. ‘다음 · 마스크 선택’에서 이 텍스처의 마스크를 새로 만드세요.':
        '{name} 还没有光泽。请在“下一步 · 选择遮罩”中为这张贴图新建遮罩。',
    '다른 텍스처에 광택을 더할 때는 먼저 ‘광택만’으로 적용한 뒤 잔결 노말을 따로 적용하세요.':
        '要给另一张贴图加光泽，请先用“仅光泽”应用，再单独添加细纹法线。',
    '이미 광택이 연결된 INI입니다. 부위를 더 체크하면 같은 마스크로 추가합니다.':
        '此 INI 已经连接了光泽。再勾选其他部位，会用同一张遮罩追加。',
    '광택 연결됨':
        '已连接光泽',
    '패널에 표시할 이름':
        '面板中显示的名称',
    '캐릭터 슬롯 추가':
        '添加角色栏位',
    '캐릭터 슬롯을 추가했습니다. OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.':
        '已添加角色栏位。OilSkin 面板中将显示为“{name}” · 请在游戏中按 F10。',
    '캐릭터 슬롯을 추가했습니다. 원래 INI는 {backup}에 보관했습니다 · OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.':
        '已添加角色栏位。原 INI 已保存为 {backup} · OilSkin 面板中将显示为“{name}” · 请在游戏中按 F10。',
    '광택을 줄 텍스처를 고르세요':
        '请选择要加光泽的贴图',
    '목록에서 직접 고르기':
        '在列表中手动选择',
    '위에서 텍스처를 고르면 그 텍스처를 쓰는 부위가 모두 선택됩니다.':
        '在上方选择贴图，即可选中所有使用它的部位。',
    'INI를 열면 이 모드의 텍스처가 여기에 표시됩니다.':
        '打开 INI 后，这里会显示该模组的贴图。',
    '광택과 잔결이 연결된 INI입니다. 부위나 다른 텍스처의 마스크는 ‘광택만’으로 더할 수 있고 잔결은 그대로 남습니다. 잔결을 바꾸려면 ‘이 INI 복구…’로 잔결부터 되돌리세요.':
        '此 INI 已连接光泽和细纹。可以用“仅光泽”添加部位或为其他贴图新建遮罩，细纹保持不变。要更改细纹，请先用“还原此 INI…”撤销细纹。',
    '텍스처를 고르면 그 텍스처를 쓰는 부위를 모두 체크합니다':
        '选择一张贴图，即可勾选所有使用它的部位',
    '텍스처 연결을 읽지 못했습니다. 아래 목록에서 직접 체크하세요.':
        '无法读取贴图关联。请在下面的列表中手动勾选。',
    '{name} 외 텍스처 {more}개 · 부위 {count}개':
        '{name} 等另外 {more} 张贴图 · {count} 个部位',
    '{name} · 부위 {count}개':
        '{name} · {count} 个部位',
    '{name}을(를) 쓰는 부위 {count}개를 체크했습니다. 목록에서 빼거나 더할 수 있습니다.':
        '已勾选使用 {name} 的 {count} 个部位。可以在列表中增减。',
    '적용할 부위를 다시 선택하세요.':
        '请重新选择应用部位。',
    '기존 마스크 불러오기…':
        '载入已有遮罩…',
    '기존 마스크 불러오기':
        '载入已有遮罩',
    '이어서 고칠 마스크 열기':
        '打开要继续修改的遮罩',
    '마스크를 불러오려면 먼저 ‘텍스처 열기’를 누르세요.':
        '要载入遮罩，请先点“打开贴图”。',
    '마스크를 불러왔습니다. 이어서 고친 뒤 저장하세요 · {name}':
        '遮罩已载入。继续修改后请保存 · {name}',
    '현재 선택을 불러온 마스크로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다.':
        '要用载入的遮罩替换当前选区吗？可以用撤销恢复。',
    '마스크 불러오기 실패':
        '载入遮罩失败',
    '편집기 닫기':
        '关闭编辑器',
    '저장하지 않은 마스크가 있습니다. 저장하지 않고 닫을까요?':
        '遮罩尚未保存。要不保存就关闭吗？',
    '이 툴킷에는 Pillow와 numpy가 필요합니다.\n지금 이 Python에 설치할까요? 인터넷 연결이 필요하고 1~2분 걸립니다.\n\n{python}':
        '此工具需要 Pillow 和 numpy。\n现在安装到这个 Python 吗？需要联网，大约 1~2 分钟。\n\n{python}',
    '설치를 마쳤습니다. 툴킷을 다시 여세요.':
        '安装完成。请重新打开工具。',
    '툴킷이 넣은 줄만 지웠습니다. 직접 고친 내용은 그대로입니다 · 게임에서 F10을 누르세요.':
        '只删除了工具添加的行。你自己的修改保持不变 · 请在游戏中按 F10。',
    '툴킷이 넣은 줄을 가려낼 수 없어 INI를 그대로 두었습니다. 같은 폴더의 적용 전 백업(.bak)과 비교해 직접 복구하세요.':
        '无法把工具添加的行与之后的修改区分开，INI 保持原样。请与同一文件夹中应用前的备份（.bak）比较后手动还原。',
    '예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}':
        '发生了意外错误。文件可能没有被修改，请重新打开 INI 确认。\n\n{error}',
    '예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}\n\n오류 기록 파일\n{path}\n\n제작자에게 문의할 때 이 파일을 함께 보내 주세요.':
        '发生了意外错误。文件可能没有被修改，请重新打开 INI 确认。\n\n{error}\n\n错误记录文件\n{path}\n\n联系作者时请附上此文件。',
    # 3.3: several textures, one mask each
    '마스크 {count}개 사용':
        '使用 {count} 个遮罩',
    '{name}의 피부 영역을 선택하세요.':
        '请选择 {name} 的皮肤区域。',
    '같은 아틀라스 배치면 마스크 하나로 (모든 텍스처에 같은 마스크)':
        '全部共用一个遮罩（仅当贴图的图集布局相同时）',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아니면 체크를 해제하세요.':
        '已预先勾选 {count} 张看起来是皮肤的贴图。如果不是，请取消勾选。',
    '광택 있음':
        '已有光泽',
    '피부 후보':
        '皮肤候选',
    '텍스처를 여러 개 고를 수 있습니다. 텍스처마다 마스크를 따로 만듭니다':
        '可以勾选多张贴图。每张贴图各自制作遮罩',
    '텍스처 {count}개를 골랐습니다. 텍스처마다 마스크를 만들어 한 번에 적용합니다. 같은 아틀라스 배치면 ‘마스크 하나로’를 체크하세요.':
        '已勾选 {count} 张贴图。每张贴图各自制作遮罩，并一次性应用。如果图集布局相同，请勾选“全部共用一个遮罩”。',
    '텍스처 {count}개의 마스크가 준비되었습니다.':
        '{count} 张贴图的遮罩已准备好。',
    '텍스처 {count}개를 골랐습니다. 편집기에서 텍스처마다 탭을 바꿔 가며 광택을 줄 곳을 고릅니다. 피부 후보가 미리 칠해져 있습니다.':
        '已勾选 {count} 张贴图。在编辑器中切换标签，为每张贴图选择光泽区域。皮肤候选已预先涂好。',
    '{hint}\n광택이 이미 있는 텍스처는 그 마스크를 그대로 씁니다.':
        '{hint}\n已有光泽的贴图继续使用原来的遮罩。',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 그림이 같아서 마스크 하나로 처리합니다.':
        '已预先勾选 {count} 张看起来是皮肤的贴图。它们的图案相同，因此共用一个遮罩。',
    '그림이 같은 텍스처 {count}개라 마스크 하나로 처리합니다. 부위 {parts}개를 체크했습니다.':
        '{count} 张贴图图案相同，共用一个遮罩。已勾选 {parts} 个部位。',
    '피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.':
        '已预先勾选 {count} 张看起来是皮肤的贴图。它们的图集布局基本相同，已开启“全部共用一个遮罩”。如需分别制作，请关闭。',
    '체크한 텍스처들의 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.':
        '勾选的贴图图集布局基本相同，已开启“全部共用一个遮罩”。如需分别制作，请关闭。',
    '노말맵이 DDS가 아니라서 잔결을 만들 수 없습니다 ({file}).':
        '法线贴图不是 DDS，无法制作细纹法线（{file}）。',
    '{name} 적용 완료 · 게임에서 F10으로 확인하세요.\n아직 광택이 없는 피부 텍스처 {texture}을(를) 체크해 두었습니다. ‘다음 · 마스크 선택’으로 이어서 하세요.':
        '{name} 已应用 · 请在游戏中按 F10 确认。\n尚无光泽的皮肤贴图已勾选：{texture}。请点击“下一步 · 选择遮罩”继续。',
    '부위 {count}개':
        '{count} 个部位',
    # 3.4: span coalescing, BC4 mask optimization & batch upgrade preview table
    '수동 연결 (원본 유지)':
        '手动连接（保持原样）',
    '수동 수정 감지 (보호)':
        '检测到手动修改（已保护）',
    '유지 ({count}쌍)':
        '保持（{count} 组）',
    '마스크 {old_m}→{new_m}쌍 · 슬롯 {old_s}→{new_s}':
        '遮罩 {old_m}→{new_m} 组 · 槽位 {old_s}→{new_s}',
    '유지 ({w}×{h} {fmt}, {mb})':
        '保持（{w}×{h} {fmt}, {mb}）',
    '{ow}×{oh} {ofmt} ({omb}) → {nw}×{nh} BC4 ({nmb})':
        '{ow}×{oh} {ofmt} ({omb}) → {nw}×{nh} BC4 ({nmb})',
    '최적화 예정 (INI+DDS)':
        '将优化（INI+DDS）',
    '최적화 예정 (INI 병합)':
        '将优化（合并 INI）',
    '최적화 예정 (DDS만)':
        '将优化（仅 DDS）',
    '이미 최적 상태':
        '已是最佳状态',
    '수동 연결 (FX 가속 적용)':
        '手动连接（自动享 FX 加速）',
    '수동 수정됨 (건너뜀)':
        '已手动修改（跳过）',
    '연결된 OilSkin 모드를 찾지 못했습니다.':
        '未找到已连接 OilSkin 的模组。',
    '캐릭터 / 모드 INI':
        '角色 / 模组 INI',
    'INI 훅 변경 예정':
        '预计 INI 钩子变更',
    '마스크 DDS 변경 예정':
        '预计遮罩 DDS 变更',
    '보존 항목':
        '保留项',
    '상태 판정':
        '状态判定',
    '슬롯':
        '槽位',
    '잔결':
        '细纹',
    '점검 요약: 전체 {total}개 중 최적화 대상 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}':
        '检查摘要：共 {total} 个，可优化 {opt} 个 · 钩子 {old_h}→{new_h} 组 · 节省遮罩显存 {saved}',
    '점검 요약: 전체 {total}개 중 선택 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}':
        '检查摘要：共 {total} 个，已选 {opt} 个 · 钩子 {old_h}→{new_h} 组 · 节省遮罩显存 {saved}',
    '폴더를 열면 기존 OilSkin 모드의 변경 예정 표가 여기에 표시됩니다.':
        '打开文件夹后，此处会显示现有 OilSkin 模组的预计变更表。',
    '전체 모드 최적화 점검':
        '全部模组优化检查',
    '점검 폴더':
        '检查文件夹',
    '폴더 바꾸기…':
        '更换文件夹…',
    '다시 점검':
        '重新检查',
    '전체 선택':
        '全选',
    '전체 해제':
        '全部取消',
    '선택한 모드 업데이트':
        '更新所选模组',
    '점검할 모드 폴더 선택':
        '选择要检查的模组文件夹',
    '선택한 {count}개 모드를 새 양식으로 최적화할까요?\n예상 마스크 VRAM 절감    {saved}\n\n적용 전 기존 INI만 각 모드 폴더 안에 .bak으로 백업합니다.':
        '要将所选的 {count} 个模组优化为新格式吗？\n预计节省遮罩显存    {saved}\n\n应用前仅在各模组文件夹内将原 INI 备份为 .bak。',
    '{count}개 모드를 새 양식으로 업데이트했습니다 · 마스크 VRAM {saved} 절감\n게임에서 F10을 누르세요.':
        '已将 {count} 个模组更新为新格式 · 节省遮罩显存 {saved}\n请在游戏中按 F10。',
    '폴더 전체 점검…':
        '检查整个文件夹…',
    '기존 연결 최적화':
        '优化现有连接',
    '{name}은(는) 이미 새 양식으로 최적화돼 있습니다.':
        '{name} 已经优化为新格式。',
    '{name}을(를) 새 양식으로 최적화할까요?\nINI 훅    {hooks}\n마스크 DDS    {dds}\n\n적용 전 기존 INI만 모드 폴더 안에 .bak으로 백업합니다.':
        '要将 {name} 优化为新格式吗？\nINI 钩子    {hooks}\n遮罩 DDS    {dds}\n\n应用前仅在模组文件夹内将原 INI 备份为 .bak。',
    '{name} 최적화 완료 · INI 백업 {backup} · 마스크 {saved} 절감 · 게임에서 F10을 누르세요.':
        '{name} 优化完成 · INI 备份 {backup} · 遮罩节省 {saved} · 请在游戏中按 F10。',
}
