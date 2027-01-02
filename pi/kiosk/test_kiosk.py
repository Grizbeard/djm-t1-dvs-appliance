"""mixxx-kiosk against stand-ins for Mixxx, the compositor and the system: which Mixxx it
starts, and what it does when that quits or crashes. Needs no Pi: python3 test_kiosk.py

SPDX-License-Identifier: MIT
"""
import os
import signal
import subprocess
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIOSK = os.path.join(HERE, "mixxx-kiosk")
MIXXX = """#!/bin/bash
name=$(basename "$(dirname "$(dirname "$0")")")
echo "$name $*" >>"$T/starts"
echo $$ >"$T/pid"
mkdir -p "$T/proc/$$"
[ -e "$T/$name.crashes" ] && exit 139
trap 'echo closed >>"$T/ended"; exit 0' USR1
caught=0000000180010000
[ -e "$T/$name.heeds" ] && trap 'echo told >>"$T/ended"; exit 143' TERM && caught=0000000180014000
printf 'Name:\tmixxx\nSigCgt:\t%s\n' "$caught" >"$T/proc/$$/status"
while :; do /bin/sleep 0.05; done
"""
STUBS = {
    "logger": 'shift 3; echo "$*" >>"$T/log"',
    "aconnect": """p=$(cat "$T/bridge" 2>/dev/null) && echo "client 20: 'Pioneer DJM-T1' [type=user,pid=$p]\"""",
    "wlr-randr": "echo '  Transform: 90'",
    # A window that asks something lets no other one of Mixxx's be closed.
    "wlrctl": '[ "$2" = close ] && [ ! -e "$T/asks" ] && kill -USR1 "$(cat "$T/pid")"',
    "systemctl": 'case "$*" in is-system-running) echo running ;; *poweroff) echo off >>"$T/off" ;; esac',
    "pgrep": 'p=$(cat "$T/pid" 2>/dev/null) && kill -0 "$p" 2>/dev/null && echo "$p"',
    "pkill": ":",
    "sleep": 'exec /bin/sleep "$(awk "BEGIN { print $1 / 20 }")"',
}


class Kiosk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = tmp.name
        for name, body in STUBS.items():
            self.program(os.path.join("bin", name), "#!/bin/bash\n" + body + "\n")
        self.program("stock/bin/mixxx", MIXXX)
        self.program("live/bin/mixxx", MIXXX)
        os.mkdir(os.path.join(self.t, "home"))
        self.env = dict(os.environ, T=self.t, HOME=os.path.join(self.t, "home"), XDG_RUNTIME_DIR=self.t,
                        PATH=os.path.join(self.t, "bin") + ":" + os.environ["PATH"], READY_TIMEOUT="1",
                        PROC=os.path.join(self.t, "proc"),
                        STOCK=os.path.join(self.t, "stock/bin/mixxx"), LIVE=os.path.join(self.t, "live/bin/mixxx"))
        self.env.pop("LABWC_PID", None)
        self.sup = None
        self.addCleanup(self.stop)

    def program(self, path, text):
        path = os.path.join(self.t, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def start(self):
        self.sup = subprocess.Popen([KIOSK], env=self.env, start_new_session=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        if self.sup:
            try:
                os.killpg(self.sup.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.sup.wait()

    def put(self, name, text=""):
        path = os.path.join(self.t, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def mixer(self, bridge):
        self.put("bridge", bridge)
        self.put("proc/asound/DJMT1Audio/stats")

    def read(self, name):
        try:
            with open(os.path.join(self.t, name)) as f:
                return f.read().split("\n")[:-1]
        except FileNotFoundError:
            return []

    def starts(self):
        return [s.split()[0] for s in self.read("starts")]

    def wait(self, what, seconds=15):
        end = time.time() + seconds
        while not what():
            self.assertLess(time.time(), end, "starts %s, log %s" % (self.starts(), self.read("log")))
            time.sleep(0.05)

    def use(self, *which):
        r = subprocess.run([KIOSK, "use", *which], env=self.env, capture_output=True, text=True, timeout=30)
        return r.returncode, (r.stdout + r.stderr).split("\n")

    def test_the_boxs_own_unless_told(self):
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        self.assertEqual(self.read("starts"), ["stock --full-screen"])
        self.assertEqual(self.use()[1][0], self.env["STOCK"])

    def test_there_and_back(self):
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        code, out = self.use("live")
        self.assertEqual((code, out[0]), (0, self.env["LIVE"]))
        self.wait(lambda: self.starts() == ["stock", "live"])
        self.assertIn("chosen", self.use()[1][1])
        self.use("stock")
        self.wait(lambda: self.starts() == ["stock", "live", "stock"])
        self.assertEqual(self.read("off"), [])

    def test_later_is_when_it_starts_the_next_time(self):
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        code, out = self.use("live", "later")
        self.assertEqual((code, out[0]), (0, self.env["LIVE"]))
        time.sleep(0.5)
        self.assertEqual(self.starts(), ["stock"])
        subprocess.run([KIOSK, "restart"], env=self.env, timeout=30)
        self.wait(lambda: self.starts() == ["stock", "live"])
        self.assertEqual(self.use("stock", "now")[0], 2)
        self.assertEqual(self.use()[1][0], self.env["LIVE"])

    def test_without_its_note_a_restart_would_switch_the_pi_off(self):
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        r = subprocess.run([KIOSK, "restart"], env=dict(self.env, XDG_RUNTIME_DIR=os.path.join(self.t, "nowhere")),
                           capture_output=True, text=True, timeout=30)
        time.sleep(0.5)
        self.assertEqual((self.starts(), self.read("off")), (["stock"], []))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not restarted", r.stderr)

    def test_it_is_remembered(self):
        self.assertEqual(self.use("live")[0], 0)        # with no Mixxx running
        self.start()
        self.wait(lambda: self.starts() == ["live"])

    def test_two_crashes_and_it_is_the_boxs_own(self):
        self.use("live")
        open(os.path.join(self.t, "live.crashes"), "w").close()
        self.start()
        self.wait(lambda: len(self.starts()) == 3)
        self.assertEqual(self.starts(), ["live", "live", "stock"])
        out = self.use()[1]
        self.assertEqual(out[0], self.env["STOCK"])
        self.assertIn("crashed twice", out[1])
        time.sleep(0.5)
        self.assertIsNone(self.sup.poll())
        self.assertEqual(len(self.starts()), 3)
        self.assertEqual(self.read("off"), [])

    def test_one_that_is_not_there(self):
        self.use("live")
        os.unlink(self.env["LIVE"])
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        self.assertEqual(self.use("live")[0], 1)
        self.assertEqual(self.use("something")[0], 2)
        time.sleep(0.3)
        self.assertEqual(self.starts(), ["stock"])

    def test_quitting_either_powers_off(self):
        for which in ("stock", "live"):
            with self.subTest(which):
                self.use(which)
                n = len(self.starts())
                self.start()
                self.wait(lambda: len(self.starts()) == n + 1)
                time.sleep(0.2)
                os.kill(int(self.read("pid")[0]), signal.SIGUSR1)
                self.sup.wait(10)
                self.assertEqual(self.read("off"), ["off"])
                os.unlink(os.path.join(self.t, "off"))

    def test_the_boxs_own_crashing_ends_after_three(self):
        open(os.path.join(self.t, "stock.crashes"), "w").close()
        self.start()
        self.sup.wait(20)
        self.assertEqual(self.starts(), ["stock"] * 3)
        self.assertEqual(self.read("off"), [])


    def test_the_mixer_is_back_and_mixxx_starts_again(self):
        self.mixer("1001")
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        self.mixer("2002")
        self.wait(lambda: self.starts() == ["stock"] * 2)
        self.assertEqual((self.read("ended"), self.read("off")), (["closed"], []))
        time.sleep(0.5)
        self.assertEqual(len(self.starts()), 2)

    def test_one_that_saves_when_it_is_told_to_stop_is_not_asked(self):
        # A track plays, so it would ask: nobody answers, and after 30 s it was killed.
        self.use("live")
        self.put("live.heeds")
        self.put("asks")
        self.mixer("1001")
        self.start()
        self.wait(lambda: self.starts() == ["live"])
        self.mixer("2002")
        self.wait(lambda: self.starts() == ["live"] * 2)
        self.assertEqual((self.read("ended"), self.read("off")), (["told"], []))
        self.assertNotIn("did not close", " ".join(self.read("log")))
        subprocess.run([KIOSK, "restart"], env=self.env, timeout=30)
        self.wait(lambda: self.starts() == ["live"] * 3)
        self.assertEqual((self.read("ended"), self.read("off")), (["told"] * 2, []))

    def test_one_that_would_lose_everything_is_asked_first(self):
        self.put("asks")
        self.start()
        self.wait(lambda: self.starts() == ["stock"])
        subprocess.run([KIOSK, "restart"], env=self.env, timeout=30)
        self.wait(lambda: self.starts() == ["stock"] * 2)
        self.assertEqual(self.read("ended"), [])
        self.assertIn("did not close within 30 s", " ".join(self.read("log")))

    def test_told_to_stop_by_somebody_else_it_starts_again(self):
        self.use("live")
        self.put("live.heeds")
        self.start()
        self.wait(lambda: self.starts() == ["live"])
        time.sleep(0.2)
        os.kill(int(self.read("pid")[0]), signal.SIGTERM)
        self.wait(lambda: self.starts() == ["live"] * 2)
        self.assertEqual(self.read("off"), [])


if __name__ == "__main__":
    unittest.main()
