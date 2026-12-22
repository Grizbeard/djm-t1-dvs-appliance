// SPDX-License-Identifier: MIT
//
// djm-bands: tell a WLED what the music sounds like, 50 times a second.
//
//   arecord ... -c 6 -f S24_3LE -r 48000 -t raw | djm-bands ADDRESS [FIRST_CHANNEL]
//
// Sends WLED's "UDP Sound Sync" packets (version 2, port 11988): 16 frequency bands,
// the loudness, the strongest pitch, and whether a kick just landed. A WLED with the
// AudioReactive usermod set to receive then runs its own audio effects on them, as if
// it had a microphone, but on the mixer's own signal. FIRST_CHANNEL defaults to 5,
// the mixer's master. Straight to the WLED's address rather than multicast, which
// Wi-Fi delivers late and in clumps.
//
// "-" as the address writes the packets to stdout, for the tests.

#include <arpa/inet.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define RATE 48000
#define N 2048                          /* 43 ms */
#define HOP 960                         /* 20 ms */
#define FRAME 18
#define QUIET 0.0006                    /* about -64 dBFS: nothing is playing */

struct packet {                         /* audio_reactive.cpp, audioSyncPacket */
	char header[6];
	uint8_t gap1[2];
	float raw, smooth;
	uint8_t peak, gap2, bands[16];
	uint16_t gap3;
	float magnitude, major;
} __attribute__((packed));

/* WLED's own band edges, in Hz, and its correction for music's falling spectrum. */
static const float edge[17] = { 43, 86, 129, 216, 301, 430, 560, 818, 1120, 1421, 1895, 2412, 3015, 3704, 4479, 7106, 9259 };
static const float pink[16] = { 1.70f, 1.71f, 1.73f, 1.78f, 1.68f, 1.56f, 1.55f, 1.63f, 1.79f, 1.62f, 1.80f, 2.06f, 2.47f, 3.35f, 6.83f, 9.55f };

static void fft(float *re, float *im)
{
	for (int i = 1, j = 0; i < N; i++) {
		int bit = N >> 1;

		for (; j & bit; bit >>= 1)
			j ^= bit;
		j ^= bit;
		if (i < j) {
			float t = re[i]; re[i] = re[j]; re[j] = t;
			t = im[i]; im[i] = im[j]; im[j] = t;
		}
	}
	for (int len = 2; len <= N; len <<= 1) {
		double a = -2 * M_PI / len;

		for (int k = 0; k < len / 2; k++) {
			float wr = (float)cos(a * k), wi = (float)sin(a * k);

			for (int i = k; i < N; i += len) {
				int j = i + len / 2;
				float xr = re[j] * wr - im[j] * wi, xi = re[j] * wi + im[j] * wr;

				re[j] = re[i] - xr; im[j] = im[i] - xi;
				re[i] += xr; im[i] += xi;
			}
		}
	}
}

int main(int argc, char **argv)
{
	static float ring[N], re[N], im[N];
	static unsigned char in[HOP * FRAME];
	int first = argc > 2 ? atoi(argv[2]) - 1 : 4, pos = 0, since_peak = 99, fd = -1, i, b;
	float shown[16] = { 0 }, top = 0, loud = 0, vol = 0, low_avg = 0;
	struct sockaddr_in to = { .sin_family = AF_INET, .sin_port = htons(11988) };

	if (argc < 2 || first < 0 || first > 4 || (strcmp(argv[1], "-") && inet_pton(AF_INET, argv[1], &to.sin_addr) != 1)) {
		fputs("usage: djm-bands ADDRESS|- [first channel 1-5] < raw 6-channel S24_3LE 48 kHz\n", stderr);
		return 2;
	}
	if (strcmp(argv[1], "-") && (fd = socket(AF_INET, SOCK_DGRAM, 0)) < 0)
		return 1;
	while (fread(in, FRAME, HOP, stdin) == HOP) {
		struct packet p = { .header = "00002" };
		float band[16], best = 0, rms = 0, low;
		int at = 0;

		for (i = 0; i < HOP; i++) {
			float s = 0;

			for (int c = 0; c < 2; c++) {
				const unsigned char *q = in + i * FRAME + 3 * (first + c);
				int v = q[0] | q[1] << 8 | q[2] << 16;

				s += (float)((v ^ 0x800000) - 0x800000) / 16777216.0f;
			}
			ring[pos] = s;
			pos = (pos + 1) % N;
			rms += s * s / HOP;
		}
		rms = sqrtf(rms);
		for (i = 0; i < N; i++) {
			re[i] = ring[(pos + i) % N] * (0.5f - 0.5f * cosf(2 * (float)M_PI * i / N));
			im[i] = 0;
		}
		fft(re, im);
		for (b = 0; b < 16; b++) {
			int lo = (int)(edge[b] * N / RATE + 0.5f), hi = (int)(edge[b + 1] * N / RATE + 0.5f);
			float sum = 0;

			for (i = lo; i < hi || i == lo; i++) {
				float m = sqrtf(re[i] * re[i] + im[i] * im[i]) * 4 / N;

				sum += m;
				if (m > best) {
					best = m;
					at = i;
				}
			}
			band[b] = sum / (hi > lo ? hi - lo : 1) * pink[b];
		}
		/*
		 * Against the loudest of the last while (halves in 12 s), so that a quiet
		 * master lights the strip like a loud one. Square root, as WLED's default.
		 */
		top *= 0.99885f;
		loud *= 0.99885f;
		for (b = 0; b < 16; b++)
			top = fmaxf(top, band[b]);
		loud = fmaxf(loud, rms);
		if (rms < QUIET)
			memset(band, 0, sizeof(band));
		for (b = 0; b < 16; b++) {
			float v = top > 0 ? 255 * sqrtf(band[b] / top) : 0;

			/* Up at once, down over a third of a second: lively, not flickering. */
			shown[b] = v > shown[b] ? shown[b] + 0.7f * (v - shown[b]) : shown[b] + 0.13f * (v - shown[b]);
			p.bands[b] = (uint8_t)(shown[b] > 255 ? 255 : shown[b] < 0 ? 0 : shown[b]);
		}
		p.raw = rms < QUIET || loud <= 0 ? 0 : 200 * rms / loud;
		vol += (p.raw > vol ? 0.5f : 0.1f) * (p.raw - vol);
		p.smooth = vol;
		low = (band[0] + band[1] + band[2]) / 3;
		if (low > 1.6f * low_avg && low > 0.15f * top && since_peak > 9) {
			p.peak = 1;
			since_peak = 0;
		}
		since_peak++;
		low_avg += 0.08f * (low - low_avg);
		p.major = at ? (float)at * RATE / N : 1;
		p.magnitude = top > 0 && rms >= QUIET ? 3000 * best / top : 0;
		if (fd < 0) {
			if (fwrite(&p, sizeof(p), 1, stdout) != 1 || fflush(stdout))
				return 1;
		} else {
			sendto(fd, &p, sizeof(p), 0, (struct sockaddr *)&to, sizeof(to));
		}
	}
	return 0;
}
