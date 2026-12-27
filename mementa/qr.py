"""The code on the screen for a phone: a QR code of one short address. Made here, so that nobody else is asked to make it."""

# version: (words of data, words that repair). All of these have one block, level L.
SIZES = {1: (19, 7), 2: (34, 10), 3: (55, 15), 4: (80, 20), 5: (108, 26)}
EXP, LOG = [0] * 512, [0] * 256
x = 1
for i in range(255):
    EXP[i] = EXP[i + 255] = x
    LOG[x] = i
    x = x << 1 ^ (0x11D if x & 0x80 else 0)


def repair_words(data, n):
    g = [1]
    for i in range(n):
        g = [a ^ (EXP[LOG[b] + i] if b else 0) for a, b in zip(g + [0], [0] + g)]
    r = list(data) + [0] * n
    for i in range(len(data)):
        first = r[i]
        if first:
            for k, c in enumerate(g):
                r[i + k] ^= EXP[LOG[c] + LOG[first]] if c else 0
    return r[-n:]


def matrix(text):
    """-> rows of True and False, without the white edge"""
    b = text.encode()
    v = next((v for v, (d, _) in SIZES.items() if len(b) + 2 <= d), None)
    if not v:
        raise ValueError('too long for this code')
    d, e = SIZES[v]
    bits = '0100' + f'{len(b):08b}' + ''.join(f'{c:08b}' for c in b) + '0000'
    bits += '0' * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)][:d]
    words += [(0xEC, 0x11)[i % 2] for i in range(d - len(words))]
    stream = ''.join(f'{c:08b}' for c in words + repair_words(words, e)) + '0' * 7
    n = 17 + 4 * v
    M = [[None] * n for _ in range(n)]

    def square(r, c):
        for y in range(-1, 8):
            for z in range(-1, 8):
                if 0 <= r + y < n and 0 <= c + z < n:
                    M[r + y][c + z] = 0 <= y <= 6 and 0 <= z <= 6 and (y in (0, 6) or z in (0, 6) or 2 <= y <= 4 and 2 <= z <= 4)
    square(0, 0), square(0, n - 7), square(n - 7, 0)
    if v > 1:
        for y in range(-2, 3):
            for z in range(-2, 3):
                M[n - 7 + y][n - 7 + z] = max(abs(y), abs(z)) != 1
    for i in range(8, n - 8):
        M[6][i] = M[i][6] = i % 2 == 0
    M[n - 8][8] = True
    mask = 0                                     # dark when row + column is even
    f = 1 << 3 | mask                            # level L is 01
    r = f << 10
    for i in range(4, -1, -1):
        if r >> i + 10 & 1:
            r ^= 0x537 << i
    f = (f << 10 | r) ^ 0x5412
    bit = lambda i: bool(f >> i & 1)
    for i in range(6):
        M[8][i] = bit(14 - i)
        M[i][8] = bit(i)
    M[8][7], M[8][8], M[7][8] = bit(8), bit(7), bit(6)
    for i in range(8):
        M[8][n - 1 - i] = bit(i)
        if i < 7:
            M[n - 1 - i][8] = bit(14 - i)
    at, up = iter(stream), True
    for c in range(n - 1, 0, -2):
        c -= c <= 6
        for r in (range(n - 1, -1, -1) if up else range(n)):
            for z in (c, c - 1):
                if M[r][z] is None:
                    M[r][z] = (next(at) == '1') ^ ((r + z) % 2 == 0)
        up = not up
    return M


def svg_path(text):
    m = matrix(text)
    return len(m), ''.join(f'M{x} {y}h1v1h-1z' for y, row in enumerate(m) for x, on in enumerate(row) if on)
