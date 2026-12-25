// A small model of what SYNC to a record leans on in Mixxx, to run the mapping's
// script against: the internal clock, the sync engine and two decks, ported from
// src/engine/sync/{internalclock,enginesync,synccontrol}.cpp, controls/bpmcontrol.cpp
// and enginebuffer.cpp (2.7), one step per 256-frame audio callback, with the script's
// timers and MIDI arriving in between as they do on the Pi.
//
//   node sync_model.js T1-Panel-scripts.js            every scenario, a table
//   node sync_model.js T1-Panel-scripts.js --json     the same for the tests
//   ... --detector PATH/djmt1-bpm                     the messages come from the real
//                                                     detector, on synthetic drums
// What it cannot say: how long the sound card and the mixer really take (OUT_MS and
// IN_MS are worked out in README.md), or what a listener hears.
//
// SPDX-License-Identifier: MIT
"use strict";
const fs = require("fs"), vm = require("vm"), cp = require("child_process");

const BUF_MS = 256 / 48;        // one audio callback
const OUT_MS = 10.3;            // from a callback to the first sample it made being heard
const IN_MS = 2.5;              // from the needle to the computer
const GRID_MS = 0.3;            // a hit starts this long before Mixxx's grid line for it
const TOLD_MS = 4.3;            // and this long before djmt1-bpm's beat: both the median of 127 tracks
const LEAD_MS = 40;             // djm-panel.py: --beat-lead
const NONE = 0, FOLLOWER = 1, SOFT = 2, EXPLICIT = 3;

let seed = 1;
const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
const wrap = (x, m) => x - Math.round(x / m) * m;

class Mixxx {
    constructor(script, wax) {
        this.now = 1e6;                 // ms, what Date.now() says
        this.wax = wax || null;         // a Mixxx that counts and loops records, and its record
        this.v = {}; this.conns = []; this.timers = []; this.nextId = 1; this.queue = [];
        this.writes = [];               // what the script wrote outside [TerminalWide]
        this.leader = null; this.trace = [];
        this.clock = { g: "[InternalClock]", mode: NONE, base: 124, pos: 0 };
        this.v["[InternalClock],bpm"] = 124;
        this.decks = [1, 2].map((n) => ({ n, g: `[Channel${n}]`, mode: NONE, adj: 1, local: 0, pos: 0,
            target: 0, unmult: 0, inst: 0, last: 1, reset: false, bd: 0, req: null, speed: 0, seeks: 0 }));
        for (const k of ["wled_tap", "wled_state", "wax_sync_ms"]) this.v["[TerminalWide]," + k] = 0;
        this.v["[TerminalWide],wax_sync_on"] = 1;
        this.v["[Wax],present"] = this.v["[Wax],enabled"] = wax ? 1 : 0;
        const self = this;
        const ctx = { console, Date: { now: () => Math.floor(self.now) },
            midi: { sendShortMsg() {} },
            engine: {
                getValue: (g, k) => {
                    // Mixxx writes a line in its log for every question about a control it has
                    // not got; [Wax],present the skin makes, as 0.
                    if (!self.wax && ((g === "[Wax]" && k !== "present") || (g !== "[TerminalWide]" && k.startsWith("wax_")))) throw new Error("no such control: " + g + "," + k);
                    return self.get(g, k);
                },
                setValue: (g, k, x) => { if (g !== "[TerminalWide]") self.writes.push([self.now, g, k, x]); self.set(g, k, x); },
                makeConnection: (g, k, f) => { self.conns.push({ k: g + "," + k, f }); return {}; },
                beginTimer: (ms, f, once) => { const id = self.nextId++; self.timers.push({ id, ms, f, once, next: self.now + ms }); return id; },
                stopTimer: (id) => { self.timers = self.timers.filter((t) => t.id !== id); },
            } };
        if (script) {
            vm.runInNewContext(script + "\nthis.T = T1Panel;", ctx);
            this.T = ctx.T;
            this.T.init();
        }
    }
    // -- controls: scripts hear of a change a moment later, on their own thread
    get(g, k) { return this.v[g + "," + k] || 0; }
    put(g, k, x) {
        const key = g + "," + k;
        if ((this.v[key] || 0) === x) return;
        this.v[key] = x;
        for (const c of this.conns) if (c.k === key) this.queue.push([this.now + 0.5, () => c.f(x, g, k)]);
    }
    set(g, k, x) {
        const d = this.decks.find((e) => e.g === g);
        if (g === "[InternalClock]") {
            if (k === "bpm") { this.put(g, k, x); this.clock.base = x; if (this.clock.mode !== NONE) this.leaderBpm(this.clock, x); }
            else if (k === "sync_leader") {
                const c = this.clock;
                if (x > 0) { if (c.mode === SOFT) c.mode = EXPLICIT; else if (c.mode !== EXPLICIT) { if (c.mode === NONE) c.base = this.get(g, "bpm"); this.request(c, EXPLICIT); } }
                else if (c.mode !== FOLLOWER) this.request(c, FOLLOWER);
            } else throw new Error("the script wrote " + g + "," + k);
        } else if (d && k === "sync_enabled") { this.askSync(d, x > 0); }
        else if (d && k === "play") { this.play(d, x > 0); }
        else if (d && k === "bpm") { if (d.local) this.setRatio(d, x / d.local); }
        else if (d && k === "rate") { this.setRatio(d, 1 + x * 0.08); }
        else this.put(g, k, x);
    }
    // -- decks
    load(n, bpm) {
        const d = this.decks[n - 1];
        d.local = 0; d.pos = 8; d.adj = 1;
        this.put(d.g, "track_loaded", 1); this.put(d.g, "file_bpm", bpm);
        this.setRatio(d, 1);                                    // SpeedAutoReset
        d.local = bpm; this.put(d.g, "bpm", bpm * this.ratio(d));
        if (d.mode === FOLLOWER) {                               // SyncControl::setLocalBpm
            const l = this.leader;
            if (l && this.base(l) > 0) { this.distTo(d, this.dist(l)); this.bpmTo(d, this.bpm(l)); }
        } else if (d.mode !== NONE) this.leaderBpm(d, bpm * this.ratio(d) / d.adj);
    }
    ratio(d) { return this.v[d.g + ",rate_ratio"] || 1; }
    setRatio(d, r) {
        if (this.ratio(d) === r) return;
        this.v[d.g + ",rate_ratio"] = r;
        this.put(d.g, "bpm", d.local * r);
        if (d.local > 0 && d.mode !== NONE) this.leaderBpm(d, d.local * r / d.adj);      // slotRateChanged
    }
    playing(s) { return s !== this.clock && this.get(s.g, "play") > 0; }
    play(d, on) {
        if (on && this.get(d.g, "passthrough")) return;
        const was = this.playing(d);
        this.put(d.g, "play", on ? 1 : 0);
        if (was === on) return;
        if (on && this.get(d.g, "quantize")) d.seekPhase = true;
        if (d.mode === NONE) return;
        const l = this.pick(d, on);                             // notifyPlayingAudible
        if (l && l !== this.leader) { this.activate(l, SOFT); this.reinit(l); }
        else { const o = this.only(); if (o) { this.unique(o); this.reinit(o); } }
    }
    askSync(d, on) {
        if (on && this.get(d.g, "passthrough")) return;
        if (!this.playing(d)) this.request(d, on ? FOLLOWER : NONE);
        else d.req = on ? "on" : d.req === "on" ? "onoff" : "off";
    }
    // -- EngineSync
    base(s) { return s === this.clock ? s.base : s.local / s.adj; }
    bpm(s) { return s === this.clock ? this.get(s.g, "bpm") : this.get(s.g, "bpm") / s.adj; }
    dist(s) {
        if (s === this.clock) return s.pos;
        let b = s.bd;
        if (s.adj === 2) { b /= 2; if (s.unmult >= 0.5) b += 0.5; }
        else if (s.adj === 0.5) { if (b >= 0.5) b -= 0.5; b /= 0.5; }
        return b;
    }
    synced() { return this.decks.filter((d) => d.mode !== NONE); }
    only() { const p = this.synced().filter((d) => this.playing(d)); return p.length === 1 ? p[0] : null; }
    mode(s, m) {
        s.mode = m;
        const light = m === SOFT ? 1 : m === EXPLICIT ? 2 : 0;
        this.put(s.g, "sync_leader", light);
        if (s !== this.clock) { this.put(s.g, "sync_enabled", m === NONE ? 0 : 1); if (m === NONE) s.adj = 1; }
    }
    activate(s, m) {
        if (this.leader === s) { if (s.mode !== m) this.mode(s, m); return; }
        const old = this.leader; this.leader = null;
        if (old) this.mode(old, FOLLOWER);
        this.leader = s; this.mode(s, m);
        if (s !== this.clock) this.mode(this.clock, FOLLOWER);
    }
    follower(s) { if (this.leader === s) this.leader = null; this.mode(s, FOLLOWER); }
    pick(trig) {
        const l = this.leader;
        if (l && l.mode === EXPLICIT && this.base(l) > 0) return l;
        const c = this.decks.filter((d) => d.local > 0 && (d === trig || d.mode !== NONE));
        const p = c.filter((d) => this.playing(d));
        if (p.length === 1) return p[0];
        if (p.length > 1) return l && l !== trig && this.playing(l) ? l : p.find((d) => d !== trig);
        return c[0] || null;
    }
    request(s, m) {
        const old = this.leader;
        if (m === EXPLICIT && !(this.base(s) > 0)) m = FOLLOWER;
        if (m === EXPLICIT) this.activate(s, EXPLICIT);
        else if (m === SOFT && this.base(s) > 0 && this.playing(s)) this.activate(s, SOFT);
        else if (m === FOLLOWER || m === SOFT) {
            if (!this.leader || this.leader === s || this.leader.mode !== EXPLICIT) {
                const nl = this.pick(s);
                if (nl) this.activate(nl, SOFT);
                if (nl !== s) this.follower(s);
            } else this.follower(s);
        } else if (s !== this.clock) {
            const was = this.leader === s; if (was) this.leader = null;
            this.mode(s, NONE);
            if (!this.synced().some((d) => d.local > 0)) { this.leader = null; this.mode(this.clock, NONE); }
            else if (was) { const nl = this.pick(null); if (nl) this.activate(nl, SOFT); }
        }
        const o = this.only(); if (o) this.unique(o);
        let src = this.leader;
        if (m === FOLLOWER && s === this.leader && s !== old) src = this.match(s) || s;
        if (src) {
            this.reinit(src);
            if (s !== this.clock) { s.inst = this.bpm(src) * s.adj; if (src !== s && m !== NONE && this.playing(s) && this.get(s.g, "quantize")) s.seekPhase = true; }
        }
    }
    match(r) {                                                  // findBpmMatchTarget: the other deck, if it may be
        const o = this.decks.find((d) => d !== r);
        if (!(o.local > 0)) return null;
        return this.playing(o) || !this.playing(r) ? o : null;
    }
    unique(d) { d.bd += d.offset || 0; d.offset = 0; d.reset = true; }
    reinit(src) {
        if (src !== this.clock) src.adj = 1;
        let b = this.dist(src);
        if (!this.playing(src) && this.synced().some((d) => d !== src && this.playing(d))) b = this.clock.pos;
        const base = this.base(src), bpm = this.bpm(src) || base;
        if (!(bpm > 0)) return;
        if (src !== this.clock) { this.clock.base = base; this.put(this.clock.g, "bpm", bpm); this.clockDist(b); }
        for (const d of this.synced()) {
            const q = this.get(d.g, "bpm") / bpm;
            d.adj = !(q > 0) ? 1 : q * q > 2 ? 2 : q * q < 0.5 ? 0.5 : 1;
            this.bpmTo(d, bpm); this.distTo(d, b);
        }
    }
    bpmTo(d, bpm) { if (d.local > 0) this.setRatio(d, bpm * d.adj / d.local); }
    distTo(d, b) { d.unmult = b; this.aim(d); }
    aim(d) {
        let t = d.unmult;
        if (d.adj === 2) t = (t >= 0.5 ? t - 0.5 : t) * 2;
        else if (d.adj === 0.5) t = t * 0.5 + (d.pos % 1 >= 0.5 ? 0.5 : 0);
        d.target = t;
    }
    leaderBpm(src, bpm) {
        if (src !== this.clock) this.put(this.clock.g, "bpm", bpm);
        for (const d of this.synced()) if (d !== src) this.bpmTo(d, bpm);
    }
    clockDist(b) { this.clock.pos = b; this.put(this.clock.g, "beat_distance", b); for (const d of this.synced()) this.distTo(d, b); }
    // -- what engine/wax shows of the record on deck 2: the beat of what is heard, at the
    // end of the buffer. It notices the fader as late as djmt1-bpm does, being the same, but
    // forgets the record as soon as the needle is up, and needs a while for the next one.
    waxStep() {
        const w = this.wax, t = this.now - w.t0 - IN_MS, s = t / 1000, g = "[Channel2]";
        w.quiet = w.silent && w.silent(s) === "gone" ? w.quiet + BUF_MS : 0;
        if (w.quiet >= 250) { w.P = 0; w.since = Math.floor(s); }
        const near = () => w.beats.reduce((a, x) => (Math.abs(x - t) < Math.abs(a - t) ? x : a)) + TOLD_MS;
        if (Math.floor(s) > w.sec) {
            w.sec = Math.floor(s);
            const P = 60000 / (w.tempo(Math.max(0, w.sec - 4)) + 0.02 * gauss()), late = Math.abs(w.tempo(s) / w.tempo(Math.max(0, s - 4.5)) - 1) > 0.002;
            if (w.sec < w.since + 10) w.P = 0;
            else if (!w.P) { w.P = w.fader = P; w.at = near() + 6 * gauss(); }
            else {
                w.at += Math.round((t - w.at) / w.P) * w.P; w.P = P;
                if (Math.abs(w.fader / P - 1) > 0.003) { w.at -= 4300 * (1 - P / w.fader); w.fader = P; w.settled = s + 3.5; }
                if (!late && !(s < w.settled)) w.at += 0.5 * wrap(near() + 1.5 * gauss() - w.at, P);
            }
        }
        const l = w.loop; let state = 0, at = w.at, P = w.P, speed = 1;
        if (l && s >= l.at && !l.done) {
            if (!l.P) { l.P = w.P; l.from = w.at + Math.round((t - w.at) / w.P) * w.P; l.closes = l.from + l.beats * l.P; }
            state = t < l.closes ? 1 : 2;
            if (s >= l.until) {
                if (!l.back) {
                    l.back = l.from + Math.ceil((t - l.from) / l.P / 4 + 0.125) * 4 * l.P;
                    if (w.P) l.back = w.at + Math.round((l.back - w.at) / w.P) * w.P;
                }
                state = 3;
            }
            if (l.back && t >= l.back) { l.done = true; state = 0; } else if (state > 1) {
                // SPEED: it is played faster and slower, to stay with a drummer
                if (l.speed) speed = l.speed(s);
                l.ahead = (l.ahead || 0) + (speed - 1) * BUF_MS;
                at = l.from - l.ahead; P = l.P;
                (l.places = l.places || []).push([t, (t - at) / P]);
            }
        }
        const i = P ? (t - at) / P : 0;
        this.put(g, "wax_loop_state", state); this.put(g, "wax_bpm", P ? 60000 / P * speed : 0);
        this.put(g, "wax_beat_distance", i - Math.floor(i)); this.put(g, "wax_count", P ? ((Math.floor(i) % 4) + 4) % 4 + 1 : 0);
    }
    // -- one audio callback
    callback() {
        if (this.wax) this.waxStep();
        for (const d of this.synced()) d.inst = this.bpm(this.clock) * d.adj;
        for (const d of this.decks) {
            if (d.req) { const r = d.req; d.req = null; if (r !== "off") this.request(d, FOLLOWER); if (r !== "on") this.request(d, NONE); }
            d.speed = 0;
            if (!this.playing(d) || !(d.local > 0)) continue;
            if (d.seekPhase) {                                  // getBeatMatchPosition: against a playing deck only
                d.seekPhase = false;
                const o = this.decks.find((e) => e !== d);
                if (this.playing(o) && o.local > 0) { d.pos += wrap(o.pos - d.pos, 1); d.seeks++; }
            }
            let rate = this.ratio(d);
            if (d.mode !== NONE) {
                rate = d.inst / d.local;
                if (this.get(d.g, "quantize")) rate *= this.adjust(d); else d.reset = true;
            }
            d.speed = rate;
            d.pos += d.local * rate * BUF_MS / 60000;
        }
        const beat = 60000 / this.bpm(this.clock);
        this.clockDist((this.clock.pos + BUF_MS / beat) % 1);
        for (const d of this.decks) {
            d.bd = ((d.pos % 1) + 1) % 1;
            if (d.local > 0 && d.mode >= SOFT) { if (this.only() === d) this.clockDist(this.dist(d)); }
            else if (d.mode === FOLLOWER) this.aim(d);
            if (this.playing(d)) this.trace.push([this.now + OUT_MS + BUF_MS, d.n, d.pos, d.speed * d.local]);
        }
    }
    adjust(d) {                                                 // calcSyncAdjustment
        if (d.reset) { d.reset = false; d.last = 1; }
        const e = wrap(d.bd - d.target, 1);
        let a = 1;
        if (Math.abs(e) > 0.2) a = 1.05;
        else if (Math.abs(e) > 0.01) {
            const delta = Math.max(-0.02, Math.min(0.02, 1 - e * 0.7 - d.last));
            a = 1 + Math.max(-0.05, Math.min(0.05, d.last - 1 + delta));
        }
        return (d.last = a);
    }
    // -- time. EVENTS is [ms from now, function], in order.
    run(ms, events) {
        const t0 = this.now, end = t0 + ms, ev = (events || []).map((e) => [t0 + e[0], e[1]]);
        let i = 0; this.nextCb = this.nextCb || t0;
        while (true) {
            let t = this.nextCb, what = "cb";
            if (i < ev.length && ev[i][0] < t) { t = ev[i][0]; what = "ev"; }
            this.queue.sort((a, b) => a[0] - b[0]);
            if (this.queue.length && this.queue[0][0] <= t) { t = this.queue[0][0]; what = "q"; }
            let tm = null;
            for (const x of this.timers) if (x.next < t || (tm && x.next < tm.next)) { if (!tm || x.next < tm.next) tm = x; }
            if (tm && tm.next < t) { t = tm.next; what = "tm"; }
            if (t >= end) break;
            this.now = Math.max(this.now, t);
            if (what === "cb") { this.callback(); this.nextCb += BUF_MS; }
            else if (what === "ev") ev[i++][1]();
            else if (what === "q") this.queue.shift()[1]();
            else { if (tm.once) this.timers = this.timers.filter((x) => x !== tm); else tm.next += tm.ms * (1 + 0.02 * rnd()); tm.f(); }
        }
        this.now = end;
    }
}

// ------------------------------------------------------------------ the record

// Beat times in ms. TEMPO(t in s) is what the pitch fader asks for; the platter adds
// its wow, +/-0.2 % once a turn. OVER: where the needle comes down again is this part of
// a beat further than where it would have been.
function pressing(seconds, tempo, silent, over) {
    const beats = []; let phase = 0.35, up = false;
    for (let t = 0; t < seconds * 1000; t++) {
        const was = Math.floor(phase), gone = !!silent && silent(t / 1000) === "gone";
        phase += tempo(t / 1000) * (1 + 0.002 * Math.sin(2 * Math.PI * t / 1800)) / 60000;
        if (up && !gone) phase += over || 0;
        up = gone;
        if (Math.floor(phase) > was && !gone) beats.push(t);
    }
    return beats;
}

// What djmt1-bpm says about it, without djmt1-bpm. Like the real one it locks after
// 8 s, hears a moved fader 4 s late and counts the old beats meanwhile, needs 3 s more
// to put its beats in their new place, and goes on counting through a breakdown.
function toldModel(seconds, beats, tempo, silent, wrong) {
    const out = [], st = (t) => (silent ? silent(t) : null) || "music";
    let locked = false, since = 0, quiet = 0, next = null, away = 0, bpm = 0;
    for (let sec = 1; sec <= seconds; sec++) {
        const s = st(sec - 0.5), from = (sec - 1) * 1000, k = wrong ? wrong(sec) : 0;
        if (s === "music") { quiet = 0; since++; } else quiet++;
        if ((s === "gone" && quiet >= 3) || (s === "beatless" && quiet > 30) || s === "reset") { locked = false; since = 0; next = null; }
        // the beats of this second, as it was counting before the second was over
        if (locked && next !== null) for (; next < from + 1000; next += 60000 / bpm) if (next >= from) out.push([next + TOLD_MS - LEAD_MS + 5 + 5 * rnd(), "beat", next]);
        if (!locked && s === "music") for (const b of beats) if (b >= from && b < from + 1000) out.push([b + 20, "hit", b]);
        if (since >= 8) locked = true;
        if (locked && s === "music") {
            bpm = tempo(Math.max(0, sec - 4)) * (k || 1) + 0.02 * gauss();
            const P = 60000 / bpm, b = beats.reduce((a, x) => (Math.abs(x - from) < Math.abs(a - from) ? x : a));
            if (next === null) { next = b; while (next < from + 1000) next += P; }
            else if (!k) {
                const off = wrap(b - next, P) + 1.5 * gauss();
                if (Math.abs(off) < 0.12 * P) { next += 0.5 * off; away = 0; } else if (++away >= 3) { next += off; away = 0; }
            }
        }
        out.push([sec * 1000, "bpm", locked ? bpm : s === "gone" && quiet >= 3 ? 0.02 : 0]);
    }
    return out.sort((a, b) => a[0] - b[0]);
}

// The same from the real one, on drums made to those beat times.
function toldReal(exe, seconds, beats, silent) {
    const n = seconds * 48000, x = new Float64Array(n);
    const hit = (at, len, f) => { const o = Math.round(at * 48); for (let i = 0; i < len && o + i < n; i++) x[o + i] += f(i / 48000); };
    beats.forEach((b, k) => {
        const s = (silent && silent(b / 1000)) || "music";
        if (s === "beatless") return;
        hit(b, 8640, (t) => 0.6 * Math.sin(2 * Math.PI * 55 * t) * Math.exp(-t / 0.05));
        if (k % 2) hit(b, 5760, (t) => 0.35 * (2 * rnd() - 1) * Math.exp(-t / 0.03));
        if (k + 1 < beats.length) hit((b + beats[k + 1]) / 2, 1920, (t) => 0.2 * (2 * rnd() - 1) * Math.exp(-t / 0.008));
    });
    for (let i = 0; i < n; i++) {
        const s = (silent && silent(i / 48000)) || "music";
        if (s === "gone") x[i] = 2e-5 * gauss();
        else x[i] += 0.08 * Math.sin(2 * Math.PI * 110 * i / 48000) + 0.003 * gauss();      // a pad, and the surface
    }
    const pcm = Buffer.alloc(n * 4);
    for (let i = 0; i < n; i++) { const v = Math.max(-32768, Math.min(32767, Math.round(x[i] * 16000))); pcm.writeInt16LE(v, 4 * i); pcm.writeInt16LE(v, 4 * i + 2); }
    return parseTold(cp.execFileSync(exe, ["--channels", "2", "--format", "s16", "--beats", "--beat-lead", String(LEAD_MS)], { input: pcm, maxBuffer: 1 << 26 }).toString());
}

// Its lines, each with the moment it was printed: a beat's once the frame LEAD_MS
// before it has been read (5 ms frames), a second's at the end of the second.
function parseTold(text) {
    const out = []; let sec = 0;
    for (const l of text.split("\n")) {
        const p = l.trim().split(/\s+/);
        if (p.length === 3) out.push([p[1] === "beat" ? (Math.ceil(+p[2] * 200 - LEAD_MS / 5) + 1) * 5 : +p[2] * 1000 + 16, p[1], +p[2] * 1000]);
        else if (p.length >= 5) out.push([++sec * 1000, "bpm", p[1] === "locked" ? +p[2] : p[1] === "listening" ? 0 : 0.02]);
    }
    return out.sort((a, b) => a[0] - b[0]);
}

// On to the script, as djm-panel passes it: tempo only when it changes or every 4 s,
// 1 ms to start aseqsend, Mixxx looking every 5 ms, and now and then something slow.
function messages(m, deck, told, shift) {
    const out = []; let sent = -1, at = -1e9;
    for (const [t, what, x] of told) {
        let w = t + IN_MS + 0.5 + 1 + 0.3 * Math.abs(gauss());
        if (rnd() < 0.03) w += -20 * Math.log(rnd() + 1e-9);
        w = Math.ceil(w / 5) * 5 + 2.2 + 0.3 * rnd();
        if (what === "bpm") {
            const v = Math.round(x * 50);
            if (v === sent && t - at < 4000) continue;
            sent = v; at = t;
            out.push([w + (shift || 0), () => m.T.heardBpm(deck - 1, v & 127, v >> 7, 0xE0 + deck - 1)]);
        } else out.push([w + (shift || 0), () => m.T.heardBeat(15, 0x20 + deck, what === "beat" ? 1 : 2)]);
    }
    return out.sort((a, b) => a[0] - b[0]);
}

// ------------------------------------------------------------------ measuring

// How far apart the two are to the ear, ms, at each of the record's beats: + when
// the digital track is late. SHARE is its beats to one of the record's.
function apart(m, n, beats, t0, share, thru) {
    const heard = [], tr = m.trace.filter((x) => x[1] === n), H = thru ? IN_MS - 0.5 + BUF_MS + OUT_MS : 1;
    for (let i = 1; i < tr.length; i++) {
        const a = tr[i - 1], b = tr[i];
        if (b[0] - a[0] > 3 * BUF_MS) continue;
        for (let k = Math.floor(a[2]) + 1; k <= b[2]; k++) heard.push(a[0] + (b[0] - a[0]) * (k - a[2]) / (b[2] - a[2]) - GRID_MS);
    }
    const out = []; let j = 0;
    for (const h of share < 1 ? heard : beats.map((b) => t0 + b + H)) {
        const other = share < 1 ? beats.map((b) => t0 + b + H) : heard;
        while (j + 1 < other.length && Math.abs(other[j + 1] - h) <= Math.abs(other[j] - h)) j++;
        if (other.length && Math.abs(other[j] - h) < 400) out.push([(h - t0) / 1000, share < 1 ? h - other[j] : other[j] - h]);
    }
    return out;
}
const stats = (e, from, to) => {
    const v = e.filter((x) => x[0] >= from && x[0] < to).map((x) => x[1]).sort((a, b) => a - b);
    if (!v.length) return null;
    const mean = v.reduce((a, b) => a + b, 0) / v.length, abs = v.map(Math.abs).sort((a, b) => a - b);
    return { n: v.length, mean, sd: Math.sqrt(v.reduce((a, b) => a + (b - mean) ** 2, 0) / v.length), p95: abs[Math.floor(0.95 * (abs.length - 1))], max: abs[abs.length - 1] };
};
// Seconds after FROM until it is within LIMIT ms for the next eight beats.
const settled = (e, from, limit) => {
    const v = e.filter((x) => x[0] >= from);
    for (let i = 0; i + 8 <= v.length; i++) if (v.slice(i, i + 8).every((x) => Math.abs(x[1]) < limit)) return v[i][0] - from;
    return null;
};
// The most the tempo strayed from what it was meant to be at the time, and any jump.
const rates = (m, n, from, to, t0) => {
    const tr = m.trace.filter((x) => x[1] === n && x[0] - t0 >= from * 1000 && x[0] - t0 < to * 1000);
    let lo = 1e9, hi = 0; for (const x of tr) { lo = Math.min(lo, x[3]); hi = Math.max(hi, x[3]); }
    return { lo, hi };
};

module.exports = { Mixxx, pressing, toldModel, toldReal, parseTold, messages, apart, stats, settled, rates, reseed: (n) => { seed = n; }, rnd };

// ------------------------------------------------------------------ scenarios

const f1 = (x) => (x === null || x === undefined ? "-" : (x >= 0 ? "+" : "") + x.toFixed(1));

// A record on deck 2, a track on deck 1. O: record (tempo function), track (bpm),
// seconds, silent, wrong, thru, quantize, hidden (bpm of a track left on deck 2),
// syncAt, playAt, off (how badly play is pressed, ms), reset.
function mix(script, exe, o) {
    const beats = pressing(o.seconds, o.tempo, o.silent, o.over);
    const m = new Mixxx(script, o.wax && { beats, tempo: o.tempo, silent: o.silent, loop: o.loop, sec: -1, since: 0, quiet: 0, P: 0, at: 0, t0: 1e6 });
    if (o.hidden) m.load(2, o.hidden);
    if (o.thru !== false) m.put("[Channel2]", "passthrough", 1);
    m.load(1, o.track);
    m.put("[Channel1]", "quantize", o.quantize ? 1 : 0);
    m.v["[TerminalWide],wax_sync_ms"] = o.trim || 0;
    if (o.switchedOff) m.v["[TerminalWide],wax_sync_on"] = 0;
    let told;
    if (exe && !o.wrong) {
        told = toldReal(exe, o.seconds, beats, o.silent);
        if (o.reset) {      // SIGUSR1 at that second: as if it had been started then
            const late = toldReal(exe, o.seconds - o.reset, beats.filter((b) => b >= o.reset * 1000).map((b) => b - o.reset * 1000));
            told = told.filter((x) => x[0] <= o.reset * 1000).concat(late.map((x) => [x[0] + o.reset * 1000, x[1], x[1] === "bpm" ? x[2] : x[2] + o.reset * 1000]));
        }
    } else told = toldModel(o.seconds, beats, o.tempo, o.reset ? (t) => (Math.floor(t) === o.reset ? "reset" : "music") : o.silent, o.wrong);
    const ev = messages(m, 2, told), t0 = m.now, thru = o.thru !== false;
    const near = beats.find((b) => b >= (o.playAt || 0) * 1000) || 0;
    const press = near + (thru ? 2 + BUF_MS + OUT_MS : 1) - OUT_MS + (o.off || 0) + GRID_MS;
    if (o.syncAt !== undefined) ev.push([o.syncAt * 1000, () => m.set("[Channel1]", "sync_enabled", 1)]);
    if (o.syncOff) ev.push([o.syncOff * 1000, () => m.set("[Channel1]", "sync_enabled", 0)]);
    if (o.playAt !== undefined) ev.push([press, () => m.set("[Channel1]", "play", 1)]);
    for (const x of o.also || []) ev.push([x[0] * 1000, () => x[1](m)]);
    m.run(o.seconds * 1000, ev.sort((a, b) => a[0] - b[0]));
    const share = o.share || 1;
    let heard = beats;
    if (o.loop) {           // the hits of the loop in place of the record's while it lasted
        const l = o.loop, back = l.back || 1e9;
        heard = beats.filter((b) => b < l.closes - 50 || b > back - 50);
        if (l.speed) for (let i = 1; i < l.places.length; i++) {
            const [[t, a], [u, b]] = [l.places[i - 1], l.places[i]], k = Math.floor(b);
            if (a < k && t < back - 50) heard.push(t + (u - t) * (k - a) / (b - a) - TOLD_MS);
        }
        else for (let b = l.closes; b < Math.min(back - 50, o.seconds * 1000); b += l.P) heard.push(b - TOLD_MS);
        heard.sort((a, b) => a - b);
    }
    return { m, t0, beats, press: press / 1000, e: apart(m, 1, heard, t0, share, thru), told };
}

const steady = (bpm) => () => bpm;
function fader(points) {        // [second, factor] corners
    return (bpm) => (t) => {
        let a = points[0];
        for (const b of points) { if (t < b[0]) return bpm * (a[1] + (b[1] - a[1]) * Math.max(0, (t - a[0]) / (b[0] - a[0]))); a = b; }
        return bpm * a[1];
    };
}

function scenarios(script, exe) {
    const rows = [], fails = [];
    const row = (name, text) => rows.push([name, text]);
    const check = (what, ok) => { if (!ok) fails.push(what); };
    const many = (count, f) => { const r = []; for (let i = 0; i < count; i++) { seed = 1000 + 77 * i; r.push(f(i)); } return r; };
    const mid = (v) => { const s = v.filter((x) => x !== null).sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };
    const worst = (v) => Math.max(...v.map((x) => (x === null ? Infinity : x)));

    // 1. The usual way: record playing, track stopped with SYNC on, play pressed by hand.
    for (const [name, o] of [["thru", {}], ["PHONO", { thru: false }], ["thru, quant on", { quantize: true }]]) {
        const r = many(exe ? 6 : 12, (i) => mix(script, exe, Object.assign({ record: 0, tempo: steady(90 + 5 * i), track: (90 + 5 * i) * (i % 2 ? 1.03 : 0.98), seconds: 110, syncAt: 14, playAt: 24, off: 40 * (2 * rnd() - 1) }, o)));
        const lock = r.map((x) => settled(x.e, x.press, 10)), s = r.map((x) => stats(x.e, x.press + 15, 108));
        row(`play pressed up to 40 ms off (${name})`, `within 10 ms after ${f1(mid(lock))} s (worst ${f1(worst(lock))}); then mean ${f1(mid(s.map((x) => x.mean)))}, spread ${mid(s.map((x) => x.sd)).toFixed(1)}, 95 % within ${Math.max(...s.map((x) => x.p95)).toFixed(1)}, worst beat ${Math.max(...s.map((x) => x.max)).toFixed(1)} ms`);
        check(name + ": locks", worst(lock) < 12); check(name + ": holds", Math.max(...s.map((x) => x.p95)) < 9);
        check(name + ": no seek", r.every((x) => x.m.decks[0].seeks === 0));
    }
    // 2. SYNC pressed on a track that is already playing, anywhere in the beat.
    {
        const r = many(exe ? 6 : 12, (i) => mix(script, exe, { tempo: steady(119.5), track: 124, seconds: 90, playAt: 16, off: 500 * rnd(), syncAt: 25 }));
        const lock = r.map((x) => settled(x.e, 25, 10)), g = r.map((x) => rates(x.m, 1, 25, 88, x.t0));
        row("SYNC on a playing track, 124 to 119.5", `within 10 ms after ${f1(mid(lock))} s (worst ${f1(worst(lock))}); its tempo stays between ${Math.min(...g.map((x) => x.lo)).toFixed(1)} and ${Math.max(...g.map((x) => x.hi)).toFixed(1)}, no jump`);
        check("playing: locks", worst(lock) < 25); check("playing: no seek", r.every((x) => x.m.decks[0].seeks === 0));
        check("playing: tempo in bounds", Math.min(...g.map((x) => x.lo)) > 119.5 * 0.965 && Math.max(...g.map((x) => x.hi)) < 124.1);
    }
    // 3. The pitch fader.
    for (const [name, pts, at, limit] of [["+2 % in 1 s", [[0, 1], [40, 1], [41, 1.02]], 40, 30], ["-4 % in 1 s", [[0, 1], [40, 1], [41, 0.96]], 40, 30], ["ridden +3 % over 20 s", [[0, 1], [40, 1], [60, 1.03]], 40, 45], ["+8 % in 1 s", [[0, 1], [40, 1], [41, 1.08]], 40, 40]]) {
        const r = many(exe ? 4 : 8, () => mix(script, exe, { tempo: fader(pts)(120), track: 121, seconds: 100, syncAt: 14, playAt: 20, off: 10 }));
        const back = r.map((x) => settled(x.e, at + 1, 10)), far = r.map((x) => (stats(x.e, at, 100) || { max: 0 }).max);
        const slip = r.map((x) => {         // whole beats lost or gained on the record
            const tr = x.m.trace.filter((y) => y[1] === 1), on = (t) => { const i = x.beats.findIndex((b) => b + 17.8 > t); return i - 1 + (t - 17.8 - x.beats[i - 1]) / (x.beats[i] - x.beats[i - 1]); };
            const a = tr.find((y) => y[0] - x.t0 > at * 1000), b = tr.find((y) => y[0] - x.t0 > 97000);
            return Math.round(b[2] - a[2] - on(b[0] - x.t0) + on(a[0] - x.t0)) + 0;
        });
        row("pitch fader " + name, `up to ${Math.max(...far).toFixed(0)} ms off, back within 10 ms after ${f1(mid(back))} s (worst ${f1(worst(back))}); beats slipped: ${[...new Set(slip)].join(", ")}`);
        if (limit) check("fader " + name, worst(back) < limit);
    }
    // 4. Nothing to hear for a while.
    for (const [name, len, limit] of [["20 s breakdown", 20, 14], ["45 s breakdown", 45, 60]]) {
        const s = (t) => (t >= 40 && t < 40 + len ? "beatless" : "music");
        const r = many(exe ? 4 : 8, () => mix(script, exe, { tempo: steady(126), track: 125, seconds: 60 + len + 30, silent: s, syncAt: 14, playAt: 20, off: 10 }));
        const at = r.map((x) => (stats(x.e, 40 + len - 2, 40 + len + 4) || { max: 0 }).max), back = r.map((x) => settled(x.e, 40 + len, 10));
        row(name, `${Math.max(...at).toFixed(1)} ms off when the beat returns, within 10 ms after ${f1(mid(back))} s (worst ${f1(worst(back))})`);
        check(name, worst(back) < limit);
    }
    {
        const r = many(exe ? 4 : 8, () => mix(script, exe, { tempo: steady(120), track: 118, seconds: 90, reset: 40, syncAt: 14, playAt: 20, off: 10 }));
        const s = r.map((x) => stats(x.e, 38, 88));
        row("tap to reset at 40 s", `worst beat afterwards ${Math.max(...s.map((x) => x.max)).toFixed(1)} ms`); check("reset", Math.max(...s.map((x) => x.max)) < 25);
    }
    // 5. The detector gets it wrong for 20 s.
    for (const k of [2 / 3, 0.8]) {
        const r = many(6, () => mix(script, null, { tempo: steady(128), track: 127, seconds: 110, wrong: (t) => (t >= 45 && t < 65 ? k : 0), syncAt: 14, playAt: 20, off: 10 }));
        const g = r.map((x) => rates(x.m, 1, 45, 66, x.t0)), s = r.map((x) => stats(x.e, 45, 108));
        row(`detector reads ${(128 * k).toFixed(1)} for 128, 20 s`, `track stays between ${Math.min(...g.map((x) => x.lo)).toFixed(2)} and ${Math.max(...g.map((x) => x.hi)).toFixed(2)}, worst beat ${Math.max(...s.map((x) => x.max)).toFixed(1)} ms`);
        check("wrong " + k, Math.min(...g.map((x) => x.lo)) > 126.5 && Math.max(...g.map((x) => x.hi)) < 129.5);
    }
    // 6. Needle up; another record. The track plays on as it was, and SYNC is Mixxx's again.
    {
        const s = (t) => (t >= 40 && t < 50 ? "gone" : "music");
        const r = many(4, () => mix(script, exe, { tempo: (t) => (t < 45 ? 122 : 126.5), track: 124, seconds: 100, silent: s, syncAt: 14, playAt: 20, off: 10 }));
        const g = r.map((x) => rates(x.m, 1, 52, 98, x.t0));
        row("needle up at 40 s, a 126.5 record at 50 s", `track stays between ${Math.min(...g.map((x) => x.lo)).toFixed(2)} and ${Math.max(...g.map((x) => x.hi)).toFixed(2)}; clock leads: ${r.map((x) => x.m.get("[InternalClock]", "sync_leader")).join(",")}`);
        check("next record leaves it alone", Math.max(...g.map((x) => x.hi)) < 122.6 && Math.min(...g.map((x) => x.lo)) > 121.4);
        check("clock handed back", r.every((x) => x.m.clock.mode === FOLLOWER && x.m.decks[0].mode === SOFT));
    }
    // 7. Half and double tempo, with and without a track left on the thru deck.
    for (const [record, track, share, hidden] of [[87, 174, 2, 0], [87, 174, 2, 88], [140, 70, 0.5, 0], [140, 70, 0.5, 139], [120, 124, 1, 87]]) {
        const r = mix(script, exe, { tempo: steady(record), track, share, hidden, seconds: 80, syncAt: 14, playAt: 24, off: 15 });
        const g = rates(r.m, 1, 40, 78, r.t0), s = stats(r.e, 45, 78);
        row(`record ${record}, track ${track}${hidden ? ", " + hidden + " left on the thru deck" : ""}`, `track runs at ${g.lo.toFixed(1)}-${g.hi.toFixed(1)}, 95 % within ${s.p95.toFixed(1)} ms`);
        check("tempo " + [record, track, hidden], Math.abs(g.lo / (record * share) - 1) < 0.01 && Math.abs(g.hi / (record * share) - 1) < 0.01 && s.p95 < 10);
    }
    // 8. A tempo that has nothing to do with the track: hands off.
    {
        const r = mix(script, exe, { tempo: steady(102.4), track: 128, seconds: 40, syncAt: 14, playAt: 24 });
        const g = rates(r.m, 1, 25, 38, r.t0); row("record 102.4, track 128", `not followed: track runs at ${g.lo.toFixed(1)}`);
        check("unfit left alone", Math.abs(g.lo - 128) < 1e-6 && !r.m.writes.some((w) => w[1] === "[InternalClock]"));
    }
    // 9. A short press: the tempo, once.
    for (const playing of [false, true]) {
        const r = mix(script, exe, { tempo: steady(120), track: 126, seconds: 40, syncAt: 25, syncOff: 25.2, playAt: playing ? 18 : 30 });
        const g = rates(r.m, 1, 32, 38, r.t0); row(`SYNC tapped, track ${playing ? "playing" : "stopped"}`, `track runs at ${g.lo.toFixed(2)}, SYNC ${r.m.get("[Channel1]", "sync_enabled") ? "on" : "off"}, clock leads ${r.m.get("[InternalClock]", "sync_leader")}`);
        check("tap " + playing, Math.abs(g.lo - 120) < 0.15 && r.m.clock.mode === NONE);
    }
    // 10. Everything that ends it.
    for (const [name, act] of [["thru switched off", (m) => { m.put("[Channel2]", "passthrough", 0); }], ["deck 1 made to lead (SHIFT + SYNC)", (m) => m.request(m.decks[0], SOFT)], ["SYNC off", (m) => m.set("[Channel1]", "sync_enabled", 0)]]) {
        const r = mix(script, exe, { tempo: steady(120), track: 121, hidden: 100, seconds: 60, syncAt: 14, playAt: 20, also: [[40, act]] });
        const g = rates(r.m, 1, 41, 58, r.t0), later = r.m.writes.filter((w) => w[1] === "[InternalClock]" && w[0] - r.t0 > 40600).length;
        row(name, `track keeps ${g.lo.toFixed(2)}-${g.hi.toFixed(2)}; writes to the clock afterwards: ${later}`);
        check(name, later === 0 && r.m.clock.mode !== EXPLICIT && g.hi - g.lo < 1.2);
    }
    // 11. Another track loaded while following and stopped.
    for (const [bpm, want] of [[118, 120], [90, 90]]) {
        const r = mix(script, exe, { tempo: steady(120), track: 121, seconds: 40, syncAt: 14, also: [[25, (m) => m.load(1, bpm)]] });
        const got = r.m.get("[Channel1]", "bpm"); row(`a ${bpm} track loaded while following 120`, `it stands at ${got.toFixed(1)}`); check("load " + bpm, Math.abs(got - want) < 0.2);
    }
    // 12. Two digital decks: the same to the last bit with this script and without it.
    {
        let same = 0, wrote = 0; const runs = 60;
        const go = (scr, i) => {
            seed = 5000 + i; const m = new Mixxx(scr); const r = () => rnd(); let s0;
            const ops = []; m.load(1, 118 + 12 * r()); m.load(2, 60 + 80 * r());
            for (let t = 500; t < 40000; t += 200 + 3000 * r()) { const n = r() < 0.5 ? 1 : 2, k = Math.floor(5 * r()), on = r() < 0.6, b = 80 + 70 * r();
                ops.push([t, () => { const g = `[Channel${n}]`; if (k < 2) m.set(g, "sync_enabled", on ? 1 : 0); else if (k === 2) m.set(g, "play", on ? 1 : 0); else if (k === 3) m.put(g, "quantize", on ? 1 : 0); else if (!m.playing(m.decks[n - 1])) m.load(n, b); }]); }
            m.run(41000, ops); return m;
        };
        for (let i = 0; i < runs; i++) { const a = go(script, i), b = go(null, i); if (JSON.stringify(a.trace) === JSON.stringify(b.trace)) same++; wrote += a.writes.length; }
        row("two digital decks, 60 random sessions", `${same} of ${runs} identical with and without the script; writes by it: ${wrote}`); check("digital decks untouched", same === runs && wrote === 0);
    }
    // 13. The switch: off, SYNC beside a playing record is Mixxx's own; switched off
    // while following, it lets go.
    {
        const o = { tempo: steady(120), track: 121, seconds: 40, syncAt: 14, playAt: 20 };
        const off = mix(script, exe, Object.assign({ switchedOff: true }, o));
        row("vinyl sync switched off, a record playing", `writes by the script: ${off.m.writes.length}, clock leads ${off.m.get("[InternalClock]", "sync_leader")}`);
        check("switched off", off.m.writes.length === 0 && off.m.clock.mode !== EXPLICIT);
        const r = mix(script, exe, Object.assign({ also: [[30, (m) => m.set("[TerminalWide]", "wax_sync_on", 0)]] }, o));
        const g = rates(r.m, 1, 31, 38, r.t0), later = r.m.writes.filter((w) => w[0] - r.t0 > 30600).length;
        row("... switched off while following", `track keeps ${g.lo.toFixed(2)}-${g.hi.toFixed(2)}; writes afterwards: ${later}`);
        check("switched off while following", later === 0 && r.m.clock.mode !== EXPLICIT && Math.abs(g.lo - 120) < 1.2);
    }
    // 14. A Mixxx that has the beat itself, and can loop the record.
    {
        const o = { wax: true, tempo: steady(124), track: 121, seconds: 100, syncAt: 14, playAt: 24 };
        const r = many(12, () => mix(script, null, Object.assign({}, o, { off: 40 * (2 * rnd() - 1) })));
        const lock = r.map((x) => settled(x.e, x.press, 10)), s = r.map((x) => stats(x.e, x.press + 15, 98));
        row("beat from Mixxx itself, up to 40 ms off", `within 10 ms after ${f1(mid(lock))} s (worst ${f1(worst(lock))}); then mean ${f1(mid(s.map((x) => x.mean)))}, 95 % within ${Math.max(...s.map((x) => x.p95)).toFixed(1)} ms`);
        check("wax: locks", worst(lock) < 10); check("wax: holds", Math.max(...s.map((x) => x.p95)) < 6);
        check("wax: its tempo is shown", r.every((x) => Math.abs(x.m.get("[TerminalWide]", "vinyl_bpm_2") - 124) < 0.2));

        for (const [how, pts, limit] of [["-4 % in 1 s", [[0, 1], [50, 1], [51, 0.96]], 20], ["+8 % in 1 s", [[0, 1], [50, 1], [51, 1.08]], 25], ["ridden +3 % over 20 s", [[0, 1], [50, 1], [70, 1.03]], 32]]) {
            const f = many(6, () => mix(script, null, Object.assign({}, o, { tempo: fader(pts)(120), off: 10 }))), back = f.map((x) => settled(x.e, 51, 10));
            const slip = f.map((x) => { const tr = x.m.trace.filter((y) => y[1] === 1), on = (t) => { const i = x.beats.findIndex((b) => b + 17.8 > t); return i - 1 + (t - 17.8 - x.beats[i - 1]) / (x.beats[i] - x.beats[i - 1]); };
                const a = tr.find((y) => y[0] - x.t0 > 49000), b = tr.find((y) => y[0] - x.t0 > 97000); return Math.round(b[2] - a[2] - on(b[0] - x.t0) + on(a[0] - x.t0)) + 0; });
            row("... pitch fader " + how, `back within 10 ms after ${f1(mid(back))} s (worst ${f1(worst(back))}); beats slipped: ${[...new Set(slip)].join(", ")}`);
            check("wax: fader " + how, worst(back) < limit && slip.every((x) => x === 0));
        }
    }
    for (const [name, factor, off] of [["", 1, 10], [", the fader moved 3 % under it", 1.03, 10], [", the track's own grid half a beat over", 1, 242]]) {
        const r = many(6, (i) => mix(script, null, { wax: true, tempo: fader([[0, 1], [50, 1], [51, factor]])(124), track: 125, seconds: 110, syncAt: 14, playAt: 20, off, loop: { at: 40.1 + i / 3, beats: 4, until: 62 + i / 3 } }));
        const rel = off > 100 ? off - 242 + 242 * 1 : 0, during = r.map((x) => stats(x.e.map((y) => [y[0], Math.abs(Math.abs(y[1]) - rel)]), 45, 61)), after = r.map((x) => settled(x.e.map((y) => [y[0], Math.abs(y[1]) - rel]), x.m.wax.loop.back / 1000, 12));
        const g = r.map((x) => rates(x.m, 1, 45, 61, x.t0));
        row("SYNC to a loop" + name, `during it 95 % within ${Math.max(...during.map((x) => x.p95)).toFixed(1)} ms, tempo ${Math.min(...g.map((x) => x.lo)).toFixed(2)}-${Math.max(...g.map((x) => x.hi)).toFixed(2)}; let go, with the record again after ${f1(mid(after))} s (worst ${f1(worst(after))})`);
        check("loop" + name, Math.max(...during.map((x) => x.p95)) < 8 && worst(after) < 20 && Math.max(...g.map((x) => x.hi)) < 124.6 && Math.min(...g.map((x) => x.lo)) > 123.4);
    }
    // The loop is eased along with a drummer: by WIDE at most, up and down in LONG seconds.
    for (const [name, wide, long, limit] of [["a steady drummer", 0.003, 30, 3], ["an ordinary one", 0.008, 20, 3], ["a wild one", 0.02, 7, 8]]) {
        const r = many(6, (i) => mix(script, null, { wax: true, tempo: steady(124), track: 125, seconds: 110, syncAt: 14, playAt: 20, off: 10, loop: { at: 40.1 + i / 3, beats: 4, until: 95, speed: (t) => 1 + wide * Math.sin(2 * Math.PI * (t - 42) / long) } }));
        const s = r.map((x) => stats(x.e, 46, 94)), g = r.map((x) => rates(x.m, 1, 46, 94, x.t0));
        row("SYNC to a loop of " + name, `95 % within ${Math.max(...s.map((x) => x.p95)).toFixed(1)} ms, worst beat ${Math.max(...s.map((x) => x.max)).toFixed(1)}; tempo ${Math.min(...g.map((x) => x.lo)).toFixed(2)}-${Math.max(...g.map((x) => x.hi)).toFixed(2)}`);
        check("loop of " + name, Math.max(...s.map((x) => x.p95)) < limit);
    }
    {
        const r = many(4, () => mix(script, null, { wax: true, tempo: steady(124), silent: (t) => (t >= 50 ? "gone" : "music"), track: 125, seconds: 90, syncAt: 14, playAt: 20, off: 10, loop: { at: 40.1, beats: 4, until: 70 } }));
        const s = r.map((x) => stats(x.e, 45, 69)), led = r.map((x) => x.m.writes.filter((w) => w[1] === "[InternalClock]" && w[2] === "sync_leader" && w[0] - x.t0 > 20000).map((w) => (w[0] - x.t0) / 1000));
        row("needle up under a loop", `the track stays with the loop (95 % within ${Math.max(...s.map((x) => x.p95)).toFixed(1)} ms) and is let go ${f1(mid(led.map((x) => (x[0] || 0) - 70)))} s after the loop ends`);
        check("needle up under a loop", Math.max(...s.map((x) => x.p95)) < 8 && led.every((x) => x.length && x[0] > 70) && r.every((x) => x.m.clock.mode !== EXPLICIT));
    }
    // 15. The same Mixxx, and another record: a playing track is not dragged after it, nor
    // after what djmt1-bpm still believes of the one before. If it could be the same one the
    // track takes its tempo, but the place is the DJ's: it is a tenth of a beat off a quarter.
    for (const [up, next] of [[1.5, 122.6], [1.5, 124], [1.5, 126.5], [1.5, 95], [8, 126.5]]) {
        const seen = [], look = [];
        for (let t = 41; t < 70; t += 0.5) look.push([t, (m) => seen.push([t, m.get("[TerminalWide]", "vinyl_bpm_2"), m.get("[Channel2]", "wax_bpm")])]);
        const r = many(4, () => mix(script, null, { wax: true, tempo: (t) => (t < 40 + up / 2 ? 122 : next), track: 124, seconds: 100, silent: (t) => (t >= 40 && t < 40 + up ? "gone" : "music"), over: 0.4, syncAt: 14, playAt: 20, off: 10, also: look }));
        const g = r.map((x) => rates(x.m, 1, 40, 98, x.t0)), lo = Math.min(...g.map((x) => x.lo)), hi = Math.max(...g.map((x) => x.hi));
        const ends = r.every((x) => x.m.clock.mode !== EXPLICIT);
        const name = `beat from Mixxx, needle up ${up} s, then ${next} bpm`;
        row(name, `track stays between ${lo.toFixed(2)} and ${hi.toFixed(2)}; the bpm box is ${seen.every((x) => Math.abs(x[1] - x[2]) < 0.02) ? "Mixxx's all along" : "somebody else's at times"}; clock leads: ${r.map((x) => x.m.get("[InternalClock]", "sync_leader")).join(",")}`);
        check(name, lo > 121.4 && hi < (next === 122.6 ? 123.2 : 122.6) && seen.length > 0 && seen.every((x) => Math.abs(x[1] - x[2]) < 0.02) && ends === (up > 3));
    }
    // ... and where the needle was changed under a loop that is let go before the next beat is known.
    for (const next of [124.5, 131]) {
        const r = many(4, () => mix(script, null, { wax: true, tempo: (t) => (t < 51 ? 124 : next), track: 125, seconds: 100, silent: (t) => (t >= 50 && t < 52 ? "gone" : "music"), over: 0.4, syncAt: 14, playAt: 20, off: 10, loop: { at: 40.1, beats: 4, until: 55 } }));
        const g = r.map((x) => rates(x.m, 1, 45, 98, x.t0)), lo = Math.min(...g.map((x) => x.lo)), hi = Math.max(...g.map((x) => x.hi));
        const name = `needle changed under a loop, then ${next} bpm`;
        row(name, `track stays between ${lo.toFixed(2)} and ${hi.toFixed(2)}`);
        // 8 % of a beat to the nearest quarter (SYNC_STRAY) is 1.6 bpm for a while.
        check(name, lo > (next < 125 ? 122.3 : 123.4) && hi < (next < 125 ? 126.2 : 124.6));
    }
    // Nothing saved in a track is ever written, anywhere above.
    return { rows, fails };
}

if (require.main === module) {
    const a = process.argv.slice(2), i = a.indexOf("--detector");
    const script = fs.readFileSync(a[0], "utf8"), exe = i > 0 ? a[i + 1] : null;
    const r = scenarios(script, exe);
    if (a.includes("--json")) console.log(JSON.stringify(r));
    else {
        for (const [n, t] of r.rows) console.log(n.padEnd(46) + t);
        console.log(r.fails.length ? "\nFAILED: " + r.fails.join("; ") : "\nall within what the tests ask for");
    }
    process.exit(r.fails.length ? 1 : 0);
}
