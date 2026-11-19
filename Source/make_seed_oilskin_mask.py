"""Regenerate the OilSkin body mask for Seed Agent Bunny Miku v1.102."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import sys

try:
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
except ImportError:
    sys.exit("Install dependencies with: python -m pip install Pillow numpy")

from create_oilskin_body_mask import dds_bytes, read_ini, write_new
from oilskin_ini_patch import _lines


OUTPUT = "Seed_Bunny_OilSkin_Mask.dds"
SIZE = 4096
COVERAGE_SHA256 = "23120364e713157eb6e47fe112030560311b2d38034f03a8ab5c464c0ff877fe"
INPUTS = {
    "0SEED00A.ib": "a3eaa919ab564d059d529adbf1f0ae96289a8ff506a27c339ce0f4ec71d9b37a",
    "0SEED00Texcoord.buf": "8fe0756752accfa5a2887f145a6834ec9e869f55f7b1983c4f909fb66124410a",
    "LightMap.dds": "4c0041cacf2f574803d9895c1d7ffc182bab48a77c6fcd22a2a7eb6426c6e800",
}

# INI name, index count, first index, expected number of skin triangles.
DRAWS = (
    ("CLOTH", 52542, 3, 264),
    ("body", 69954, 436371, 12302),
    ("body0", 70107, 506325, 12353),
    ("body1", 27096, 576432, 9008),
    ("legB", 20436, 675414, 6812),
    ("leg1B", 25806, 649608, 8602),
    ("LB", 55752, 123771, 18584),
)


def check_mod(mod):
    body = mod if (mod / "0SEED.ini").is_file() else mod / "Body"
    ini = body / "0SEED.ini"
    if not ini.is_file():
        raise ValueError("Choose the Seed Agent Bunny Miku v1.102 folder or its Body folder.")
    # Both the original INI and the OilSkin-patched INI retain these draws.
    triples = Counter()
    in_body = False
    for line in _lines(read_ini(ini), False):
        line = line.partition(";")[0].strip()
        if line.startswith("["):
            in_body = line.casefold() == "[textureoverride0seed00a]"
        if in_body:
            match = re.fullmatch(r"drawindexed\s*=\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", line, re.I)
            if match:
                triples[tuple(map(int, match.groups()))] += 1
    for name, count, first, _ in DRAWS:
        if triples[count, first, 0] != 1:
            raise ValueError(f"Expected one {name} draw ({count}, {first}, 0) in {ini.name}.")
    for filename, expected in INPUTS.items():
        with (body / filename).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"{filename} differs from the verified v1.102 input.")
    return body


def material_gate(lightmap):
    with Image.open(lightmap) as image:
        if image.size != (8192, 8192) or image.mode != "RGBA":
            raise ValueError("Expected the 8192 x 8192 Seed RGBA LightMap.")
        red = image.getchannel("R").point(lambda r: 255 if r >= 248 else 0)
        green = image.getchannel("G").point(lambda g: 255 if g <= 5 else 0)
    return np.asarray(ImageChops.darker(red, green))


def sample(image, points):
    height, width = image.shape
    x = np.clip((points[..., 0] * width).astype(int), 0, width - 1)
    y = np.clip((points[..., 1] * height).astype(int), 0, height - 1)
    return image[y, x] != 0


def paint(canvas, triangles):
    target = ImageDraw.Draw(canvas)
    coords = np.clip(np.floor(triangles * SIZE), 0, SIZE - 1).astype(int)
    for triangle in coords.tolist():
        target.polygon([tuple(point) for point in triangle], fill=255)


def make_mask(body):
    # XYZ lives in a different buffer. UV0 is two little-endian half floats
    # starting at byte 4 within each 24-byte texcoord record.
    records = np.fromfile(body / "0SEED00Texcoord.buf", dtype=np.uint8).reshape(-1, 24)
    uv = records[:, 4:8].copy().view("<f2").astype(np.float32)
    indices = np.fromfile(body / "0SEED00A.ib", dtype="<u4")
    gate = material_gate(body / "LightMap.dds")
    skin = Image.new("L", (SIZE, SIZE))
    excluded = Image.new("L", (SIZE, SIZE))
    center_checks = []
    for name, count, first, expected_skin in DRAWS:
        triangles = uv[indices[first:first + count].reshape(-1, 3)]
        centers = triangles.mean(axis=1)
        selected = sample(gate, centers)
        if selected.sum() != expected_skin or not np.all(sample(gate, triangles) == selected[:, None]):
            raise ValueError(f"Unexpected LightMap classification for draw {name}.")
        paint(skin, triangles[selected])
        paint(excluded, triangles[~selected])
        center_checks.append((centers, selected))
        print(f"{name}: {expected_skin:,} / {len(triangles):,} triangles selected")
    # Expand by two pixels at UV seams. Excluded triangles keep priority.
    mask = ImageChops.subtract(skin.filter(ImageFilter.MaxFilter(5)), excluded)
    pixels = np.asarray(mask)
    for centers, selected in center_checks:
        if not np.array_equal(sample(pixels, centers), selected):
            raise ValueError("Mask pixels do not match the expected triangle centers.")
    return mask


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mod", type=Path, help="mod root or Body directory")
    parser.add_argument("-o", "--output", type=Path, default=Path(OUTPUT),
                        help=f"new DDS path (default: ./{OUTPUT})")
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".dds":
            raise ValueError("Choose an output filename ending in .dds.")
        if args.output.exists() or args.output.is_symlink():
            raise FileExistsError(f"Output already exists: {args.output}. Choose a new path with -o.")
        body = check_mod(args.mod)
        mask = make_mask(body)
        if hashlib.sha256(mask.tobytes()).hexdigest() != COVERAGE_SHA256:
            raise ValueError("Skin coverage differs from the reference mask. No file was written.")
        payload = dds_bytes(mask)
        write_new(args.output, payload)
        print(f"Created {args.output.resolve()}\nSHA-256: {hashlib.sha256(payload).hexdigest()}")
    except (OSError, ValueError, NotImplementedError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
