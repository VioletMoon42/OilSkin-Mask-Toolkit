# 마스크 제작과 연결 예제

모든 명령은 나히다에서 받은 툴킷 폴더에서 실행합니다. `D:\Mods\MyMod`, 파일 이름, 부위 번호(draw ID)는 자신의 모드에 맞게 바꾸세요. `py -3` 대신 `python`도 쓸 수 있습니다. Python 모듈은 `Source/`에 들어 있습니다.

## 캐릭터 INI에 연결

```bat
py -3 Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --list
py -3 Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --draws 1,3 --mask "D:\Masks\Skin.dds"
```

두 번째 명령은 **미리보기**입니다. 같은 명령 끝에 `--apply`를 붙이면 연결합니다. 기본 출력은 선택한 INI 옆 `OilSkin_Body_Mask.dds`입니다. 툴킷이 만드는 광택 마스크는 BC7 sRGB이며 밉맵을 포함합니다. 선형 적용량을 sRGB로 인코딩하므로 광택을 절반만 주는 50% 회색은 파일에서 약 188/255가 됩니다. 툴킷에 추가로 감마를 적용할 필요가 없습니다. 잔결 노말은 BC7 선형으로 별도 저장됩니다. 같은 이름에 다른 DDS가 있으면 `--mask-name MySkin.dds`로 새 이름을 고르세요.

```bat
py -3 Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --undo
```

적용한 뒤 INI를 직접 고쳤다면 끝에 `--keep-edits`를 붙이세요. 툴킷이 넣은 줄만 지우고, 지우기 전 INI는 `.before-oilskin-undo.bak`으로 보관합니다. 버전은 `py -3 Apply_OilSkin_Mod.py --version`으로 확인합니다.

## DDS만 생성

```bat
py -3 Make_OilSkin_Mask.py editor
py -3 Make_OilSkin_Mask.py "D:\Mods\MyMod" --inspect
py -3 Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --grid 2x2 --cells 1,4 -o Grid.dds
py -3 Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --skin-at 180,420 --skin-at 250,510 --tolerance 15 -o Color.dds
py -3 Make_OilSkin_Mask.py "D:\Mods\MyMod" --source "Textures\SkinMask.dds" --channel R -o Extracted.dds
py -3 Make_OilSkin_Mask.py "D:\Mods\MyMod" --suggest --diffuse "Textures\BodyDiffuse.dds" --reference "Textures\BodyLightMap.dds" -o Draft.dds --preview Draft.png
```

첫 번째 명령으로 편집기를 열면 **추가**(붓 +)와 **지우기**(지우개 −)로 마스크를 수정할 수 있습니다. 색 도구는 클릭해서 고른 색 영역을, **아틀라스 칸**은 선택한 칸을 통째로, **브러시**는 끌어서 칠한 자리를 더하거나 지웁니다.

`--skin-at`의 좌표는 왼쪽 위가 `0,0`입니다. 허용차는 R·G·B 각 채널에 적용합니다. `--reference`는 같은 UV의 LightMap 등이 있을 때만 지정합니다. 채널 추출에서 흑백을 반전하려면 `--invert`를 더하세요. 기존 결과와 겹치면 새 출력 이름을 지정하세요.

메시 버퍼로 마스크를 만들려면 같은 아틀라스를 사용하는 draw를 확인하세요. 아래의 `3 6`과 `2`는 사용 예시입니다. `draws`에서 부여하는 목록 ID와 `install --list`의 INI별 ID는 각 명령의 목록에서 따로 확인하세요.

```bat
py -3 Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --list
py -3 Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --include 3 6 --exclude 2 --size 4096 -o MeshMask.dds
```

## 함께 든 예제와 자동 생성

[주연 비키니 ver.1 예제 DDS](../Examples/ZhuYuan_Bikini_v1/OilSkin_Body_Mask.dds)와 [흑백 미리보기](../Examples/ZhuYuan_Bikini_v1/Mask.png)는 해당 버전의 UV 전용입니다. 머리 높이의 피부 `1272, 0, 0`, 몸통·다리 `113670, 85296, 0`, 재킷 손목 `9075, 208566, 0`, 맨팔 `14724, 1350, 0`이 각각 별도 draw입니다. 마스크가 덮는 영역 중 **연결한 draw**에서만 광택이 표시됩니다. 이 버전의 `Hands`는 검은 장갑입니다.

주연 비키니 ver.1, Seed Agent Bunny Miku v1.102, 확인된 Phoenix 바디 디퓨즈 등은 일치하는 자료가 있을 때 자동 생성할 수 있습니다. 폴더를 `Make_OilSkin_Mask.py`에 끌어 놓으면 지원 자료는 툴킷 폴더에 DDS로 저장하며, 직접 편집이 필요한 경우 편집기가 열립니다. 다른 버전은 디퓨즈와 draw 목록을 먼저 확인하세요.

이전 복사본에서 사용한 아틀라스 예시는 클라렛 메이드 `ClaretBodyADiffuse.dds`의 2×2 중 4번(상체 draw 1), 리나 Immaculate Devotion `Textures/Rina_D.dds`의 4×4 중 7번(draw 1·2·3)입니다. 리나 7번은 몸통 일부만 선택합니다.

## INI를 직접 연결하는 경우

캐릭터 INI 기준으로 마스크를 선언합니다.

```ini
[ResourceOilSkinBodyMask]
filename = OilSkin_Body_Mask.dds
```

연결할 draw의 재질 설정 **뒤**에 다음 두 줄을 놓습니다.

```ini
ps-t126 = ResourceOilSkinBodyMask
run = CommandList\KatFXMatcap\OilSkinMasked
```

원래 `drawindexed` 직후, **같은 조건 분기 안에** `run = CommandList\KatFXMatcap\Clear`를 놓습니다. `Clear`는 v12 FX 전체를 초기화합니다. 기존 일반 `OilSkin`은 마스크 슬롯을 비우므로 마스크에는 `OilSkinMasked`를 사용하세요.

창이 열리지 않으면 `py -3 -m tkinter`로 Tcl/Tk 설치를 확인하세요. 명령별 전체 옵션은 `py -3 Make_OilSkin_Mask.py --help`, `py -3 Apply_OilSkin_Mod.py --help`와 `py -3 Make_OilSkin_Mask.py draws --help`에서 확인할 수 있습니다.

## 같은 피부 마스크로 노말 잔결 만들기

선택한 부위에 이미 광택이 있으면 아래처럼 미리 확인합니다. `--normal-intensity`에 원하는 0~100의 정수를 넣으세요. 예제의 INI와 마스크 이름, 부위 번호는 자기 모드에 맞춥니다.

```text
python Apply_OilSkin_Mod.py Practice.ini --draws 2 --mask Skin_Mask.dds --effect normal --normal-intensity 23 --normal-key "Shift+Ins"
```

확인한 결과를 적용하려면 같은 명령 끝에 `--apply`를 붙입니다. 광택도 함께 처음 연결할 때는 `--effect both`를 씁니다. [피부 잔결 노말 가이드](Skin_Normal_KO.md) · [게임에서 전환하고 되돌리는 그림](Guide/KO/10_NormalToggle.png)
