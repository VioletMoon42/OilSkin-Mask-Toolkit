# OilSkin Mask Toolkit 3.3

젠레스 존 제로(ZZMI) 캐릭터 모드에 **OilSkin 광택**을 연결하는 도구입니다. 흑백 마스크로 광택이 생길 곳을 정하고(흰색 = 광택, 검정 = 그대로), 캐릭터 INI에 자동으로 연결합니다. 피부 잔결 노말도 만들 수 있습니다.

A Python tool that links the **OilSkin gloss** effect to ZZZ (ZZMI) character mods with a black-and-white mask. · 用黑白遮罩为绝区零（ZZMI）角色模组连接 OilSkin 光泽的 Python 工具。

- **빠른 가이드 (Quick guide / 快速指南):** https://oilskin-guide.pages.dev/
- **다운로드 (Download / 下载):** 이 저장소의 [Releases](../../releases) 또는 [나히다](https://nahida.live/akasha/mod/BtppHhnITvxtDywlIfrN8)
- 자세한 설명: [한국어](README_KO.md) · [English](README_EN.md) · [简体中文](README_ZH-CN.md)

## 설치 방법

1. **Python 준비** — Windows용 Python 3.12 이상을 [python.org/downloads](https://www.python.org/downloads/)에서 설치합니다. 설치 화면에서 **Add python.exe to PATH**를 켜고 **tcl/tk**는 끄지 마세요. 자세한 안내: [RQMT.md](RQMT.md)
2. **툴킷 받기** — [Releases](../../releases)에서 `OilSkin_Mask_Toolkit_3.3.0.zip`을 받아 원하는 곳에 압축을 풉니다. (초록색 **Code → Download ZIP**으로 받아도 툴킷은 똑같이 실행됩니다.)
3. **실행** — 압축을 푼 폴더의 `Apply_OilSkin_Mod.py`를 더블클릭합니다. 처음 열 때 Pillow·numpy가 없으면 설치할지 묻습니다. 직접 설치하려면 그 폴더에서:
   ```
   python -m pip install -r requirements.txt
   ```
4. **게임 쪽 준비** — 게임에서 광택을 보려면 공용 FX(`KatMatcapFX_v12 + ZZZOilSkin 3.2`)가 `ZZMI/Mods`에 있어야 합니다. 공용 FX는 이 저장소에 들어 있지 않으니 [나히다 배포 페이지](https://nahida.live/akasha/mod/BtppHhnITvxtDywlIfrN8)에서 받으세요.

사용 순서(INI 열기 → 텍스처 고르기 → 마스크 만들기 → 적용)는 [빠른 가이드](https://oilskin-guide.pages.dev/)와 [README_KO.md](README_KO.md)를 보세요.

## 폴더 구성

| 위치 | 내용 |
|---|---|
| `Apply_OilSkin_Mod.py`, `Make_OilSkin_Mask.py` | 실행 파일 (사용자용) |
| `Source/` | 툴킷 코드 |
| `Docs/` | 자세한 사용법, 피부 잔결 노말 안내, 가이드 그림(한·영·중) |
| `Examples/` | 주연 비키니 v1용 예제 마스크 미리보기 |
| `tests/` | 자동 검사 (`python -m unittest discover tests`, 창 없이 돌리려면 `python tests/run_hidden.py`) |
| `guide_artwork/` | 가이드 그림·빠른 가이드 사이트를 만드는 제작자용 스크립트 |

- 예제 DDS(`Examples/ZhuYuan_Bikini_v1/OilSkin_Body_Mask.dds`)는 다른 제작자의 모드를 바탕으로 해서 이 저장소와 Releases ZIP에는 넣지 않았습니다. 문서 속 예제 DDS 링크는 나히다 배포본에서만 열립니다.
- `guide_artwork/` 스크립트는 입력·출력 위치를 옵션으로 받습니다. 예: `python -B render_guides.py --fx-docs <KatMatcapFX_v12/Docs>` (결과는 `guide_artwork/output/`), `python build_site.py --toolkit <툴킷 폴더> --output <폴더>`. `guide_artwork/practice/`의 연습용 모드는 `make_practice.py`가 직접 그려 만든 것입니다.

## 라이선스

- 이 저장소의 **툴킷 코드와 직접 만든 문서·가이드 그림**은 [MIT 라이선스](LICENSE)입니다. 단, 가이드 그림에 보이는 게임 화면과 공용 FX 패널(`Docs/Guide/*/01_FX.png` 등)은 아래 외부 자료의 조건을 따릅니다.
- **외부 자료는 각 원래 조건을 따릅니다.** 이 저장소에 포함되지 않았거나 링크만 걸어 둔 것들입니다.
  - 공용 FX `KatMatcapFX_v12 + ZZZOilSkin` (3.2 포함): KatDev님의 KatMatcapFX를 개조한 것으로, 이 저장소에 포함되지 않으며 MIT 라이선스 대상이 아닙니다.
  - 젠레스 존 제로의 게임 자산과 캐릭터, 다른 제작자의 모드(예제 DDS 포함)는 각 권리자에게 있습니다.
  - Python, Pillow, numpy는 각자의 라이선스를 따르며, 이 저장소에는 포함되지 않습니다(설치 시 내려받음).
  - 문서에 링크한 외부 글(예: 아카라이브 Paint.NET 예시)은 원 작성자의 조건을 따릅니다.

This toolkit's own code is MIT-licensed. Third-party materials (the shared FX based on KatDev's KatMatcapFX, game assets, other creators' mods, Python packages, linked articles) keep their original terms and are not covered by this license.
