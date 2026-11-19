"""Store linear skin coverage in an sRGB BC7 DDS and recover the shader's mask values."""
import io
import struct

from PIL import Image, ImageChops
from oilskin_bc7 import dds_header, encode_blocks, require_game_size


def _srgb(v):
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def _linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


TO_SRGB = [round(255 * _srgb(i / 255)) for i in range(256)]
TO_LINEAR = [round(255 * _linear(i / 255)) for i in range(256)]
SRGB_FORMATS = {29, 72, 75, 78, 91, 93, 99}


def _format(data):
    if len(data) < 128 or data[:4] != b"DDS ":
        raise ValueError("Choose a DDS texture.")
    if struct.unpack_from("<I", data, 112)[0] or struct.unpack_from("<I", data, 24)[0] > 1:
        raise ValueError("Choose a single 2D mask texture.")
    if data[84:88] != b"DX10":
        return None
    if len(data) < 148:
        raise ValueError("Incomplete DDS header.")
    fmt, dimension, misc, count, _ = struct.unpack_from("<5I", data, 128)
    if dimension != 3 or misc & 4 or count != 1:
        raise ValueError("Choose a single 2D mask texture.")
    if fmt in (98, 99):
        height, width = struct.unpack_from("<II", data, 12)
        mips = max(1, struct.unpack_from("<I", data, 28)[0])
        if not width or not height or mips > max(width, height).bit_length():
            raise ValueError("Invalid BC7 mask dimensions or mip count.")
        length = 148
        for _ in range(mips):
            length += ((width + 3) // 4) * ((height + 3) // 4) * 16
            width, height = max(1, width // 2), max(1, height // 2)
        if length != len(data):
            raise ValueError("BC7 mask data does not match its mip chain.")
    return fmt


def read_coverage(data, channel=None):
    """Read one channel as linear 8-bit coverage. D3D never gamma-decodes alpha."""
    fmt = _format(data)
    if fmt in (87, 88, 91, 93):
        # Pillow does not expose these DX10 BGR layouts on every supported version.
        height, width, pitch = struct.unpack_from("<III", data, 12)
        pitch = pitch or width * 4
        if not width or not height or pitch < width * 4 or len(data) - 148 < pitch * height:
            raise ValueError("Incomplete BGRA mask texture.")
        with_alpha = fmt in (87, 91)
        raw_mode = "BGRA" if with_alpha else "BGRX"
        img = Image.frombytes("RGBA" if with_alpha else "RGB", (width, height), data[148:148 + pitch * height],
                              "raw", raw_mode, pitch)
    else:
        # Read the stored texels even when Pillow only recognizes the linear twin.
        linear_twin = {29:28, 72:71, 75:74, 78:77}.get(fmt)
        if linear_twin:
            data = data[:128] + struct.pack("<I", linear_twin) + data[132:]
        img = Image.open(io.BytesIO(data))
    with img:
        if channel is None:
            channel = "R" if "R" in img.getbands() else "L"
        if channel not in img.getbands():
            raise ValueError(f"DDS does not have a {channel} channel.")
        band = img.getchannel(channel)
    return band.point(TO_LINEAR) if fmt in SRGB_FORMATS and channel != "A" else band


def dds_bytes(mask):
    """Encode linear coverage; build mips from linear values before encoding RGB."""
    coverage = mask.convert("L") if mask.mode != "L" else mask
    width, height = coverage.size
    require_game_size(width, height)
    result = bytearray(dds_header(width, height, max(width, height).bit_length(), srgb=True, alpha_mode=3))
    while True:
        stored = coverage.point(TO_SRGB)
        rgba = Image.merge("RGBA", (stored, stored, stored, Image.new("L", stored.size, 255)))
        result.extend(encode_blocks(rgba))
        if coverage.size == (1, 1):
            return bytes(result)
        next_size = (max(1, coverage.width // 2), max(1, coverage.height // 2))
        coverage = coverage.resize(next_size, Image.Resampling.BOX)


def selection_payload(mask, effect):
    if effect != "normal":
        return dds_bytes(mask)
    # The normal-only path never binds or installs this mask. Keep selection precision.
    with io.BytesIO() as stream:
        mask.convert("L").save(stream, format="DDS")
        return stream.getvalue()


def game_mask(data):
    """Keep a matching supplied mask, or export a BC7 sRGB copy of its R coverage."""
    if _format(data) == 99:
        with Image.open(io.BytesIO(data)) as img:
            require_game_size(*img.size)
            red = img.getchannel("R")
            if (img.getchannel("A").getextrema() == (255, 255)
                    and ImageChops.difference(red, img.getchannel("G")).getbbox() is None
                    and ImageChops.difference(red, img.getchannel("B")).getbbox() is None):
                return data
    return dds_bytes(read_coverage(data))
