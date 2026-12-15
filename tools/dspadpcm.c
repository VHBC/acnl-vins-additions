/* DSP-ADPCM encoder (the 4-bit ADPCM of the GameCube / Wii / 3DS DSP), used by tools/build_cave_music.py.
   The coefficient search and the frame encoder follow the public reimplementation of Nintendo's DSPADPCM.dll
   by Jack Andersen (gc-dspadpcm-encode, MIT licence).

   usage: dspadpcm in.s16 out.adpcm out.coef out.dec
     in.s16     one channel, signed 16-bit little-endian samples
     out.adpcm  the frames: 8 bytes per 14 samples (header = predictor << 4 | scale, then 14 nibbles);
                the last frame is cut to 1 + ceil(n / 2) bytes for the n samples it holds
     out.coef   the 8 predictor pairs as 16 s16 (pair i = coef for hist1, coef for hist2)
     out.dec    the samples as the console will decode them (s16), for seek tables and checks */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>

typedef double tvec[3];

static void InnerProductMerge(tvec vecOut, const short pcmBuf[28]) {
    for (int i = 0; i <= 2; i++) {
        vecOut[i] = 0.0;
        for (int x = 0; x < 14; x++) vecOut[i] -= pcmBuf[14 + x - i] * pcmBuf[14 + x];
    }
}

static void OuterProductMerge(tvec mtxOut[3], const short pcmBuf[28]) {
    for (int x = 1; x <= 2; x++)
        for (int y = 1; y <= 2; y++) {
            mtxOut[x][y] = 0.0;
            for (int z = 0; z < 14; z++) mtxOut[x][y] += pcmBuf[14 + z - x] * pcmBuf[14 + z - y];
        }
}

static int AnalyzeRanges(tvec mtx[3], int *vecIdxsOut) {
    double recips[3], val, tmp, min, max;
    for (int x = 1; x <= 2; x++) {
        val = fmax(fabs(mtx[x][1]), fabs(mtx[x][2]));
        if (val < DBL_EPSILON) return 1;
        recips[x] = 1.0 / val;
    }
    int maxIndex = 0;
    for (int i = 1; i <= 2; i++) {
        for (int x = 1; x < i; x++) {
            tmp = mtx[x][i];
            for (int y = 1; y < x; y++) tmp -= mtx[x][y] * mtx[y][i];
            mtx[x][i] = tmp;
        }
        val = 0.0;
        for (int x = i; x <= 2; x++) {
            tmp = mtx[x][i];
            for (int y = 1; y < i; y++) tmp -= mtx[x][y] * mtx[y][i];
            mtx[x][i] = tmp;
            tmp = fabs(tmp) * recips[x];
            if (tmp >= val) { val = tmp; maxIndex = x; }
        }
        if (maxIndex != i) {
            for (int y = 1; y <= 2; y++) { tmp = mtx[maxIndex][y]; mtx[maxIndex][y] = mtx[i][y]; mtx[i][y] = tmp; }
            recips[maxIndex] = recips[i];
        }
        vecIdxsOut[i] = maxIndex;
        if (mtx[i][i] == 0.0) return 1;
        if (i != 2) {
            tmp = 1.0 / mtx[i][i];
            for (int x = i + 1; x <= 2; x++) mtx[x][i] *= tmp;
        }
    }
    min = 1.0e10; max = 0.0;
    for (int i = 1; i <= 2; i++) {
        tmp = fabs(mtx[i][i]);
        if (tmp < min) min = tmp;
        if (tmp > max) max = tmp;
    }
    return min / max < 1.0e-10;
}

static void BidirectionalFilter(tvec mtx[3], const int *vecIdxs, tvec vecOut) {
    double tmp;
    for (int i = 1, x = 0; i <= 2; i++) {
        int index = vecIdxs[i];
        tmp = vecOut[index];
        vecOut[index] = vecOut[i];
        if (x != 0)
            for (int y = x; y <= i - 1; y++) tmp -= vecOut[y] * mtx[i][y];
        else if (tmp != 0.0)
            x = i;
        vecOut[i] = tmp;
    }
    for (int i = 2; i > 0; i--) {
        tmp = vecOut[i];
        for (int y = i + 1; y <= 2; y++) tmp -= vecOut[y] * mtx[i][y];
        vecOut[i] = tmp / mtx[i][i];
    }
    vecOut[0] = 1.0;
}

static int QuadraticMerge(tvec inOutVec) {
    double v2 = inOutVec[2], tmp = 1.0 - v2 * v2;
    if (tmp == 0.0) return 1;
    double v0 = (inOutVec[0] - v2 * v2) / tmp;
    double v1 = (inOutVec[1] - inOutVec[1] * v2) / tmp;
    inOutVec[0] = v0;
    inOutVec[1] = v1;
    return fabs(v1) > 1.0;
}

static void FinishRecord(tvec in, tvec out) {
    for (int z = 1; z <= 2; z++) {
        if (in[z] >= 1.0) in[z] = 0.9999999999;
        else if (in[z] <= -1.0) in[z] = -0.9999999999;
    }
    out[0] = 1.0;
    out[1] = in[2] * in[1] + in[1];
    out[2] = in[2];
}

static void MatrixFilter(const tvec src, tvec dst) {
    tvec mtx[3];
    mtx[2][0] = 1.0;
    for (int i = 1; i <= 2; i++) mtx[2][i] = -src[i];
    for (int i = 2; i > 0; i--) {
        double val = 1.0 - mtx[i][i] * mtx[i][i];
        for (int y = 1; y <= i; y++) mtx[i - 1][y] = (mtx[i][i] * mtx[i][y] + mtx[i][y]) / val;
    }
    dst[0] = 1.0;
    for (int i = 1; i <= 2; i++) {
        dst[i] = 0.0;
        for (int y = 1; y <= i; y++) dst[i] += mtx[i][y] * dst[i - y];
    }
}

static void MergeFinishRecord(const tvec src, tvec dst) {
    tvec tmp;
    double val = src[0];
    dst[0] = 1.0;
    for (int i = 1; i <= 2; i++) {
        double v2 = 0.0;
        for (int y = 1; y < i; y++) v2 += dst[y] * src[i - y];
        dst[i] = val > 0.0 ? -(v2 + src[i]) / val : 0.0;
        tmp[i] = dst[i];
        for (int y = 1; y < i; y++) dst[y] += dst[i] * dst[i - y];
        val *= 1.0 - dst[i] * dst[i];
    }
    FinishRecord(tmp, dst);
}

static double ContrastVectors(const tvec s1, const tvec s2) {
    double val = (s2[2] * s2[1] + -s2[1]) / (1.0 - s2[2] * s2[2]);
    double val1 = s1[0] * s1[0] + s1[1] * s1[1] + s1[2] * s1[2];
    double val2 = s1[0] * s1[1] + s1[1] * s1[2];
    double val3 = s1[0] * s1[2];
    return val1 + 2.0 * val * val2 + 2.0 * (-s2[1] * val + -s2[2]) * val3;
}

static void FilterRecords(tvec vecBest[8], int exp, tvec records[], int recordCount) {
    tvec bufferList[8], buffer2;
    int buffer1[8];
    for (int x = 0; x < 2; x++) {
        for (int y = 0; y < exp; y++) { buffer1[y] = 0; for (int i = 0; i <= 2; i++) bufferList[y][i] = 0.0; }
        for (int z = 0; z < recordCount; z++) {
            int index = 0;
            double value = 1.0e30;
            for (int i = 0; i < exp; i++) {
                double t = ContrastVectors(vecBest[i], records[z]);
                if (t < value) { value = t; index = i; }
            }
            buffer1[index]++;
            MatrixFilter(records[z], buffer2);
            for (int i = 0; i <= 2; i++) bufferList[index][i] += buffer2[i];
        }
        for (int i = 0; i < exp; i++)
            if (buffer1[i] > 0)
                for (int y = 0; y <= 2; y++) bufferList[i][y] /= buffer1[i];
        for (int i = 0; i < exp; i++) MergeFinishRecord(bufferList[i], vecBest[i]);
    }
}

static short clamp_coef(double d) {
    if (d > 0.0) return d > 32767.0 ? 32767 : (short)lround(d);
    return d < -32768.0 ? -32768 : (short)lround(d);
}

static void DSPCorrelateCoefs(const short *source, int samples, short coefsOut[8][2]) {
    int numFrames = (samples + 13) / 14;
    short *blockBuffer = calloc(0x3800 + 14, sizeof(short));
    short pcmHistBuffer[2][14] = { { 0 } };
    tvec vec1, vec2, mtx[3], vecBest[8];
    int vecIdxs[3];
    tvec *records = calloc((size_t)numFrames * 2 + 1, sizeof(tvec));
    int recordCount = 0;
    for (int x = samples; x > 0;) {
        int frameSamples;
        if (x > 0x3800) { frameSamples = 0x3800; x -= 0x3800; }
        else {
            frameSamples = x;
            for (int z = 0; z < 14 && z + frameSamples < 0x3800; z++) blockBuffer[frameSamples + z] = 0;
            x = 0;
        }
        memcpy(blockBuffer, source, frameSamples * sizeof(short));
        source += frameSamples;
        for (int i = 0; i < frameSamples;) {
            for (int z = 0; z < 14; z++) pcmHistBuffer[0][z] = pcmHistBuffer[1][z];
            for (int z = 0; z < 14; z++) pcmHistBuffer[1][z] = blockBuffer[i++];
            InnerProductMerge(vec1, pcmHistBuffer[0]);
            if (fabs(vec1[0]) > 10.0) {
                OuterProductMerge(mtx, pcmHistBuffer[0]);
                if (!AnalyzeRanges(mtx, vecIdxs)) {
                    BidirectionalFilter(mtx, vecIdxs, vec1);
                    if (!QuadraticMerge(vec1)) { FinishRecord(vec1, records[recordCount]); recordCount++; }
                }
            }
        }
    }
    if (recordCount == 0) {                                   /* silence: any predictor will do */
        memset(coefsOut, 0, 8 * 2 * sizeof(short));
        free(records); free(blockBuffer);
        return;
    }
    vec1[0] = 1.0; vec1[1] = 0.0; vec1[2] = 0.0;
    for (int z = 0; z < recordCount; z++) {
        MatrixFilter(records[z], vecBest[0]);
        for (int y = 1; y <= 2; y++) vec1[y] += vecBest[0][y];
    }
    for (int y = 1; y <= 2; y++) vec1[y] /= recordCount;
    MergeFinishRecord(vec1, vecBest[0]);
    int exp = 1;
    for (int w = 0; w < 3;) {
        vec2[0] = 0.0; vec2[1] = -1.0; vec2[2] = 0.0;
        for (int i = 0; i < exp; i++)
            for (int y = 0; y <= 2; y++) vecBest[exp + i][y] = 0.01 * vec2[y] + vecBest[i][y];
        ++w;
        exp = 1 << w;
        FilterRecords(vecBest, exp, records, recordCount);
    }
    for (int z = 0; z < 8; z++) {
        coefsOut[z][0] = clamp_coef(-vecBest[z][1] * 2048.0);
        coefsOut[z][1] = clamp_coef(-vecBest[z][2] * 2048.0);
    }
    free(records); free(blockBuffer);
}

/* pcmInOut[0], [1] = the two decoded samples before the frame (older, newer); [2..] the frame's samples, which
   come back as decoded. */
static void DSPEncodeFrame(short pcmInOut[16], int sampleCount, unsigned char adpcmOut[8], const short coefsIn[8][2]) {
    int inSamples[8][16], outSamples[8][14], scale[8];
    double distAccum[8];
    for (int i = 0; i < 8; i++) {
        int v1, v2, v3, distance = 0, index;
        inSamples[i][0] = pcmInOut[0];
        inSamples[i][1] = pcmInOut[1];
        for (int s = 0; s < sampleCount; s++) {
            inSamples[i][s + 2] = v1 = (pcmInOut[s] * coefsIn[i][1] + pcmInOut[s + 1] * coefsIn[i][0]) / 2048;
            v2 = pcmInOut[s + 2] - v1;
            v3 = v2 >= 32767 ? 32767 : v2 <= -32768 ? -32768 : v2;
            if (abs(v3) > abs(distance)) distance = v3;
        }
        for (scale[i] = 0; scale[i] <= 12 && (distance > 7 || distance < -8); scale[i]++, distance /= 2) {}
        scale[i] = scale[i] <= 1 ? -1 : scale[i] - 2;
        do {
            scale[i]++;
            distAccum[i] = 0;
            index = 0;
            for (int s = 0; s < sampleCount; s++) {
                v1 = inSamples[i][s] * coefsIn[i][1] + inSamples[i][s + 1] * coefsIn[i][0];
                v2 = (pcmInOut[s + 2] << 11) - v1;
                v3 = v2 > 0 ? (int)((double)v2 / (1 << scale[i]) / 2048 + 0.4999999f)
                            : (int)((double)v2 / (1 << scale[i]) / 2048 - 0.4999999f);
                if (v3 < -8) { if (index < (v3 = -8 - v3)) index = v3; v3 = -8; }
                else if (v3 > 7) { if (index < (v3 -= 7)) index = v3; v3 = 7; }
                outSamples[i][s] = v3;
                v1 = (v1 + ((v3 * (1 << scale[i])) << 11) + 1024) >> 11;
                inSamples[i][s + 2] = v2 = v1 >= 32767 ? 32767 : v1 <= -32768 ? -32768 : v1;
                v3 = pcmInOut[s + 2] - v2;
                distAccum[i] += v3 * (double)v3;
            }
            for (int x = index + 8; x > 256; x >>= 1)
                if (++scale[i] >= 12) scale[i] = 11;
        } while (scale[i] < 12 && index > 1);
    }
    int best = 0;
    double min = DBL_MAX;
    for (int i = 0; i < 8; i++) if (distAccum[i] < min) { min = distAccum[i]; best = i; }
    for (int s = 0; s < sampleCount; s++) pcmInOut[s + 2] = (short)inSamples[best][s + 2];
    adpcmOut[0] = (unsigned char)((best << 4) | (scale[best] & 0xf));
    for (int s = sampleCount; s < 14; s++) outSamples[best][s] = 0;
    for (int y = 0; y < 7; y++)
        adpcmOut[y + 1] = (unsigned char)((outSamples[best][y * 2] << 4) | (outSamples[best][y * 2 + 1] & 0xf));
}

int main(int argc, char **argv) {
    if (argc != 5) { fprintf(stderr, "usage: dspadpcm in.s16 out.adpcm out.coef out.dec\n"); return 2; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    fseek(f, 0, SEEK_END);
    long bytes = ftell(f);
    fseek(f, 0, SEEK_SET);
    int n = (int)(bytes / 2);
    short *pcm = malloc((size_t)n * 2 + 32), *dec = malloc((size_t)n * 2 + 32);
    if (fread(pcm, 2, n, f) != (size_t)n) { fprintf(stderr, "short read\n"); return 1; }
    fclose(f);
    short coefs[8][2];
    DSPCorrelateCoefs(pcm, n, coefs);
    FILE *fa = fopen(argv[2], "wb"), *fc = fopen(argv[3], "wb"), *fd = fopen(argv[4], "wb");
    if (!fa || !fc || !fd) { fprintf(stderr, "cannot write outputs\n"); return 1; }
    fwrite(coefs, 2, 16, fc);
    short conv[16] = { 0 };
    for (int p = 0; p * 14 < n; p++) {
        int cnt = n - p * 14 < 14 ? n - p * 14 : 14;
        memset(conv + 2, 0, 14 * sizeof(short));
        memcpy(conv + 2, pcm + p * 14, cnt * sizeof(short));
        unsigned char fr[8];
        DSPEncodeFrame(conv, cnt, fr, (const short (*)[2])coefs);
        fwrite(fr, 1, cnt == 14 ? 8 : 1 + (cnt + 1) / 2, fa);
        memcpy(dec + p * 14, conv + 2, cnt * sizeof(short));
        conv[0] = conv[14];
        conv[1] = conv[15];
    }
    fwrite(dec, 2, n, fd);
    fclose(fa); fclose(fc); fclose(fd);
    printf("%d samples, %d frames\n", n, (n + 13) / 14);
    return 0;
}
