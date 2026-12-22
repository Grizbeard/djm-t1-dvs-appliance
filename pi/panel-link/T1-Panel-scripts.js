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
T1Panel.LAMP_MS = 90;
T1Panel.lampTimer = [0, 0, 0];
T1Panel.connected = false;

T1Panel.send = function (cc, value) {
    midi.sendShortMsg(T1Panel.STATUS, cc, value);
};

// Any change of wled_tap is a press: the skin's button steps it round.
T1Panel.pressed = function () {
    var state = engine.getValue("[TerminalWide]", "wled_state");
    var lit = state === T1Panel.ON || state === T1Panel.LOOKING;
    T1Panel.send(T1Panel.CC_LIGHT, lit ? 0 : 127);
};

T1Panel.heardLight = function (_channel, _control, value) {
    T1Panel.lastHeard = Date.now();
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "wled_state", value);
    }
};

// The tempo of an ordinary record: a pitch bend, deck 1 on channel 1 and deck 2
// on channel 2, in fiftieths of a bpm. 0 is "not sure". Mixxx hands a script the
// low seven bits as the control and the high seven as the value.
T1Panel.heardBpm = function (_channel, low, high, status) {
    T1Panel.lastBpm = Date.now();
    if (T1Panel.connected) {
        engine.setValue("[TerminalWide]", "vinyl_bpm_" + ((status & 0x0F) + 1),
            ((high << 7) | low) / 50);
    }
};

// The lamp beside it: a blink for each beat.
T1Panel.heardBeat = function (_channel, control, value) {
    var n = control - T1Panel.CC_BEAT;
    if (!T1Panel.connected) {
        return;
    }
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
        var live = engine.getValue(deck, "passthrough") || !engine.getValue(deck, "track_loaded");
        engine.setValue("[TerminalWide]", "vinyl_bpm_show_" + n, live ? 1 : 0);
    }
};

T1Panel.checkLink = function () {
    if (Date.now() - T1Panel.lastBpm > T1Panel.SILENCE_MS) {
        engine.setValue("[TerminalWide]", "vinyl_bpm_1", 0);
        engine.setValue("[TerminalWide]", "vinyl_bpm_2", 0);
    }
    if (Date.now() - T1Panel.lastHeard > T1Panel.SILENCE_MS) {
        engine.setValue("[TerminalWide]", "wled_state", T1Panel.NO_LINK);
    }
};

// The controls are the skin's, and the skin loads after the controllers start.
T1Panel.connect = function () {
    if (engine.makeConnection("[TerminalWide]", "wled_tap", T1Panel.pressed) === undefined) {
        return false;
    }
    T1Panel.connected = true;
    engine.beginTimer(2000, T1Panel.checkLink);
    for (var n = 1; n <= 2; n++) {
        engine.makeConnection("[Channel" + n + "]", "passthrough", T1Panel.showBpm);
        engine.makeConnection("[Channel" + n + "]", "track_loaded", T1Panel.showBpm);
        engine.makeConnection("[Channel" + n + "]", "beat_active", T1Panel.trackBeat);
        engine.makeConnection("[TerminalWide]", "wax_tap_" + n, T1Panel.waxTapped);
    }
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

T1Panel.shutdown = function () {};
