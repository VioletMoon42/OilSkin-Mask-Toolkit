"""BC7 DDS writer for OilSkin, using only the toolkit's existing NumPy and Pillow.

Input channel bytes are already in their intended encoding. The sRGB flag labels
the DDS; it deliberately does not transform coverage, normals, or alpha.
Packing follows Microsoft's BC7 Mode Reference (modes 3, 4, 5 and 6).
"""
import struct

import numpy as np
from PIL import Image


_WEIGHTS2 = np.array([0, 21, 43, 64], dtype=np.int32)
_WEIGHTS3 = np.array([0, 9, 18, 27, 37, 46, 55, 64], dtype=np.int32)
_WEIGHTS4 = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64], dtype=np.int32)


def _solid_endpoint_table():
    # Mode 5's 7-bit RGB endpoints miss some byte values. A constant index of
    # one interpolates two nearby endpoints to reproduce *every* solid color.
    q = np.arange(128, dtype=np.int32)
    e = (q << 1) | (q >> 6)
    decoded = (43 * e[:, None] + 21 * e[None, :] + 32) >> 6
    distance = np.abs(e[:, None] - e[None, :])
    order = np.argsort(distance, axis=None, kind="stable")
    _, first = np.unique(decoded.ravel()[order], return_index=True)
    return np.column_stack(np.unravel_index(order[first], decoded.shape))


_SOLID_ENDPOINTS = _solid_endpoint_table()


def _rgba(image):
    if isinstance(image, Image.Image):
        image = image.convert("RGBA") if image.mode != "RGBA" else image
    pixels = np.asarray(image)
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] != 4 or min(pixels.shape[:2]) < 1:
        raise ValueError("Expected a nonempty H x W x 4 uint8 array or Pillow image.")
    return pixels


def _pack(fields, count):
    """Write little-endian BC7 fields across two 64-bit words per block."""
    words = np.zeros((count, 2), dtype="<u8")
    pos = 0
    for value, bits in fields:
        value = np.asarray(value, dtype=np.uint64)
        word, shift = divmod(pos, 64)
        words[:, word] |= value << np.uint64(shift)
        if shift + bits > 64:
            words[:, word + 1] |= value >> np.uint64(64 - shift)
        pos += bits
    assert pos == 128
    return words.view(np.uint8)


def _index_field(indices, bits):
    # The anchor texel (0,0) omits its high index bit.
    shifts = np.maximum(0, np.arange(16) * bits - 1).astype(np.uint64)
    return np.bitwise_or.reduce(indices.astype(np.uint64) << shifts, axis=1)


def _pack5(q0, q1, colors, alpha, rotation):
    endpoints = [(v[:, c], 7 if c < 3 else 8) for c in range(4) for v in (q0, q1)]
    return _pack([(32, 6), (rotation, 2), *endpoints, (_index_field(colors, 2), 31),
                  (_index_field(alpha, 2), 31)], len(q0))


def _pack6(q0, q1, parity0, parity1, indices):
    endpoints = [(v[:, c], 7) for c in range(4) for v in (q0, q1)]
    return _pack([(64, 7), *endpoints, (parity0, 1), (parity1, 1),
                  (_index_field(indices, 4), 63)], len(q0))


def _point_range(values):
    """Pick endpoint colors on the line through the largest channel variation."""
    center = values.mean(axis=1, dtype=np.float32)
    offset = values - center[:, None]
    axis = np.argmax(np.sum(offset * offset, axis=1), axis=1)
    major = np.take_along_axis(offset, axis[:, None, None], axis=2)
    direction = np.sum(offset * major, axis=1)
    projection = np.sum(offset * direction[:, None], axis=2)
    extent = np.sum(direction * direction, axis=1)
    extent[extent == 0] = 1
    scale = projection / extent[:, None]
    lo = center + scale.min(axis=1)[:, None] * direction
    hi = center + scale.max(axis=1)[:, None] * direction
    return np.clip(lo, 0, 255), np.clip(hi, 0, 255)


def _fit(values, low, high, weights):
    low = low.astype(np.int32)
    direction = high.astype(np.int32) - low
    counts = np.maximum(1, np.sum(direction * direction, axis=1, dtype=np.int32))
    dots = np.sum((values - low[:, None]) * direction[:, None], axis=2, dtype=np.int32)
    indices = np.clip(np.rint(dots * ((len(weights)-1) / counts[:, None])), 0, len(weights)-1).astype(np.uint8)
    decoded = low[:, None] + ((direction[:, None] * weights[indices, None] + 32) >> 6)
    delta = decoded - values
    return indices, np.sum(delta * delta, axis=(1, 2), dtype=np.int64)


def _anchor(q0, q1, indices, max_index, anchor=0):
    flip = indices[:, anchor] > max_index // 2
    return (np.where(flip[:, None], q1, q0), np.where(flip[:, None], q0, q1),
            np.where(flip[:, None], max_index - indices, indices), flip)


def _quantize6(endpoint, alphas):
    # P-bits are shared by four endpoint channels. Keep uniformly transparent
    # and opaque alpha exact even when a neighbouring RGB byte wants the opposite parity.
    q0 = np.clip(np.rint(endpoint / 2), 0, 127).astype(np.int32)
    q1 = np.clip(np.rint((endpoint - 1) / 2), 0, 127).astype(np.int32)
    err0 = np.sum((q0 * 2 - endpoint)**2, axis=1)
    err1 = np.sum((q1 * 2 + 1 - endpoint)**2, axis=1)
    parity = np.where(alphas.min(axis=1) == 255, 1,
                      np.where(alphas.max(axis=1) == 0, 0, err1 < err0)).astype(np.uint8)
    return np.where(parity[:, None], q1, q0), parity


def _mode6(blocks):
    lo, hi = _point_range(blocks)
    q0, p0 = _quantize6(lo, blocks[:, :, 3])
    q1, p1 = _quantize6(hi, blocks[:, :, 3])
    idx, err = _fit(blocks, 2*q0 + p0[:, None], 2*q1 + p1[:, None], _WEIGHTS4)
    q0, q1, idx, flip = _anchor(q0, q1, idx, 15)
    return _pack6(q0,q1,np.where(flip,p1,p0),np.where(flip,p0,p1),idx),err


def _gray_mask4(blocks):
    # Mode 4 with index selector 1 gives RGB eight coverage levels and leaves
    # alpha independently opaque. Both black and white endpoints are exact.
    red = blocks[:,:,0:1]
    lo = np.rint(red.min(axis=1)*(31/255)).astype(np.int32)
    hi = np.rint(red.max(axis=1)*(31/255)).astype(np.int32)
    idx,err = _fit(red,(lo << 3) | (lo >> 2),(hi << 3) | (hi >> 2),_WEIGHTS3)
    lo,hi,idx,_ = _anchor(lo,hi,idx,7)
    endpoints = [(lo[:,0],5),(hi[:,0],5)] * 3
    fields = [(16,5),(0,2),(1,1),*endpoints,(63,6),(63,6),(0,31),(_index_field(idx,3),47)]
    return _pack(fields,len(blocks)),3*err


def _mode5(blocks, rotation):
    # A rotation gives R, G, or B the separately indexed alpha plane.
    order = [0, 1, 2, 3]
    if rotation:
        order[rotation-1], order[3] = 3, rotation-1
    rotated = blocks[:, :, order]
    colors, alpha = rotated[:, :, :3], rotated[:, :, 3:]
    lo, hi = _point_range(colors)
    q0 = np.rint(lo * (127/255)).astype(np.int32)
    q1 = np.rint(hi * (127/255)).astype(np.int32)
    ci, ce = _fit(colors, (q0 << 1) | (q0 >> 6), (q1 << 1) | (q1 >> 6), _WEIGHTS2)
    q0, q1, ci, _ = _anchor(q0, q1, ci, 3)
    a0, a1 = alpha.min(axis=1), alpha.max(axis=1)
    ai, ae = _fit(alpha, a0, a1, _WEIGHTS2)
    a0, a1, ai, _ = _anchor(a0, a1, ai, 3)
    return _pack5(np.column_stack((q0,a0)),np.column_stack((q1,a1)),ci,ai,rotation),ce+ae


def _packed_normal3(blocks, partition):
    # Mode 3 has implicit opaque alpha and 8-bit RGB endpoints. Two subsets
    # with independently fitted direction lines can keep a flat B exact.
    masks = {0:0xcccc, 13:0xff00, 32:0xaaaa, 33:0xf0f0}
    second = ((masks[partition] >> np.arange(16)) & 1) != 0
    indices = np.zeros((len(blocks),16),np.uint8)
    endpoints = []
    pbits = []
    errors = np.zeros(len(blocks),np.int64)
    # These four balanced patterns all have subset anchors at texels 0 and 15.
    for columns, anchor in ((~second,0),(second,7)):
        rgb = blocks[:,columns,:3]
        parity = (rgb[:,0,2] & 1).astype(np.int32)
        lo,hi = _point_range(rgb)
        q0 = np.rint((lo-parity[:,None])/2).clip(0,127).astype(np.int32)
        q1 = np.rint((hi-parity[:,None])/2).clip(0,127).astype(np.int32)
        idx,err = _fit(rgb,2*q0+parity[:,None],2*q1+parity[:,None],_WEIGHTS2)
        q0,q1,idx,_ = _anchor(q0,q1,idx,3,anchor=anchor)
        indices[:,columns] = idx
        errors += err
        endpoints.extend((q0,q1))
        pbits.extend((parity,parity))
    fields = [(8,4),(partition,6)] + [(q[:,c],7) for c in range(3) for q in endpoints]
    fields.extend((p,1) for p in pbits)
    fields.append((_index_field(indices,2),30))  # final texel's high bit is already zero
    return _pack(fields,len(blocks)),errors


def _batch(blocks):
    output = np.empty((len(blocks), 16), np.uint8)
    solid = np.all(blocks == blocks[:, :1], axis=(1,2))
    if solid.any():
        rgba = blocks[solid, 0]
        q = _SOLID_ENDPOINTS[rgba[:, :3]]
        ones = np.ones((len(rgba),16), np.uint8)
        output[solid] = _pack5(np.column_stack((q[:,:,0],rgba[:,3])),
                               np.column_stack((q[:,:,1],rgba[:,3])),ones,ones*0,0)
    if solid.all():
        return output
    varying = blocks[~solid]
    best, error = _mode6(varying)
    gray = np.all(varying[:,:,0:1] == varying[:,:,1:3], axis=(1,2))
    mask = gray & np.all(varying[:,:,3] == 255, axis=1)
    flat_normal = (~gray & np.all(varying[:,:,2] == varying[:,:1,2], axis=1)
                   & np.all(varying[:,:,3] == 255,axis=1))
    # Mode 6 cannot represent opaque black at its endpoint (shared p-bit).
    # Give black mask texels a hard guarantee through mode 5 with separate alpha.
    needs_black = mask & np.any(varying[:,:,0] == 0, axis=1)
    blue = varying[:,0,2]
    mode5_exact_blue = (blue & 1) == (blue >> 7)
    error[needs_black | (flat_normal & ((blue & 1) == 0))] = np.iinfo(np.int64).max
    if mask.any():
        chosen = np.flatnonzero(mask)
        packed,score = _gray_mask4(varying[chosen])
        better = score < error[chosen]
        best[chosen[better]] = packed[better]
        error[chosen[better]] = score[better]
    for rotation in (0, 1, 2, 3):
        eligible = error > 0
        if rotation:
            eligible &= ~mask
        if rotation != 3:
            eligible &= ~flat_normal | mode5_exact_blue
        eligible = np.flatnonzero(eligible)
        if not len(eligible):
            continue
        packed, score = _mode5(varying[eligible],rotation)
        better = score < error[eligible]
        best[eligible[better]] = packed[better]
        error[eligible[better]] = score[better]
    if flat_normal.any():
        # A flat even B (in particular neutral 128) is not generally a legal
        # mode-5 RGB endpoint. These two candidates keep packed B and A exact.
        for partition in (0,13,32,33):
            chosen = np.flatnonzero(flat_normal & (error > (0 if partition == 0 else 128)))
            if not len(chosen):
                break
            packed,score = _packed_normal3(varying[chosen],partition)
            better = score < error[chosen]
            best[chosen[better]] = packed[better]
            error[chosen[better]] = score[better]
    output[~solid] = best
    return output


def encode_blocks(rgba):
    """Return row-major 4x4 BC7 blocks; short edges repeat the last valid texel."""
    pixels = _rgba(rgba)
    height, width = pixels.shape[:2]
    columns = (width+3)//4
    output = bytearray()
    # Limit temporary storage for large textures and for very tall strips of sparse blocks.
    band_rows = 4 * max(1, 4096//columns)
    for y in range(0,height,band_rows):
        band = pixels[y:y+band_rows]
        if band.shape[0]%4 or width%4:
            band = np.pad(band, ((0,(-band.shape[0])%4),(0,(-width)%4),(0,0)), mode="edge")
        blocks = band.reshape(-1,4,columns,4,4).transpose(0,2,1,3,4).reshape(-1,16,4)
        output.extend(_batch(blocks).tobytes())
    return bytes(output)


def dds_header(width, height, mip_count=1, *, srgb=False, alpha_mode=0):
    if min(width,height)<1 or not 1 <= mip_count <= max(width,height).bit_length():
        raise ValueError("Invalid BC7 texture dimensions or mip count.")
    if alpha_mode not in (0,1,2,3,4):
        raise ValueError("Invalid DDS alpha mode.")
    flags = 0x81007 | (0x20000 if mip_count>1 else 0)
    caps = 0x1000 | (0x400008 if mip_count>1 else 0)
    length = ((width+3)//4) * ((height+3)//4) * 16
    return struct.pack("<4s36I",b"DDS ",124,flags,height,width,length,0,mip_count,*([0]*11),
                       32,4,int.from_bytes(b"DX10","little"),0,0,0,0,0,caps,0,0,0,0,
                       99 if srgb else 98,3,0,1,alpha_mode)


def require_game_size(width, height):
    """Validate the top mip only. Subsequent levels may be smaller than a BC block."""
    if min(width, height) < 1 or width % 4 or height % 4:
        raise ValueError(f"BC7 textures for the game require a width and height divisible by 4; got {width} x {height}.")


def encode_dds(levels, *, srgb=False, alpha_mode=0):
    """Encode supplied mip levels. Color conversion and mip filtering belong to the caller."""
    payload = bytearray()
    count = 0
    for level in levels:
        rgba = _rgba(level)
        height, width = rgba.shape[:2]
        if count == 0:
            base = width, height
        elif (width,height) != (max(1,base[0] >> count),max(1,base[1] >> count)):
            raise ValueError("Invalid BC7 mip chain.")
        payload.extend(encode_blocks(rgba))
        count += 1
    if not count:
        raise ValueError("A BC7 texture requires at least one level.")
    return dds_header(*base,count,srgb=srgb,alpha_mode=alpha_mode)+payload
