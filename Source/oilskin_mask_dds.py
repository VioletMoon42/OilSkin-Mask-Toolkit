"""Store linear skin coverage in an sRGB BC7 DDS and recover the shader's mask values."""
import io
import struct

from PIL import Image, ImageChops
from oilskin_bc7 import (dds_header, dds_header_bc4, decode_bc4_blocks,
                         encode_bc4_blocks, encode_blocks, require_game_size)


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
    fourcc = data[84:88]
    if fourcc in (b"BC4U", b"ATI1"):
        height, width = struct.unpack_from("<II", data, 12)
        mips = max(1, struct.unpack_from("<I", data, 28)[0])
        if not width or not height or mips > max(width, height).bit_length():
            raise ValueError("Invalid BC4 mask dimensions or mip count.")
        return "BC4_FOURCC"
    if fourcc != b"DX10":
        return None
    if len(data) < 148:
        raise ValueError("Incomplete DDS header.")
    fmt, dimension, misc, count, _ = struct.unpack_from("<5I", data, 128)
    if dimension != 3 or misc & 4 or count != 1:
        raise ValueError("Choose a single 2D mask texture.")
    if fmt in (80, 98, 99):
        block_bytes = 8 if fmt == 80 else 16
        height, width = struct.unpack_from("<II", data, 12)
        mips = max(1, struct.unpack_from("<I", data, 28)[0])
        if not width or not height or mips > max(width, height).bit_length():
            raise ValueError("Invalid BC4 mask dimensions or mip count." if fmt == 80
                             else "Invalid BC7 mask dimensions or mip count.")
        length = 148
        for _ in range(mips):
            length += ((width + 3) // 4) * ((height + 3) // 4) * block_bytes
            width, height = max(1, width // 2), max(1, height // 2)
        if length != len(data):
            raise ValueError("BC4 mask data does not match its mip chain." if fmt == 80
                             else "BC7 mask data does not match its mip chain.")
    return fmt


def read_coverage(data, channel=None):
    """Read one channel as linear 8-bit coverage. D3D never gamma-decodes alpha or BC4_UNORM."""
    fmt = _format(data)
    if fmt in (80, "BC4_FOURCC"):
        height, width = struct.unpack_from("<II", data, 12)
        offset = 148 if fmt == 80 else 128
        if channel not in (None, "R", "L"):
            if channel == "A":
                return Image.new("L", (width, height), 255)
            if channel in ("G", "B"):
                return Image.new("L", (width, height), 0)
            raise ValueError(f"DDS does not have a {channel} channel.")
        return Image.fromarray(decode_bc4_blocks(data[offset:], width, height), "L")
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
    """Encode linear coverage into BC7_UNORM_SRGB; build mips from linear values before encoding RGB."""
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


def scaled_mask_size(width, height, max_dim=2048, *, half_res=False, min_dim=256):
    """Keep aspect ratio and 4-texel alignment with optional half-resolution downscale and max_dim cap."""
    require_game_size(width, height)
    tw, th = float(width), float(height)
    if half_res and max(width, height) > min_dim:
        half_scale = max(0.5, float(min_dim) / float(max(width, height)))
        tw *= half_scale
        th *= half_scale
    if max_dim and max(tw, th) > max_dim:
        cap_scale = float(max_dim) / float(max(tw, th))
        tw *= cap_scale
        th *= cap_scale
    if round(tw) == width and round(th) == height:
        return width, height
    nw = max(4, int(round(tw / 4.0)) * 4)
    nh = max(4, int(round(th / 4.0)) * 4)
    return nw, nh


def dds_bytes_bc4(mask, *, max_dim=0, half_res=False):
    """Encode linear 8-bit coverage directly into linear BC4_UNORM with a full mip chain."""
    coverage = mask.convert("L") if mask.mode != "L" else mask
    width, height = coverage.size
    nw, nh = scaled_mask_size(width, height, max_dim=max_dim, half_res=half_res)
    if (nw, nh) != (width, height):
        coverage = coverage.resize((nw, nh), Image.Resampling.BOX)
        width, height = nw, nh
    result = bytearray(dds_header_bc4(width, height, max(width, height).bit_length()))
    while True:
        result.extend(encode_bc4_blocks(coverage))
        if coverage.size == (1, 1):
            return bytes(result)
        next_size = (max(1, coverage.width // 2), max(1, coverage.height // 2))
        coverage = coverage.resize(next_size, Image.Resampling.BOX)


def optimize_mask_bytes(data, *, max_dim=2048, half_res=False):
    """Convert any supported mask DDS into a mipmapped BC4_UNORM mask capped at max_dim.

    Idempotent when half_res=False: if data is already a full-mip DX10 BC4_UNORM within max_dim, returns data unchanged.
    """
    fmt = _format(data)
    old_h, old_w = struct.unpack_from("<II", data, 12)
    old_mips = max(1, struct.unpack_from("<I", data, 28)[0])
    new_w, new_h = scaled_mask_size(old_w, old_h, max_dim=max_dim, half_res=half_res)
    full_mips = max(new_w, new_h).bit_length()
    old_fmt_name = ("BC4_UNORM" if fmt in (80, "BC4_FOURCC") else
                    "BC7_UNORM_SRGB" if fmt == 99 else
                    "BC7_UNORM" if fmt == 98 else f"DXGI_{fmt}" if fmt else "LEGACY_DDS")
    if fmt == 80 and (old_w, old_h) == (new_w, new_h) and old_mips == full_mips:
        return data, dict(changed=False, old_format=old_fmt_name, new_format="BC4_UNORM",
                          old_width=old_w, old_height=old_h, new_width=new_w, new_height=new_h,
                          old_bytes=len(data), new_bytes=len(data))
    cov = read_coverage(data)
    if (new_w, new_h) != cov.size:
        cov = cov.resize((new_w, new_h), Image.Resampling.BOX)
    out = dds_bytes_bc4(cov)
    return out, dict(changed=(out != data), old_format=old_fmt_name, new_format="BC4_UNORM",
                     old_width=old_w, old_height=old_h, new_width=new_w, new_height=new_h,
                     old_bytes=len(data), new_bytes=len(out))


def selection_payload(mask, effect, *, max_dim=2048, half_res=True):
    if effect == "mask":
        return dds_bytes_bc4(mask, max_dim=max_dim, half_res=half_res)
    # Keep full atlas resolution in memory when detail normal is requested (`normal` or `both`);
    # `make_plan` exports the half-res BC4 mask DDS for `both` while feeding full-res coverage to normal detail!
    with io.BytesIO() as stream:
        mask.convert("L").save(stream, format="DDS")
        return stream.getvalue()


def game_mask(data, *, max_dim=2048, half_res=False):
    """Keep a matching supplied BC4_UNORM mask, or export an optimized BC4_UNORM copy of its R coverage."""
    out, _ = optimize_mask_bytes(data, max_dim=max_dim, half_res=half_res)
    return out
