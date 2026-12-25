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
            return panel.unit_state(f"LoadState={loaded}\nActiveState={active}\nExecMainStatus={status}\n")
        self.assertEqual(state("inactive"), panel.OFF)
        self.assertEqual(state("active"), panel.ON)
        self.assertEqual(state("activating"), panel.LOOKING)
        self.assertEqual(state("failed", 3), panel.NO_STRIP)
        self.assertEqual(state("failed", 1), panel.ERROR)
        self.assertEqual(state("inactive", loaded="not-found"), panel.ERROR)


    def test_effect_in_the_lights_settings(self):
        text = "DJM_WLED_HOST=x.local\nDJM_WLED_EFFECT=plasma\nDJM_WLED_ARGS=\n"
        self.assertEqual(panel.read_effect(text), 0)
        text = panel.with_setting(text, "DJM_WLED_EFFECT", "meter")
        self.assertEqual(panel.EFFECTS[panel.read_effect(text)], "meter")
        self.assertEqual(text.count("DJM_WLED_EFFECT"), 1)
        self.assertIn("DJM_WLED_HOST=x.local\n", text)
        self.assertEqual(panel.EFFECTS[panel.read_effect("DJM_WLED_HOST=\n")], "beat")
        self.assertEqual(panel.read_effect(panel.with_setting("", "DJM_WLED_EFFECT", "flow")), 1)

    def test_key_detection_can_be_switched_off(self):
        self.assertTrue(panel.wants_key(""))
        off = panel.with_setting("", "DJM_KEY", "off")
        self.assertFalse(panel.wants_key(off))
        self.assertTrue(panel.wants_key(panel.with_setting(off, "DJM_KEY", "on")))
        with tempfile.TemporaryDirectory() as d:
            old, panel.PANEL_CONF = panel.PANEL_CONF, os.path.join(d, "djm-panel.env")
            try:
                panel.again.clear()
                panel.set_key(True)                     # as it is: nothing to do
                self.assertFalse(panel.again.is_set())
                panel.set_key(False)
                self.assertTrue(panel.again.is_set())
                self.assertFalse(panel.wants_key(panel.conf(panel.PANEL_CONF)))
            finally:
                panel.PANEL_CONF = old
                panel.again.clear()

    def test_two_units_from_one_answer(self):
        show = ("LoadState=loaded\nActiveState=active\nExecMainStatus=0\n\n"
                "LoadState=loaded\nActiveState=inactive\nExecMainStatus=0\n")
        old, panel.run = panel.run, lambda *a: type("R", (), {"stdout": show})
        try:
            self.assertEqual(panel.read_units(), (panel.ON, panel.OFF))
        finally:
            panel.run = old

    def test_tempo_messages(self):
        self.assertEqual(panel.bpm_message("1 locked 124.02 0.71 -17.4"), (1, (0xE0, 0x39, 0x30)))
        self.assertEqual((0x30 << 7 | 0x39) / 50, 124.02)
        self.assertEqual(panel.bpm_message("2 listening 0.00 0.20 -17.4"), (2, (0xE1, 0, 0)))
        self.assertEqual(panel.bpm_message("2 timecode 0.00 0.00 -19.3"), (2, (0xE1, 1, 0)))
        self.assertEqual(panel.bpm_message("1 silent 0.00 0.00 -82.0"), (1, (0xE0, 1, 0)))
        self.assertEqual(panel.beat_message("2 beat 12.345"), (0xBF, 0x22, 1))
        self.assertEqual(panel.beat_message("1 hit 3.000"), (0xBF, 0x21, 2))
        self.assertIsNone(panel.beat_message("1 locked 124.02 0.71 -17.4"))
        self.assertIsNone(panel.bpm_message("2 beat 12.345"))
        self.assertEqual(panel.key_message("1 key 8A 0.74 -12"), (1, (0xBF, 0x25, 8)))
        self.assertEqual(panel.key_message("2 key 12B 0.60 3"), (2, (0xBF, 0x26, 24)))
        self.assertEqual(panel.key_message("2 key - 0.00 0"), (2, (0xBF, 0x26, 0)))
        self.assertIsNone(panel.key_message("2 locked 124.02 0.71 -17.4"))
        self.assertIsNone(panel.bpm_message("1 key 8A 0.74 -12"))
        for bad in ("", "3 locked 1 1 1", "1 locked x 0 0", "djmt1-bpm: hello"):
            self.assertIsNone(panel.bpm_message(bad))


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
    beginTimer: (ms, f, once) => timers.push({ ms, f, once, next: now + ms }),
    stopTimer: (id) => { timers[id - 1].f = null; },
    getValue: (g, k) => ctl[k],
    setValue: (g, k, v) => { ctl[k] = v; },
  },
};
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.T = T1Panel;", ctx);
const run = (ms) => { for (const end = now + ms; now < end;) { now += 100;
  for (const t of timers) if (t.f && now >= t.next) { const f = t.f; t.next = now + t.ms; if (t.once) t.f = null; f(); } } };
const tap = () => conns.filter((c) => c[0] === "wled_tap").forEach((c) => c[1](1));
const hear = (v) => ctx.T.heardLight(15, 0x20, v, 0xBF, "[TerminalWide]");
const out = {};
ctx.T.init(); run(5000); out.beforeSkin = sent.length;
skin = true; ctl.wled_state = 5; run(1500); out.asks = sent.splice(0);
out.connections = conns.filter((c) => c[0] === "wled_tap").length;
hear(0); out.off = ctl.wled_state; tap(); out.pressOff = sent.splice(0);
hear(2); tap(); out.pressLooking = sent.splice(0);
hear(1); tap(); out.pressOn = sent.splice(0);
hear(3); tap(); out.pressNoStrip = sent.splice(0);
hear(1); run(10000); out.after10s = ctl.wled_state; run(6000); out.after16s = ctl.wled_state;
hear(1); out.back = ctl.wled_state;
const shows = () => [ctl.vinyl_bpm_show_1, ctl.vinyl_bpm_show_2];
out.showEmpty = shows(); ctl.track_loaded = 1; conns.find((c) => c[0] === "track_loaded")[1](1);
out.showTrack = shows(); ctl.passthrough = 1; conns.find((c) => c[0] === "passthrough")[1](1);
out.showThru = shows();
ctx.T.heardBpm(1, 0x39, 0x30, 0xE1, "[TerminalWide]"); out.bpm = [ctl.vinyl_bpm_1, ctl.vinyl_bpm_2];
run(15000); out.bpmStale = ctl.vinyl_bpm_2;
sent.length = 0; const fire = (k, ...a) => conns.filter((c) => c[0] === k).forEach((c) => c[1](...a));
ctx.T.heardBeat(15, 0x22, 1); out.lampOn = ctl.wax_lamp_2; run(200); out.lampOff = ctl.wax_lamp_2;
ctl.vinyl_bpm_2 = 119; fire("wax_tap_2", 1, "[TerminalWide]", "wax_tap_2"); out.tapped = [ctl.vinyl_bpm_2, sent.splice(0)];
conns.filter((c) => c[0] === "beat_active")[1][1](1, "[Channel2]", "beat_active"); out.beatOnThru = sent.splice(0);
ctl.passthrough = 0; conns.filter((c) => c[0] === "beat_active")[1][1](1, "[Channel2]", "beat_active"); out.trackBeat = sent.splice(0);
sent.length = 0; ctl.radio_state = 0; fire("radio_tap", 1, "[TerminalWide]", "radio_tap");
ctl.radio_state = 1; fire("radio_tap", 0, "[TerminalWide]", "radio_tap"); fire("effect_tap", 1, "[TerminalWide]", "effect_tap");
out.radioAndEffect = sent.splice(0);
ctx.T.heardKey(15, 0x26, 17); out.key = ctl.wax_key_2; fire("wax_tap_2", 0, "[TerminalWide]", "wax_tap_2"); out.keyAfterTap = ctl.wax_key_2;
ctx.T.heardRadio(15, 0x23, 1); ctx.T.heardEffect(15, 0x24, 3); out.shown = [ctl.radio_state, ctl.effect_state];
sent.length = 0; ctl.key_state = 1; fire("key_tap", 1, "[TerminalWide]", "key_tap"); ctl.wax_key_1 = 9; ctx.T.heardKeyState(15, 0x27, 0);
out.keyOff = [sent.splice(0), ctl.key_state, ctl.wax_key_1]; fire("key_tap", 0, "[TerminalWide]", "key_tap"); out.keyOn = sent.splice(0);
console.log(JSON.stringify(out));
"""


# The same in a Mixxx that has the beat of the record on thru itself.
MOCK_WAX = r"""
const fs = require("fs"), vm = require("vm");
let now = 1e6, timers = [], conns = [], sent = [];
const v = { "[Wax],present": 1, "[Wax],enabled": 1, "[Channel1],passthrough": 0, "[Channel2],passthrough": 1, "[Channel2],wax_bpm": 0 };
const set = (g, k, x) => { v[g + "," + k] = x; conns.filter((c) => c[0] === g && c[1] === k).forEach((c) => c[2](x, g, k)); };
const ctx = {
  Date: { now: () => now },
  midi: { sendShortMsg: (a, b, c) => sent.push([a, b, c]) },
  engine: {
    makeConnection: (g, k, f) => { conns.push([g, k, f]); return {}; },
    beginTimer: (ms, f, once) => timers.push({ ms, f, once, next: now + ms }),
    stopTimer: (id) => { timers[id - 1].f = null; },
    getValue: (g, k) => v[g + "," + k] || 0, setValue: set,
  },
};
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.T = T1Panel;", ctx);
const run = (ms) => { for (const end = now + ms; now < end;) { now += 50;
  for (const t of timers) if (t.f && now >= t.next) { const f = t.f; t.next = now + t.ms; if (t.once) t.f = null; f(); } } };
const S = "[TerminalWide]", bpm = () => v[S + ",vinyl_bpm_2"], out = {};
const panelSays = (x) => { const f = Math.round(x * 50); ctx.T.heardBpm(1, f & 0x7F, f >> 7, 0xE1, S); };
ctx.T.init(); run(1500);
panelSays(102.4); run(200); out.beforeMixxxKnows = bpm();
const lampBy = (x) => { ctx.T.heardBeat(15, 0x22, x); const l = v[S + ",wax_lamp_2"] || 0; run(200); return l; };
out.lampBefore = [lampBy(1), lampBy(2)];
set("[Channel2]", "wax_bpm", 128.0041); run(200); out.mixxxKnows = bpm();
panelSays(102.4); run(200); out.panelSaysOtherwise = bpm();
out.lampByPanel = [lampBy(1), lampBy(2)];
set("[Channel2]", "wax_count", 3); out.lampByMixxx = v[S + ",wax_lamp_2"]; run(200); out.lampOff = v[S + ",wax_lamp_2"];
run(20000); out.panelGone = bpm();
set("[Channel2]", "wax_bpm", 0); run(200); panelSays(128); out.needleUp = bpm();
set("[Channel2]", "wax_bpm", 95.5); run(200); out.nextRecord = bpm();
const reset = []; conns.push(["[Channel2]", "wax_beats_reset", (x) => reset.push(x)]);
set(S, "wax_tap_2", 1); out.tap = [reset, bpm()];
set("[Wax]", "enabled", 0); run(200); panelSays(102.4); run(200); out.switchedOff = bpm();
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Mapping(unittest.TestCase):
    def test_where_mixxx_has_the_beat_that_counts(self):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(MOCK_WAX)
        self.addCleanup(os.unlink, f.name)
        got = json.loads(subprocess.run(["node", f.name, os.path.join(HERE, "T1-Panel-scripts.js")],
                                        capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got, {
            "beforeMixxxKnows": 0, "lampBefore": [0, 2], "mixxxKnows": 128, "panelSaysOtherwise": 128,
            "lampByPanel": [0, 0], "lampByMixxx": 1, "lampOff": 0, "panelGone": 128,
            "needleUp": 0, "nextRecord": 95.5, "tap": [[1, 0], 0], "switchedOff": 102.4})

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
            "after10s": 1, "after16s": 5, "back": 1,
            "showEmpty": [1, 1], "showTrack": [0, 0], "showThru": [1, 1],
            "bpm": [0, 124.02], "bpmStale": 0, "lampOn": 1, "lampOff": 0,
            "tapped": [0, [[0xBF, 0x12, 2]]], "beatOnThru": [], "trackBeat": [[0xBF, 0x22, 1]],
            "radioAndEffect": [[0xBF, 0x13, 127], [0xBF, 0x13, 0], [0xBF, 0x14, 127]], "shown": [1, 3], "keyOff": [[[0xBF, 0x15, 0]], 0, 0], "keyOn": [[0xBF, 0x15, 127]], "key": 17, "keyAfterTap": 0})


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class SyncToARecord(unittest.TestCase):
    """The mapping's script against a model of Mixxx's clock and decks (sync_model.js)."""

    def test_every_scenario(self):
        r = subprocess.run(["node", os.path.join(HERE, "sync_model.js"),
                            os.path.join(HERE, "T1-Panel-scripts.js"), "--json"],
                           capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        got = json.loads(r.stdout)
        self.assertEqual(got["fails"], [])
        self.assertGreater(len(got["rows"]), 25)

    def test_both_sides_agree_on_the_lead(self):
        with open(os.path.join(HERE, "sync_model.js")) as f:
            self.assertIn(f"const LEAD_MS = {panel.BEATS[-1]};", f.read())


if __name__ == "__main__":
    unittest.main()
