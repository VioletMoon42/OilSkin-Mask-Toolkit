"""Suggest an editable OilSkin mask from an atlas and an optional aligned material map."""

import numpy as np

from oilskin_i18n import Message
from PIL import Image, ImageDraw


def _bands(diffuse, use_alpha):
    px = np.asarray(diffuse.convert("RGBA"))
    r, g, b = (px[:, :, i].astype(np.int16) for i in range(3))
    rg, gb, rb = r - g, g - b, r - b
    visible = (px[:, :, 3] >= 16) if use_alpha else np.ones(r.shape, dtype=bool)
    # Relative channel differences retain dark skin and pale pink highlights.
    # The narrower band supplies votes for material colors; only supported
    # material groups may extend into the wider color range.
    narrow = (
        (r >= 32) & (rg >= 4) & (rb >= 8) & (gb >= -10)
        & (gb <= rg + 10) & (rg <= 75) & (rg * 100 <= r * 47)
        & (rb * 100 <= r * 64) & (gb <= 51)
    )
    wider = (
        (r >= 20) & (rg >= 0) & (rb >= 2) & (gb >= -24)
        & (gb <= rg * 2 + 16) & (rg * 100 <= r * 56)
        & (rb * 100 <= r * 73) & (gb <= 65)
    )
    # Stronger chroma is needed to distinguish warm gray metal or off-white
    # fabric from a material group with representative skin pixels.
    core = narrow & (rg >= 9) & (rg * 100 >= r * 5) & (rb * 100 >= r * 10)
    return narrow & visible, wider & visible, core & visible, visible


def _material_groups(image):
    pixels = np.asarray(image.convert("RGBA"))
    # Quantize all four channels, including the alpha material ID in packed maps.
    bins = (pixels >> 5).astype(np.uint16)
    return ((bins[..., 0] << 9) | (bins[..., 1] << 6)
            | (bins[..., 2] << 3) | bins[..., 3])


def _background(small):
    """Find nearly uniform padding connected to the atlas border, if present."""
    rgb = np.asarray(small.convert("RGB"), dtype=np.int16)
    edges = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]))
    quant = (edges // 8).astype(np.int32)
    codes = (quant[:, 0] << 10) | (quant[:, 1] << 5) | quant[:, 2]
    counts = np.bincount(codes)
    mode = counts.argmax()
    if counts[mode] < len(codes) * 0.45:
        return None, None
    color = np.median(edges[codes == mode], axis=0).astype(np.int16)
    near = np.max(np.abs(rgb - color), axis=2) <= 3
    if np.count_nonzero(near) < near.size * 0.04:
        return None, None
    padded = Image.fromarray(np.pad(near.astype(np.uint8), 1, constant_values=1))
    ImageDraw.floodfill(padded, (0, 0), 2)
    connected = (np.asarray(padded)[1:-1, 1:-1] == 2) & near
    # On a nearly monochrome full-skin texture edge color is ambiguous.
    if np.mean(connected) > 0.94:
        return None, None
    return color, Image.fromarray(connected.astype(np.uint8) * 255)


def _strip(image, width, height, y, bottom):
    if (width, height) == image.size:
        return image.crop((0, y, width, bottom))
    sx, sy = image.width / width, image.height / height
    return image.transform((width, bottom - y), Image.Transform.AFFINE,
                           (sx, 0, 0, 0, sy, y * sy), Image.Resampling.NEAREST)


def suggest_mask(diffuse: Image.Image, reference: Image.Image | None = None) -> tuple[Image.Image, str]:
    """Return a full-resolution L candidate; a human confirms it in the editor."""
    width, height = diffuse.size
    scale = min(1, 640 / max(width, height))
    small_size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = diffuse.resize(small_size, Image.Resampling.NEAREST).convert("RGBA")
    alpha = np.asarray(small)[:, :, 3]
    # Some game diffuse textures have an unused all-zero alpha channel.
    use_alpha = bool((alpha >= 16).any() and (alpha < 16).any())
    background_color, padding = _background(small)
    small_strict, _, small_core, visible = _bands(small, use_alpha)
    if padding is not None:
        visible &= np.asarray(padding) == 0
    groups = None
    if reference is not None:
        sample = reference.resize(small_size, Image.Resampling.NEAREST)
        codes = _material_groups(sample)
        total = np.bincount(codes[visible], minlength=4096)
        votes = np.bincount(codes[small_strict & visible], minlength=4096)
        core_votes = np.bincount(codes[small_core & visible], minlength=4096)
        large = total >= max(8, int(visible.sum() * 0.0005))
        purity = votes / np.maximum(total, 1)
        core_share = core_votes / np.maximum(total, 1)
        favored = large & (purity >= 0.65) & (core_share >= 0.25)
        # Use material evidence only if the map actually separates classes.
        if np.any(favored) and np.any(large & (purity <= 0.15)):
            groups = (favored, large & ((purity <= 0.03) | (core_share <= 0.06)))

    mask = Image.new("L", diffuse.size)
    count = 0
    # Keep the working arrays roughly constant in size for 1K to 8K atlases.
    rows = max(1, min(256, 524288 // width))
    for y in range(0, height, rows):
        bottom = min(height, y + rows)
        tile = diffuse.crop((0, y, width, bottom))
        strict, broad, core, _ = _bands(tile, use_alpha)
        chosen = strict
        if groups is not None:
            code = _material_groups(_strip(reference, width, height, y, bottom))
            favored, rejected = groups
            chosen = (core & ~rejected[code]) | (broad & favored[code])
        if padding is not None:
            rgb = np.asarray(tile.convert("RGB"), dtype=np.int16)
            near = np.max(np.abs(rgb - background_color), axis=2) <= 3
            chosen &= ~(near & (np.asarray(_strip(padding, width, height, y, bottom)) > 0))
        count += np.count_nonzero(chosen)
        mask.paste(Image.fromarray(chosen.astype(np.uint8) * 255), (0, y))
    method = "색상·재질" if groups is not None else "디퓨즈 색상"
    if count == 0:
        return mask, Message("피부색 후보를 찾지 못했습니다. 스포이드로 피부를 직접 선택해 주세요.")
    percent = 100 * count / (width * height)
    return mask, Message("{method} 후보 {percent:.1f}% · 옷·장식·빈 UV를 확인하고 빠진 피부를 보정해 주세요.",
                         method=Message(method), percent=percent)
