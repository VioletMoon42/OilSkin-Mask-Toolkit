"""Verified Zhu Yuan Bikini ver.1 recipe for the common OilSkin mask tool."""

import hashlib
from pathlib import Path

from PIL import Image, ImageChops

from oilskin_draw_mask import bake_draws, fields, scan_draws, split_sections


INI = "ZhuYuan.ini"
SECTION = "textureoverridezhuyuanbodya"
# The body draw, the optional bare arms, the head-height skin patch and the
# jacket draw (which includes a small piece of exposed skin at each wrist).
DRAW_RANGES = {(113670, 85296), (14724, 1350), (1272, 0), (9075, 208566)}
INPUTS = {
    "ZhuYuanBodyA.ib": "12609c9522366cb36f2743f25dc78337a9671a55841d8be42382d8f8d9c70b64",
    "ZhuYuanBodyTexCoord.buf": "a4200471d61854a0bcbe766e31424198deb08fbda894069f88adea00fa0dc45b",
    "ZhuYuanBodyALightMap.dds": "83b7b04c57dde3eddd3a98fa804d442fb05885ccb1d82528a5f1b82387865f6c",
}


def _chosen_draws(root):
    _, parsed = split_sections(root / INI)
    sections = {name.casefold(): lines for name, lines in parsed}
    bindings = {
        value.casefold().removeprefix("ref ").strip()
        for key, value in fields(sections.get(SECTION, []))
        if key == r"resource\zzmi\lightmap"
    }
    if len(bindings) != 1:
        return []
    filenames = {
        (root / value.strip('"').replace("\\", "/")).resolve()
        for key, value in fields(sections.get(bindings.pop(), [])) if key == "filename"
    }
    if filenames != {(root / "ZhuYuanBodyALightMap.dds").resolve()}:
        return []
    draws = [
        draw for draw in scan_draws(root / INI)
        if draw.section.casefold() == SECTION
        and (draw.count, draw.first) in DRAW_RANGES
    ]
    if len(draws) != len(DRAW_RANGES) or {(d.count, d.first) for d in draws} != DRAW_RANGES:
        return []
    for draw in draws:
        if (draw.base != 0 or not draw.ib or not draw.vb or draw.vb.stride != 24
                or draw.ib.fmt != "DXGI_FORMAT_R32_UINT"
                or draw.ib.path.resolve() != (root / "ZhuYuanBodyA.ib").resolve()
                or draw.vb.path.resolve() != (root / "ZhuYuanBodyTexCoord.buf").resolve()):
            return []
    return draws


def _verified_draws(root):
    if not (root / INI).is_file():
        return []
    for filename, expected in INPUTS.items():
        source = root / filename
        if not source.is_file():
            return []
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                return []
    return _chosen_draws(root)


def matches(root):
    return bool(_verified_draws(Path(root)))


def make_mask(root):
    """Return a 4096-square L mask for the verified body atlas."""
    root = Path(root)
    draws = _verified_draws(root)
    if not draws:
        raise ValueError("Zhu Yuan Bikini ver.1 inputs or draw ranges do not match.")
    # A one-pixel margin includes the centers of subpixel-wide UV triangles.
    coverage = bake_draws(draws, size=4096, pad=1)
    # R=255, G=0, B=13 was checked against the diffuse on the actual UVs.
    # The LightMap marks unused atlas space red too, so restrict it to mesh UVs.
    with Image.open(root / "ZhuYuanBodyALightMap.dds") as light:
        red = light.getchannel("R").point(lambda x: 255 if x == 255 else 0)
        green = light.getchannel("G").point(lambda x: 255 if x == 0 else 0)
        blue = light.getchannel("B").point(lambda x: 255 if x == 13 else 0)
    gate = ImageChops.darker(ImageChops.darker(red, green), blue)
    return ImageChops.darker(coverage, gate)
