// T1 panel link: buttons on the Terminal-wide skin's options page that do
// something on the Pi rather than in Mixxx. A skin button can only set a
// control, so this script turns the press into a MIDI message on ALSA's "Midi
// Through" port, where the djm-panel service (pi/panel-link) hears it, and
// turns that service's answers into the state the button shows.
//
// Everything is a control change on channel 16. Through hands every message to
// everyone on it, this script included, so the two directions use different
// controller numbers. Nothing here reaches the mixer.
//
// SPDX-License-Identifier: MIT

var T1Panel = {};

T1Panel.STATUS = 0xBF;
T1Panel.CC_LIGHT = 0x10;    // to the Pi: 127 light on, 0 light off
T1Panel.CC_ASK = 0x11;      // to the Pi: say how things are
T1Panel.CC_RADIO = 0x13;    // to the Pi: 127 radio on, 0 radio off
T1Panel.CC_EFFECT = 0x14;   // to the Pi: the light's next effect
T1Panel.CC_KEY_ON = 0x15;   // to the Pi: 127 listen for a record's key, 0 do not
T1Panel.CC_RESET = 0x12;    // to the Pi: start deck 1 or 2's tempo again
T1Panel.CC_BEAT = 0x20;     // + deck: a beat (1), or a hit before there is a tempo (2)

// [TerminalWide],wled_state, the text on the button (skin: options.xml).
T1Panel.ON = 1;
T1Panel.LOOKING = 2;
T1Panel.NO_LINK = 5;        // the service has not been heard from

T1Panel.SILENCE_MS = 12000; // djm-panel speaks every 5 s
T1Panel.RETRY_MS = 1000;
T1Panel.RETRIES = 120;

T1Panel.lastHeard = 0;
T1Panel.lastBpm = 0;
T1Panel.CC_KEY = 0x24;      // + deck: the record's key, 1-12 for 1A-12A, 13-24 for 1B-12B
T1Panel.LAMP_MS = 90;
T1Panel.lampTimer = [0, 0, 0];
T1Panel.connected = false;

// A Mixxx that can loop a record on thru (docs/live-loop.md) knows the beat of what is
// heard there, the loop included, to the frame. The bpm box, the lamp and SYNC go by that
// alone, also while it has none: it forgets a record as soon as the needle is up, where
// djm-panel stands by the old tempo for a good while into the next one.
T1Panel.hasWax = false;
T1Panel.exact = [false, false, false];      // per deck: it is Mixxx that is asked

T1Panel.askMixxx = function (n) {
    if (!T1Panel.hasWax) {
        return;
    }
    var deck = "[Channel" + n + "]";
    var had = T1Panel.exact[n];
    var has = T1Panel.exact[n] =
        engine.getValue("[Wax]", "enabled") > 0 && engine.getValue(deck, "passthrough") > 0;
    if (!has && !had) {
        return;
    }
    var record = T1Panel.wax[n];
    var bpm = has ? Math.round(engine.getValue(deck, "wax_bpm") * 50) / 50 : 0;
    if (!had || record.bpm !== bpm) {
        engine.setValue("[TerminalWide]", "vinyl_bpm_" + n, bpm);
    }
    record.bpm = bpm;                       // 0 until djm-panel speaks again, if this was the end
    record.gone = has && !bpm && record.silent;     // a loop goes on without a needle
    record.heard = Date.now();
};

T1Panel.send = function (cc, value) {
    midi.sendShortMsg(T1Panel.STATUS, cc, value);
};

// Any change of wled_tap is a press: the skin's button steps it round.
T1Panel.pressed = function (_value, _group, control) {
    var radio = control === "radio_tap";
    var state = engine.getValue("[TerminalWide]", radio ? "radio_state" : "wled_state");
    var lit = state === T1Panel.ON || state === T1Panel.LOOKING;
    T1Panel.send(radio ? T1Panel.CC_RADIO : T1Panel.CC_LIGHT, lit ? 0 : 127);
};

T1Panel.effectPressed = function () {
    T1Panel.send(T1Panel.CC_EFFECT, 127);
};

T1Panel.keyPressed = function () {
    var on = engine.getValue("[TerminalWide]", "key_state") === T1Panel.ON;
    T1Panel.send(T1Panel.CC_KEY_ON, on ? 0 : 127);
};

T1Panel.heardKeyState = function (_channel, _control, value) {
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "key_state", value);
        if (value === 0) {
            engine.setValue("[TerminalWide]", "wax_key_1", 0);
            engine.setValue("[TerminalWide]", "wax_key_2", 0);
        }
    }
};

T1Panel.heardRadio = function (_channel, _control, value) {
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "radio_state", value);
    }
};

T1Panel.heardEffect = function (_channel, _control, value) {
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "effect_state", value);
    }
};

T1Panel.heardLight = function (_channel, _control, value) {
    T1Panel.lastHeard = Date.now();
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "wled_state", value);
    }
};

// The tempo of an ordinary record: a pitch bend, deck 1 on channel 1 and deck 2
// on channel 2, in fiftieths of a bpm. 0 is "not sure", 1 "no record". Mixxx hands a
// script the low seven bits as the control and the high seven as the value.
T1Panel.heardBpm = function (_channel, low, high, status) {
    var n = (status & 0x0F) + 1;
    var fiftieths = (high << 7) | low;
    var bpm = fiftieths > 1 ? fiftieths / 50 : 0;
    T1Panel.lastBpm = Date.now();
    T1Panel.wax[n].silent = fiftieths === 1;
    if (T1Panel.exact[n]) {
        return;
    }
    T1Panel.wax[n].bpm = bpm;
    T1Panel.wax[n].gone = fiftieths === 1;
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "vinyl_bpm_" + n, bpm);
    }
};

T1Panel.heardKey = function (_channel, control, value) {
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "wax_key_" + (control - T1Panel.CC_KEY), value <= 24 ? value : 0);
    }
};

T1Panel.heardBeat = function (_channel, control, value) {
    var n = control - T1Panel.CC_BEAT;
    if (!T1Panel.connected) {
        return;
    }
    if (!T1Panel.exact[n]) {
        T1Panel.waxBeat(n, value);
    } else if (value === 1 || T1Panel.wax[n].bpm > 0) {
        return;                             // a hit still shows that something is heard
    }
    T1Panel.lamp(n, value);
};

T1Panel.countedBeat = function (value, group) {
    if (value > 0) {
        T1Panel.lamp(group === "[Channel2]" ? 2 : 1, 1);
    }
};

// The lamp beside it: a blink for each beat.
T1Panel.lamp = function (n, value) {
    if (T1Panel.lampTimer[n]) {
        engine.stopTimer(T1Panel.lampTimer[n]);
    }
    engine.setValue("[TerminalWide]", "wax_lamp_" + n, value);
    T1Panel.lampTimer[n] = engine.beginTimer(T1Panel.LAMP_MS, function () {
        T1Panel.lampTimer[n] = 0;
        engine.setValue("[TerminalWide]", "wax_lamp_" + n, 0);
    }, true);
};

// A tap on the box: forget the tempo and listen again.
T1Panel.waxTapped = function (_value, _group, control) {
    var n = control === "wax_tap_2" ? 2 : 1;
    engine.setValue("[TerminalWide]", "vinyl_bpm_" + n, 0);
    engine.setValue("[TerminalWide]", "wax_key_" + n, 0);
    if (T1Panel.hasWax) {
        engine.setValue("[Channel" + n + "]", "wax_beats_reset", 1);
        engine.setValue("[Channel" + n + "]", "wax_beats_reset", 0);
    }
    T1Panel.send(T1Panel.CC_RESET, n);
};

// The WLED light moves with the beat. For a record that is djmt1-bpm's; for a
// track Mixxx plays, digital or on a control record, it is Mixxx's own.
T1Panel.trackBeat = function (value, group) {
    var n = group === "[Channel2]" ? 2 : 1;
    if (value === 1 && !engine.getValue(group, "passthrough")) {
        T1Panel.send(T1Panel.CC_BEAT + n, 1);
    }
};

// The deck's bpm box shows it when Mixxx has no tempo of its own to show.
T1Panel.showBpm = function () {
    for (var n = 1; n <= 2; n++) {
        var deck = "[Channel" + n + "]";
        engine.setValue("[TerminalWide]", "vinyl_bpm_show_" + n, T1Panel.onWax(deck) ? 1 : 0);
    }
};

T1Panel.checkLink = function () {
    if (Date.now() - T1Panel.lastBpm > T1Panel.SILENCE_MS) {
        for (var n = 1; n <= 2; n++) {
            engine.setValue("[TerminalWide]", "wax_key_" + n, 0);
            if (!T1Panel.exact[n]) {
                engine.setValue("[TerminalWide]", "vinyl_bpm_" + n, 0);
                T1Panel.wax[n].bpm = 0;
            }
        }
    }
    if (Date.now() - T1Panel.lastHeard > T1Panel.SILENCE_MS) {
        engine.setValue("[TerminalWide]", "wled_state", T1Panel.NO_LINK);
        engine.setValue("[TerminalWide]", "radio_state", T1Panel.NO_LINK);
        engine.setValue("[TerminalWide]", "effect_state", T1Panel.NO_LINK);
        engine.setValue("[TerminalWide]", "key_state", T1Panel.NO_LINK);
    }
};

// ---------------------------------------------------------------- SYNC to a record
//
// SYNC on a deck with a track follows the ordinary record on the other deck, once
// djmt1-bpm has its tempo. Mixxx's own [InternalClock] is made the explicit sync
// leader and steered from here; the deck follows it as it would follow a deck.
//
// Only the clock's tempo is ever written. Its beat_distance is not: Mixxx sets that
// from the deck whenever the deck starts (EngineSync::notifyPlayingAudible), and
// from then on clock and deck run on the same tempo, so they stay together with
// quantize on or off. Being ahead or behind the record is therefore made up by
// running a little slower or faster, never by a jump. Nothing is written to the
// track.
//
// On real music djmt1-bpm changes its mind about where the beat is, by a quarter or a
// half, about once a minute. A record cannot do that, and the DJ who pressed play on
// the beat knows better: so what is corrected is the distance to the nearest quarter
// of a beat, and only while it stays small. Only SYNC pressed on a track that is
// already playing has to take djmt1-bpm's word for the beat.
//
// It finds the beat, not the one: starting on the phrase is up to the DJ.
//
// A loop of a record can be thrown to a sampler (docs/live-loop.md), where it goes on without
// the record, and can be played again later. If no record or track plays on the other deck,
// SYNC follows that: Mixxx has its tempo and its beat to the frame. It also knows whether others
// can go by it ([SamplerN],wax_leads): not if nobody hears it, nor while the loop itself goes by
// somebody, which may be this very track.
//
// All of it is behind options > records > vinyl sync, [TerminalWide],wax_sync_on:
// off, nothing below writes anything, and SYNC is Mixxx's own.

T1Panel.CLOCK = "[InternalClock]";
T1Panel.EXPLICIT = 2;       // [InternalClock],sync_leader: it leads because we said so
T1Panel.THROWN = 5;         // wax_loop_state: the loop plays in a sampler, and the deck is quiet

T1Panel.SYNC_TICK_MS = 100;
T1Panel.SYNC_FIT = 0.15;    // follow a tempo this close to the track's own, or its half or
                            // double; the detector's usual mistakes (2/3, 4/5) are further off
T1Panel.SYNC_FADER = 0.085; // a playing track goes along with a change up to this (8 %)
T1Panel.SYNC_SAME = 0.01;   // after a gap: the same record again
T1Panel.SYNC_GLIDE = 0.03;  // how fast its tempo moves, per second
T1Panel.SYNC_CAP = 0.03;    // most it runs fast or slow to catch the beat
T1Panel.SYNC_EASE_MS = 3000;
T1Panel.SYNC_BEATS = 5;     // the median of this many beats says how far off it is
T1Panel.SYNC_CLOSE_MS = 12; // the lamp is lit within this
T1Panel.SYNC_STRAY = 0.08;  // once there: further off than this part of a beat is a mistake
T1Panel.SYNC_FADER_MS = 4300;   // how long djmt1-bpm trails the pitch fader (3.8 to 4.8 s)
T1Panel.SYNC_SETTLE_MS = 3500;  // and then puts its beats in the wrong place for a while
T1Panel.SYNC_FAR = 0.05;    // a move this big leaves the nearest quarter in doubt as well
T1Panel.SYNC_ARMED_MS = 30000;
T1Panel.SYNC_ONCE_MS = 450;

// From the moment a beat's message arrives to the moment the clock's beat has to
// fall for the two to be heard together, in ms. Worked out for Mixxx's 256-frame
// buffer and the driver's 4 x 1 ms (README.md has the sum): the last few ms have to
// be found by ear, and are [TerminalWide],wax_sync_ms.
T1Panel.SYNC_THRU_MS = 27;  // the record goes through Mixxx as well
T1Panel.SYNC_PHONO_MS = 10; // the record goes straight through the mixer
T1Panel.SYNC_LINE_MS = 5;   // djmt1-bpm's beat is this long after Mixxx's line for it
T1Panel.SYNC_STEP_MS = 3;
T1Panel.SYNC_TRIM_MAX = 60;

T1Panel.wax = [null, {bpm: 0, gone: true, silent: false, heard: 0}, {bpm: 0, gone: true, silent: false, heard: 0}];
T1Panel.loop = {bpm: 0, gone: true, silent: false, heard: 0};       // the one in a sampler
T1Panel.sync = null;        // the deck that follows, and how it is doing
T1Panel.armed = [0, 0, 0];  // per deck: when SYNC was last switched on
T1Panel.syncOn = [false, false, false];     // per deck: whether it is
T1Panel.lampSync = [0, 0, 0];

T1Panel.onWax = function (deck) {
    return engine.getValue(deck, "passthrough") > 0 || !engine.getValue(deck, "track_loaded");
};

T1Panel.playing = function (n) {
    return engine.getValue("[Channel" + n + "]", "play") > 0;
};

// How many of the track's beats go to one of the record's (1/2, 1 or 2), or 0 if
// the tempos have nothing to do with each other.
T1Panel.fit = function (record, track) {
    var best = 0;
    var off = T1Panel.SYNC_FIT;
    [0.5, 1, 2].forEach(function (m) {
        var d = track > 0 ? Math.abs(record * m / track - 1) : 1;
        if (d <= off) {
            off = d;
            best = m;
        }
    });
    return best;
};

// SYNC was pressed and does nothing. The deck it was pressed on says why, in the place of its
// title, for a while (skin: deck.xml has the words).
T1Panel.NOTE_OFF = 1;       // the switch on the options page is off: a tap on this turns it on
T1Panel.NOTE_OTHER = 2;     // a record cannot follow, but the track on the other deck can
T1Panel.NOTE_NO_TEMPO = 3;  // the record has none yet
T1Panel.NOTE_APART = 4;     // the two tempos have nothing to do with each other
T1Panel.NOTE_AGAIN = 5;     // it is switched on now: once more
T1Panel.NOTE_ALONE = 6;     // two records
T1Panel.NOTE_MS = 4000;
T1Panel.noteTimer = [0, 0, 0];

T1Panel.syncNote = function (n, note) {
    if (T1Panel.noteTimer[n]) {
        engine.stopTimer(T1Panel.noteTimer[n]);
        T1Panel.noteTimer[n] = 0;
    }
    engine.setValue("[TerminalWide]", "sync_note_" + n, note);
    if (note > 0) {
        T1Panel.noteTimer[n] = engine.beginTimer(T1Panel.NOTE_MS, function () {
            T1Panel.noteTimer[n] = 0;
            engine.setValue("[TerminalWide]", "sync_note_" + n, 0);
        }, true);
    }
};

// Whether there is a record on that deck, and not just no track.
T1Panel.hasRecord = function (n) {
    var deck = "[Channel" + n + "]";
    return engine.getValue(deck, "passthrough") > 0 || (T1Panel.onWax(deck) && T1Panel.wax[n].bpm > 0);
};

// What keeps deck N from following the record on the other one, or 0.
T1Panel.whyNot = function (n) {
    if (T1Panel.hasRecord(n)) {
        return T1Panel.hasRecord(3 - n) ? T1Panel.NOTE_ALONE :
            engine.getValue("[TerminalWide]", "wax_sync_on") > 0 ? T1Panel.NOTE_OTHER : T1Panel.NOTE_OFF;
    }
    if (!T1Panel.hasRecord(3 - n) || T1Panel.sync !== null) {
        return 0;
    }
    if (!(engine.getValue("[TerminalWide]", "wax_sync_on") > 0)) {
        return T1Panel.NOTE_OFF;
    }
    return T1Panel.wax[3 - n].bpm > 0 ? T1Panel.NOTE_APART : T1Panel.NOTE_NO_TEMPO;
};

// Mixxx does not let a deck on thru have SYNC, and counts how often it was asked to.
T1Panel.syncRefused = function (_value, group) {
    var n = group === "[Channel2]" ? 2 : 1;
    T1Panel.syncNote(n, T1Panel.whyNot(n));
};

// Any change is a tap on the note.
T1Panel.noteTapped = function (_value, _group, control) {
    var n = control === "sync_note_tap_2" ? 2 : 1;
    if (engine.getValue("[TerminalWide]", "sync_note_" + n) === T1Panel.NOTE_OFF) {
        engine.setValue("[TerminalWide]", "wax_sync_on", 1);
        T1Panel.syncNote(n, T1Panel.hasRecord(n) ? T1Panel.NOTE_OTHER : T1Panel.NOTE_AGAIN);
    }
};

// Held down, SYNC stays on. A short press is on and off again: Mixxx's way of asking
// for the tempo once, so give it all of it rather than the start of a glide.
T1Panel.syncPressed = function (value, group) {
    var n = group === "[Channel2]" ? 2 : 1;
    if (value > 0 && T1Panel.syncOn[n]) {
        return;     // Mixxx says it again each time that somebody else takes the lead
    }
    T1Panel.syncOn[n] = value > 0;
    var s = T1Panel.sync;
    var once = !(value > 0) && Date.now() - T1Panel.armed[n] < T1Panel.SYNC_ONCE_MS;
    T1Panel.armed[n] = value > 0 ? Date.now() : 0;
    T1Panel.syncTick();
    if (value > 0) {
        T1Panel.syncNote(n, T1Panel.whyNot(n));
    }
    if (once && s !== null && s.n === n && !s.doubt) {
        engine.setValue(group, "bpm", s.target * s.m);
    }
};

// Mixxx sets the clock from the deck as it starts: what was measured is void.
T1Panel.syncPlay = function (_value, group) {
    T1Panel.syncDeck();
    var s = T1Panel.sync;
    if (s !== null && group === s.deck) {
        s.off = [];
        s.moved = s.nudge = s.settled = 0;
        s.guess = false;
        s.whole = s.held = s.stay = false;  // the DJ has just said where the beat is
        s.part = s.place = 0;
    }
};

T1Panel.syncTrim = function (_value, _group, control) {
    var step = control === "wax_sync_less" ? -T1Panel.SYNC_STEP_MS : T1Panel.SYNC_STEP_MS;
    var ms = engine.getValue("[TerminalWide]", "wax_sync_ms") + step;
    var max = T1Panel.SYNC_TRIM_MAX;
    engine.setValue("[TerminalWide]", "wax_sync_ms", Math.max(-max, Math.min(max, ms)));
};

// 1 on the beat, 2 on its way there, holding or waiting, 0 not following.
T1Panel.showSync = function (n, state) {
    if (T1Panel.lampSync[n] !== state) {
        T1Panel.lampSync[n] = state;
        engine.setValue("[TerminalWide]", "wax_sync_" + n, state);
    }
};

// Clock beats to one of the record's beats. Mixxx may itself run the deck at half
// or twice the clock, and changes its mind when the deck starts, so that is read off
// every time rather than assumed.
T1Panel.clockShare = function (s) {
    var ratio = engine.getValue(s.deck, "bpm") / engine.getValue(T1Panel.CLOCK, "bpm");
    var share = s.m / (ratio > 1.41 ? 2 : ratio > 0 && ratio < 0.71 ? 0.5 : 1);
    if (share !== s.share) {
        s.share = share;
        s.off = [];
    }
};

// Whether deck N can be made to follow: it has SYNC on, and plays a track.
T1Panel.canFollow = function (n) {
    var deck = "[Channel" + n + "]";
    return engine.getValue(deck, "sync_enabled") > 0 && !T1Panel.onWax(deck);
};

// Whether others can go by a loop in that sampler. What there is to know of it is in T1Panel.loop.
T1Panel.askLoop = function (sampler) {
    var group = "[Sampler" + sampler + "]";
    var loop = T1Panel.loop;
    loop.gone = !(engine.getValue(group, "wax_leads") > 0);
    loop.bpm = loop.gone ? 0 : engine.getValue(group, "bpm");
    loop.heard = Date.now();
    return !loop.gone;
};

// The first sampler with such a loop, or 0.
T1Panel.findLoop = function () {
    if (T1Panel.hasWax && engine.getValue("[Wax]", "throw") > 0) {
        for (var i = 1; i <= engine.getValue("[App]", "num_samplers"); i++) {
            if (T1Panel.askLoop(i)) {
                return i;
            }
        }
    }
    return 0;
};

// What a deck follows: the record on the other one, or a loop.
T1Panel.leaderOf = function (s) {
    return s.sampler > 0 ? T1Panel.loop : T1Panel.wax[3 - s.n];
};

// The sampler that a deck's loop has gone to. With the needle up already the deck is free at once,
// and this over long before the next tick.
T1Panel.thrown = function (value) {
    var s = T1Panel.sync;
    if (value > 0 && s !== null) {
        s.thrown = value;
        s.back = 0;
    }
};

// A loop that was thrown has left the deck. If the needle was lifted, or thru switched off, it goes
// on in the sampler, and the deck with it: SYNC as well. Or the record is back. It takes a moment
// to show which, and for so long all stays as it is.
T1Panel.syncWaits = function (s) {
    var n = 3 - s.n;
    if (!(s.thrown > 0) || s.sampler > 0 || engine.getValue("[Channel" + n + "]", "wax_thrown") > 0) {
        return false;
    }
    if (!(T1Panel.wax[n].bpm > 0) && T1Panel.askLoop(s.thrown)) {
        s.sampler = s.thrown;
        return false;
    }
    if (++s.back > 5) {
        s.thrown = 0;
    }
    return s.thrown > 0;
};

// Whether what a deck follows is still there.
T1Panel.leaderPlays = function (s) {
    if (s.sampler > 0) {
        return T1Panel.askLoop(s.sampler);
    }
    return !T1Panel.wax[3 - s.n].gone && T1Panel.onWax("[Channel" + (3 - s.n) + "]");
};

// Deck N is to follow the record, or the loop in that sampler.
T1Panel.syncBegin = function (n, sampler) {
    var deck = "[Channel" + n + "]";
    var record = T1Panel.leaderOf({n: n, sampler: sampler}).bpm;
    var m = T1Panel.fit(record, engine.getValue(deck, "file_bpm"));
    if (!m) {
        return;
    }
    // First the lead, then the tempo: the clock already runs at the deck's.
    engine.setValue(T1Panel.CLOCK, "sync_leader", 1);
    if (engine.getValue(T1Panel.CLOCK, "sync_leader") !== T1Panel.EXPLICIT) {
        return;
    }
    var s = T1Panel.sync = {
        n: n,
        deck: deck,
        sampler: sampler,   // the loop in that one is what it follows, or 0: the record
        thrown: 0,          // the sampler that has the record's loop, or had it until just now
        back: 0,            // for so many ticks it has left the deck
        m: m,               // the track's beats to one of the record's
        share: 0,           // the clock's
        tempo: record,
        target: record,
        steady: true,       // the record has had a tempo all along since the last one taken
        doubt: false,       // it has another tempo now: hold
        off: [],            // how far behind the clock was at the last beats, ms, before
        moved: 0,           //   what has been made up since
        guess: false,       // that is worked out from the fader, not heard
        settled: 0,         // no beat is to be believed until then
        whole: false,       // look for the beat itself, not the nearest quarter,
        part: 0,            //   or for the place this far after it, ms
        place: 0,           // the track is this far after that quarter, and stays there,
        stay: false,        //   and how far that is, the next look will tell
        raw: 0,             // how far behind the beat the clock was, whole beats and all, ms
        held: false,        // it has been on the beat
        nudge: 0,           // running fast or slow by this much
        exact: false,       // it is Mixxx itself that says where the record is,
        pushes: -1,         // and how often a hand has moved it, or -1: not asked yet
        looped: false,      // and what is heard of it is a loop
        at: Date.now()
    };
    T1Panel.clockShare(s);
    if (T1Panel.playing(n)) {       // it glides over from its own tempo
        s.tempo = engine.getValue(T1Panel.CLOCK, "bpm") / s.share;
        s.whole = true;
    }
};

// Back to SYNC as Mixxx has it. The first 0 makes the clock an ordinary leader, the
// second lets a deck have the lead. The deck keeps its tempo.
T1Panel.syncEnd = function () {
    if (T1Panel.sync === null) {
        return;
    }
    T1Panel.sync = null;
    for (var i = 0; i < 2 && engine.getValue(T1Panel.CLOCK, "sync_leader") > 0; i++) {
        engine.setValue(T1Panel.CLOCK, "sync_leader", 0);
    }
};

// By a loop in a sampler two tracks can go, both with SYNC on. The clock is steered for the one
// that plays, or that has SYNC on still. The other goes by the clock, as Mixxx has it, and can be
// stopped, loaded or put on thru without being heard in this one.
T1Panel.syncDeck = function () {
    var s = T1Panel.sync;
    if (s === null || s.sampler === 0) {
        return;
    }
    var n = 3 - s.n;
    if (T1Panel.canFollow(n) && (!T1Panel.canFollow(s.n) || (T1Panel.playing(n) && !T1Panel.playing(s.n)))) {
        T1Panel.syncEnd();                  // Mixxx takes tempo and beat from that deck,
        T1Panel.syncBegin(n, s.sampler);    // and the clock starts from there
        if (T1Panel.sync !== null && T1Panel.playing(n) && Date.now() - T1Panel.armed[n] >= T1Panel.SYNC_TICK_MS) {
            // SYNC has not just been pressed: it is in the mix, and stays where the DJ has it.
            T1Panel.sync.whole = false;
            T1Panel.sync.stay = true;
        }
    }
};

// What to do about the tempo the record has now. A stopped track takes any that
// fits. A playing one goes along with the pitch fader, which moves the tempo while
// it is there to be heard; anything else is another record or a mistake, and a
// track people are hearing is not to be dragged after it.
T1Panel.syncTempo = function (s, record) {
    if (!(record > 0)) {
        s.steady = false;
        return;
    }
    var change = record / s.target - 1;
    if (!T1Panel.playing(s.n)) {
        var m = T1Panel.fit(record, engine.getValue(s.deck, "file_bpm"));
        s.doubt = !m;
        if (m) {
            s.m = m;
            s.tempo = s.target = record;
            s.steady = true;
        }
    } else if (Math.abs(change) <= (s.steady ? T1Panel.SYNC_FADER : T1Panel.SYNC_SAME)) {
        // Mixxx had no beat for a while: the needle was up, and what plays now is somewhere
        // else. How far off it is by now cannot be worked out, and is the DJ's.
        var known = s.steady || !s.exact;
        if (known && Math.abs(change) > 0.0015) {
            s.held = false;     // it will be further off than usual, and rightly
        }
        if (known && Math.abs(change) > 0.003) {
            // The record moved a while ago and has pulled away since, and will some more
            // while the track glides after it. Make that up while the beats settle.
            s.off = [s.moved + T1Panel.syncBehind(s) + change * T1Panel.SYNC_FADER_MS
                + 500 * change * Math.abs(change) / T1Panel.SYNC_GLIDE];
            s.guess = true;
            if (s.exact) {
                T1Panel.keepPlace(s);       // Mixxx knows where that leaves the beat
            } else {
                s.whole = s.whole || Math.abs(change) > T1Panel.SYNC_FAR;
                s.settled = Date.now() + T1Panel.SYNC_SETTLE_MS;
            }
        }
        s.target = record;
        s.steady = true;
        s.doubt = false;
    } else {
        s.doubt = true;
        s.steady = false;
    }
};

// How far behind the record the clock is now, ms.
T1Panel.syncBehind = function (s) {
    var sorted = s.off.slice().sort(function (a, b) { return a - b; });
    return sorted.length ? sorted[Math.floor(sorted.length / 2)] - s.moved : 0;
};

// A beat (1) or a hit (2) on deck n, just now.
T1Panel.waxBeat = function (n, value) {
    var s = T1Panel.sync;
    var now = Date.now();
    if (!T1Panel.onWax("[Channel" + n + "]")) {
        return;             // our own message about a track's beat, come back
    }
    T1Panel.wax[n].heard = now;
    if (value !== 1 || s === null || s.sampler > 0 || n !== 3 - s.n || s.doubt || !(T1Panel.wax[n].bpm > 0) ||
            now < s.settled || !T1Panel.playing(s.n) || Math.abs(s.tempo / s.target - 1) > 0.003) {
        return;
    }
    T1Panel.compare(s, 60000 / engine.getValue(T1Panel.CLOCK, "bpm"),
        -(engine.getValue("[Channel" + n + "]", "passthrough") > 0
            ? T1Panel.SYNC_THRU_MS : T1Panel.SYNC_PHONO_MS));
};

// The same, read off Mixxx, ten times a second: both places are as of the end of the
// audio buffer it has just made.
T1Panel.readBeat = function (s) {
    var deck = "[Channel" + (3 - s.n) + "]";
    var state = s.sampler > 0 ? T1Panel.THROWN : engine.getValue(deck, "wax_loop_state");
    var looped = state === 2 || state === 3 || state === T1Panel.THROWN;
    // In this order: Mixxx says first that there was a hand, and then where the beat is.
    var place = engine.getValue(deck, "wax_beat_distance");
    var pushes = engine.getValue(deck, "wax_pushed");
    if ((s.looped && !looped) || (s.pushes >= 0 && s.pushes !== pushes)) {
        T1Panel.keepPlace(s);   // back to the record, or that has been pushed
        s.off = [];
    }
    s.looped = looped;
    s.pushes = pushes;
    if (!s.doubt && T1Panel.playing(s.n) && Math.abs(s.tempo / s.target - 1) <= 0.003) {
        var beat = 60000 / engine.getValue(T1Panel.CLOCK, "bpm");
        // In a sampler the loop is a track, with lines as Mixxx draws them. Its beats are half way
        // between those if the DJ says so, and has made it jump there.
        var loop = "[Sampler" + s.sampler + "]";
        T1Panel.compare(s, beat, s.sampler > 0
            ? (engine.getValue(loop, "beat_distance") + engine.getValue(loop, "wax_beats_half") / 2) * s.share * beat
            : T1Panel.SYNC_LINE_MS + place * s.share * beat);
    }
};

// The record itself is somewhere else, or about to be, and Mixxx can say where. Be to its beat
// then what the track is to it now, by whole beats and not by the nearest quarter: that is for
// when only the detector has changed its mind.
T1Panel.keepPlace = function (s) {
    if (!s.whole) {
        var quarter = 15000 / engine.getValue(T1Panel.CLOCK, "bpm") * s.share;
        s.part = Math.round((s.raw - s.place) / quarter) * quarter + s.place;
        s.whole = true;
    }
    s.held = false;
};

// RECORD: how long ago the record's beat was, ms. BEAT: the clock's, ms.
T1Panel.compare = function (s, beat, record) {
    s.raw = record - engine.getValue("[TerminalWide]", "wax_sync_ms")
        - engine.getValue(T1Panel.CLOCK, "beat_distance") * beat;
    var apart = s.whole ? beat * Math.min(1, s.share) : beat * s.share / 4;
    if (s.stay) {
        s.stay = false;
        s.place = s.raw - Math.round(s.raw / apart) * apart;
    }
    var behind = s.raw - (s.whole ? s.part : s.place) + s.moved;
    var near = s.off.length ? s.off[s.off.length - 1] : s.moved;
    behind += Math.round((near - behind) / apart) * apart;
    if (s.guess) {
        s.guess = false;
        s.off = [];
    }
    s.off.push(behind);
    if (s.off.length > T1Panel.SYNC_BEATS) {
        s.off.shift();
    }
};

T1Panel.syncTick = function () {
    var now = Date.now();
    var s;
    var n;
    T1Panel.askMixxx(1);
    T1Panel.askMixxx(2);
    if (!(engine.getValue("[TerminalWide]", "wax_sync_on") > 0)) {
        T1Panel.syncEnd();                  // the track plays on at its tempo
        T1Panel.armed = [0, 0, 0];
        T1Panel.showSync(1, 0);
        T1Panel.showSync(2, 0);
        return;
    }
    T1Panel.syncDeck();
    s = T1Panel.sync;
    if (s !== null) {
        if (engine.getValue(s.deck, "sync_enabled") > 0 && engine.getValue(T1Panel.CLOCK, "sync_leader") !== T1Panel.EXPLICIT) {
            T1Panel.sync = null;            // SHIFT + SYNC: the deck was made to lead
            T1Panel.armed[s.n] = 0;
        } else if (!T1Panel.canFollow(s.n)) {
            T1Panel.syncEnd();              // it is a record's now, or SYNC is off
            T1Panel.armed[s.n] = 0;
        } else if (T1Panel.syncWaits(s)) {
            return;
        } else if (!T1Panel.leaderPlays(s)) {
            T1Panel.syncEnd();              // the needle is up, or it is a track now
            T1Panel.armed[s.n] = 0;
        }
    }
    if (T1Panel.sync === null) {
        for (n = 1; n <= 2 && T1Panel.sync === null; n++) {
            // While it plays only a fresh press will do: a record put on later is
            // the DJ's to mix in, not something to chase.
            if (T1Panel.canFollow(n) &&
                    (!T1Panel.playing(n) || now - T1Panel.armed[n] < T1Panel.SYNC_ARMED_MS)) {
                if (T1Panel.wax[3 - n].bpm > 0 && T1Panel.onWax("[Channel" + (3 - n) + "]")) {
                    T1Panel.syncBegin(n, 0);
                } else if (!T1Panel.playing(3 - n)) {
                    var sampler = T1Panel.findLoop();
                    if (sampler > 0) {
                        T1Panel.syncBegin(n, sampler);
                    }
                }
            }
        }
    }
    s = T1Panel.sync;
    for (n = 1; n <= 2; n++) {
        if (s === null || s.n !== n) {
            T1Panel.showSync(n, 0);
        }
    }
    if (s === null) {
        return;
    }

    var dt = Math.min(1000, now - s.at);
    s.at = now;
    s.moved += s.nudge * dt;
    var leader = T1Panel.leaderOf(s);
    T1Panel.syncTempo(s, leader.bpm);
    if (s.doubt && !T1Panel.playing(s.n)) {
        // Another track went on, and the record's tempo is nowhere near its own.
        T1Panel.syncEnd();
        engine.setValue(s.deck, "rate", 0);
        T1Panel.showSync(s.n, 0);
        return;
    }
    T1Panel.clockShare(s);
    var exact = s.sampler > 0 || T1Panel.exact[3 - s.n];
    if (s.exact !== exact) {
        s.exact = exact;
        s.off = [];
        s.guess = false;
        s.settled = 0;
    }
    if (s.exact && leader.bpm > 0) {
        T1Panel.readBeat(s);
    } else {
        s.looped = false;                   // if there was one, it did not end on a known beat
    }
    var step = s.target * T1Panel.SYNC_GLIDE * dt / 1000;
    s.tempo += Math.max(-step, Math.min(step, s.target - s.tempo));

    // Without fresh beats, or with ones that cannot be trusted: hold the tempo.
    var fresh = now - leader.heard < 2500 && leader.bpm > 0;
    if (!fresh || s.doubt) {
        s.off = [];
        s.guess = false;
    }
    var close = false;
    s.nudge = 0;
    if (s.off.length) {
        var behind = T1Panel.syncBehind(s);
        var stray = s.held && Math.abs(behind) > T1Panel.SYNC_STRAY * 60000 / s.tempo;
        if (!stray) {
            s.nudge = Math.max(-T1Panel.SYNC_CAP, Math.min(T1Panel.SYNC_CAP, behind / T1Panel.SYNC_EASE_MS));
        }
        var there = s.off.length >= 3 && Math.abs(behind) < T1Panel.SYNC_CLOSE_MS;
        close = there && Math.abs(behind + s.place) < T1Panel.SYNC_CLOSE_MS;
        if (there && s.off.length === T1Panel.SYNC_BEATS) {
            s.held = true;
            s.whole = false;
            s.part = 0;
        }
    }
    var bpm = s.tempo * s.share * (1 + s.nudge);
    if (Math.abs(engine.getValue(T1Panel.CLOCK, "bpm") - bpm) > 0.005) {
        engine.setValue(T1Panel.CLOCK, "bpm", bpm);
    }
    T1Panel.showSync(s.n, close ? 1 : 2);
};

// The controls are the skin's, and the skin loads after the controllers start.
T1Panel.connect = function () {
    if (engine.makeConnection("[TerminalWide]", "wled_tap", T1Panel.pressed) === undefined) {
        return false;
    }
    T1Panel.connected = true;
    // The skin makes the controls it names itself, as 0, in a Mixxx without them.
    T1Panel.hasWax = engine.getValue("[Wax]", "present") > 0;
    engine.makeConnection("[TerminalWide]", "radio_tap", T1Panel.pressed);
    engine.makeConnection("[TerminalWide]", "effect_tap", T1Panel.effectPressed);
    engine.makeConnection("[TerminalWide]", "key_tap", T1Panel.keyPressed);
    engine.beginTimer(2000, T1Panel.checkLink);
    for (var n = 1; n <= 2; n++) {
        engine.makeConnection("[Channel" + n + "]", "passthrough", T1Panel.showBpm);
        engine.makeConnection("[Channel" + n + "]", "track_loaded", T1Panel.showBpm);
        engine.makeConnection("[Channel" + n + "]", "beat_active", T1Panel.trackBeat);
        if (T1Panel.hasWax) {
            engine.makeConnection("[Channel" + n + "]", "wax_count", T1Panel.countedBeat);
            engine.makeConnection("[Channel" + n + "]", "wax_thrown", T1Panel.thrown);
            engine.makeConnection("[Channel" + n + "]", "sync_refused", T1Panel.syncRefused);
        }
        engine.makeConnection("[TerminalWide]", "wax_tap_" + n, T1Panel.waxTapped);
        engine.makeConnection("[Channel" + n + "]", "sync_enabled", T1Panel.syncPressed);
        engine.makeConnection("[TerminalWide]", "sync_note_tap_" + n, T1Panel.noteTapped);
        engine.makeConnection("[Channel" + n + "]", "play", T1Panel.syncPlay);
    }
    engine.makeConnection("[TerminalWide]", "wax_sync_less", T1Panel.syncTrim);
    engine.makeConnection("[TerminalWide]", "wax_sync_more", T1Panel.syncTrim);
    engine.beginTimer(T1Panel.SYNC_TICK_MS, T1Panel.syncTick);
    T1Panel.showBpm();
    T1Panel.send(T1Panel.CC_ASK, 127);
    return true;
};

T1Panel.init = function () {
    if (T1Panel.connect()) {
        return;
    }
    var tries = 0;
    var timer = engine.beginTimer(T1Panel.RETRY_MS, function () {
        tries++;
        if (T1Panel.connect() || tries >= T1Panel.RETRIES) {
            engine.stopTimer(timer);
        }
    });
};

T1Panel.shutdown = function () {
    T1Panel.syncEnd();
};
