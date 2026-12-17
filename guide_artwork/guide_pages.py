"""Illustrated instructions in Korean, English and Simplified Chinese."""
from render_guides import Page, T, capture, fx_character, fx_panel, hand_examples, marked_screen


def draw_pages(lang):
    start(lang)
    fx(lang)
    ini(lang)
    hand(lang)
    parts(lang)
    modes(lang)
    tools(lang)
    views(lang)
    apply(lang)
    normal(lang)
    normal_toggle(lang)
    character_slot(lang)
    update(lang)
    multi_texture(lang)
    optimize_mods(lang)


def start(lang):
    p=Page(lang,0,T("처음이라면: Python 설치부터","New here? Start with Python","第一次使用：从安装 Python 开始"),
           T("Python이 없는 PC에서 툴킷을 열기까지의 순서입니다. 이미 툴킷이 열린다면 4쪽으로 가세요.",
             "From a PC without Python to an open toolkit. If the toolkit already opens, go to page 4.",
             "从没有 Python 的电脑到打开工具的步骤。工具已经能打开的话，请直接看第 4 页。"))
    p.step(1,T("Python 설치","Install Python","安装 Python"),
           T("python.org/downloads에서 Windows용 Python을 받아 설치하세요. 3.12 이상이면 됩니다. 설치 화면에 PATH에 추가하는 선택이 나오면 켜고, tcl/tk 항목이 보이면 끄지 마세요.",
             "Get Python for Windows from python.org/downloads. Version 3.12 or newer works. If the installer offers to add Python to PATH, turn it on. If you see a tcl/tk option, leave it on.",
             "从 python.org/downloads 下载并安装 Windows 版 Python，3.12 或更高版本即可。安装界面如果有“添加到 PATH”的选项请勾选；看到 tcl/tk 选项时请保持勾选。"))
    p.step(2,T("툴킷 폴더 그대로 두기","Keep the toolkit folder together","保持工具文件夹完整"),
           T("받은 툴킷은 폴더째 두세요. 실행 파일 두 개와 Source 폴더가 같은 곳에 있어야 합니다.",
             "Keep the toolkit as one folder. The two launchers and the Source folder must stay side by side.",
             "下载的工具请整个文件夹一起保存。两个启动文件和 Source 文件夹必须放在同一位置。"))
    p.code([("OilSkin_Mask_Toolkit_3.4",False),("    Apply_OilSkin_Mod.py",True),("    Make_OilSkin_Mask.py",False),
            ("    Source",False),("    requirements.txt",False),("    RQMT.md",False)])
    p.step(3,T("Apply_OilSkin_Mod.py 열기","Open Apply_OilSkin_Mod.py","打开 Apply_OilSkin_Mod.py"),
           T("더블클릭하세요. 어떤 프로그램으로 열지 물으면 Python을 고르세요. 툴킷은 이 파일로 엽니다. Make_OilSkin_Mask.py는 마스크 편집기만 따로 여는 보조용이라 처음에는 열 필요가 없습니다.",
             "Double-click it. If Windows asks which program to use, choose Python. This file opens the toolkit. Make_OilSkin_Mask.py only opens the mask editor on its own, so you don't need it to start.",
             "双击它。如果 Windows 询问用什么程序打开，请选择 Python。工具用这个文件打开。Make_OilSkin_Mask.py 只单独打开遮罩编辑器，开始时不需要打开它。"))
    p.step(4,T("Pillow와 numpy 설치","Install Pillow and numpy","安装 Pillow 和 numpy"),
           T("처음 열 때 설치할지 묻는 창이 뜨면 ‘예’를 누르세요. 검은 창에서 설치가 끝나면 툴킷이 열립니다. 인터넷 연결이 필요합니다. 직접 설치하려면 툴킷 폴더에서 아래 명령을 실행하세요.",
             "On first start the toolkit offers to install them. Choose Yes. A console window shows the progress and the toolkit opens when it finishes. This needs an internet connection. To install them yourself, run this in the toolkit folder.",
             "第一次打开时会询问是否安装，请选择“是”。黑色窗口显示进度，完成后工具自动打开。需要联网。想手动安装时，请在工具文件夹中运行下面的命令。"))
    p.code([("python -m pip install -r requirements.txt",True)])
    p.photo(capture("parts_start",lang),T("이 창이 뜨면 준비가 끝났습니다. 연습용 Practice.ini를 연 모습입니다.",
             "When this window opens, you are ready. It shows the practice file, Practice.ini.",
             "出现这个窗口就准备好了。图中打开的是练习用的 Practice.ini。"),maxh=520)
    p.step(5,T("게임 쪽 준비","Set up the game side","准备游戏一侧"),
           T("광택을 보려면 XXMI(ZZMI)와 공용 FX가 필요합니다. 1쪽을 따라 KatMatcapFX_v12 + ZZZOilSkin 3.2 폴더를 설치하세요.",
             "To see the shine you need XXMI (ZZMI) and the shared FX. Follow page 1 to install the KatMatcapFX_v12 + ZZZOilSkin 3.2 folder.",
             "要看到光泽，需要 XXMI（ZZMI）和公共 FX。请按第 1 页安装 KatMatcapFX_v12 + ZZZOilSkin 3.2 文件夹。"))
    p.note(T("막히면: python을 찾을 수 없다고 나오면 PC를 다시 시작하거나, Python을 다시 설치하면서 PATH 선택을 켜세요. 툴킷에서 오류 창이 뜨면 거기 적힌 error.log 파일을 제작자에게 보내 주세요.",
             "Stuck? If python is not found, restart the PC or reinstall Python with the PATH option on. If the toolkit shows an error dialog, send the error.log file it names to the author.",
             "遇到问题时：提示找不到 python，请重启电脑，或重新安装 Python 并勾选 PATH 选项。工具弹出错误窗口时，请把其中写明的 error.log 文件发给作者。"))
    p.finish("00_Start")


def fx(lang):
    p=Page(lang,1,T("게임에서 광택 켜기","Try a highlight in game","在游戏中试用高光"),
           T("이미 OilSkin을 쓰는 캐릭터라면 공용 FX만 설치하세요.",
             "For a character that already supports OilSkin, install the shared FX only.",
             "如果角色模组已支持 OilSkin，只需安装公共 FX。"))
    p.step(1,T("FX 폴더 넣기","Install the FX","安装 FX"),
           T("FX ZIP을 풀고 KatMatcapFX_v12 + ZZZOilSkin 3.2 폴더를 ZZMI/Mods에 넣습니다. 이전 FX 폴더는 Mods 밖으로 옮기거나 이름 앞에 DISABLED를 붙여 꺼 주세요.",
             "Extract the FX ZIP. Put KatMatcapFX_v12 + ZZZOilSkin 3.2 in ZZMI/Mods. Move your old FX folder outside Mods or add DISABLED to the front of its name.",
             "解压 FX 压缩包，将 KatMatcapFX_v12 + ZZZOilSkin 3.2 文件夹放进 ZZMI/Mods。旧版 FX 文件夹请移出 Mods，或在名称前加上 DISABLED。"))
    p.photo(fx_panel(lang),
            T("XXMI가 그린 한국어 패널을 캡처했습니다. 슬롯 2에는 Silk Sweep과 강도 55%가 저장돼 있습니다.",
              "Captured from XXMI’s English panel. Slot 2 holds Silk Sweep at 55%.",
              "此图截取自 XXMI 渲染的英文面板。第 2 栏保存了 Silk Sweep，强度为 55%。"),maxh=900,zoom=False)
    p.step(2,T("흑백 → Silk Sweep → 55%","Set Silk Sweep to 55%","将 Silk Sweep 设为 55%"),
           T("F10을 누르고 Ctrl + Alt + O로 패널을 엽니다. 영어로 열렸다면 오른쪽 위 ‘한국어’를 누르세요. 두 번째 흑백 탭에서 Silk Sweep을 고르고 광택 강도를 55%로 맞춥니다.",
             "Press F10, then Ctrl + Alt + O. If the panel opens in Korean, click English at the top right. Open the second tab, Monochrome. Choose Silk Sweep and set Strength to 55%.",
             "按 F10，再按 Ctrl + Alt + O。若面板显示韩语，点右上角 English。打开第二个标签 Monochrome（黑白），选 Silk Sweep，将 Strength（强度）调到 55%。"))
    p.step(3,T("슬롯 2에 저장하고 불러오기","Save and recall Slot 2","保存到第 2 栏并读取"),
           T("퀵슬롯 오른쪽 위 칸에서 ‘2번에 저장’을 누르세요. 다른 광택을 골랐다가 같은 칸의 ‘슬롯 2’ 카드를 누르면 Silk Sweep과 55%가 함께 돌아옵니다.",
             "In the upper-right quick slot, click Save to 2. Try another style, then click the Slot 2 card above that button to restore Silk Sweep and 55%.",
             "在快捷栏区右上格点 Save to 2（保存到第 2 栏）。换一种高光，再点该按钮上方的 Slot 2 卡片，即可调回 Silk Sweep 和 55% 强度。"))
    p.finish("01_FX")


def ini(lang):
    p=Page(lang,2,T("INI에서 피부 부위 연결하기","Connect a skin draw in the INI","用 INI 给皮肤添加高光"),
           T("직접 편집하는 분을 위한 예시입니다. 먼저 캐릭터 INI를 복사해 두세요.",
             "For manual setup, start with a backup of the character INI. A draw is the line that renders one part.",
             "手动设置前先备份角色 INI。drawindexed 是绘制某个部位的那一行。"))
    draw="drawindexed = 1266, 1110, 0"
    clear=r"run = CommandList\KatFXMatcap\Clear"
    p.label(T("피부만 그리는 줄이라면","When the draw contains only skin","只绘制皮肤的部位"))
    p.code([(r"run = CommandList\KatFXMatcap\OilSkin",True),(draw,False),(clear,True)])
    p.note(T("가운데는 예제의 Hands 줄입니다. 내 모드의 원래 줄과 숫자를 유지하고 재질 설정 뒤에 초록색 두 줄을 넣으세요.",
             "The middle line draws the hand in our example. Keep your own draw and numbers. After the material setup, insert the two green lines around it.",
             "中间是示例中绘制手部的一行。保留自己模组原有的 drawindexed 和数字，在材质设置之后，把绿色两行加在它的前后。"))
    p.label(T("피부와 의상을 함께 그린다면","When skin and clothing share a draw","皮肤和衣物一起绘制的部位"))
    p.code([("[ResourceOilSkinBodyMask]",True),("filename = OilSkin_Body_Mask.dds",True)])
    p.note(T("흑백 마스크 DDS를 캐릭터 INI 옆에 놓고 위 선언은 INI 끝에 한 번 넣으세요. 그 부위에는 아래처럼 씁니다.",
             "Put your mask beside the character INI. Add this declaration once at the end of the INI and use the masked draw below.",
             "将遮罩 DDS 放在角色 INI 旁边。把上面两行加到 INI 末尾一次，再将该部位写成下面这样。"))
    p.code([("ps-t126 = ResourceOilSkinBodyMask",True),(r"run = CommandList\KatFXMatcap\OilSkinMasked",True),(draw,False),(clear,True)])
    p.note(T("이미 연결한 곳에는 덧붙이지 마세요. 원래 draw는 한 번만 남기고 같은 if/else 분기에 두세요. 저장하고 F10을 누릅니다.",
             "Skip draws already connected to OilSkin. Keep the draw once, inside its original if/else branch. Save and press F10.",
             "已接入 OilSkin 的部位无需再次添加。绘制行保留一次，仍放在原来的 if/else 分支中。保存后按 F10。"))
    p.finish("02_INI")


def hand(lang):
    p=Page(lang,3,T("손으로 피부 마스크 만들기","Trace a skin mask by hand","手动选出皮肤并制作遮罩"),
           T("연습용 손 그림에서 소매는 남겨 두고 피부만 고릅니다. 세 그림 모두 같은 위치입니다.",
             "Trace the skin on this practice hand, leaving the cuff outside. All three pictures show the same spot.",
             "沿着练习图中的手部选取皮肤，避开袖口。三张图展示的是同一位置。"))
    _,_,pen,over,mask,_=hand_examples()
    p.band([pen,over,mask],[T("피부 둘레","Outline","圈出皮肤"),T("선택 영역","Selection","检查选区"),T("저장한 DDS의 R","Saved red channel","保存后的红通道")],tall=325)
    p.step(1,T("피부만 선택","Select skin","选中皮肤"),
           T("DDS를 여는 그림 편집기에서 몸의 디퓨즈를 여세요. 올가미로 피부만 따고 손가락 사이는 비워 둡니다.",
             "Open the body diffuse in an editor that supports DDS. Trace the skin with a lasso and leave the gaps between fingers outside.",
             "用支持 DDS 的图像编辑器打开身体颜色贴图。用套索勾选皮肤，避开指缝。"))
    p.step(2,T("검정 바탕에 흰 피부","Fill white on black","黑底上填白"),
           T("원본과 같은 크기의 검정 레이어를 만들고 선택한 피부만 흰색으로 채우세요. 게임은 빨강 채널을 읽습니다.",
             "Add a black layer at the original size. Fill the selection white. The game reads the red channel; keep the mask opaque.",
             "新建与原图尺寸相同的黑色图层，把选区填白。游戏读取红通道，遮罩保持不透明。"))
    p.step(3,T("DDS로 저장","Save as DDS","保存为 DDS"),
           T("원본 크기와 방향을 유지하세요. 마스크는 BC7 sRGB로 저장하고 회색 적용량에 sRGB 변환을 한 번만 사용합니다. 툴킷에서 기존 DDS 사용을 고르세요.",
             "Keep the original size and orientation. Save the mask as BC7 sRGB, encoding gray coverage to sRGB once. In the toolkit, choose Use existing DDS.",
             "保持原尺寸和方向，将遮罩保存为 BC7 sRGB。灰度覆盖率只需进行一次 sRGB 编码。在工具中选择“使用已有 DDS”。"))
    p.finish("03_ManualMask")


def parts(lang):
    p=Page(lang,4,T("광택을 줄 텍스처 고르기","Choose the texture that should shine","选择要加光泽的贴图"),
           T("Apply_OilSkin_Mod.py를 열고 ‘INI 열기…’로 캐릭터 INI를 여세요. 툴킷이 이 모드의 텍스처를 읽어 섬네일 카드로 보여 주고, 피부로 보이는 텍스처는 미리 체크해 둡니다.",
             "Open Apply_OilSkin_Mod.py and click Open INI… to open your character INI. The toolkit reads the mod, shows its textures as picture cards, and checks the ones that look like skin.",
             "运行 Apply_OilSkin_Mod.py，点“打开 INI…”打开角色 INI。工具会读取模组，把其中的贴图显示为缩略图卡片，并预先勾选看起来是皮肤的贴图。"))
    p.photo(marked_screen("parts",lang),T("연습용 Practice.ini를 연 화면입니다. Body_Diffuse.dds가 피부 후보로 체크되어 이 텍스처로 그리는 부위 4개가 모두 체크됐습니다.",
             "Practice.ini as it opens. Body_Diffuse.dds is a skin candidate, so all four parts drawn with it are checked.",
             "图中打开了练习用的 Practice.ini。Body_Diffuse.dds 是皮肤候选，使用它的 4 个部位已全部勾选。"),maxh=620)
    p.step(1,T("피부 후보 확인","Check the skin candidates","确认皮肤候选"),
           T("‘피부 후보’로 체크된 텍스처가 맞는지 보세요. 텍스처 카드를 누르면 체크가 켜지거나 꺼지고, 그 텍스처로 그리는 부위가 함께 바뀝니다. 어디가 피부인지는 다음 단계의 마스크가 정하니 옷이 함께 체크돼도 괜찮습니다. 피부가 다른 텍스처에도 있으면 13쪽을 보세요.",
             "See that the textures checked as skin candidate are right. Click a texture to check or uncheck it with every part drawn with it. The mask in the next step decides where the skin is, so clothing in the same texture can stay checked. If skin is in another texture too, see page 13.",
             "确认标为“皮肤候选”的贴图是否正确。点击贴图卡片可勾选或取消，使用它的部位会一起变化。哪里是皮肤由下一步的遮罩决定，所以同一张贴图上的衣物一起勾选也没关系。如果皮肤还在其他贴图上，请看第 13 页。"))
    p.step(2,T("목록에서 확인","Check the list","在列表中确认"),
           T("‘목록에서 직접 고르기’를 켜면 체크된 부위가 보입니다. 줄을 눌러 빼거나 더할 수 있습니다. 텍스처 카드가 나오지 않는 모드에서는 여기서 직접 체크하세요.",
             "Turn on Choose in the list to see the checked parts. Click a row to remove or add it. If a mod shows no texture cards, check the parts here yourself.",
             "勾选“在列表中手动选择”可以看到已勾选的部位。点某一行即可取消或添加。模组没有显示贴图卡片时，请在这里手动勾选。"))
    p.step(3,T("다음 · 마스크 선택","Next · Choose mask","下一步 · 选择遮罩"),
           T("부위가 맞으면 다음으로 갑니다. 마스크 편집기는 방금 고른 텍스처로 열립니다.",
             "When the parts look right, continue. The mask editor opens on the texture you picked.",
             "部位无误后进入下一步。遮罩编辑器会直接打开刚才选的贴图。"))
    p.note(T("이미 광택을 연결한 INI를 열면 연결된 부위에 ‘광택 연결됨’이 표시됩니다. 다른 부위를 더 체크하면 같은 마스크로 추가되고, 다른 텍스처 카드를 누르면 그 텍스처의 마스크를 새로 만듭니다.",
             "When an INI already has shine, its connected parts are marked “shine connected”. Check more parts to add them with the same mask; click another texture to make a mask for it.",
             "打开已连接光泽的 INI 时，已连接的部位会标注“已连接光泽”。再勾选其他部位，会用同一张遮罩追加；点其他贴图的按钮会为它新建遮罩。"))
    p.finish("04_SelectParts")


def modes(lang):
    p=Page(lang,5,T("마스크 준비 방법 하나 고르기","Choose one mask source","选择一种遮罩来源"),
           T("이미 마스크 DDS가 있다면 가운데 버튼을 누르세요.",
             "Already have a mask DDS? Click the middle option and browse to your file.",
             "已有遮罩 DDS？点中间的选项，再浏览并选择文件。"))
    p.photo(capture("modes",lang),T("기존 DDS 사용을 고른 실제 화면","The Use existing DDS option selected","已选中“使用已有 DDS”的实际界面"),maxh=620)
    p.step(1,T("직접 편집","Edit a mask","手动编辑"),
           T("마스크 편집기 열기…를 누르세요. 피부를 칠한 뒤 이 마스크 사용으로 돌아옵니다.",
             "Click Open mask editor… and select skin. Click Use this mask to return.",
             "点“打开遮罩编辑器…”。选好皮肤后点“使用此遮罩”返回。"))
    p.step(2,T("기존 DDS 사용","Use existing DDS","使用已有 DDS"),
           T("DDS 찾기…에서 만든 흑백 DDS를 선택하세요.",
             "Click Browse for DDS… and select your finished grayscale mask.",
             "点“查找 DDS…”，选择做好的灰度遮罩。"))
    p.step(3,T("자동 생성","Generate automatically","自动生成"),
           T("지원하는 모드의 텍스처나 메시에서 피부를 찾습니다. 인식되지 않으면 직접 편집을 쓰세요.",
             "The toolkit looks for supported texture or mesh data. If it cannot identify the skin, choose Edit a mask.",
             "工具会从支持的纹理或网格中提取皮肤。无法识别时，请选择“手动编辑”。"))
    p.note(T("INI 옆에 저장할 DDS 이름을 확인한 뒤 변경 미리보기를 누르세요. 같은 이름의 다른 파일이 있다면 새 이름을 쓰세요.",
             "Check the output DDS name, then click Preview changes. Choose a different name if another file already uses it.",
             "检查 DDS 输出文件名，然后点“预览更改”。若已有其他同名文件，请换个名字。"))
    p.finish("05_MaskModes")


def tools(lang):
    p=Page(lang,6,T("피부를 고르고 경계 다듬기","Select skin and clean up the edges","选取皮肤，修整边缘"),
           T("오른쪽에서 도구를 고르고 왼쪽 그림에 칠하세요. 초록색이 선택한 피부입니다.",
             "Choose a tool on the right, then work on the canvas on the left. Green shows selected skin.",
             "右侧选工具，左侧画布上操作。绿色表示已选中的皮肤。"))
    p.photo(capture("editor",lang),maxh=570)
    p.band([capture("action_add",lang),capture("action_erase",lang)],
           [T("추가가 켜진 상태","Add selected","已选择“添加”"),
            T("지우기가 켜진 상태","Erase selected","已选择“擦除”")],tall=83)
    p.note(T("붓에 +가 붙은 ‘추가’는 선택 영역을 늘립니다. 지우개에 -가 붙은 ‘지우기’는 선택을 덜어냅니다. 색, 브러시, 아틀라스 칸 모두 같은 버튼을 씁니다.",
             "The brush with a plus adds to the mask. The eraser with a minus removes from it. These buttons work with both color tools, Brush and Atlas cells.",
             "带加号的画笔“添加”会扩大选区，带减号的橡皮擦“擦除”会从选区中擦除。两种颜色工具、画笔和网格都使用这两个按钮。"))
    _,_,_,_,_,demos=hand_examples()
    p.band(demos[:2],[T("연결된 색","Connected color","相连颜色"),T("같은 색 전체","All similar colors","全部相同颜色")],tall=178)
    p.note(T("연결된 색은 찍은 곳에 이어진 색만, 같은 색 전체는 떨어진 같은 색까지 고릅니다. 옷이 섞이면 색 허용차를 낮추세요.",
             "Connected color follows touching pixels. All similar colors also picks matching pixels elsewhere. Lower Color tolerance if clothing gets selected.",
             "“相连颜色”只选与点击处相连的相似颜色；“全部相同颜色”会选中整张贴图中的匹配区域。误选衣物时调低“颜色容差”。"))
    p.band(demos[2:],[T("아틀라스 칸","Atlas cells","图集格"),T("브러시","Brush","画笔")],tall=178)
    p.note(T("격자는 왼쪽 위가 1번입니다. 칸을 누르거나 1,3-4처럼 적고 번호 적용을 누르세요. 손가락 사이에 초록색이 남으면 브러시와 지우기를 고르고 그 틈을 칠하세요.",
             "Atlas cells count across from 1 at the top left. Click a cell, or enter 1,3-4 and click Apply IDs. If green spills between the fingers, choose Brush and Erase, then paint over the gap.",
             "网格从左上角的 1 向右计数。点格子，或输入 1,3-4 再点“应用编号”。如果指缝里还有绿色，请选“画笔”和“擦除”，在指缝处涂抹。"))
    p.finish("06_EditorTools")


def views(lang):
    p=Page(lang,7,T("경계 확인하고 저장하기","Check the edges and save","检查边缘并保存"),
           T("손끝을 확대해서 옷까지 선택한 곳을 찾아보세요.",
             "Zoom in on a fingertip to find any clothing caught in the selection.",
             "放大指尖，检查衣物有没有被一同选中。"))
    raw,_,_,over,mask,_=hand_examples()
    p.band([raw,over,mask],[T("원본 보기","Original","查看原图"),T("선택 겹쳐 보기","Mask overlay","叠加显示选区"),T("흑백 마스크","Grayscale mask","黑白遮罩")],tall=222)
    p.photo(capture("hands_zoom",lang),maxh=530)
    p.photo(capture("navigation",lang),maxh=97)
    p.step(1,T("확대하고 이동","Zoom and pan","缩放与平移"),
           T("경계 위에서 휠을 돌립니다. Space + 왼쪽 드래그로 이동하세요. 100%는 원본 픽셀, 전체 보기는 그림 전체입니다.",
             "Scroll over the edge to zoom there. Hold Space and left-drag to pan. Click 100% for actual pixels or Fit for the whole texture.",
             "指向边缘后滚动滚轮即可缩放。按住空格并用左键拖动来平移。100% 显示原始像素，“查看全图”显示整图。"))
    p.step(2,T("선택 확인","Check the mask","检查遮罩"),
           T("흑백 마스크에서 피부는 흰색, 옷은 검정인지 보세요. 피부 후보 제안으로 시작할 수 있습니다. Ctrl+Z로 취소, Ctrl+Y로 다시 실행합니다. 저장해 둔 마스크를 이어서 고치려면 ‘기존 마스크 불러오기…’를 누르세요.",
             "Choose Grayscale mask. Skin should be white and clothing black. Suggest skin can make a starting selection. Ctrl+Z undoes and Ctrl+Y redoes an edit. Load an existing mask… reopens a mask you saved earlier.",
             "选“黑白遮罩”。皮肤应为白色，衣物为黑色。“建议皮肤候选”可生成初始选区。Ctrl+Z 撤销，Ctrl+Y 重做。要继续修改保存过的遮罩，请点“载入已有遮罩…”。"))
    p.step(3,T("이 마스크 사용 또는 DDS 저장…","Use this mask or Save DDS…","“使用此遮罩”或“保存 DDS…”"),
           T("모드 연결 중에는 이 마스크 사용을 누릅니다. 그림만 만들 때는 Make_OilSkin_Mask.py에서 DDS 저장…을 누릅니다.",
             "Inside the installer, click Use this mask. To export a DDS, click Save DDS… in Make_OilSkin_Mask.py.",
             "从安装工具进入时，点“使用此遮罩”返回。只保存遮罩时，运行 Make_OilSkin_Mask.py，点“保存 DDS…”。"))
    p.finish("07_EditorView")


def apply(lang):
    p=Page(lang,8,T("미리 보고 적용하기","Preview, apply and restore","预览、应用与还原"),
           T("선택한 부위와 흑백 마스크가 맞는지 마지막으로 확인합니다.",
             "Check the selected parts and their mask before saving to the character mod.",
             "将改动写入角色模组前，先核对部位和遮罩。"))
    p.photo(marked_screen("review",lang),maxh=585)
    p.step(1,T("마스크 크게 보기…","Enlarge mask…","放大查看遮罩…"),
           T("부위 ID와 파일 이름을 확인하세요. 큰 미리보기에서 휠로 확대하고 왼쪽 드래그로 이동합니다.",
             "Check the part IDs and filename. In the viewer, scroll to zoom and left-drag to pan.",
             "核对部位 ID 和文件名。在大图里滚动滚轮缩放，按住左键拖动平移。"))
    p.step(2,T("INI 변경 내용 확인","Check INI changes","核对“INI 更改内容”"),
           T("표시된 줄이 원하는 부위의 변경인지 확인하세요. 마스크를 고치려면 이전 · 마스크로 돌아갑니다.",
             "Check the edits under INI changes. Click Back · Mask to adjust your selection.",
             "检查“INI 更改内容”框中的改动。若要调整选区，点“上一步 · 遮罩”。"))
    p.step(3,T("DDS + INI 적용","Apply DDS + INI","应用 DDS + INI"),
           T("눌러 저장한 뒤 게임에서 F10으로 다시 읽으세요.",
             "Click Apply DDS + INI, then press F10 in game to reload.",
             "点“应用 DDS + INI”保存，然后回到游戏按 F10 重载。"))
    p.note(T("되돌리기: 같은 INI를 다시 열고 첫 탭의 이 INI 복구…를 누르세요. 적용한 뒤 INI를 직접 고쳤다면 툴킷이 넣은 줄만 지울지 묻고, 고친 내용은 그대로 둡니다.",
             "To undo this installation, reopen the same INI and click Restore this INI… on the first tab. If you edited the INI after applying, the toolkit offers to remove only its own lines and keeps your edits.",
             "要还原，重新打开相同的 INI，在第一页点“还原此 INI…”。如果应用后手动改过 INI，工具会询问是否只删除它添加的行，你的修改会保留。"))
    p.photo(capture("restore_strip",lang),maxh=90)
    p.finish("08_ApplyRestore")


def normal(lang):
    p=Page(lang,9,T("피부 마스크로 잔결 노말 만들기","Use a skin mask to make a detail normal","用皮肤遮罩制作细纹法线"),
           T("노말맵은 빛이 피부 표면에서 어떻게 보일지 정하는 그림입니다. 손에만 미세한 결이 생기도록 피부를 골라 봅니다.",
             "A normal map controls how light catches a surface. In this example, fine texture goes on the hand while the cuff stays smooth.",
             "法线贴图影响光照在表面的表现。下面只给手部皮肤添加细纹，袖口保持原样。"))
    p.step(1,T("잔결을 넣을 피부 선택","Choose the skin","选出要加细纹的皮肤"),
           T("Apply_OilSkin_Mod.py에서 캐릭터 INI를 열고 몸 텍스처 카드를 누르세요. 예제는 Body_Diffuse.dds입니다. 2 마스크에서 직접 편집하거나 ‘기존 DDS 사용’으로 만들어 둔 피부 마스크를 여세요.",
             "In Apply_OilSkin_Mod.py, open your character INI and click the body texture card. Here it is Body_Diffuse.dds. On Choose mask, use Edit a mask or open a finished skin mask with Use existing DDS.",
             "运行 Apply_OilSkin_Mod.py，打开角色 INI，点身体贴图的卡片。这里是 Body_Diffuse.dds。到“2 遮罩”页点“手动编辑”手绘，或点“使用已有 DDS”打开已有的皮肤遮罩。"))
    raw,_,_,_,mask,_=hand_examples()
    p.band([raw,mask],[T("몸 텍스처의 손과 소매","Hand and cuff on the body texture","身体贴图上的手和袖口"),
                       T("흰색은 피부 · 검은색은 원본 유지","White gets detail · black stays original","白色加细纹，黑色保留原状")],tall=187)
    p.step(2,T("이 마스크로 만들 효과 고르기","Choose what to make","选择要生成的效果"),
           T("이미 피부광이 보이면 ‘잔결 노말만’을 고르세요. 광택도 처음 연결하면 ‘광택 + 잔결 노말’을 고릅니다. 아래 전환 키를 확인한 뒤 ‘변경 미리보기’를 누르세요.",
             "If the mod already has shine, choose Skin detail only. For a new shine setup, choose Shine + skin detail. Check the toggle key beneath the options, then click Preview changes.",
             "模组已有高光时选“仅细纹法线”。还要首次接入高光时选“光泽 + 细纹法线”。确认下方切换键，再点“预览更改”。"))
    p.photo(capture("normal_options",lang),maxh=173)
    p.step(3,T("같은 피부를 보며 강도 조절","Adjust intensity on the review screen","在预览中直接调节强度"),
           T("‘3 적용 전 확인’의 노이즈 강도를 끌어 보세요. 왼쪽 원본은 고정되고 오른쪽 잔결만 바뀝니다. 기본값은 20이며 숫자 칸에 0~100을 입력할 수도 있습니다.",
             "Drag Noise intensity on Review changes. The original stays fixed on the left while the detail updates on the right. The default is 20. You can also type a whole number from 0 to 100.",
             "在“3 应用前确认”页拖动“噪点强度”。左侧原图固定，右侧细纹实时变化。默认是 20，也可以输入 0 到 100 的整数。"))
    p.photo(capture("normal_review_controls_zero",lang),
            T("0 · 연습용 평면 노말은 양쪽 모두 RGB(128, 128, 128)입니다.",
              "0 · Both sides show the flat practice normal, RGB (128, 128, 128).",
              "0 · 两侧都是练习用平坦法线，RGB 为 (128, 128, 128)。"),maxh=190)
    p.photo(capture("normal_review_controls",lang),
            T("23 · 피부의 R·G에 잔결을 더하고 원본 B(차폐)와 알파를 가져와 BC7 선형 DDS로 저장합니다.",
              "23 · Grain goes into the selected R and G channels. The blend uses the original blue occlusion and alpha, then saves as linear BC7.",
              "23 · 仅在皮肤选区的 R、G 通道添加细纹，合成时采用原 B 遮蔽通道和透明通道，再保存为线性 BC7。"),maxh=190)
    p.finish("09_SkinNormal")


def normal_toggle(lang):
    p=Page(lang,10,T("잔결 적용하고 원본과 전환하기","Apply detail and switch to the original","应用细纹并切换回原法线"),
           T("툴킷은 원본 노말 DDS를 보관하고 잔결용 DDS를 하나 더 만듭니다. 캐릭터 INI에 두 노말을 전환하는 키도 함께 추가합니다.",
             "The toolkit keeps the original normal, creates a separate detail DDS and adds a toggle to the character INI.",
             "工具会保留原法线 DDS，另存细纹 DDS，并在角色 INI 中添加切换键。"))
    p.step(1,T("부위와 강도 확인 후 적용","Check the part and apply","核对部位后应用"),
           T("‘3 적용 전 확인’ 위쪽에서 부위 ID와 잔결 파일 이름을 보세요. 아래 예제는 부위 ID 1~4, 노이즈 강도 23입니다. 오른쪽 아래 ‘DDS + INI 적용’을 누르면 마지막에 본 값으로 저장됩니다.",
             "At the top of Review changes, check the part ID and detail DDS name. The example uses part IDs 1–4 at intensity 23. Click Apply DDS + INI at the bottom right to save the value shown.",
             "在“3 应用前确认”页上方核对部位编号和细纹 DDS 文件名。图中是编号 1~4 的部位，强度为 23。点右下角“应用 DDS + INI”，按当前强度保存。"))
    p.photo(capture("normal_review",lang),maxh=598)
    p.step(2,T("게임에서 두 상태 비교","Compare both settings in game","进游戏对比两种状态"),
           T("게임에서 F10으로 다시 읽고, 선택한 피부가 보이도록 카메라를 두세요. 같은 거리와 조명에서 Shift + Insert를 누를 때마다 원본과 잔결이 번갈아 보입니다. 직접 지정한 키가 있으면 그 키를 쓰세요.",
             "Press F10 in game to reload. Keep the selected skin in view at the same distance and lighting. Press Shift + Insert to switch between original and detail. If you picked another key, use that one.",
             "回到游戏按 F10 重载，让选中的皮肤保持可见。固定镜头距离和光照，按 Shift + Insert 在原法线和细纹之间来回切换。已自定义按键时，请按自己设置的键。"))
    p.step(3,T("나히다에서 키 바꾸기","Rebind the key in Nahida","在 Nahida 中改键"),
           T("나히다에서 해당 모드의 토글 목록을 열고 이름에 SkinDetailNormal이 들어간 항목의 키를 바꾸세요. 저장하고 게임에서 F10을 누르면 새 키로 전환됩니다.",
             "Open the mod’s toggle list in Nahida. Find the entry containing SkinDetailNormal and change its key. Save, then press F10 in game to use the new binding.",
             "在 Nahida 中打开该模组的开关列表，找到名称包含 SkinDetailNormal 的条目，修改按键。保存后回到游戏按 F10，新按键即可生效。"))
    p.label(T("툴킷이 INI에 만든 토글","Toggle generated in the character INI","工具在角色 INI 中生成的开关"))
    p.code([("[KeySkinDetailNormal]",True),
            ("condition = $skin_detail_visible == 1",False),
            ("key = no_ctrl no_alt shift VK_INSERT",False),
            ("type = cycle",False),
            ("$skin_detail_normal = 0,1",False)])
    p.note(T("0은 원본, 1은 잔결입니다. 위 구문은 적용할 때 자동으로 들어갑니다.",
             "0 selects the original. 1 selects detail. The toolkit writes these lines when you apply.",
             "0 是原法线，1 是细纹。点击应用时，工具会自动写入以上内容。"))
    p.step(4,T("설치까지 되돌리기","Undo the installation","撤销安装"),
           T("원래 외형만 보고 싶으면 전환 키를 누르세요. 마지막 설치 작업까지 되돌리려면 툴킷에서 같은 INI를 열고 첫 탭의 ‘이 INI 복구…’를 누른 뒤 게임에서 F10을 누르세요.",
             "Use the toggle to see the original look. To undo the latest installation, reopen the same INI in the toolkit, click Restore this INI… on the first tab, then press F10 in game.",
             "想看原本的外观时可直接按切换键。要撤销最近一次安装，在工具中重新打开同一个 INI，点第一页的“还原此 INI…”，再回到游戏按 F10。"))
    p.photo(capture("restore_strip",lang),maxh=90)
    p.finish("10_NormalToggle")


def character_slot(lang):
    p=Page(lang,11,T("캐릭터마다 다른 광택 (3.2)","A look for each character (3.2)","每个角色单独的光泽（3.2）"),
           T("OilSkin 패널에서 화면의 캐릭터만 다른 광택을 쓰게 합니다. 공용 FX 3.2와 툴킷 3.2가 필요합니다.",
             "Let the OilSkin panel keep a different look for the character on screen. Needs shared FX 3.2 and toolkit 3.2.",
             "让 OilSkin 面板为画面中的角色单独保存光泽。需要公共 FX 3.2 和工具 3.2。"))
    p.step(1,T("패널에 표시할 이름 적기","Type the name for the panel","填写面板中显示的名称"),
           T("툴킷 첫 탭에서 캐릭터 INI를 열면 ‘패널에 표시할 이름’에 모드 폴더 이름이 들어갑니다. ‘시그리드’나 ‘시그리드 · 여름’처럼 알아보기 쉬운 이름으로 바꾸세요. 툴킷 3.2로 새로 광택을 연결하면 적용할 때 이 이름으로 캐릭터 슬롯이 함께 들어갑니다.",
             "Open the character INI on the first tab. Name in the panel starts as the mod folder name. Change it to something you recognise, such as Sigrid or Sigrid · Summer. A new connection made with toolkit 3.2 gets its character slot with this name when you apply.",
             "在工具第一页打开角色 INI 后，“面板中显示的名称”会填入模组文件夹名。请改成容易辨认的名称，例如角色名，或“角色名 · 服装名”。用工具 3.2 新接入光泽时，应用时会同时以这个名称加入角色栏位。"))
    p.photo(marked_screen("slot",lang),T("직접 OilSkin 줄을 넣어 둔 연습용 INI를 연 화면입니다. 이런 INI는 ‘캐릭터 슬롯 추가’가 켜집니다.",
             "The practice INI with a hand-written OilSkin line. For an INI like this, Add character slot is enabled.",
             "图中打开的是手动写入 OilSkin 行的练习 INI。这样的 INI 可以点“添加角色栏位”。"),maxh=560)
    p.step(2,T("이미 연결한 모드는 ‘캐릭터 슬롯 추가’","Add character slot for earlier mods","已接入的模组点“添加角色栏位”"),
           T("3.1 이하로 연결했거나 INI에 직접 OilSkin 줄을 넣은 모드는 이 버튼으로 슬롯만 덧붙입니다. 광택 연결은 그대로입니다. 툴킷 설치 기록이 맞으면 ‘이 INI 복구…’로 함께 되돌릴 수 있고, 그 밖의 INI는 넣기 전 상태를 .pre-oilskin-slot.bak로 보관합니다.",
             "For mods connected with 3.1 or earlier, or with OilSkin lines written by hand, this button adds only the slot and leaves the shine as it is. If the toolkit's install record still matches, Restore this INI… takes it back too. Any other INI is first kept as .pre-oilskin-slot.bak.",
             "用 3.1 及更早版本接入、或手动写入 OilSkin 行的模组，用这个按钮只追加栏位，光泽连接保持不变。工具的安装记录仍匹配时，可用“还原此 INI…”一起撤销；其他 INI 会先另存为 .pre-oilskin-slot.bak。"))
    p.photo(capture("slot_message",lang),maxh=110)
    p.step(3,T("게임에서 적용 대상 고르기","Choose Apply to in game","在游戏中选择适用对象"),
           T("F10을 누르고 Ctrl + Alt + O로 패널을 엽니다. ‘적용 대상’ 줄에서 캐릭터 이름을 누른 뒤 광택과 강도를 바꾸면 그 캐릭터에만 저장됩니다. ‘공통으로 되돌리기’를 누르면 다시 공통 광택을 따릅니다.",
             "Press F10, then Ctrl + Alt + O. Click the character's name in the Apply to row, then change the style or strength: only that character keeps it. Use shared look returns it to the shared one.",
             "按 F10，再按 Ctrl + Alt + O 打开面板。在 Apply to（适用对象）一行点角色名，再更改样式或强度，就只保存到这个角色。点 Use shared look 可恢复为公共光泽。"))
    p.photo(fx_character(lang),T("시그리드에게만 Silk Sweep 55%를 저장한 예시입니다.",
             "Silk Sweep at 55% saved for Sigrid only.",
             "只为 Sigrid 一个角色保存 Silk Sweep 55% 的示例（英文面板）。"),maxh=700,zoom=False)
    p.note(T("캐릭터별 광택은 ZZMI 사용자 설정에 모드 INI마다 저장됩니다. 모드 폴더 이름을 바꾸거나 옮기면, 또는 Ctrl + Alt + F10으로 사용자 설정을 지우면 공통 광택으로 돌아갑니다. 숫자패드 단축키는 언제나 공통 광택을 바꿉니다.",
             "Each character's look is saved per mod INI in the ZZMI user settings. Renaming or moving the mod folder, or wiping the user settings with Ctrl + Alt + F10, returns it to the shared look. The numpad keys always change the shared look.",
             "角色光泽按模组 INI 保存在 ZZMI 用户设置中。重命名或移动模组文件夹，或用 Ctrl + Alt + F10 清除用户设置后，会恢复为公共光泽。小键盘快捷键始终修改公共光泽。"))
    p.finish("11_CharacterSlot")


def update(lang):
    p=Page(lang,12,T("3.1에서 3.2로 업데이트","Updating from 3.1 to 3.2","从 3.1 更新到 3.2"),
           T("캐릭터별 매트캡 설정을 따로 저장할 수 있게 바뀌었습니다. 이미 OilSkin을 적용한 모드는 처음부터 다시 할 필요가 없습니다.",
             "Each character can now keep its own matcap settings. Mods that already have OilSkin do not need to be set up again.",
             "现在可以为每个角色单独保存高光设置。已经接入 OilSkin 的模组无需从头重做。"))
    p.step(1,T("공용 FX 새로 설치","Install the new shared FX","安装新版公共 FX"),
           T("새 폴더를 ZZMI/Mods에 넣고, 예전 폴더는 지우거나 Mods 밖으로 옮기세요. 이름 앞에 DISABLED를 붙여 꺼 둬도 됩니다. 폴더 이름이 달라 덮어쓰기가 되지 않고, 두 벌이 함께 켜지면 충돌합니다. 고른 광택·강도·퀵슬롯은 그대로 이어집니다.",
             "Put the new folder in ZZMI/Mods. Delete the old one, move it outside Mods, or add DISABLED to the front of its name. The names differ, so the new folder does not replace the old one, and two active copies conflict. Your styles, strength and quick slots carry over.",
             "把新文件夹放进 ZZMI/Mods，旧文件夹请删除、移出 Mods，或在名称前加上 DISABLED。两者名称不同，不会覆盖；两份同时启用会冲突。已选的高光、强度和快捷栏都会保留。"))
    p.code([("ZZMI/Mods",False),("    DISABLED KatMatcapFX_v12 + ZZZOilSkin",False),("    KatMatcapFX_v12 + ZZZOilSkin 3.2",True)])
    p.step(2,T("툴킷 새로 받기","Get the new toolkit","换用新版工具"),
           T("예전 툴킷 폴더는 지우고 최신 툴킷(OilSkin_Mask_Toolkit_3.4)을 쓰세요. 창 제목에 v3.4.1이 보이면 됩니다.",
             "Delete the old toolkit folder and use the latest toolkit (OilSkin_Mask_Toolkit_3.4). The window title shows v3.4.1.",
             "删除旧版工具文件夹，改用最新工具（OilSkin_Mask_Toolkit_3.4）。窗口标题显示 v3.4.1 即可。"))
    p.step(3,T("기존 모드에 ‘캐릭터 슬롯 추가’","Add character slot to your mods","给已有模组点“添加角色栏位”"),
           T("툴킷에서 폴더나 INI를 지정하고, 패널에 보일 이름을 적은 뒤 ‘캐릭터 슬롯 추가’를 누르면 끝입니다. 광택 연결은 그대로입니다.",
             "In the toolkit, open the mod folder or INI, type the name for the panel and click Add character slot. That is all; the shine stays as it is.",
             "在工具中指定文件夹或 INI，填写面板中显示的名称，再点“添加角色栏位”即可。光泽连接保持不变。"))
    p.photo(marked_screen("slot",lang),maxh=520)
    p.step(4,T("게임에서 F10","Press F10 in game","回到游戏按 F10"),
           T("패널의 ‘적용 대상’에서 캐릭터 이름을 누르고 광택을 바꾸면 그 캐릭터에만 저장됩니다. 자세한 내용은 11쪽을 보세요.",
             "Click the character's name in the panel's Apply to row and change the look; only that character keeps it. Page 11 has the details.",
             "在面板 Apply to（适用对象）一行点角色名再改高光，就只保存到这个角色。详见第 11 页。"))
    p.note(T("슬롯을 넣지 않은 모드도 지금처럼 공통 광택으로 작동합니다. 캐릭터별로 쓰고 싶은 모드만 슬롯을 추가하세요.",
             "Mods without a slot keep working with the shared look. Add a slot only to the mods you want to tune per character.",
             "没有加栏位的模组仍按公共光泽正常工作。只给想单独调整的模组加栏位即可。"))
    p.finish("12_Update")


def multi_texture(lang):
    p=Page(lang,13,T("피부가 여러 텍스처에 나뉜 모드 (3.3)","Skin split across textures (3.3)","皮肤分在多张贴图上的模组（3.3）"),
           T("상체와 다리처럼 피부가 여러 텍스처에 있으면 텍스처를 모두 체크하세요. 텍스처마다 마스크를 만들어 한 번에 적용하고, 한 번에 복구합니다.",
             "If the skin is in several textures, such as the upper body and the legs, check them all. Each texture gets its own mask; they are applied and restored together.",
             "如果皮肤分在多张贴图上（例如上身和腿），请全部勾选。每张贴图各做一张遮罩，一次应用，一次还原。"))
    p.step(1,T("텍스처를 모두 체크","Check every skin texture","勾选所有皮肤贴图"),
           T("피부가 있는 텍스처 카드를 모두 누르세요. 체크한 텍스처가 두 개 이상이면 2번 탭은 ‘직접 편집’과 ‘광택만’으로 정해집니다.",
             "Click every texture that holds skin. With two or more textures checked, tab 2 uses Edit a mask and Shine only.",
             "点击所有含皮肤的贴图卡片。勾选两张以上时，第 2 页固定为“手动编辑”和“仅光泽”。"))
    p.photo(marked_screen("multi_start",lang),T("연습용 INI에 다리 텍스처(Legs_Diffuse.dds)를 더한 화면입니다. 두 텍스처를 체크했습니다.",
             "The practice INI with a leg texture (Legs_Diffuse.dds) added. Both textures are checked.",
             "在练习 INI 中加入腿部贴图（Legs_Diffuse.dds）后的界面。两张贴图都已勾选。"),maxh=560)
    p.step(2,T("탭마다 마스크 고치기","Correct each tab","逐个标签修改遮罩"),
           T("‘마스크 편집기 열기…’를 누르면 위쪽에 텍스처마다 탭이 생기고, 피부 후보가 미리 칠해져 있습니다. 탭을 바꿔 가며 고친 뒤 ‘마스크 N개 사용’을 누르세요. 비어 있는 탭이 있으면 그 탭을 보여 줍니다.",
             "Open mask editor… shows a tab for each texture at the top, with the skin suggestion painted in. Switch tabs to correct each, then click Use N masks. An empty tab is shown to you first.",
             "点“打开遮罩编辑器…”后，上方每张贴图各有一个标签，皮肤候选已预先涂好。切换标签逐一修改，然后点“使用 N 个遮罩”。如果有空白标签，会先显示那个标签。"))
    p.photo(marked_screen("multi_editor",lang),maxh=600)
    p.step(3,T("한 번에 적용","Apply them together","一次应用"),
           T("미리보기에 마스크가 나란히 보입니다. ‘DDS + INI 적용’을 누르면 두 번째 마스크는 OilSkin_Body_Mask_2.dds로 저장되고, ‘이 INI 복구…’ 한 번에 모두 되돌아갑니다.",
             "The preview shows the masks side by side. Apply DDS + INI saves the second mask as OilSkin_Body_Mask_2.dds, and one Restore this INI… undoes them all.",
             "预览中遮罩并排显示。点“应用 DDS + INI”后，第二张遮罩保存为 OilSkin_Body_Mask_2.dds，一次“还原此 INI…”即可全部撤销。"))
    p.photo(marked_screen("multi_review",lang),maxh=520)
    p.note(T("그림이 같은 텍스처는 저절로 마스크 하나로 묶고, 배치가 대부분 같으면 ‘같은 아틀라스 배치면 마스크 하나로’가 켜집니다. 마스크가 하나면 잔결 노말도 함께 넣을 수 있습니다. 텍스처 하나만 먼저 적용하면 남은 피부 텍스처를 체크해 두고 이어서 하라고 알려 줍니다.",
             "Textures with the same picture share one mask by themselves, and a mostly shared layout turns on One mask for all. With one mask you can add skin detail too. If you apply one texture first, the toolkit checks the remaining skin textures and tells you to continue.",
             "图案相同的贴图会自动共用一张遮罩，布局基本相同时会开启“全部共用一个遮罩”。只用一张遮罩时也可以同时加细纹法线。先只应用一张贴图时，工具会勾选剩下的皮肤贴图并提示继续。"))
    p.finish("13_MultiTexture")


def optimize_mods(lang):
    p=Page(lang,14,T("기존 모드 최적화와 폴더 전체 점검 (3.4)","Optimize existing mods & folder check (3.4)","优化现有模组与全文件夹检查（3.4）"),
           T("예전 버전(3.0~3.3)으로 연결한 모드를 다시 칠하지 않고 새 양식(연속 구간 병합 + 선형 BC4 마스크)으로 가볍게 업데이트합니다.",
             "Upgrade mods connected with 3.0–3.3 to the lighter 3.4 format (coalesced hook spans + linear BC4 masks) without repainting.",
             "无需重新绘制遮罩，即可将 3.0–3.3 接入的旧版模组升级为更轻量的 3.4 格式（连续区间合并 + 线性 BC4 遮罩）。"))
    p.step(1,T("열려 있는 모드 하나만 업데이트","Optimize one opened mod","直接优化当前打开的模组"),
           T("캐릭터 INI를 열었을 때 예전 양식이 감지되면 1번 탭 아래의 ‘기존 연결 최적화’ 버튼이 켜집니다. 누르면 바뀔 INI 훅 수와 마스크 용량을 보여 준 뒤 한 번에 반영합니다.",
             "When an opened INI uses the older layout, ‘Optimize existing hook’ at the bottom of tab 1 lights up. Click it to review the hook and mask savings and upgrade in place.",
             "打开旧格式的角色 INI 时，第 1 页底部的“优化现有连接”按钮会亮起。点击即可查看预计减少的钩子数和遮罩体积并直接更新。"))
    p.step(2,T("Mods 폴더 전체 점검과 선택 업데이트","Scan your Mods folder and update selected mods","检查整个 Mods 文件夹并批量更新"),
           T("위쪽 제목 줄의 ‘폴더 전체 점검…’을 누르면 Mods 폴더 안의 모든 OilSkin 모드를 찾아 표로 보여 줍니다. ① 폴더를 확인하고 ② 업데이트할 모드를 체크한 뒤 ③ ‘선택한 모드 업데이트’를 누르세요.",
             "Click ‘Scan Mods folder…’ in the header to list every OilSkin mod in a preview table. ① Check the folder, ② tick the mods you want, and ③ click ‘Update selected mods’.",
             "点击顶部标题栏的“检查整个文件夹…”，即可在预览表中列出所有已接入 OilSkin 的模组。① 确认文件夹，② 勾选要更新的模组，③ 点击“更新所选模组”。"))
    p.photo(marked_screen("batch_optimize",lang),
            T("연속 피부 부위는 한 번의 구간으로 묶이고, 4K~8K BC7 마스크는 선형 BC4_UNORM으로 줄어 VRAM 사용량이 최대 85~97% 감소합니다.",
              "Consecutive skin draws merge into one span, and 4K–8K BC7 masks convert to linear BC4_UNORM, cutting mask VRAM by up to 85–97%.",
              "连续皮肤部位合并为单组区间，4K–8K BC7 遮罩转换为线性 BC4_UNORM，遮罩显存占用最高减少 85–97%。"),maxh=560)
    p.step(3,T("명령줄에서도 같은 표 확인","Same preview table from the command line","命令行也可查看同样的预览表"),
           T("--optimize는 변경 예정 표만 보여 주고, 뒤에 --apply를 덧붙이면 실제로 업데이트합니다.",
             "--optimize prints the preview table without writing files; add --apply to install the updates.",
             "--optimize 仅打印预计变更表而不改动文件；在末尾加上 --apply 即可执行更新。"))
    p.code([("python Apply_OilSkin_Mod.py D:\\Mods --optimize",True),
            ("python Apply_OilSkin_Mod.py D:\\Mods --optimize --apply",False)])
    p.note(T("업데이트 전 각 모드 폴더 안에 기존 INI만 .bak으로 백업합니다. 저장해 둔 캐릭터별 광택·이름표·잔결 노말·복구 기록은 그대로 유지되며, 손으로 연결한 모드는 원본을 건드리지 않습니다. 새로 만드는 마스크는 기본 절반 해상도(최대 2048px) BC4로, 이름표는 BC7 압축으로, 잔결 노말은 원본 해상도 그대로 저장됩니다(3.4.1).",
             "Only each prior INI is backed up as .bak inside its mod folder. Saved per-character looks, name pictures, skin-detail normals and undo records stay intact, and hand-wired INIs are left untouched. New masks default to half-resolution BC4 (2048px cap), name pictures use BC7 compression, and detail normals keep full native resolution (3.4.1).",
             "更新前仅在各模组文件夹内将原 INI 备份为 .bak。已保存的角色专属光泽、名称图片、细纹法线与还原记录均保持不变，手动接入的模组保持原样。新建遮罩默认保存为半分辨率 BC4（上限 2048px），名称图片采用 BC7 压缩，细纹法线完整保留原始分辨率（3.4.1）。"))
    p.finish("14_Optimize")
