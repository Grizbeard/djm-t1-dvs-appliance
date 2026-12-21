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

// [TerminalWide],wled_state, the text on the button (skin: options.xml).
T1Panel.ON = 1;
T1Panel.LOOKING = 2;
T1Panel.NO_LINK = 5;        // the service has not been heard from

T1Panel.SILENCE_MS = 12000; // djm-panel speaks every 5 s
T1Panel.RETRY_MS = 1000;
T1Panel.RETRIES = 120;

T1Panel.lastHeard = 0;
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

T1Panel.checkLink = function () {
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
