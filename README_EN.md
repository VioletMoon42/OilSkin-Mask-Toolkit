# OilSkin Mask Toolkit 3.1 · Quick start

[Korean](README_KO.md) · [Simplified Chinese](README_ZH-CN.md)

Want shiny skin and matte gloves? A **mask** is a picture of where the shine goes. White adds shine, black keeps the surface matte.

**[Skin detail normal guide](Docs/Skin_Normal_EN.md)** · Use your skin mask to make fine texture and toggle back to the original in game.

**To change shine on a character that already supports OilSkin**, you only need the shared FX. Put the extracted `KatMatcapFX_v12 + ZZZOilSkin` folder in `ZZMI/Mods`, keep one copy active, then press **F10** and **Ctrl + Alt + O** in game. If the panel opens in Korean, click **English** in the top-right corner. Open the second tab, **Monochrome**, choose **Silk Sweep** and set the strength slider to 55%. [See the game panel and quick slots](Docs/Guide/EN/01_FX.png)

## Connect a character for the first time

1. **Open the toolkit.** On a PC without Python, follow [RQMT.md](RQMT.md) and the [illustrated first-start page](Docs/Guide/EN/00_Start.png) first. Extract the toolkit ZIP. On Windows, install Python 3.12 or newer with Tcl/Tk. In the folder containing `Apply_OilSkin_Mod.py`, open a terminal and run `python -m pip install Pillow numpy` once. Open `Apply_OilSkin_Mod.py`. If the window opens in Korean, click **English** at the top right.
2. **Choose the texture to shine.** Click **Open INI…** and open your character mod’s INI. Under **Choose the texture to shine** at the top, click the body texture. Every part drawn with it is checked. Then click **Next · Choose mask**. To pick parts one by one, turn on **Choose in the list**. In the list, **Ctrl+click** toggles a part and **Shift+click** selects a range. [See the texture buttons](Docs/Guide/EN/04_SelectParts.png)
3. **Make the mask.** Choose **Edit a mask → Open mask editor…**. Open the body texture under **Display diffuse / atlas**. On the right, choose **Connected color** and **Add** (brush with a plus), then click the skin on the left. If the selection covers a glove, choose **Brush** and **Erase** (eraser with a minus) and drag over the glove. Click **Use this mask**. Already have a mask DDS? Choose **Use existing DDS → Browse for DDS…** instead. [See the English editor](Docs/Guide/EN/06_EditorTools.png)
4. **Apply and check.** Click **Preview changes**. When the white regions match the skin, click **Apply DDS + INI**. Press **F10** in game and pick a style in the OilSkin panel. To undo the installation, reopen the same INI and click **Restore this INI…**. [See the English review screen](Docs/Guide/EN/08_ApplyRestore.png)

If a part already has shine, choose **Preview skin detail only** to keep it and preview the normal. To start over, use **Restore this INI…**. Restore is available for a recorded toolkit installation or a verified backup from a supported earlier version.

When you choose skin detail, the toolkit automatically unchecks parts without an identifiable original normal and previews the remaining parts. The comparison shows which IDs were skipped. If none of the selected parts qualifies, a dialog gives the reason and your checks stay. Choose **Shine only** to add shine to a transparent part.

**Back up and restore.** Each installation keeps the preceding INI as a `.bak` in the same folder. Click **INI / backup folder** to locate it, or **Restore this INI…** to undo the latest installation. Opening the backup folder can also extract the original INI stored inside an older skin detail record. If you edited the INI after applying, the toolkit offers to remove only its own lines and keeps your edits.

**Add parts later.** When you reopen a connected INI, connected parts are marked **shine connected**. Check more parts and apply to add them with the same mask.

**If an error dialog appears**, send the `error.log` file it names to the author.

The toolkit saves shine masks as **BC7 sRGB** DDS files and detail normals as **linear BC7**. It automatically applies the sRGB transfer to mask coverage.

[Full guide · all tools, manual INI setup, command-line examples and all eleven illustrated pages](Docs/Details_EN.md)
