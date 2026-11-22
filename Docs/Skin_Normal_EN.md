# Skin detail normal guide

A matcap sets the shape of the highlight. A detail normal gives the skin a fine texture under that light. You can use the skin mask you already made.

## 1. Choose the skin

Open **Apply_OilSkin_Mod.py → Open INI…** and choose your **character mod’s INI**. Click the body texture under **Choose the texture to shine**, or turn on **Choose in the list** and check the part you want, such as a hand or arm. Then click **Next · Choose mask**. The practice example calls the hand part `Hands`. If the toolkit opens in Korean, click **English** in the upper-right corner.

For a finished skin mask, select **Use existing DDS → Browse for DDS…**. To draw one, select **Edit a mask → Open mask editor…**, select the skin and click **Use this mask**. **White** receives fine detail. **Black** keeps the original surface. [See the selection tools](Guide/EN/06_EditorTools.png)

## 2. Choose what to make

| What you want | Under “Use this skin mask for,” choose |
| --- | --- |
| Set up shine and skin detail together | **Shine + skin detail**. Install the shared FX to use the shine in game. |
| Add only the detail toggle, including on a mod that already has shine | **Skin detail only**. The detail toggle works without the shared FX. |

![Mask setup with the effect choice and original/detail toggle key](Guide/Controls/EN/NormalOptions.png)

The default **Original / detail toggle key** is **Shift + Insert**. Some keyboards label the Insert key **Ins**. Enter a different key here if you prefer. A toggle you installed earlier keeps its assigned key.

## 3. Adjust the same patch of skin

Click **Preview changes** once. Drag **Noise intensity** while comparing the original on the left with the detail on the right. You can also type a whole number from **0 to 100**. Zero adds no grain. The default is **20**. Try **23** to reproduce the picture.

![The fixed original normal beside the live detail sample at intensity 23](Guide/Controls/EN/NormalCompare.png)

The flat skin in this example is gray, **RGB (128, 128, 128)**. ZZZ normals store surface direction in **R and G** and occlusion in **B**. The toolkit adds grain to R and G inside the mask, keeps the original B and alpha for the blend, then saves the result as a linear BC7 DDS. [See mask setup and the live comparison on one sheet](Guide/EN/09_SkinNormal.png)

## 4. Apply, toggle in game and restore

1. Click **Apply DDS + INI**. The toolkit saves a separate detail DDS at the last intensity you saw and adds a toggle to the selected INI. The original normal stays in place.
2. Press **F10** in game to reload. **With the selected body part visible**, press your toggle key to switch between the original and detail. Keep the lighting and camera distance the same to compare them.
3. To rebind in Nahida, refresh the mod’s toggles, change the key for **SkinDetailNormal**, save and press **F10** in game.
4. To remove the change, reopen the same INI in the toolkit and click **Restore this INI…** on the first tab. This undoes the most recent installation. If you edited the INI or a DDS after applying, the toolkit offers to remove only its own lines and keeps your edits.

![Restore this INI on the first tab](Guide/Controls/EN/Restore.png)

[See application, key changes and recovery on one sheet](Guide/EN/10_NormalToggle.png)

**If you also selected transparent parts**, the toolkit automatically unchecks any parts without an identifiable original normal and opens the preview for the rest. The comparison lists their IDs. If none of the selected parts qualifies, a dialog gives the reason and your checks stay. Choose a body or arm part, or switch the effect to **Shine only**. Save with **Apply DDS + INI**.

**If the original normal cannot be identified**, check the selected body part and its INI binding. The toolkit needs to resolve a single original normal DDS for that draw. The mask and normal need matching UV layouts and aspect ratios. Supported linear DDS formats are RGBA8, BGRA8, BC3 (DXT5) and BC7. From 3.3, a mod that picks its normal with `if … else` (a color key, say) gets a detail normal for each choice, and the toggle swaps whichever is in use. Mods without their own normal map (they use the game's) or with JPG normals cannot get skin detail.

[Quick start](../README_EN.md) · [Toolkit reference](Details_EN.md)
