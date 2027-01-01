# Live stems: a record without its vocals, while it plays

Four buttons on a deck that is on thru: **no vocals**, **vocals**, **no drums** and **drums**. They work on the record as it turns, with no delay.

It is an **experiment**, *off* to begin with, and it does not quite work: the voice is turned down a lot, not gone. For a loop there is something much
better, [its stems in the pads](live-loop.md#drums-bass-vocals-other). The owner's idea of 1 January 2027, to play with. It has been heard from a Mac only, on the owner's records;
nobody has tried it on the box.

![Deck 1 with "no vocals" lit, above the time](live-loop/live-stems.png)

On this page: [playing with it](#playing-with-it) · [how good it is](#how-good-it-is) · [what it costs](#what-it-costs) · [how it works](#how-it-works) · [the network](#the-network) · [next](#next)

## Playing with it

1. options > controller > sampler pads > **how they work**, and there **live stems**: *on*.
2. A record on thru. Where the title of a track would be there are four buttons.
3. Tap one. Tap it again, and you have the whole record back. Only one is lit at a time.

On the mixer, **SHIFT + hot cue 4** is *no vocals*, on and off.

- **It can be wrong, so listen first:** with the fader down, and the headphone CUE of the channel lit.
- **The loop of the deck goes through it too.** So a loop can go on without its vocals.
- **What a pad takes is whole.** You can take a loop with its vocals while the room hears none.
- **Is the row not on the options page?** Then its [network](#the-network) is not on the box.
- *Off* means off: nothing is computed. And as long as none of the four is lit, the record goes through untouched, bit for bit.

## How good it is

On the owner's records, none of which it had heard before, next to a big program that had all the time it wanted (`htdemucs`, which also makes the stems of the loops). The first line is
from 15 places on four records, and says what it was in the middle; the others are from three places on three of them:

| | what it is for | and what it should leave alone |
|---|---|---|
| **no vocals** | the voice is 10 dB softer; 15 at best, 6 at worst | the rest loses 1 dB; 4 at worst |
| **vocals** | the rest is 10 to 17 dB softer | the voice loses 1 to 2 dB |
| **no drums** | the drums are 8 to 19 dB softer | the rest loses 1 to 2 dB |
| **drums** | the rest is 9 to 14 dB softer | the drums lose 1 to 2 dB |

10 dB is about half as loud. Under a beat the voice then mostly sinks into the mix.

- **The start of a word gets through:** it has to hear the voice before it can turn it down. That is a few hundredths of a second.
- **Best** with a voice over a beat. Where the voice is nearly all there is, more of the rest goes with it.
- **No buttons for bass and the rest:** that was tried as well, and is not good enough.

## What it costs

On the Pi a deck on thru takes **30 % of one of its four cores**, two decks 34 % each: 3.3 to 3.7 ms for every 10.7 ms of music, and 5.5 at most in the test. Also while no button is lit, as it has to know what
goes on before it is asked. And 10 MB of memory for each deck. The audio thread itself needs 0.1 ms more of every 5.3 while a button is lit, and nothing while none is.

If the sound crackles or the panel gets slow, switch it off first.

## How it works

Most ways to take a voice out of a mix need to hear what comes next, and give the music back late. For a record that is mixed by hand, late will not do. So:

1. A thread beside the audio thread hears the last 43 ms of the record, 94 times a second. A small network says of each of 1025 frequencies how much of it is drums, bass, other and vocals.
2. From that it makes a **filter** that lets through what is wanted. Of all the filters that do so, it takes the one that is the least late itself (minimum phase).
3. The audio thread puts the record through the newest of these filters, and goes from one to the next within 11 ms.

So what is heard is the record of this moment, and only what is *known* about it is 10 to 30 ms old. Applied to the very sound that it was made from, the same network takes away 1 dB more, and everything is 21 ms
late plus the time to compute. That was not worth it.

| In Mixxx, `src/engine/wax/` | |
|---|---|
| `WaxLiveNet`, `waxproduct` | the network, without any library: 20 million products for each step |
| `WaxLiveEar` | from sound to network, and from what that says to a filter |
| `WaxLiveFilter` | the filter, for the middle and the sides of the stereo picture, and how one turns into the next |
| `WaxLiveParts` | the thread, and what the audio thread sees of it |
| `WaxDeck` | the four buttons. It comes after the loop, and after everything that takes from the record |

If the thread is late the last filter stays; if it is far behind, it leaves out what it has missed. With the needle up it has nothing to do. Tests: `src/test/waxliveparts_test.cpp`, and `WaxDeckLiveTest` in
`waxdeck_test.cpp`, with a small network that only knows high from low. The controls are in [live-loop-build.md](live-loop-build.md#controls).

## The network

2.5 million numbers, learned in 4.2 hours on the owner's Mac from 625 songs: 119 of the owner's, and 506 from the Free Music Archive. 42 others were kept to test it. `htdemucs` had taken them all apart, so that is who it
learned from, and it cannot get better than that. Half of what it heard were songs as they are, and half had the drums of one, the bass of another and the voice of a third; all of it faster or slower, with other tone, hiss
and crackle.

**It is not in this repository,** because it has learned from the owner's music. It is one file of 9.9 MB, `live-parts.net`. On the Mac it is in `../appliance-live-stems`, with the programs that made it, and
`pc/deploy-extras.sh live-loop` takes it along to `~/.mixxx/live-parts.net` on the box. Without it Mixxx has no such row on the options page, and nothing else is different.

Whoever wants one of their own: `waxlivenet.cpp` says what it is made of, in the order in which it reads the file.

## Next

Only if playing with it is fun:

- **The voice rings out** in an echo when it goes, as a stem of a loop does, instead of being gone at once.
- **More songs to learn from,** above all more records, and some longer training.
- **The big program for a whole record,** the day before: then it would be as good as a loop's stems. But the box would have to find out where on the record the needle is, each time.
