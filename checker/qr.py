"""Finds QR codes in a picture and reads them, in plain Python.

Made for pictures in emails: drawn by a computer, straight, or turned, or with a logo
in the middle. It isn't made for photos taken from the side. ISO/IEC 18004 describes the code.
"""

import re
import time

from . import pictures

MAX_CODES = 4

# For each of the 40 sizes: letters for repair in one block, and the number of blocks.
REPAIR = {
    "L": ([7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30,
           30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
          [1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19,
           19, 20, 21, 22, 24, 25]),
    "M": ([10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28,
           28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28],
          [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33,
           35, 37, 38, 40, 43, 45, 47, 49]),
    "Q": ([13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30,
           30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
          [1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43,
           45, 48, 51, 53, 56, 59, 62, 65, 68]),
    "H": ([17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30,
           30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
          [1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51,
           54, 57, 60, 63, 66, 70, 74, 77, 81]),
}
MASKS = [lambda x, y: (x + y) % 2, lambda x, y: y % 2, lambda x, y: x % 3, lambda x, y: (x + y) % 3,
         lambda x, y: (x // 3 + y // 2) % 2, lambda x, y: x * y % 2 + x * y % 3,
         lambda x, y: (x * y % 2 + x * y % 3) % 2, lambda x, y: ((x + y) % 2 + x * y % 3) % 2]
LETTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"


class Broken(Exception):
    pass


# --- numbers for the repair (Reed and Solomon) ---------------------------------------

POWER, LOG = [0] * 512, [0] * 256
_value = 1
for _i in range(255):
    POWER[_i] = POWER[_i + 255] = _value
    LOG[_value] = _i
    _value = _value << 1 ^ (0x11D if _value & 128 else 0)


def _times(a, b):
    return POWER[LOG[a] + LOG[b]] if a and b else 0


def _at(numbers, x):
    """The value of a polynomial, highest power first."""
    total = 0
    for number in numbers:
        total = _times(total, x) ^ number
    return total


def repair(block, extra):
    """Puts wrong letters right, or raises Broken. The last `extra` letters are for the repair."""
    signs = [_at(block, POWER[i]) for i in range(extra)]
    if not any(signs):
        return block[:-extra]
    # Berlekamp and Massey: the shortest rule that explains the signs. Lowest power first.
    rule, old, length, gap, last = [1], [1], 0, 1, 1
    for i in range(extra):
        off = signs[i]
        for j in range(1, length + 1):
            off ^= _times(rule[j] if j < len(rule) else 0, signs[i - j])
        if not off:
            gap += 1
            continue
        part = _times(off, POWER[255 - LOG[last]])
        new = rule + [0] * max(0, len(old) + gap - len(rule))
        for j, number in enumerate(old):
            new[j + gap] ^= _times(part, number)
        if 2 * length <= i:
            length, old, last, gap = i + 1 - length, rule, off, 1
        else:
            gap += 1
        rule = new
    places = [i for i in range(len(block)) if not _at(rule[::-1], POWER[(255 - i) % 255])]
    if length * 2 > extra or len(places) != length:
        raise Broken
    size = [0] * extra
    for i, a in enumerate(signs):
        for j, b in enumerate(rule[:extra - i]):
            size[i + j] ^= _times(a, b)
    slope = [rule[i] if i % 2 else 0 for i in range(len(rule))][1:]
    fixed = list(block)
    for i in places:
        x, back = POWER[i], POWER[(255 - i) % 255]
        under = _at(slope[::-1], back)
        if not under:
            raise Broken
        fixed[-1 - i] ^= _times(x, _times(_at(size[::-1], back), POWER[255 - LOG[under]]))
    if any(_at(fixed, POWER[i]) for i in range(extra)):
        raise Broken
    return fixed[:-extra]


# --- from squares to text ------------------------------------------------------------

def _centres(version):
    """Where the small squares are that help to find the lines."""
    if version == 1:
        return []
    count = version // 7 + 2
    step = (version * 8 + count * 3 + 5) // (count * 4 - 4) * 2
    return [6] + [version * 4 + 10 - i * step for i in range(count - 1)][::-1]


def _letters_in_all(version):
    dots = (16 * version + 128) * version + 64
    if version > 1:
        count = version // 7 + 2
        dots -= (25 * count - 10) * count - 55
        if version > 6:
            dots -= 36
    return dots // 8


def _format(dark, size):
    """Two copies say how much repair there is, and which pattern lies over the squares."""
    first = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(5 - i, 8) for i in range(6)]
    second = [(size - 1 - i, 8) for i in range(8)] + [(8, size - 7 + i) for i in range(7)]
    best = (4, 0)
    for places in (first, second):
        bits = sum(dark(x, y) << i for i, (x, y) in enumerate(places))
        for value in range(32):
            rest = value
            for _ in range(10):
                rest = rest << 1 ^ (rest >> 9) * 0x537
            best = min(best, (bin(bits ^ (value << 10 | rest) ^ 0x5412).count("1"), value))
    if best[0] > 3:
        raise Broken
    return "MLHQ"[best[1] >> 3], best[1] & 7


def decode(rows):
    """rows has 1 for each dark square. Returns the text."""
    size = len(rows)
    version = (size - 17) // 4
    if not 1 <= version <= 40 or size != version * 4 + 17:
        raise Broken
    level, mask = _format(lambda x, y: rows[y][x], size)
    used = [[(x < 9 and y < 9) or (x < 9 and y > size - 9) or (x > size - 9 and y < 9) or x == 6 or y == 6
             or version > 6 and (x < 6 and y > size - 12 or y < 6 and x > size - 12)
             for x in range(size)] for y in range(size)]
    centres = _centres(version)
    for cx in centres:
        for cy in centres:
            if (cx, cy) not in ((6, 6), (6, size - 7), (size - 7, 6)):
                for y in range(cy - 2, cy + 3):
                    used[y][cx - 2:cx + 3] = [True] * 5
    over, bits = MASKS[mask], []
    for turn, right in enumerate(x if x > 6 else x - 1 for x in range(size - 1, 0, -2)):
        for y in (range(size) if turn % 2 else range(size - 1, -1, -1)):
            for x in (right, right - 1):
                if not used[y][x]:
                    bits.append(rows[y][x] ^ (not over(x, y)))
    total = _letters_in_all(version)
    code = [int("".join("1" if b else "0" for b in bits[i * 8:i * 8 + 8]), 2) for i in range(total)]
    extra, blocks = REPAIR[level][0][version - 1], REPAIR[level][1][version - 1]
    short = total // blocks - extra
    small = blocks - total % blocks
    parts, at = [[] for _ in range(blocks)], 0
    for i in range(short + 1):
        for number in range(blocks):
            if i < short or number >= small:
                parts[number].append(code[at])
                at += 1
    for _ in range(extra):
        for number in range(blocks):
            parts[number].append(code[at])
            at += 1
    return _text([letter for part in parts for letter in repair(part, extra)], version)


def _text(data, version):
    bits = "".join(f"{b:08b}" for b in data)
    at, out = 0, b""
    group = 0 if version < 10 else 1 if version < 27 else 2

    def take(count):
        nonlocal at
        if at + count > len(bits):
            raise Broken
        at += count
        return int(bits[at - count:at], 2)

    while at + 4 <= len(bits):
        kind = take(4)
        if kind == 1:
            left = take((10, 12, 14)[group])
            while left:
                now = min(left, 3)
                out += str(take((0, 4, 7, 10)[now])).zfill(now).encode()
                left -= now
        elif kind == 2:
            left = take((9, 11, 13)[group])
            while left:
                value = take(11 if left > 1 else 6)
                if value >= 45 * (45 if left > 1 else 1):
                    raise Broken
                out += (LETTERS[value // 45] + LETTERS[value % 45] if left > 1 else LETTERS[value]).encode()
                left -= min(left, 2)
        elif kind == 4:
            out += bytes(take(8) for _ in range(take((8, 16, 16)[group])))
        elif kind == 7:  # which alphabet comes
            first = take(8)
            if first >= 128:
                take(8 if first < 192 else 16)
        elif kind == 3:  # one code in several pieces
            take(16)
        elif kind not in (5, 9):
            break  # the end, or Japanese signs, which don't make a link
    return out.decode("utf-8", "replace")


# --- finding the code in a picture ---------------------------------------------------

def _border(shades):
    """The shade between dark and light that splits the picture best (Otsu)."""
    count = [0] * 256
    for value in range(256):
        count[value] = shades.count(value)
    total, whole = sum(count), sum(v * c for v, c in enumerate(count))
    low = below = 0
    best = (-1, 128)
    for value in range(256):
        low += count[value]
        below += value * count[value]
        if 0 < low < total:
            gap = below / low - (whole - below) / (total - low)
            best = max(best, (low * (total - low) * gap * gap, value + 1))
    return best[1]


def _eye(runs):
    """Dark, light, three times dark, light, dark. Returns the size of one square, or 0."""
    one = sum(runs) / 7
    if min(runs) < 1 or max(abs(runs[i] - one) for i in (0, 1, 3, 4)) > one * 0.6 or abs(runs[2] - 3 * one) > one * 1.2:
        return 0
    return one


def _cross(line, at):
    """The same test through one point of another line. Returns (centre, size) or None."""
    if not line[at]:
        return None
    ends = [at, at]
    runs = [0] * 5
    for side, step in ((0, -1), (1, 1)):
        place = at
        for part in range(3):
            begin = place
            while 0 <= place < len(line) and line[place] == (part + 1) % 2 and abs(place - begin) < 2000:
                place += step
            if part == 0:
                ends[side] = place
                runs[2] += abs(place - begin)
            else:
                runs[2 + step * part] = abs(place - begin)
    runs[2] -= 1
    one = _eye(runs)
    return ((ends[0] + ends[1]) / 2, one) if one else None


def _eyes(dark, width, height, end):
    found = []
    pattern = re.compile(rb"\x01+|\x00+")
    for y in range(0, height, 1 + height // 900):
        if not y & 15 and time.monotonic() > end:
            break
        row = dark[y * width:(y + 1) * width]
        if b"\x01\x00" not in row:
            continue
        spans = [m.span() for m in pattern.finditer(row)]
        if len(spans) > 3000:
            continue
        sizes = [b - a for a, b in spans]
        for i in range(0 if row[0] else 1, len(spans) - 4, 2):
            wide = sizes[i + 2]
            if wide < 3 or wide > 4.4 * sizes[i] + 3 or not _eye(sizes[i:i + 5]):
                continue
            x = sum(spans[i + 2]) // 2
            if any(abs(x - e[0]) < e[2] * 2 and abs(y - e[1]) < e[2] * 2 for e in found):
                continue
            down = _cross(dark[x::width], y)
            if not down:
                continue
            middle = int(down[0])
            across = _cross(dark[middle * width:(middle + 1) * width], x)
            if across and abs(across[1] - down[1]) < 0.5 * down[1] + 0.5:
                found.append((across[0], down[0], (across[1] + down[1]) / 2))
                if len(found) > 40:
                    return found
    return found


def _sample(dark, width, height, corner, right, below, size):
    """The colour in the middle of each square, if the three eyes are in the right place."""
    span = size - 7
    ax, ay = (right[0] - corner[0]) / span, (right[1] - corner[1]) / span
    bx, by = (below[0] - corner[0]) / span, (below[1] - corner[1]) / span
    ox, oy = corner[0] - 3 * (ax + bx), corner[1] - 3 * (ay + by)
    rows = []
    for v in range(size):
        row = []
        for u in range(size):
            x, y = int(ox + u * ax + v * bx), int(oy + u * ay + v * by)
            row.append(dark[y * width + x] if 0 <= x < width and 0 <= y < height else 0)
        rows.append(row)
    return rows


def _codes(dark, width, height, end):
    out = []
    eyes = _eyes(dark, width, height, end)
    for corner in eyes:
        for right in eyes:
            for below in eyes:
                if corner is right or corner is below or right is below or time.monotonic() > end:
                    continue
                ax, ay, bx, by = (right[0] - corner[0], right[1] - corner[1], below[0] - corner[0], below[1] - corner[1])
                long, other = (ax * ax + ay * ay) ** 0.5, (bx * bx + by * by) ** 0.5
                one = (corner[2] + right[2] + below[2]) / 3
                if (ax * by - ay * bx <= 0 or abs(long - other) > 0.12 * long or abs(ax * bx + ay * by) > 0.12 * long * other
                        or max(corner[2], right[2], below[2]) > 1.7 * min(corner[2], right[2], below[2]) + 0.5):
                    continue
                turned = max(abs(ax), abs(ay)) / long  # a turned eye looks larger along a row
                guess = (long / (one * turned) + 7 - 17) / 4
                for version in sorted(range(max(1, int(guess) - 2), min(40, int(guess) + 3) + 1), key=lambda v: abs(v - guess)):
                    try:
                        text = decode(_sample(dark, width, height, corner, right, below, version * 4 + 17))
                    except (Broken, IndexError):
                        continue
                    if text and text not in out:
                        out.append(text)
                    break
                if len(out) >= MAX_CODES:
                    return out
    return out


def drawn(text, end):
    """A code that is drawn with letters like \u2588 and \u2584, so that no picture is in the email."""
    lines = [line.replace("\u00a0", " ").rstrip() for line in text.split("\n")]
    lines = [line for line in lines if len(re.findall("[\u2580\u2584\u2588]", line)) > 6 and len(line) < 400][:200]
    if len(lines) < 11:
        return []
    width = max(map(len, lines)) + 8
    rows = [bytes(width * 4)] * 16
    for line in lines:
        line = f"    {line}".ljust(width)
        for full in ("\u2588\u2580", "\u2588\u2584"):
            rows += [b"".join([b"\1\1\1\1" if c in full else b"\0\0\0\0" for c in line])] * 4
    rows += [bytes(width * 4)] * 16
    return search(width * 4, len(rows), b"".join(rows).translate(bytes([255, 0]) + bytes(254)), end)


def read(data, end=None):
    """Returns the text of each QR code in a picture."""
    end = end or time.monotonic() + 5
    picture = pictures.read(data, end)
    return search(*picture, end) if picture else []


def search(width, height, shades, end):
    """The same, for a picture that is already unpacked: one byte for each dot."""
    if width < 21 or height < 21:
        return []
    middle = _border(shades)
    for border in dict.fromkeys((middle, 128, (middle + 255) // 2, middle // 2)):
        for light, black in ((0, 1), (1, 0)):  # also white on black
            table = bytes(black if v < border else light for v in range(256))
            found = _codes(shades.translate(table), width, height, end)
            if found:
                return found
    return []
