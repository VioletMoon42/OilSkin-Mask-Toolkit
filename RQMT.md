# 실행에 필요한 것 · Requirements · 运行环境

OilSkin 마스크 툴킷 3.3 · Windows 10 / 11

| | 한국어 | English | 中文 |
|---|---|---|---|
| Python | 3.12 이상 (Tcl/Tk 포함) | 3.12 or newer, with Tcl/Tk | 3.12 或更高版本，含 Tcl/Tk |
| Pillow | 10.1 이상 | 10.1 or newer | 10.1 或更高版本 |
| numpy | 1.26 이상 | 1.26 or newer | 1.26 或更高版本 |
| 게임 쪽 · In game · 游戏内 | XXMI(ZZMI)와 `KatMatcapFX_v12 + ZZZOilSkin 3.2` | XXMI (ZZMI) and `KatMatcapFX_v12 + ZZZOilSkin 3.2` | XXMI（ZZMI）和 `KatMatcapFX_v12 + ZZZOilSkin 3.2` |

## 한국어 · Python이 없는 PC에서 시작하기

1. **Python을 설치합니다.** <https://www.python.org/downloads/> 에서 Windows용 Python을 받아 설치하세요. 3.12 이상이면 됩니다.
   - 설치 화면에 **PATH에 추가**하는 선택이 나오면 켜세요.
   - **tcl/tk** 항목이 보이면 끄지 마세요. 툴킷 창이 이것으로 그려집니다.
2. **툴킷을 엽니다.** `Apply_OilSkin_Mod.py`를 더블클릭하세요. 어떤 프로그램으로 열지 물으면 Python을 고르세요. **툴킷은 `Apply_OilSkin_Mod.py`로 엽니다.** `Make_OilSkin_Mask.py`는 마스크 편집기만 따로 여는 보조용이라 처음에는 열 필요가 없습니다.
3. **Pillow와 numpy를 설치합니다.** 없으면 툴킷이 설치할지 묻습니다. **예**를 누르면 검은 창에서 설치가 진행되고, 끝나면 툴킷이 열립니다. 인터넷 연결이 필요합니다.
   - 직접 설치하려면 이 폴더에서 명령 프롬프트를 열고 `python -m pip install -r requirements.txt`를 실행하세요.
4. **확인합니다.** 툴킷 창 제목에 버전(예: v3.3.2)이 보이면 준비가 끝났습니다.

막히면: `python`을 찾을 수 없다고 나오면 PC를 다시 시작하거나 Python을 다시 설치하면서 PATH 선택을 켜세요. 창이 열리지 않고 Tcl/Tk 안내가 나오면 Python 설치 프로그램의 수정 메뉴에서 tcl/tk를 추가하세요.

## English · Starting on a PC without Python

1. **Install Python.** Get Python for Windows from <https://www.python.org/downloads/>. Version 3.12 or newer works.
   - If the installer offers to **add Python to PATH**, turn it on.
   - If you see a **tcl/tk** option, leave it on. The toolkit windows need it.
2. **Open the toolkit.** Double-click `Apply_OilSkin_Mod.py`. If Windows asks which program to use, choose Python. **The toolkit opens from `Apply_OilSkin_Mod.py`.** `Make_OilSkin_Mask.py` only opens the mask editor on its own, so you don't need it to start.
3. **Install Pillow and numpy.** When they are missing, the toolkit offers to install them. Choose **Yes**; a console window shows the progress and the toolkit opens when it finishes. This needs an internet connection.
   - To install them yourself, open a terminal in this folder and run `python -m pip install -r requirements.txt`.
4. **Check.** The toolkit window title shows the version, for example v3.3.2.

If you get stuck: when `python` is not found, restart the PC or reinstall Python with the PATH option on. If the toolkit reports that Tcl/Tk is missing, add tcl/tk from the Python installer's Modify screen.

## 中文 · 在没有 Python 的电脑上开始

1. **安装 Python。** 从 <https://www.python.org/downloads/> 下载并安装 Windows 版 Python，3.12 或更高版本即可。
   - 安装界面如果有**添加到 PATH** 的选项，请勾选。
   - 如果看到 **tcl/tk** 选项，请保持勾选。工具窗口需要它。
2. **打开工具。** 双击 `Apply_OilSkin_Mod.py`。如果 Windows 询问用什么程序打开，请选择 Python。**工具用 `Apply_OilSkin_Mod.py` 打开。**`Make_OilSkin_Mask.py` 只单独打开遮罩编辑器，开始时不需要打开它。
3. **安装 Pillow 和 numpy。** 缺少时工具会询问是否安装。选择**是**，黑色窗口会显示进度，完成后工具自动打开。需要联网。
   - 想手动安装，请在此文件夹打开终端，运行 `python -m pip install -r requirements.txt`。
4. **确认。** 工具窗口标题会显示版本，例如 v3.3.2。

遇到问题时：提示找不到 `python`，请重启电脑，或重新安装 Python 并勾选 PATH 选项。提示缺少 Tcl/Tk，请在 Python 安装程序的“修改”界面添加 tcl/tk。
