# OilSkin Mask Toolkit 3.4 · Reference

[Back to quick start](../README_EN.md)

## Find the picture you need

[0. From installing Python to an open toolkit](Guide/EN/00_Start.png)

| In game or in your character INI | In the toolkit |
| --- | --- |
| [1. Choose a style and save a quick slot](Guide/EN/01_FX.png) | [5. Choose a mask source](Guide/EN/05_MaskModes.png) |
| [2. Add the INI commands](Guide/EN/02_INI.png) | [6. Select skin and clean the edges](Guide/EN/06_EditorTools.png) |
| [3. Trace skin in an image editor](Guide/EN/03_ManualMask.png) | [7. Zoom, pan and inspect the mask](Guide/EN/07_EditorView.png) |
| [4. Choose the texture to shine](Guide/EN/04_SelectParts.png) | [8. Preview, apply and restore](Guide/EN/08_ApplyRestore.png) |

[9. Make a detail normal and a toggle from the mask](Guide/EN/09_SkinNormal.png) · [10. Apply, toggle and restore the normal](Guide/EN/10_NormalToggle.png)

[11. A look for each character (3.2)](Guide/EN/11_CharacterSlot.png) · [12. Updating from 3.1 to 3.2](Guide/EN/12_Update.png) · [13. Skin split across textures (3.3)](Guide/EN/13_MultiTexture.png) · [14. Optimize existing mods & folder check (3.4)](Guide/EN/14_Optimize.png)

**[Skin detail normal guide](Skin_Normal_EN.md)**

## In-game styles and quick slots

Press **F10** to reload the mod, then **Ctrl + Alt + O** to open the panel. If the panel opens in Korean, click **English** in the top-right corner. The panel remembers your language and shares the same saved looks in both languages. The desktop toolkit has its own language button.

- **Default** contains Wet and the four skin styles. For a wet sheen, choose **Default → Wet**. For a soft diagonal highlight, choose **Monochrome → Silk Sweep** and set **Strength** to 55%.
- To save both style and strength, click **Save to 2** in the quick-slot area. The **Slot 2** card now shows **Silk Sweep** and **55%**. Try a different style, then click **Slot 2** to restore both values.
- The four slots form a two-by-two grid. Unused slots show **Empty**. Each of the four slots works the same way. Saving again replaces only that slot. **Ctrl + Alt + P** resets the panel position.

## Choose a mask and edit it

Open **Apply_OilSkin_Mod.py** and switch to **English** in the upper-right corner if needed. Use **Open INI…** to select the character’s file. **Choose the texture to shine** at the top lists this mod’s textures as picture cards. Click a texture to check every part drawn with it; the mask editor then opens on that texture. From 3.3 you can check several textures. On an INI without shine, textures named like Body, Torso or Legs that the skin suggestion finds mostly skin start checked as **skin candidate**. With several textures, each gets its own mask, they are applied together, and the editor has a tab for each. Textures with the same picture share one mask by themselves; a mostly shared layout turns on **One mask for all**. Apply several textures with **Shine only**; add skin detail where one mask is used.

To pick parts yourself, turn on **Choose in the list**. Use **Find parts** to search the draw list. Changing the search term keeps your checked parts. Parts of another texture can also be applied later; that adds a mask for that texture to the same INI. After an apply, the toolkit checks the skin textures still without shine and tells you to continue. Parts that already have shine are marked **shine connected**. Check more parts and apply to add them with the same mask.

Under **Next · Choose mask**, pick the method that matches your source.

- **Edit a mask → Open mask editor…** opens the body texture for painting. The **Display diffuse / atlas** field controls the picture on the canvas. **Selection texture (same UV)** can use a material map with matching dimensions and UVs. Tick **Show selection texture** to inspect it.
- **Use existing DDS → Browse for DDS…** takes a completed mask. The toolkit reads its red channel.
- **Generate automatically** builds a mask for a recognized texture or mesh. If it cannot recognize your mod, use the editor.

**Add** (brush with a plus) puts an area into the mask. **Erase** (eraser with a minus) clears it from the mask. With a color tool, this affects the matching pixels. With **Atlas cells**, it affects whole cells. With **Brush**, it affects the pixels you paint over.

| What you want to do | English controls |
| --- | --- |
| Start with likely skin | Click **Suggest skin**, then check clothing, straps and empty texture areas. |
| Select touching or separated patches | **Connected color** picks similar pixels touching the click. **All similar colors** includes matching pixels anywhere. Lower **Color tolerance** if too much gets selected. Choose RGB or a single channel under **Channel**. |
| Add or remove details | Choose **Brush** and **Add** to paint missing skin. Switch to **Erase** and drag over any glove you picked up. **Brush radius (source px)** sets the radius in original texture pixels. |
| Select atlas cells | Use **Atlas cells**. Set **Columns** and **Rows**, then click cells or enter values such as 1,3-4 under **Cell IDs** and click **Apply IDs**. Count across from 1 at the top left. |
| Inspect the result | Switch between **Original**, **Mask overlay** and **Grayscale mask**. White receives shine, black stays matte, gray receives less shine. |
| Zoom, pan or undo | Scroll over an edge to zoom at the pointer. Click **100%** for original pixels or **Fit** for the full image. Hold **Space** and left-drag, drag with the middle or right mouse button, or use **Pan**. Press **Ctrl+Z** to undo and **Ctrl+Y** to redo. |

**Use this mask** returns to character setup. To create a standalone mask, open **Make_OilSkin_Mask.py** and use **Save DDS…**. **Also save PNG** adds a preview. To keep editing a saved mask, open the texture and click **Load an existing mask…**.

Choose **Preview changes** before saving. **Enlarge mask…** shows the full mask. Use **Back · Mask** to edit or **Apply DDS + INI** to write the changes. To undo a toolkit installation, open the same INI and click **Restore this INI…**. If you edited the INI or a DDS after applying, the toolkit offers to remove only its own lines. Choose **Yes** to keep your edits and the changed DDS. The INI as it was before removal is saved as `.before-oilskin-undo.bak`.

An unexpected error opens a dialog with the message and the location of `error.log`. Attach that file when you ask for help.

## Add OilSkin to the INI by hand

Back up the character INI. A draw call tells the game which part of the mesh to draw. The examples use the hand draw (`Hands`) in a practice file named `Practice.ini`. Keep the **original draw line and numbers from your own mod exactly once**, after any material settings and inside its original outfit-toggle branch.

**Whole part.** Put one OilSkin command immediately before the draw, then Clear immediately after it. Save and press **F10**.

```ini
run = CommandList\KatFXMatcap\OilSkin
drawindexed = 1266, 1110, 0
run = CommandList\KatFXMatcap\Clear
```

**Skin only within one draw.** Open the original body diffuse in a DDS-capable image editor and trace the skin. Fill the selection with white on a black layer. Keep the original size, orientation and placement, then export a separate opaque grayscale DDS. For manual export, choose BC7 sRGB (BC7_UNORM_SRGB). For gray levels, encode linear coverage to sRGB once. Half coverage is stored near 188/255 in the red channel and reads back as about 50% in game. The toolkit handles this conversion automatically. Skin and clothing that share an identical texture pixel will share its mask value.

Place **OilSkin_Body_Mask.dds** beside the character INI. Declare the mask once at the end of the INI using the following section.

```ini
[ResourceOilSkinBodyMask]
filename = OilSkin_Body_Mask.dds
```

The skin draw uses the following masked call.

```ini
ps-t126 = ResourceOilSkinBodyMask
run = CommandList\KatFXMatcap\OilSkinMasked
drawindexed = 1266, 1110, 0
run = CommandList\KatFXMatcap\Clear
```

Clear resets the v12 effects for this draw. Save the INI and press **F10**. To undo hand edits, restore your own INI backup.

## Use the command line

Run these commands from the extracted toolkit folder. Replace the example paths, draw ID and filenames with your own. If Windows provides the **py** launcher instead of **python**, use **py -3**. If double-clicking a launcher opens a text editor, run **python Apply_OilSkin_Mod.py** or **python Make_OilSkin_Mask.py** here.

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --list
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --draws 3 --mask "D:\Masks\Skin.dds"
```

The first command lists the draw IDs and the second shows the changes. Add **--apply** to the second command to save. If the proposed DDS name is already used by a different file, add **--mask-name MySkin.dds**. Run the following command to restore the original INI.

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --undo
```

If you edited the INI after applying, add **--keep-edits** to remove only the toolkit's lines. **python Apply_OilSkin_Mod.py --version** prints the version in use.

Character slots (3.2): when applying, **--panel-name "Sigrid"** sets the name the panel shows. Add **--no-slot** to connect the shine without a slot. For an INI connected earlier, add only the slot:

```bat
python Apply_OilSkin_Mod.py "D:\Mods\MyMod" --ini MyMod.ini --add-slot --panel-name "Sigrid"
python Apply_OilSkin_Mod.py "D:\Mods" --optimize
```

Optimize earlier connections (3.4): **--optimize** prints a preview table of planned INI hook coalescing and `BC4_UNORM` mask savings for one mod or an entire `Mods` folder; add **--apply** to install (**--max-mask-size 4096** or **0** adjusts the size cap; default 2048).

To make a standalone DDS, choose the example that matches your source.

```bat
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --inspect
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --grid 2x2 --cells 1,4 -o Grid.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --diffuse "Textures\BodyDiffuse.dds" --skin-at 180,420 --tolerance 15 -o Color.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --source "Textures\SkinMask.dds" --channel R -o Red.dds
python Make_OilSkin_Mask.py "D:\Mods\MyMod" --suggest --diffuse "Textures\BodyDiffuse.dds" --reference "Textures\BodyLightMap.dds" -o Draft.dds --preview Draft.png
```

Grid IDs start at 1 in the top-left cell. Color coordinates start at pixel 0,0 in the top-left corner. Repeat **--skin-at** to sample more colors. Add **--invert** to invert a known source channel. **--reference** is optional and must share the diffuse’s UV layout.

To bake a mask from mesh draws, use the IDs printed by the **draws** command’s own list.

```bat
python Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --list
python Make_OilSkin_Mask.py draws "D:\Mods\MyMod\MyMod.ini" --include 3 6 --exclude 2 --size 4096 -o MeshMask.dds
```

The [example DDS](../Examples/ZhuYuan_Bikini_v1/OilSkin_Body_Mask.dds) and [preview](../Examples/ZhuYuan_Bikini_v1/Mask.png) match Zhu Yuan Bikini v1. The mesh and texture layout determine where a mask fits.

## Make a detail normal and a toggle from the mask

Use an edited selection, an existing DDS or an automatically generated mask. On **Choose mask → Use this skin mask for**, choose **Shine + skin detail** for a new setup. Choose **Skin detail only** if the mod already has shine.

The flat skin in the example normal is RGB (128, 128, 128), a neutral gray. In ZZZ normals, R and G encode surface direction and B stores occlusion. The toolkit adds grain to R and G inside the skin mask and keeps the source B and alpha values.

Click **Preview changes** once to see **Original normal** and **Detail normal** side by side. Both show the same skin area. Drag **Noise intensity** on this screen or type a whole number from 0 to 100. The original stays fixed and the detail sample updates as you drag. At 0, no grain is added. The default is 20. Try 17–23, then click **Apply DDS + INI** to save the strength you see.

Click **Apply DDS + INI** to keep the original and create a separate detail DDS and toggle. Press **F10** and, with the part visible, press your key (default **Shift + Insert**). **0 selects the original and 1 selects detail**. You can rebind **SkinDetailNormal** in Nahida’s mod toggles. If the toolkit cannot identify the original normal for a part, the preview explains why.

Supported input normals are linear RGBA8, BGRA8, BC3 (DXT5) and BC7. The detail DDS uses **linear BC7 (BC7_UNORM)** and retains the source mip levels. At zero intensity an existing linear BC7 file is reused unchanged. Other formats are converted to BC7. Lossy block compression can slightly change decoded channel values.

For game-ready BC4/BC7 masks and normals, both base dimensions must be multiples of four. Other base sizes stop export and leave the source intact. Smaller mip levels may have odd dimensions or end at 1×1.

**Backups and restore.** Both skin detail modes save the pre-installation INI alongside the mod with the suffix `.pre-oilskin-normal.bak`. Restoring the latest change keeps this backup. For an older installation, open **INI / backup folder** to extract the original INI saved in its installation record.

### How to make the grain manually in an image editor

1. Open a **copy of the original normal DDS**. Load the skin mask’s red channel as a selection and check the skin lines up.
2. On a new transparent layer, fill the selected skin with gray **RGB (128, 128, 128)** and add noise. The Paint.NET example uses intensities of **17–23**. Set the layer’s blend mode to **Overlay**.
3. Transfer only the resulting **R and G** channels back to the normal copy. Keep the source **B (occlusion) and alpha** and check the area outside the skin. Save under a new name as linear BC7 (BC7_UNORM), keeping the same UV layout. [Original Paint.NET example](https://arca.live/b/genshinskinmode/189530150)

The toolkit performs this layer work for you. The file you choose under **Use existing DDS** is the **skin mask**.
