// SPDX-License-Identifier: MIT
//
// djm-mp3: one stereo pair of the DJM-T1's six channels as an MP3 stream.
//
//   arecord ... -c 6 -f S24_3LE -r 48000 -t raw | djm-mp3 FIRST_CHANNEL [KBPS] > mp3
//
// FIRST_CHANNEL is 1, 3 or 5. The level is evened out on the way: the mixer's
// master can sit 40 dB down when the faders are low. The gain moves slowly, holds
// still through quiet passages, and a limiter catches what is too loud.
//
// Links to the libmp3lame.so.0 that Mixxx's FFmpeg brings along. Its headers are
// not installed, so the few functions used are declared here (LAME 3.100).

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct lame_global_struct lame_t;
lame_t *lame_init(void);
int lame_set_in_samplerate(lame_t *, int);
int lame_set_num_channels(lame_t *, int);
int lame_set_brate(lame_t *, int);
int lame_set_mode(lame_t *, int);
int lame_set_quality(lame_t *, int);
int lame_set_bWriteVbrTag(lame_t *, int);
int lame_set_disable_reservoir(lame_t *, int);
int lame_init_params(lame_t *);
int lame_encode_buffer_ieee_float(lame_t *, const float *, const float *, int, unsigned char *, int);
int lame_encode_flush(lame_t *, unsigned char *, int);

#define RATE 48000
#define CHANNELS 6
#define FRAME (CHANNELS * 3)
#define BLOCK 576                       /* 12 ms */
#define TARGET -16.0                    /* dBFS RMS aimed for */
#define QUIET -62.0                     /* below this the gain stays where it is */
#define GAIN_MAX 36.0
#define UP_DB_S 3.0                     /* how fast the gain may rise, and fall */
#define DOWN_DB_S 12.0
#define CEILING 0.89                    /* -1 dBFS */

static float s24(const unsigned char *p)
{
	int v = p[0] | p[1] << 8 | p[2] << 16;

	return (float)((v ^ 0x800000) - 0x800000) / 8388608.0f;
}

int main(int argc, char **argv)
{
	int first = argc > 1 ? atoi(argv[1]) - 1 : -1, kbps = argc > 2 ? atoi(argv[2]) : 256;
	static unsigned char in[BLOCK * FRAME], out[16384];
	static float now[2][BLOCK], held[2][BLOCK];     /* one block of look-ahead */
	double mean = 0, gain = 0, limit = 1;
	int have = 0, i, c, n;
	lame_t *g;

	if (first != 0 && first != 2 && first != 4) {
		fputs("usage: djm-mp3 1|3|5 [kbps] < raw 6-channel S24_3LE 48 kHz > mp3\n", stderr);
		return 2;
	}
	g = lame_init();
	if (!g)
		return 1;
	lame_set_in_samplerate(g, RATE);
	lame_set_num_channels(g, 2);
	lame_set_brate(g, kbps);
	lame_set_mode(g, 1);                    /* joint stereo */
	lame_set_quality(g, 5);
	lame_set_bWriteVbrTag(g, 0);
	lame_set_disable_reservoir(g, 1);       /* so a listener can join at any frame */
	if (lame_init_params(g) < 0) {
		fputs("djm-mp3: LAME refused the settings\n", stderr);
		return 1;
	}
	while (fread(in, FRAME, BLOCK, stdin) == BLOCK) {
		double ms = 0, level, want, peak = 0, next;
		float pair[2][BLOCK];

		for (i = 0; i < BLOCK; i++)
			for (c = 0; c < 2; c++) {
				now[c][i] = s24(in + i * FRAME + 3 * (first + c));
				ms += (double)now[c][i] * now[c][i] / (2 * BLOCK);
			}
		/* Loudness over about 3 s; the first block sets it outright. */
		mean += (ms - mean) * (have ? (double)BLOCK / RATE / 3 : 1);
		level = mean > 1e-12 ? 10 * log10(mean) : -120;
		if (level > QUIET) {
			want = TARGET - level;
			if (want > GAIN_MAX)
				want = GAIN_MAX;
			if (want < -12)
				want = -12;
			if (!have)
				gain = want;
			else if (want > gain)
				gain = fmin(want, gain + UP_DB_S * BLOCK / RATE);
			else
				gain = fmax(want, gain - DOWN_DB_S * BLOCK / RATE);
		}
		/* Limit: be down before the peak arrives, come back over 0.2 s. */
		for (c = 0; c < 2; c++)
			for (i = 0; i < BLOCK; i++) {
				now[c][i] *= (float)pow(10, gain / 20);
				peak = fmax(peak, fabs(now[c][i]));
			}
		next = peak > CEILING ? CEILING / peak : 1;
		next = fmin(next, limit + (1 - limit) * BLOCK / RATE / 0.2);
		if (have) {
			for (c = 0; c < 2; c++)
				for (i = 0; i < BLOCK; i++) {
					double k = limit + (next - limit) * (next < limit ? fmin(1, i * 2.0 / BLOCK) : (double)i / BLOCK);
					float v = held[c][i] * (float)k;

					pair[c][i] = v > 0.99f ? 0.99f : v < -0.99f ? -0.99f : v;
				}
			n = lame_encode_buffer_ieee_float(g, pair[0], pair[1], BLOCK, out, sizeof(out));
			if (n < 0 || (n > 0 && (fwrite(out, 1, n, stdout) != (size_t)n || fflush(stdout))))
				return 1;
		}
		limit = next;
		memcpy(held, now, sizeof(held));
		have = 1;
	}
	n = lame_encode_flush(g, out, sizeof(out));
	if (n > 0)
		fwrite(out, 1, n, stdout);
	return 0;
}
