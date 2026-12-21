"""Tests for the panel link: python3 -m unittest, from this directory. The mapping
script is run by Node against a mock of Mixxx's engine, if Node is installed."""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


panel, cfg = load("djm_panel", "djm-panel.py"), load("mixxx_cfg", "mixxx_cfg.py")


class Service(unittest.TestCase):
    def test_reads_channel_16_only(self):
        line = " 14:0   Control change         15, controller 16, value 127"
        self.assertEqual(panel.parse(line), (16, 127))
        self.assertIsNone(panel.parse(line.replace("15,", "0,")))
        self.assertIsNone(panel.parse(" 14:0   Note on                15, note 16, velocity 127"))

    def test_states(self):
        def state(active, status=0, loaded="loaded"):
            return panel.light_state(f"LoadState={loaded}\nActiveState={active}\nExecMainStatus={status}\n")
        self.assertEqual(state("inactive"), panel.OFF)
        self.assertEqual(state("active"), panel.ON)
        self.assertEqual(state("activating"), panel.LOOKING)
        self.assertEqual(state("failed", 3), panel.NO_STRIP)
        self.assertEqual(state("failed", 1), panel.ERROR)
        self.assertEqual(state("inactive", loaded="not-found"), panel.ERROR)


class Settings(unittest.TestCase):
    TEXT = "[ControllerPreset]\nA_1 /x.xml\n\n[Controller]\nA_1 1\n\n[Controls]\nCueDefault 0\n"

    def test_adds_changes_and_leaves_the_rest(self):
        t = cfg.put(self.TEXT, "[Controller]", "midi_through_enabled", "1")
        t = cfg.put(t, "[Controller]", "A_1", "0")
        t = cfg.put(t, "[New]", "k", "v w")
        self.assertEqual(cfg.get(t, "[Controller]", "midi_through_enabled"), "1")
        self.assertEqual(cfg.get(t, "[Controller]", "A_1"), "0")
        self.assertEqual(cfg.get(t, "[ControllerPreset]", "A_1"), "/x.xml")
        self.assertEqual(cfg.get(t, "[New]", "k"), "v w")
        self.assertEqual(cfg.get(t, "[Controls]", "CueDefault"), "0")
        self.assertEqual(t.count("[Controller]\n"), 1)

    def test_check_then_set_keeps_a_backup(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "mixxx.cfg")
            with open(path, "w") as f:
                f.write(self.TEXT)
            args = [path, "[Controller]", "B", "1"]
            self.assertEqual(cfg.main(["x", "--check"] + args), 1)
            self.assertEqual(cfg.main(["x", "--set"] + args), 0)
            self.assertEqual(cfg.main(["x", "--check"] + args), 0)
            baks = [n for n in os.listdir(d) if ".bak-" in n]
            self.assertEqual(len(baks), 1)
            with open(os.path.join(d, baks[0])) as f:
                self.assertEqual(f.read(), self.TEXT)


MOCK = r"""
const fs = require("fs"), vm = require("vm");
let now = 1e6, skin = false, timers = [], conns = [], sent = [], ctl = {};
const ctx = {
  Date: { now: () => now },
  midi: { sendShortMsg: (a, b, c) => sent.push([a, b, c]) },
  engine: {
    makeConnection: (g, k, f) => { if (!skin) return undefined; conns.push([k, f]); return {}; },
    beginTimer: (ms, f) => timers.push({ ms, f, next: now + ms }),
    stopTimer: (id) => { timers[id - 1].f = null; },
    getValue: (g, k) => ctl[k],
    setValue: (g, k, v) => { ctl[k] = v; },
  },
};
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.T = T1Panel;", ctx);
const run = (ms) => { for (const end = now + ms; now < end;) { now += 100;
  for (const t of timers) if (t.f && now >= t.next) { t.next = now + t.ms; t.f(); } } };
const tap = () => conns.filter((c) => c[0] === "wled_tap").forEach((c) => c[1](1));
const hear = (v) => ctx.T.heardLight(15, 0x20, v, 0xBF, "[TerminalWide]");
const out = {};
ctx.T.init(); run(5000); out.beforeSkin = sent.length;
skin = true; ctl.wled_state = 5; run(1500); out.asks = sent.splice(0);
out.connections = conns.length;
hear(0); out.off = ctl.wled_state; tap(); out.pressOff = sent.splice(0);
hear(2); tap(); out.pressLooking = sent.splice(0);
hear(1); tap(); out.pressOn = sent.splice(0);
hear(3); tap(); out.pressNoStrip = sent.splice(0);
hear(1); run(10000); out.after10s = ctl.wled_state; run(6000); out.after16s = ctl.wled_state;
hear(1); out.back = ctl.wled_state;
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Mapping(unittest.TestCase):
    def test_against_a_mock_engine(self):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(MOCK)
        self.addCleanup(os.unlink, f.name)
        got = json.loads(subprocess.run(["node", f.name, os.path.join(HERE, "T1-Panel-scripts.js")],
                                        capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got, {
            "beforeSkin": 0, "asks": [[0xBF, 0x11, 127]], "connections": 1, "off": 0,
            "pressOff": [[0xBF, 0x10, 127]], "pressLooking": [[0xBF, 0x10, 0]],
            "pressOn": [[0xBF, 0x10, 0]], "pressNoStrip": [[0xBF, 0x10, 127]],
            "after10s": 1, "after16s": 5, "back": 1})


if __name__ == "__main__":
    unittest.main()
