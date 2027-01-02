# Recorder: why was the sound interrupted?

The mixer's driver counts every interruption (`capture.xruns` in `/proc/asound/DJMT1Audio/stats`), and Mixxx writes when it
was into its log (`grep interrupted ~/.mixxx/mixxx.log`). Neither says why. This does: it keeps what the kernel did with
Mixxx's audio thread in the half minute before each of them. That is how the one of 1 January 2027 was found
([what it was](../../docs/live-loop-build.md#what-the-audio-thread-must-not-wait-for)).

On the Pi, in this folder:

```sh
sudo nohup ./recorder >/dev/null 2>&1 &     # for a day; or ./recorder 3, for three hours
cat /tmp/djm-recorder/log.txt               # what has happened so far
python3 read.py /tmp/djm-recorder/*.gz      # what the audio thread slept on
sudo touch /tmp/djm-recorder/stop           # enough
```

It can run while somebody plays: the audio thread takes a thousandth of one processor more, and nothing of Mixxx is touched.
It is gone after a restart, and so are its recordings.

Every 5.33 ms the audio thread waits for the sound card, which is the line with `do_sys_poll`. Everything else in the list
it did not choose. Two that have been seen:

| | |
|---|---|
| `migration_entry_wait` | the kernel is moving the page of memory that it needs, and below the list it says who |
| `filemap_fault` | a piece of the program is being read from the card |

If it did not sleep at all but ran for more than 4 ms at a time, Mixxx itself has taken too long.
