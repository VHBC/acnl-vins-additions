"""The waterfall cave's music (cave.c MUSIC_ID): the user's own track (Waterfall Room ost.ogg) as the game stream file
romfs Sound/stream/STRM_SE_FUR_MNH_MEAT_IT.bcstm.

That stream (sound 0x10000e2: player 7, 2 channels, archive volume 40) is the Italian voice line of the Monster
Hunter meat furniture, which the USA game never plays: FUN_002d2684 picks the meat stream by FUN_005d46dc, and for
region 1 (USA) that only returns English / French / Spanish. So its file can carry the cave's music without
changing any sound of the stock game. The stream is external to GardenSound.bcsar, so only the file is replaced.

Steps: ffmpeg decodes the OGG -> 32000 Hz stereo (scipy polyphase resampling of a wrapped copy, so the loop seam
stays seamless) -> peak-normalised to -1 dBFS (the cave sets how loud it plays) -> DSP-ADPCM per channel
(tools/dspadpcm.c, compiled with gcc on first use) -> a CSTM 2.3.1 file laid out like the stock one (no track
table, 0x2000-byte blocks of 14336 samples), looping over the whole track. Then ffmpeg decodes the result again:
it must give exactly the samples the encoder meant (the layout is right) and the SNR against the source is shown.

usage: python tools/build_cave_music.py [source audio]
"""
import os, struct, subprocess, sys
from math import gcd
import numpy as np
from scipy.signal import resample_poly

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, 'work', 'cave_music')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WORK, 'Waterfall Room ost.ogg')
OUT = os.path.join(ROOT, 'mod', 'romfs', 'Sound', 'stream', 'STRM_SE_FUR_MNH_MEAT_IT.bcstm')
ENC_C = os.path.join(ROOT, 'tools', 'dspadpcm.c')
ENC = os.path.join(WORK, 'dspadpcm.exe')
RATE = 32000                       # as the stock file
PEAK_DB = -1.0
BLOCK = 0x2000                     # bytes per channel per block
BLOCK_SAMPLES = BLOCK // 8 * 14    # 14336
VERSION = 0x02030100               # as the stock file


def run(args, **kw):
    return subprocess.run(args, check=True, capture_output=True, **kw)


def source_rate(path):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate',
               '-of', 'csv=p=0', path]).stdout.decode().strip()
    return int(out)


def decode(path, fmt='f32le'):
    raw = run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '2', '-f', fmt, '-']).stdout
    if fmt == 'f32le':
        return np.frombuffer(raw, '<f4').reshape(-1, 2).astype(np.float64)
    return np.frombuffer(raw, '<i2').reshape(-1, 2)


def to_32k(x, rate):
    """Resample to RATE as one turn of a loop: the ends see each other, so the seam has no click."""
    g = gcd(RATE, rate)
    up, down = RATE // g, rate // g
    pad = down * max(1, 4096 // down + 1)                   # whole periods: the cut falls on output samples
    xp = np.concatenate([x[-pad:], x, x[:pad]])
    y = resample_poly(xp, up, down, axis=0)
    skip = pad * up // down
    n = int(round(len(x) * up / down))
    return y[skip:skip + n]


def encode_channel(pcm, tag):
    base = os.path.join(WORK, 'ch%d' % tag)
    pcm.astype('<i2').tofile(base + '.s16')
    run([ENC, base + '.s16', base + '.adpcm', base + '.coef', base + '.dec'])
    adpcm = open(base + '.adpcm', 'rb').read()
    coefs = np.fromfile(base + '.coef', '<i2')
    dec = np.fromfile(base + '.dec', '<i2')
    return adpcm, coefs, dec


def build_cstm(chans, n):
    nch = len(chans)
    nb = (n + BLOCK_SAMPLES - 1) // BLOCK_SAMPLES
    last_samples = n - (nb - 1) * BLOCK_SAMPLES
    rem = last_samples % 14
    last_size = last_samples // 14 * 8 + (1 + (rem + 1) // 2 if rem else 0)
    last_padded = (last_size + 0x1f) & ~0x1f
    for adpcm, _, _ in chans:
        assert len(adpcm) == (nb - 1) * BLOCK + last_size, (len(adpcm), nb, last_size)

    # INFO: stream info, no track table, channel table -> channel infos -> DSP-ADPCM infos
    ch_table = 0x6c
    adpcm_base = ch_table + 4 + 16 * nch
    info_size = (adpcm_base + 0x2e * nch + 0x1f) & ~0x1f
    info = bytearray(info_size)
    struct.pack_into('<4sI', info, 0, b'INFO', info_size)
    struct.pack_into('<HHI', info, 0x08, 0x4100, 0, 0x18)
    struct.pack_into('<HHI', info, 0x10, 0, 0, 0xffffffff)
    struct.pack_into('<HHI', info, 0x18, 0x0101, 0, ch_table - 8)
    struct.pack_into('<BBBBIIIIIIIIIII', info, 0x20, 2, 1, nch, 0, RATE, 0, n, nb, BLOCK, BLOCK_SAMPLES,
                     last_size, last_samples, last_padded, 4, BLOCK_SAMPLES)
    struct.pack_into('<HHI', info, 0x50, 0x1f00, 0, 0x18)          # samples at DATA + 8 + 0x18
    struct.pack_into('<HH', info, 0x58, 0x100, 0)                    # region info size, no regions
    struct.pack_into('<HHI', info, 0x5c, 0, 0, 0xffffffff)
    struct.pack_into('<II', info, 0x64, 0, n)                        # original loop start / end
    struct.pack_into('<I', info, ch_table, nch)
    for c, (adpcm, coefs, _) in enumerate(chans):
        entry = ch_table + 4 + 8 * nch + 8 * c
        struct.pack_into('<HHI', info, ch_table + 4 + 8 * c, 0x4102, 0, entry - ch_table)
        a = adpcm_base + 0x2e * c
        struct.pack_into('<HHI', info, entry, 0x0300, 0, a - entry)
        ps = adpcm[0]
        struct.pack_into('<16hHhhHhhH', info, a, *[int(v) for v in coefs], ps, 0, 0, ps, 0, 0, 0)

    # SEEK: the two decoded samples before each block, per channel (hist1 = the newer)
    seek_size = (8 + nb * nch * 4 + 0x1f) & ~0x1f
    seek = bytearray(seek_size)
    struct.pack_into('<4sI', seek, 0, b'SEEK', seek_size)
    for b in range(nb):
        s = b * BLOCK_SAMPLES
        for c, (_, _, dec) in enumerate(chans):
            h1 = int(dec[s - 1]) if s >= 1 else 0
            h2 = int(dec[s - 2]) if s >= 2 else 0
            struct.pack_into('<hh', seek, 8 + (b * nch + c) * 4, h1, h2)

    # DATA: blocks interleaved by channel, the last one padded to 0x20
    data_size = 0x20 + (nb - 1) * nch * BLOCK + nch * last_padded
    data = bytearray(data_size)
    struct.pack_into('<4sI', data, 0, b'DATA', data_size)
    pos = 0x20
    for b in range(nb):
        last = b == nb - 1
        for adpcm, _, _ in chans:
            chunk = adpcm[b * BLOCK: b * BLOCK + (last_size if last else BLOCK)]
            data[pos:pos + len(chunk)] = chunk
            pos += last_padded if last else BLOCK
    assert pos == data_size

    hdr = bytearray(0x40)
    o_info, o_seek = 0x40, 0x40 + info_size
    o_data = o_seek + seek_size
    total = o_data + data_size
    struct.pack_into('<4sHHIIH', hdr, 0, b'CSTM', 0xfeff, 0x40, VERSION, total, 3)
    for i, (t, o, s) in enumerate(((0x4000, o_info, info_size), (0x4001, o_seek, seek_size), (0x4002, o_data, data_size))):
        struct.pack_into('<HHII', hdr, 0x14 + 12 * i, t, 0, o, s)
    return bytes(hdr + info + seek + data), nb


def main():
    os.makedirs(WORK, exist_ok=True)
    if not os.path.exists(ENC) or os.path.getmtime(ENC) < os.path.getmtime(ENC_C):
        run(['gcc', '-O2', '-o', ENC, ENC_C, '-lm'])
    rate = source_rate(SRC)
    x = decode(SRC)
    y = to_32k(x, rate)
    gain = 10 ** (PEAK_DB / 20) / np.max(np.abs(y))
    pcm = np.clip(np.round(y * gain * 32767), -32768, 32767).astype(np.int16)
    n = len(pcm)
    print('source %s: %d Hz, %.2f s -> %d samples at %d Hz, gain %+.1f dB' %
          (os.path.basename(SRC), rate, len(x) / rate, n, RATE, 20 * np.log10(gain)))
    chans = [encode_channel(np.ascontiguousarray(pcm[:, c]), c) for c in range(2)]
    blob, nb = build_cstm(chans, n)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'wb').write(blob)
    print('wrote %s: %d bytes, %d blocks, loop 0..%d' % (OUT, len(blob), nb, n))

    # The layout, read back from the file on its own: each channel's blocks must be exactly the encoder's frames,
    # with its coefficients and first-frame header, looping over the whole track.
    head, got, coefs = read_cstm(open(OUT, 'rb').read())
    assert head == dict(loop=1, nch=2, rate=RATE, ls=0, le=n), head
    snr = lambda ref, y: 10 * np.log10(np.sum(ref ** 2) / max(np.sum((ref - y) ** 2), 1.0))
    back = decode(OUT, 's16le')                               # and a real reader of the format plays it
    assert len(back) == n, (len(back), n)
    for c, (adpcm, co, dec) in enumerate(chans):
        assert bytes(got[c]) == adpcm, 'channel %d: the blocks are not the encoded frames' % c
        assert np.array_equal(coefs[c][0], co) and coefs[c][1] == adpcm[0], 'channel %d: coefficients' % c
        ref = pcm[:, c].astype(np.float64)
        # The console decodes exactly as the encoder modelled (Citra / Azahar codec.cpp:
        # ((nibble << scale) << 11) + 0x400 + c1 * yn1 + c2 * yn2 >> 11). ffmpeg's THP decoder leaves out the
        # + 0x400 rounding, so it drifts a little; it only shows that the file plays as music, not noise.
        s_dsp, s_ff = snr(ref, dec), snr(ref, back[:, c].astype(np.float64))
        assert s_ff > 30, 'channel %d: ffmpeg hears noise (%.1f dB)' % (c, s_ff)
        print('channel %d: layout exact; SNR %.1f dB as the console decodes it (ffmpeg %.1f dB)' % (c, s_dsp, s_ff))
    rms = np.sqrt(np.mean((pcm.astype(np.float64) / 32768) ** 2))
    print('file level: mean %.1f dBFS' % (20 * np.log10(rms)))


def read_cstm(b):
    """-> (head, per-channel frame bytes, per-channel (coefficients, first header)) from a CSTM file."""
    assert b[:4] == b'CSTM'
    blocks = {}
    for i in range(struct.unpack_from('<H', b, 0x10)[0]):
        t, _, o, s = struct.unpack_from('<HHII', b, 0x14 + 12 * i)
        blocks[t] = (o, s)
    io, do = blocks[0x4000][0], blocks[0x4002][0]
    s = io + 8 + struct.unpack_from('<I', b, io + 0x0c)[0]
    enc, loop, nch, _, rate, ls, le, nb, bs, bsc, lbs, lbsc, lbsp = struct.unpack_from('<BBBBIIIIIIIII', b, s)
    assert enc == 2
    pos = do + 8 + struct.unpack_from('<I', b, s + 0x34)[0]
    frames = [bytearray() for _ in range(nch)]
    for k in range(nb):
        last = k == nb - 1
        for c in range(nch):
            frames[c] += b[pos:pos + (lbs if last else bs)]
            pos += lbsp if last else bs
    ct = io + 8 + struct.unpack_from('<I', b, io + 0x1c)[0]
    assert struct.unpack_from('<I', b, ct)[0] == nch
    coefs = []
    for c in range(nch):
        e = ct + struct.unpack_from('<I', b, ct + 4 + 8 * c + 4)[0]
        a = e + struct.unpack_from('<I', b, e + 4)[0]
        coefs.append((np.frombuffer(b, '<i2', 16, a), struct.unpack_from('<H', b, a + 0x20)[0]))
    return dict(loop=loop, nch=nch, rate=rate, ls=ls, le=le), frames, coefs


if __name__ == '__main__':
    main()
