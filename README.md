<p align="center">
  <img src="Docs/readme/banner.png" alt="OilSkin Mask Toolkit — gloss masks for ZZZ (ZZMI) character mods" width="100%">
</p>

<p align="center">
  <a href="../../releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/VioletMoon42/OilSkin-Mask-Toolkit?color=1f6b52&label=release"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-1f6b52?logo=python&logoColor=white">
  <img alt="Windows" src="https://img.shields.io/badge/platform-Windows-1f6b52">
  <img alt="ZZMI" src="https://img.shields.io/badge/ZZMI-Zenless%20Zone%20Zero-173b34">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-173b34"></a>
</p>

<p align="center">
  <b><a href="https://oilskin-guide.pages.dev/">빠른 가이드 · Quick guide · 快速指南</a></b>
  &nbsp;·&nbsp;
  <b><a href="../../releases/latest">다운로드 · Download · 下载</a></b>
  &nbsp;·&nbsp;
  <a href="README_KO.md">한국어</a> · <a href="README_EN.md">English</a> · <a href="README_ZH-CN.md">简体中文</a>
</p>

젠레스 존 제로(ZZMI) 캐릭터 모드에 **OilSkin 광택**을 연결하는 도구입니다. 흑백 마스크로 광택이 생길 곳을 정하고(흰색 = 광택, 검정 = 그대로), 캐릭터 INI에 자동으로 연결합니다. 피부 잔결 노말도 만들 수 있습니다.

> A Python tool that links the **OilSkin gloss** effect to ZZZ (ZZMI) character mods with a black-and-white mask — white shines, black stays as it is. · 用黑白遮罩为绝区零（ZZMI）角色模组连接 OilSkin 光泽的 Python 工具。

<p align="center">
  <img src="Docs/readme/workflow_KO.png" alt="1 피부 텍스처 고르기 → 2 마스크 칠하기 → 3 INI 변경 확인 후 적용" width="100%">
</p>

## 할 수 있는 것

| 기능 | 설명 |
|---|---|
| 🎯 **피부 후보 자동 제안** | INI를 열면 Body·Torso·Legs처럼 피부로 보이는 텍스처를 미리 골라 체크해 둡니다. |
| 🖌️ **마스크 편집기** | 연결된 색 · 같은 색 전체 · 브러시 · 아틀라스 칸으로 칠하고 지웁니다. 실행 취소·확대·손 이동 지원. |
| 🧩 **텍스처 여러 개를 한 번에** | 상체·하체처럼 나뉜 피부도 텍스처마다 마스크를 만들어 한 번에 적용합니다. |
| ⚡ **가벼운 BC4 마스크 & 일괄 최적화** | 연속 부위 호출을 묶고 마스크를 선형 `BC4_UNORM`으로 줄여 VRAM을 최대 85~97% 아끼며, 기존 연결 모드도 미리보기 표로 한 번에 업데이트합니다. |
| 🔍 **적용 전 INI 변경 미리보기** | 무엇이 바뀌는지 diff로 보여 주고, 원본은 자동 백업. **이 INI 복구…** 한 번에 되돌립니다. |
| ✨ **피부 잔결 노말** | 마스크 안쪽 피부에만 미세한 결을 넣고, 게임에서 원본과 키로 번갈아 볼 수 있습니다. |
| 👤 **캐릭터마다 다른 광택** | OilSkin 패널에서 캐릭터 모드별로 광택 스타일·세기를 따로 기억합니다. |
| 🌐 **한국어 · English · 简体中文** | 툴킷 화면, 문서, 그림 가이드 모두 세 언어로 제공합니다. |

## 설치 방법

1. **Python 준비** — Windows용 Python 3.12 이상을 [python.org/downloads](https://www.python.org/downloads/)에서 설치합니다. 설치 화면에서 **Add python.exe to PATH**를 켜고 **tcl/tk**는 끄지 마세요. 자세한 안내: [RQMT.md](RQMT.md)
2. **툴킷 받기** — [Releases](../../releases/latest)에서 `OilSkin_Mask_Toolkit_3.4.x.zip`을 받아 원하는 곳에 압축을 풉니다. (초록색 **Code → Download ZIP**으로 받아도 툴킷은 똑같이 실행됩니다.)
3. **실행** — 압축을 푼 폴더의 `Apply_OilSkin_Mod.py`를 더블클릭합니다. 툴킷은 이 파일로 엽니다(`Make_OilSkin_Mask.py`는 마스크 편집기만 따로 여는 보조용이라 처음에는 열 필요가 없습니다). 처음 열 때 Pillow·numpy가 없으면 설치할지 묻습니다. 직접 설치하려면 그 폴더에서:
   ```
   python -m pip install -r requirements.txt
   ```
4. **게임 쪽 준비** — 게임에서 광택을 보려면 공용 FX(`KatMatcapFX_v12 + ZZZOilSkin 3.2`)가 `ZZMI/Mods`에 있어야 합니다. 공용 FX는 이 저장소에 들어 있지 않으니 [나히다 배포 페이지](https://nahida.live/akasha/mod/BtppHhnITvxtDywlIfrN8)에서 받으세요.

사용 순서(INI 열기 → 텍스처 고르기 → 마스크 만들기 → 적용)는 [빠른 가이드](https://oilskin-guide.pages.dev/)와 [README_KO.md](README_KO.md)를 보세요. 그림 가이드는 [Docs/Guide](Docs/Guide)에 15장씩 있습니다.

<details>
<summary><b>English · install in brief</b></summary>

1. Install Python 3.12+ for Windows with **Add python.exe to PATH** on and **tcl/tk** kept ([RQMT.md](RQMT.md)).
2. Download the ZIP from [Releases](../../releases/latest) and extract it.
3. Double-click `Apply_OilSkin_Mod.py` — this is the toolkit (`Make_OilSkin_Mask.py` only opens the mask editor on its own). It offers to install Pillow and numpy if they are missing.
4. To see the gloss in game, put the shared FX `KatMatcapFX_v12 + ZZZOilSkin 3.2` from the [Nahida page](https://nahida.live/akasha/mod/BtppHhnITvxtDywlIfrN8) in `ZZMI/Mods`.

Full walkthrough: [README_EN.md](README_EN.md) · [Quick guide](https://oilskin-guide.pages.dev/)
</details>

## 폴더 구성

| 위치 | 내용 |
|---|---|
| `Apply_OilSkin_Mod.py` | **툴킷 실행 파일** — 이걸 더블클릭해서 엽니다 |
| `Make_OilSkin_Mask.py` | 마스크 편집기만 따로 여는 보조 실행 파일 |
| `Source/` | 툴킷 코드 |
| `Docs/` | 자세한 사용법, 피부 잔결 노말 안내, 가이드 그림(한·영·중) |
| `Examples/` | 주연 비키니 v1용 예제 마스크 미리보기 |
| `tests/` | 자동 검사 (`python -m unittest discover tests`, 창 없이 돌리려면 `python tests/run_hidden.py`) |
| `guide_artwork/` | 가이드 그림·빠른 가이드 사이트·README 그림을 만드는 제작자용 스크립트 |

- 예제 DDS(`Examples/ZhuYuan_Bikini_v1/OilSkin_Body_Mask.dds`)는 다른 제작자의 모드를 바탕으로 해서 이 저장소와 Releases ZIP에는 넣지 않았습니다. 문서 속 예제 DDS 링크는 나히다 배포본에서만 열립니다.
- `guide_artwork/` 스크립트는 입력·출력 위치를 옵션으로 받습니다. 예: `python -B render_guides.py --fx-docs <KatMatcapFX_v12/Docs>` (결과는 `guide_artwork/output/`), `python build_site.py --toolkit <툴킷 폴더> --output <폴더>`. README 그림은 `python -B guide_artwork/readme_art.py`로 다시 그립니다. `guide_artwork/practice/`의 연습용 모드는 `make_practice.py`가 직접 그려 만든 것입니다.

변경 내역은 [CHANGELOG.md](CHANGELOG.md)에 있습니다.

## 라이선스

- 이 저장소의 **툴킷 코드와 직접 만든 문서·가이드 그림**은 [MIT 라이선스](LICENSE)입니다. 단, 가이드 그림에 보이는 게임 화면과 공용 FX 패널(`Docs/Guide/*/01_FX.png` 등)은 아래 외부 자료의 조건을 따릅니다.
- **외부 자료는 각 원래 조건을 따릅니다.** 이 저장소에 포함되지 않았거나 링크만 걸어 둔 것들입니다.
  - 공용 FX `KatMatcapFX_v12 + ZZZOilSkin` (3.2 포함): KatDev님의 KatMatcapFX를 개조한 것으로, 이 저장소에 포함되지 않으며 MIT 라이선스 대상이 아닙니다.
  - 젠레스 존 제로의 게임 자산과 캐릭터, 다른 제작자의 모드(예제 DDS 포함)는 각 권리자에게 있습니다.
  - Python, Pillow, numpy는 각자의 라이선스를 따르며, 이 저장소에는 포함되지 않습니다(설치 시 내려받음).
  - 문서에 링크한 외부 글(예: 아카라이브 Paint.NET 예시)은 원 작성자의 조건을 따릅니다.

This toolkit's own code is MIT-licensed. Third-party materials (the shared FX based on KatDev's KatMatcapFX, game assets, other creators' mods, Python packages, linked articles) keep their original terms and are not covered by this license.
