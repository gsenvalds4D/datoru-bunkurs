# Autors: Guntis Šenvalds
# ISO/IEC 18004 QR Code (Byte mode, Error Correction L, Versions 1-5) SVG ģenerators

_VERSIONS = {
    1: (21, 19, 7, None),
    2: (25, 34, 10, 18),
    3: (29, 55, 15, 22),
    4: (33, 80, 20, 26),
    5: (37, 108, 26, 30),
}

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def safe_utf8_truncate(text: str, max_bytes: int) -> str:
    raw_bytes = (text.encode("utf-8") if isinstance(text, str) else text)
    if len(raw_bytes) <= max_bytes:
        return text
    return raw_bytes[:max_bytes].decode("utf-8", errors="ignore")


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_ec(data: list, ec_len: int) -> list:
    gen = [1]
    for i in range(ec_len):
        new_gen = [0] * (len(gen) + 1)
        factor = _GF_EXP[i]
        for j, c in enumerate(gen):
            new_gen[j] ^= c
            new_gen[j + 1] ^= _gf_mul(c, factor)
        gen = new_gen

    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


def _encode_data(raw: bytes) -> tuple:
    ver = 5
    for v in (1, 2, 3, 4, 5):
        if len(raw) + 2 <= _VERSIONS[v][1]:
            ver = v
            break
    size, data_cap, ec_len, align = _VERSIONS[ver]
    payload = safe_utf8_truncate(raw, data_cap - 2)

    bits = [0, 1, 0, 0]
    for b in range(7, -1, -1):
        bits.append((len(payload) >> b) & 1)
    for byte in payload:
        for b in range(7, -1, -1):
            bits.append((byte >> b) & 1)

    max_bits = data_cap * 8
    for _ in range(min(4, max_bits - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = []
    for i in range(0, len(bits), 8):
        val = 0
        for bit in bits[i : i + 8]:
            val = (val << 1) | bit
        codewords.append(val)

    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(codewords) < data_cap:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    full_cw = codewords + _rs_ec(codewords, ec_len)
    out_bits = []
    for cw in full_cw:
        for b in range(7, -1, -1):
            out_bits.append((cw >> b) & 1)
    if ver > 1:
        out_bits.extend([0] * 7)
    return ver, size, align, out_bits


def _build_matrix(size: int, align, bits: list) -> list:
    grid = [[None] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            func[r][c] = True

    def place_finder(r0: int, c0: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    if dr in (-1, 7) or dc in (-1, 7):
                        set_mod(r, c, 0)
                    elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                        set_mod(r, c, 1)
                    else:
                        set_mod(r, c, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    if align is not None:
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                set_mod(align + dr, align + dc, val)

    for i in range(8, size - 8):
        set_mod(6, i, 1 if i % 2 == 0 else 0)
        set_mod(i, 6, 1 if i % 2 == 0 else 0)

    set_mod(size - 8, 8, 1)

    fmt = 0x77C4
    fmt_bits = [(fmt >> i) & 1 for i in range(14, -1, -1)]
    coords1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords2 = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
    for bit, (r, c) in zip(fmt_bits, coords1):
        set_mod(r, c, bit)
    for bit, (r, c) in zip(fmt_bits, coords2):
        set_mod(r, c, bit)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not func[r][c]:
                    b = bits[bit_idx] if bit_idx < len(bits) else 0
                    bit_idx += 1
                    grid[r][c] = b ^ (1 if (r + c) % 2 == 0 else 0)
        upward = not upward
        col -= 2
    return grid


def generate_qr_svg(text: str, pixel_size: int = 96) -> str:
    _, size, align, bits = _encode_data((text.encode("utf-8") if isinstance(text, str) else text))
    grid = _build_matrix(size, align, bits)
    total = size + 4
    rects = []
    for r in range(size):
        for c in range(size):
            if grid[r][c] == 1:
                rects.append(f'<rect x="{c + 2}" y="{r + 2}" width="1" height="1"/>')
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{pixel_size}" height="{pixel_size}" '
        f'viewBox="0 0 {total} {total}" shape-rendering="crispEdges" aria-label="QR kods">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<g fill="#0f172a">{body}</g></svg>'
    )


_raw_generate_qr_svg = generate_qr_svg

def generate_qr_svg(text: str, pixel_size: int = 132) -> str:
    raw = str(text or "https://datoru-bunkurs.onrender.com").strip()
    for max_bytes in (len(raw.encode("utf-8")), 42, 32, 24, 17):
        candidate = raw.encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore")
        try:
            svg = _raw_generate_qr_svg(candidate, pixel_size=pixel_size)
            if svg and "<rect" in svg:
                return svg
        except Exception:
            continue
    return _raw_generate_qr_svg("https://datoru-bunkurs.onrender.com", pixel_size=pixel_size)
