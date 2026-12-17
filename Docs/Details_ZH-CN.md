# OilSkin 皮肤光泽工具 3.4 详细指南

[返回快速上手](../README_ZH-CN.md)

## 按需要查看图解

[0. 从安装 Python 到打开工具](Guide/ZH-CN/00_Start.png)

| 游戏面板和角色文件 | 遮罩编辑工具 |
| --- | --- |
| [1. 选择光泽样式、保存快捷栏](Guide/ZH-CN/01_FX.png) | [5. 选择遮罩来源](Guide/ZH-CN/05_MaskModes.png) |
| [2. 在 INI 中添加指令](Guide/ZH-CN/02_INI.png) | [6. 选择皮肤、修整边缘](Guide/ZH-CN/06_EditorTools.png) |
| [3. 在绘图软件中抠出皮肤](Guide/ZH-CN/03_ManualMask.png) | [7. 缩放、平移和检查遮罩](Guide/ZH-CN/07_EditorView.png) |
| [4. 选择要加光泽的贴图](Guide/ZH-CN/04_SelectParts.png) | [8. 预览、应用与还原](Guide/ZH-CN/08_ApplyRestore.png) |

[9. 用皮肤遮罩生成细纹法线和切换键](Guide/ZH-CN/09_SkinNormal.png) · [10. 应用细纹、切换按键与还原](Guide/ZH-CN/10_NormalToggle.png)

[11. 每个角色单独的光泽（3.2）](Guide/ZH-CN/11_CharacterSlot.png) · [12. 从 3.1 更新到 3.2](Guide/ZH-CN/12_Update.png) · [13. 皮肤分在多张贴图上的模组（3.3）](Guide/ZH-CN/13_MultiTexture.png) · [14. 优化现有模组与全文件夹检查（3.4）](Guide/ZH-CN/14_Optimize.png)

**[皮肤细纹法线指南](Skin_Normal_ZH-CN.md)**

## 在游戏里选择和保存光泽

按 **F10** 重载模组，再按 **Ctrl + Alt + O** 打开面板。游戏内面板支持韩语和英语，桌面工具支持韩语、英语和中文，语言可分别设置。若游戏面板显示韩语，点右上角的 **English**。面板会记住语言选择，两种语言共用已保存的光泽设置。

- **Default**（默认）中也有四种皮肤光泽。想要湿润的光泽，选 **Default → Wet**（默认 → 水光）。想要柔和的斜向光带，选 **Monochrome → Silk Sweep**（黑白 → 柔和斜光），把 **Strength**（强度）调到 55%。
- 想把样式和强度一起保存到第 2 栏，在快捷栏区点 **Save to 2**（保存到第 2 栏）。对应的 **Slot 2** 卡片会显示 **Silk Sweep** 和 **55%**。换一种样式，再点 **Slot 2**（栏位 2）卡片即可调回这两个值。
- 四个快捷栏按两行两列排列。空栏显示 **Empty**（空）。四个快捷栏的用法相同。再次保存只会覆盖选中的那一栏。需要将面板移回初始位置时按 **Ctrl + Alt + P**。

## 选择部位、制作遮罩

打开 **Apply_OilSkin_Mod.py**。工具首次打开时按 Windows 显示语言选择界面语言，右上角的按钮可依次切换。下面标出的按钮名和中文界面一致。

点 **打开 INI…**选择角色的配置文件。最上方的 **请选择要加光泽的贴图**会把该模组的贴图列成缩略图卡片。点击贴图，使用它的部位会全部勾选，遮罩编辑器也会直接打开这张贴图。从 3.3 起可以勾选多张贴图。打开尚无光泽的 INI 时，名称像 Body、Torso、Legs 且皮肤建议显示皮肤较多的贴图会标为 **皮肤候选** 并预先勾选。勾选多张贴图时，每张贴图各自制作遮罩并一次性应用，编辑器中每张贴图各有一个标签。图案相同的贴图会自动共用一张遮罩，布局基本相同时会开启 **全部共用一个遮罩**。多张贴图请用 **仅光泽** 应用，细纹法线在只用一张遮罩时添加。

想自己选择部位时，请勾选 **在列表中手动选择**。在 **搜索部位**输入名称或 ID，点击一行即可勾选。更换搜索词时，勾选的部位会保留。其他贴图的部位之后单独应用，也会在同一个 INI 中为那张贴图添加遮罩。应用后如果还有尚无光泽的皮肤贴图，工具会把它勾选并提示继续。已连接光泽的部位会标出 **已连接光泽**。勾选其他部位并应用，就会用同一张遮罩添加。

点 **下一步 · 选择遮罩**，选择与手头材料相符的一项。

- **手动编辑 → 打开遮罩编辑器…**。**显示用漫反射 / 图集** 用来打开画布上显示的身体颜色贴图。**判定用贴图（相同 UV）** 用来选择辅助取色的材质贴图，其尺寸和 UV 布局要与身体贴图一致。勾选 **查看判定贴图** 可查看辅助图。
- **使用已有 DDS → 查找 DDS…**。选择已完成的遮罩，工具会读取红色通道。
- **自动生成**。工具可从能识别的贴图或网格中提取皮肤。如果当前模组无法识别，请使用编辑器。

**添加**把所选区域加入遮罩。**擦除**从遮罩中擦除该区域。用颜色工具时，两者作用于匹配的像素。选 **图集格** 时作用于整格。选 **画笔** 时作用于画笔经过的地方。

| 想做什么 | 英文界面怎么选 |
| --- | --- |
| 先选出大部分皮肤 | 点 **建议皮肤候选**，然后检查衣物、肩带和贴图空白处。 |
| 选取相近颜色 | **相连颜色** 只选与点击位置相连的近似颜色。**全部相同颜色** 会在整张图中匹配。若把衣服也选中了，调低 **颜色容差**。**通道** 可选 RGB 或单个通道。 |
| 修整边缘 | 选 **画笔**和 **添加** 补上漏选的皮肤。若涂到手套，切到 **擦除**，在手套处拖动擦除。**画笔半径（原图 px）** 以原图像素为单位设置画笔半径。 |
| 按格选区域 | 选 **图集格**。设置 **横向格数（列）**和 **纵向格数（行）**，直接点格子，或在 **格编号** 输入 1,3-4 并点 **应用编号**。编号从左上角的 1 开始，先横后竖。 |
| 检查遮罩 | 在 **查看原图**、**叠加显示选区**和 **黑白遮罩**之间切换。白色会加上光泽，黑色保持原样，灰色只加一部分。 |
| 缩放、平移、撤销 | 在要检查的位置滚动滚轮，即可围绕光标缩放。**100%** 显示原始像素，**查看全图** 显示整张图。按住 **Space** 并用左键拖动即可平移，也可以用中键、右键或 **手形平移** 工具。**Ctrl+Z** 撤销，**Ctrl+Y** 重做。 |

点 **使用此遮罩** 将结果带回角色设置。只想保存遮罩时，可单独打开 **Make_OilSkin_Mask.py**，点 **保存 DDS…**。勾选 **同时保存 PNG** 会额外保存预览图。想继续修改已保存的遮罩时，先打开贴图，再点 **载入已有遮罩…**。

点 **预览更改**查看部位和 INI 改动，点 **放大查看遮罩…** 可放大遮罩。要修改就点 **上一步 · 遮罩**。确认后点 **应用 DDS + INI** 写入角色文件。要撤销工具做过的安装，请重新打开同一份 INI，点 **还原此 INI…**。如果应用后又手动改过 INI 或 DDS，工具会询问是否只删除它添加的行。选择**是**会保留你的修改和已更改的 DDS，并把删除前的 INI 另存为 `.before-oilskin-undo.bak`。

出现意外错误时，工具会弹窗显示内容和记录文件 `error.log` 的位置。求助时请附上这个文件。

## 手动连接角色 INI

先备份角色模组的 INI。每条绘制指令对应模型的一个部位。下方用练习文件 `Practice.ini` 中的 `Hands`（手部）绘制行举例。请保留自己模组的原始绘制行和数字，**原始绘制行只出现一次**。新增指令应写在该部位的材质设置之后。有服装开关时，把指令放在原来的同一个条件分支内。

**整个部位加光泽。** 在绘制行正上方加 OilSkin，在正下方加 Clear。保存后回到游戏按 **F10**。

```ini
run = CommandList\KatFXMatcap\OilSkin
drawindexed = 1266, 1110, 0
run = CommandList\KatFXMatcap\Clear
```

**同一部位中只给皮肤加光泽。** 在支持 DDS 的绘图软件中打开原始身体颜色贴图，勾出皮肤。用黑色作底，把皮肤选区填白。保持原图尺寸、方向和位置，将遮罩另存为不透明的灰度 DDS。手动导出时请选择 BC7 sRGB（BC7_UNORM_SRGB）。使用灰度时，将线性覆盖率编码为 sRGB 一次。50% 覆盖率对应存储的红通道值约 188/255，游戏采样后约为 50%。工具会自动完成转换。皮肤和衣服若共用同一个贴图像素，两者就会读取同一个遮罩值。

把 **OilSkin_Body_Mask.dds** 放在角色 INI 旁边，在 INI 末尾添加以下小节一次。

```ini
[ResourceOilSkinBodyMask]
filename = OilSkin_Body_Mask.dds
```

回到绘制皮肤的地方，按下方的顺序调用遮罩。

```ini
ps-t126 = ResourceOilSkinBodyMask
run = CommandList\KatFXMatcap\OilSkinMasked
drawindexed = 1266, 1110, 0
run = CommandList\KatFXMatcap\Clear
```

Clear 会清除此处的 v12 特效。保存后按 **F10**。手动修改的 INI 可以用事先保留的原始备份还原。

## 命令行示例

在解压后的工具文件夹内运行。请把示例路径、绘制部位 ID 和文件名换成自己模组的内容。使用 Windows 的 **py** 启动器时，将开头的 **python** 换成 **py -3**。如果双击脚本时打开了文本编辑器，可在终端运行 **python Apply_OilSkin_Mod.py** 或 **python Make_OilSkin_Mask.py**。

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --list
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --draws 3 --mask "D:\Masks\Skin.dds"
```

第一条列出绘制部位 ID，第二条预览变更。确认后，在第二条末尾加 **--apply** 执行写入。目标目录已有其他同名 DDS 时，可以用 **--mask-name MySkin.dds** 指定新名称。要还原工具所做的安装，请运行下面的还原命令。

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --undo
```

应用后手动改过 INI 时，请在末尾加 **--keep-edits**，只删除工具添加的行。**python Apply_OilSkin_Mod.py --version** 会显示当前版本。

角色栏位（3.2）：应用时用 **--panel-name "角色名"** 设置面板中显示的名称。只连接光泽、不加栏位时加 **--no-slot**。对已接入的 INI 只追加栏位：

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --add-slot --panel-name "角色名"
python Apply_OilSkin_Mod.py "D:\Mods" --optimize
```

优化旧版连接（3.4）：**--optimize** 会打印单个模组或整个 `Mods` 文件夹的 INI 钩子合并与 `BC4_UNORM` 遮罩显存节省预览表；加上 **--apply** 执行更新（可用 **--max-mask-size 4096** 或 **0** 调整最大尺寸，默认 2048）。

只需生成 DDS 时，根据材料选一条命令运行。

```bat
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --inspect
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --grid 2x2 --cells 1,4 -o Grid.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --skin-at 180,420 --tolerance 15 -o Color.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --source "Textures\SkinMask.dds" --channel R -o Red.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --suggest --diffuse "Textures\BodyDiffuse.dds" --reference "Textures\BodyLightMap.dds" -o Draft.dds --preview Draft.png
```

格子编号从左上角的 1 开始，取色坐标从左上角像素 0,0 开始。重复 **--skin-at** 可采样多种颜色。提取单通道时加 **--invert** 可反转黑白。**--reference** 是可选项，辅助贴图的 UV 布局须与身体颜色贴图一致。

要从网格生成遮罩，先用下面的 **draws** 命令列出 ID，再从这份列表中选择需要包含和排除的绘制部位。

```bat
python Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --list
python Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --include 3 6 --exclude 2 --size 4096 -o MeshMask.dds
```

[示例 DDS](../Examples/ZhuYuan_Bikini_v1/OilSkin_Body_Mask.dds) 和[灰度预览图](../Examples/ZhuYuan_Bikini_v1/Mask.png)使用朱鸢比基尼 v1 的贴图布局。换用其他角色时，应按该角色的布局制作遮罩。

## 用皮肤遮罩生成细纹法线和切换键

可使用编辑器选区、已有 DDS 或自动生成的遮罩。在 **Choose mask → Use this skin mask for** 中，首次接入请选择 **光泽 + 细纹法线**。已有高光时选 **仅细纹法线**。

示例中平坦的皮肤法线为中性灰，RGB (128, 128, 128)。在《绝区零》的法线贴图中，R 和 G 通道记录表面方向，B 通道记录遮蔽值。工具仅在皮肤选区的 R 和 G 通道添加细纹，保留原有的 B 通道和透明度。

点一次 **预览更改**，即可并排看到同一处皮肤的 **原始法线**和 **细纹法线**。在当前页面拖动 **噪点强度**，或直接输入 0 到 100 的整数。原图保持固定，细纹预览会随强度实时变化。0 表示不添加细纹，默认值为 20。可以先试 17 到 23，满意后点 **应用 DDS + INI**，按当前强度保存。

点 **应用 DDS + INI** 后，工具将保留原法线，另存细纹 DDS 并创建切换键。回到游戏按 **F10**，在该部位可见时按选定的键（默认 **Shift + Insert**）。**0 为原法线，1 为细纹法线**。可在 Nahida 的模组开关列表中更改 **SkinDetailNormal** 的按键。工具无法确定某个部位的原法线时，预览会说明原因。

支持线性 RGBA8、BGRA8、BC3（DXT5）和 BC7 法线贴图。细纹法线以线性 BC7（BC7_UNORM）另存为 DDS，并保留原有 mip 层级。强度为 0 时会直接沿用线性 BC7 原文件，其他输入格式则会转换为 BC7。由于 BC7 是有损压缩，解码后的部分通道值可能略有变化。

用于游戏的 BC4/BC7 遮罩和法线要求顶层宽和高均为 4 的倍数。尺寸不符时，工具保留原文件并停止导出；较小的 mip 层可以为奇数尺寸，最小可至 1×1。

**备份与还原。** 两种细纹法线模式都会将应用前的 INI 以 `.pre-oilskin-normal.bak` 为后缀保存在同一目录。撤销最近一次应用后，此备份仍然保留。如果旧版本仅在安装记录中保存了原 INI，可点 **INI·备份文件夹** 将它提取为 `.bak` 文件。

### 用图像编辑器手动制作细纹的原理

1. 打开**原法线 DDS 的副本**，将皮肤遮罩的红色（R）通道载入为选区，检查皮肤位置是否对齐。
2. 新建透明图层，只在选中的皮肤上填充灰色 **RGB (128, 128, 128)**，然后添加噪点。Paint.NET 教程中的强度范围为 **17–23**。将图层混合模式设为**叠加**（Overlay）。
3. 只把合成结果的 **R、G** 通道复制回法线副本。保留原 **B（遮蔽）和透明通道**，检查皮肤外的像素是否保持原貌，选择线性 BC7（BC7_UNORM），保持原有 UV 布局并另存为新文件。[Paint.NET 原文示例](https://arca.live/b/genshinskinmode/189530150)

使用工具时，这些图层操作会自动完成。**使用已有 DDS** 中要选择的是标记皮肤的**遮罩**。
