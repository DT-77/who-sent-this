"""Turns a PNG, GIF or JPEG into shades of grey, to look for a QR code in it.

Only what is needed for that, in plain Python. A picture comes from a stranger, so
sizes are checked before anything is unpacked, and there is a limit for the time.
"""

import functools
import math
import struct
import time
import zlib

MAX_DOTS = 6_000_000


class Unreadable(Exception):
    pass


def read(data, end=None):
    """Returns (width, height, one byte for each dot), or None if it can't be read."""
    end = end or time.monotonic() + 5
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return _png(data, end)
        if data[:4] == b"GIF8":
            return _gif(data, end)
        if data[:3] == b"\xff\xd8\xff":
            return _jpeg(data, end)
    except (Unreadable, IndexError, KeyError, ValueError, struct.error, zlib.error):
        pass
    return None


def _check(width, height, end):
    if not width or not height or width * height > MAX_DOTS or time.monotonic() > end:
        raise Unreadable


def grey(width, height, dots, colours):
    """dots has 1 (grey), 2 (grey, alpha), 3 (RGB) or 4 (RGB, alpha) bytes for each dot."""
    if colours == 1:
        return bytes(dots)
    if colours == 2:
        light, alpha = dots[0::2], dots[1::2]
    else:
        light = bytes([(r + g + g + b) >> 2 for r, g, b in
                       zip(dots[0::colours], dots[1::colours], dots[2::colours])])
        alpha = dots[3::4] if colours == 4 else b""
    if alpha and min(alpha) < 255:  # mail programs show it on white
        light = bytes([(v * a + 255 * (255 - a)) // 255 for v, a in zip(light, alpha)])
    return bytes(light)


# --- PNG ---------------------------------------------------------------------------

def _png(data, end):
    at, packed, palette, clear = 8, [], b"", b""
    width = height = depth = kind = 0
    while at + 8 <= len(data):
        size, name = struct.unpack(">I4s", data[at:at + 8])
        part = data[at + 8:at + 8 + size]
        at += size + 12
        if name == b"IHDR":
            width, height, depth, kind, _, _, laced = struct.unpack(">IIBBBBB", part[:13])
            _check(width, height, end)
            if laced or depth not in (1, 2, 4, 8, 16) or kind not in (0, 2, 3, 4, 6):
                raise Unreadable
        elif name == b"PLTE":
            palette = part[:768]
        elif name == b"tRNS":
            clear = part[:256]
        elif name == b"IDAT":
            packed.append(part)
        elif name == b"IEND":
            break
    colours = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
    line = (width * colours * depth + 7) // 8
    whole = (line + 1) * height
    raw = zlib.decompressobj().decompress(b"".join(packed), whole)  # never more than it should have
    if len(raw) < whole:
        raw += bytes(whole - len(raw))
    step = max(1, colours * depth // 8)
    rows, last = [], bytearray(line)
    for y in range(height):
        if not y & 31 and time.monotonic() > end:
            raise Unreadable
        start = y * (line + 1)
        last = unfilter(raw[start], bytearray(raw[start + 1:start + 1 + line]), last, step)
        rows.append(last)
    if depth == 16:
        rows = [row[0::2] for row in rows]
    if depth < 8:
        table = [bytes((byte >> shift) & ((1 << depth) - 1) for shift in range(8 - depth, -1, -depth))
                 for byte in range(256)]
        rows = [b"".join([table[byte] for byte in row])[:width] for row in rows]
        if kind == 0:
            scale = bytes(min(255, v * 255 // ((1 << depth) - 1)) for v in range(256))
            rows = [row.translate(scale) for row in rows]
    dots = b"".join(rows)
    if kind == 3:
        return width, height, _coloured(dots, palette, clear)
    return width, height, grey(width, height, dots, colours)


def _coloured(dots, palette, clear=b""):
    count = len(palette) // 3
    colours = b"".join(palette[i * 3:i * 3 + 3] + bytes([clear[i] if i < len(clear) else 255]) for i in range(count))
    shades = grey(count, 1, colours, 4) if count else b""
    return dots.translate(shades.ljust(256, b"\xff")[:256])


def unfilter(kind, row, above, step):
    size = len(row)
    if kind == 1:
        for i in range(step, size):
            row[i] = (row[i] + row[i - step]) & 255
    elif kind == 2:
        row = bytearray([(a + b) & 255 for a, b in zip(row, above)])
    elif kind == 3:
        for i in range(size):
            row[i] = (row[i] + ((row[i - step] if i >= step else 0) + above[i] >> 1)) & 255
    elif kind == 4:
        for i in range(min(step, size)):
            row[i] = (row[i] + above[i]) & 255
        for i in range(step, size):
            a, b, c = row[i - step], above[i], above[i - step]
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - c - c)
            row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
    elif kind:
        raise Unreadable
    return row


# --- GIF ---------------------------------------------------------------------------

def _gif(data, end):
    flags = data[10]
    at = 13
    palette = b""
    if flags & 128:
        palette = data[at:at + 3 * (2 << (flags & 7))]
        at += len(palette)
    clear = -1
    while data[at] == 0x21:  # notes about time and transparent dots
        if data[at + 1] == 0xF9 and data[at + 3] & 1:
            clear = data[at + 6]
        at += 2
        while data[at]:
            at += data[at] + 1
        at += 1
    if data[at] != 0x2C:
        raise Unreadable
    width, height, flags = struct.unpack("<HHB", data[at + 5:at + 10])
    _check(width, height, end)
    at += 10
    if flags & 128:
        palette = data[at:at + 3 * (2 << (flags & 7))]
        at += len(palette)
    least = data[at]
    at += 1
    pieces = []
    while at < len(data) and data[at]:
        pieces.append(data[at + 1:at + 1 + data[at]])
        at += data[at] + 1
    dots = _unpack_gif(b"".join(pieces), least, width * height, end)
    if flags & 64:
        order = [y for first, step in ((0, 8), (4, 8), (2, 4), (1, 2)) for y in range(first, height, step)]
        rows = [b""] * height
        for number, y in enumerate(order):
            rows[y] = dots[number * width:(number + 1) * width]
        dots = b"".join(rows)
    seen = bytes(0 if i == clear else 255 for i in range(len(palette) // 3)) if clear >= 0 else b""
    return width, height, _coloured(dots, palette, seen)


def _unpack_gif(data, least, want, end):
    if not 1 < least < 9:
        raise Unreadable
    stop = (1 << least) + 1
    start = [bytes([i]) for i in range(1 << least)] + [b"", b""]
    words, size, last = list(start), least + 1, b""
    out, have, bits, held = [], 0, 0, 0
    for count, byte in enumerate(data):
        bits |= byte << held
        held += 8
        while held >= size:
            code = bits & ((1 << size) - 1)
            bits >>= size
            held -= size
            if code == stop - 1:
                words, size, last = list(start), least + 1, b""
                continue
            if code == stop:
                return b"".join(out).ljust(want, b"\0")[:want]
            if code < len(words):
                word = words[code]
                if last and len(words) < 4096:
                    words.append(last + word[:1])
            elif last:
                word = last + last[:1]
                if len(words) < 4096:
                    words.append(word)
            else:
                raise Unreadable
            out.append(word)
            have += len(word)
            last = word
            if len(words) == 1 << size and size < 12:
                size += 1
        if have >= want or not count & 4095 and time.monotonic() > end:
            break
    return b"".join(out).ljust(want, b"\0")[:want]


# --- JPEG, the normal kind ------------------------------------------------------------

ZIGZAG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7,
          14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39,
          46, 53, 60, 61, 54, 47, 55, 62, 63]


@functools.lru_cache(4)
def _waves(size):
    """What each of the 64 numbers of a square adds to its dots. size is 8, 4 or 2: smaller is faster."""
    half = math.sqrt(0.5)
    wave = [[(half if u == 0 else 1) * math.cos((2 * (x + 0.5) * 8 / size) * u * math.pi / 16) / 2 for x in range(size)]
            for u in range(8)]
    return [[wave[v][y] * wave[u][x] for y in range(size) for x in range(size)]
            if u < size and v < size else None for v in range(8) for u in range(8)]


def _codes(counts, symbols):
    """For the next 16 bits: which symbol comes, and how many bits it takes."""
    table, code, number = [0] * 65536, 0, 0
    for length in range(1, 17):
        for _ in range(counts[length - 1]):
            room = 1 << (16 - length)
            begin = code << (16 - length)
            table[begin:begin + room] = [length << 8 | symbols[number]] * room
            code += 1
            number += 1
        code <<= 1
    if len(table) != 65536:
        raise Unreadable
    return table


def _jpeg(data, end):
    at, scales, codes, parts, every = 2, {}, {}, [], 0
    width = height = 0
    while True:
        while data[at] == 255 and data[at + 1] == 255:
            at += 1
        mark, size = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
        if data[at] != 255:
            raise Unreadable
        part = data[at + 4:at + 2 + size]
        at += 2 + size
        if mark == 0xDB:
            while part:
                wide = part[0] >> 4
                numbers = struct.unpack(">64H", part[1:129]) if wide else part[1:65]
                scales[part[0] & 15] = [numbers[i] for i in range(64)]
                part = part[129 if wide else 65:]
        elif mark == 0xC4:
            while part:
                total = sum(part[1:17])
                codes[part[0]] = _codes(part[1:17], part[17:17 + total])
                part = part[17 + total:]
        elif mark in (0xC0, 0xC1):
            height, width, count = struct.unpack(">HHB", part[1:6])
            _check(width, height, end)
            parts = [[part[6 + i * 3], part[7 + i * 3] >> 4, part[7 + i * 3] & 15, part[8 + i * 3]] for i in range(count)]
        elif 0xC2 <= mark <= 0xCF:
            raise Unreadable
        elif mark == 0xDD:
            every = struct.unpack(">H", part[:2])[0]
        elif mark == 0xDA:
            break
    if not parts or part[0] != len(parts):
        raise Unreadable
    if len(parts) == 1:
        parts[0][1:3] = [1, 1]
    which = {part[1 + i * 2]: part[2 + i * 2] for i in range(part[0])}
    most_x, most_y = max(p[1] for p in parts), max(p[2] for p in parts)
    if parts[0][1:3] != [most_x, most_y] or not 0 < most_x * most_y <= 16:
        raise Unreadable
    small = 8 if width * height < 700_000 else 4 if width * height < 2_500_000 else 2
    waves = _waves(small)
    scale = scales[parts[0][3]]
    waves = [(waves[z], scale[i]) if waves[z] else None for i, z in enumerate(ZIGZAG)]
    across = -(-width // (8 * most_x))
    down = -(-height // (8 * most_y))
    line = across * most_x * small
    out = [None] * (down * most_y * small)
    plan = [(i, x, y, codes[which[p[0]] >> 4], codes[16 | which[p[0]] & 15])
            for i, p in enumerate(parts) for y in range(p[2]) for x in range(p[1])]
    before, bits, held = [0] * len(parts), 0, 0
    data = data[at:] + b"\xff\xd9" * 8
    at, left = 0, every
    for row in range(down):
        if time.monotonic() > end:
            raise Unreadable
        squares = [[b""] * (across * most_x) for _ in range(most_y)]
        for column in range(across):
            if every and not left:
                at = data.index(b"\xff", at)
                while not 0xD0 <= data[at + 1] <= 0xD7:
                    at = data.index(b"\xff", at + 1)
                at += 2
                before, bits, held, left = [0] * len(parts), 0, 0, every
            left -= 1
            for i, x, y, dc, ac in plan:
                number, dots = 0, None
                while number < 64:
                    while held < 32:  # enough for one code and its value
                        byte = data[at]
                        if byte == 255:
                            if data[at + 1]:
                                byte = 0  # a mark: the end of this piece
                            else:
                                at += 2
                        else:
                            at += 1
                        bits = (bits << 8 | byte) & 0xFFFFFFFFFFFF
                        held += 8
                    found = (ac if number else dc)[bits >> held - 16 & 65535]
                    held -= found >> 8
                    if not found:
                        raise Unreadable
                    length = found & 15
                    if number:
                        number += found >> 4 & 15
                        if not length:
                            if found & 255 != 0xF0:
                                break
                            number += 1
                            continue
                    held -= length
                    value = bits >> held & (1 << length) - 1
                    if length and not value >> length - 1:
                        value -= (1 << length) - 1
                    if not number:
                        before[i] += value
                        if not i:
                            dots = [before[0] * scale[0] / 8 + 128] * (small * small)
                    elif not i and number < 64 and waves[number]:
                        wave, times = waves[number]
                        value *= times
                        dots = [d + value * w for d, w in zip(dots, wave)]
                    number += 1
                if not i:
                    squares[y][column * most_x + x] = bytes([0 if d < 0 else 255 if d > 255 else int(d) for d in dots])
        for y, squad in enumerate(squares):
            for inner in range(small):
                out[(row * most_y + y) * small + inner] = b"".join([s[inner * small:(inner + 1) * small] for s in squad])
    keep_x, keep_y = width * small // 8, height * small // 8
    return keep_x, keep_y, b"".join(r[:keep_x] for r in out[:keep_y]) if line >= keep_x else b""
