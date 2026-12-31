// Tests for the page, in a real browser: node --test test_page.mjs, from this directory.
// They need Node 22, Chrome, cc and LAME. A phone does two things to the page that a computer
// does not: it cuts its connection when it goes to sleep, and pauses it when another app speaks.
import {after, before, test} from "node:test";
import assert from "node:assert/strict";
import {execFileSync, spawn} from "node:child_process";
import {chmodSync, existsSync, mkdtempSync, rmSync, writeFileSync} from "node:fs";
import {connect, createServer} from "node:net";
import {tmpdir} from "node:os";
import {join} from "node:path";

const HERE = import.meta.dirname, dir = mkdtempSync(join(tmpdir(), "radio."));
const first = (...paths) => paths.find(existsSync);
const chrome = process.env.CHROME || first("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
	"/usr/bin/google-chrome", "/usr/bin/chromium");
const lame = first("/opt/homebrew/lib/libmp3lame.dylib", "/usr/lib/aarch64-linux-gnu/libmp3lame.so.0",
	"/usr/lib/x86_64-linux-gnu/libmp3lame.so.0");
const skip = chrome && lame ? false : "needs Chrome and LAME";
const sleep = s => new Promise(r => setTimeout(r, s * 1000));
let radio, browser, line, page;

// The line between the phone and the radio, which can be cut.
function theLine(to) {
	const ends = new Set();
	const line = {asleep: false, streams: 0, asked: "", cut() { this.asleep = true; for (const s of ends) s.resetAndDestroy(); }};
	line.server = createServer(phone => {
		if (line.asleep) return phone.resetAndDestroy();
		const box = connect(to, "127.0.0.1");
		for (const [s, other] of [[phone, box], [box, phone]]) {
			ends.add(s);
			s.on("error", () => {}).on("close", () => { ends.delete(s); other.destroy(); });
		}
		phone.on("data", d => { const m = /^GET (\/\w+\.mp3\S*)/.exec(d); if (m) { line.streams++; line.asked = m[1]; } });
		phone.pipe(box); box.pipe(phone);
	});
	return new Promise(r => line.server.listen(0, "127.0.0.1", () => { line.port = line.server.address().port; r(line); }));
}

before(async () => {
	if (skip) return;
	execFileSync("cc", ["-O2", "-o", join(dir, "djm-mp3"), join(HERE, "djm_mp3.c"), lame, "-lm"]);
	const card = join(dir, "card");         // six channels with a tone, in real time
	writeFileSync(card, `#!/usr/bin/env python3
import math, sys, time
b = b"".join((int(0.1 * math.sin(2 * math.pi * 440 * i / 48000) * 8388607) & 0xFFFFFF).to_bytes(3, "little") * 6 for i in range(48000))
t = time.monotonic()
while True:
    for i in range(0, len(b), 17280):
        sys.stdout.buffer.write(b[i:i + 17280]); sys.stdout.flush(); t += 0.02; time.sleep(max(0, t - time.monotonic()))
`);
	chmodSync(card, 0o755);
	radio = spawn("python3", [join(HERE, "djm-radio.py")], {stdio: ["ignore", "ignore", "pipe"],
		env: {...process.env, DJM_RADIO_PORT: "0", DJM_RADIO_RECORD: card, DJM_RADIO_ENCODE: join(dir, "djm-mp3")}});
	const port = await new Promise(r => radio.stderr.on("data", d => { const m = /on the air at .*:(\d+)\//.exec(d); if (m) r(+m[1]); }));
	line = await theLine(port);
	browser = spawn(chrome, ["--headless=new", "--mute-audio", "--remote-debugging-port=0", "--no-first-run",
		"--user-data-dir=" + join(dir, "chrome"), "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});
	const at = await new Promise(r => browser.stderr.on("data", d => { const m = /ws:\/\/([^/]+)/.exec(d); if (m) r(m[1]); }));
	const tab = (await (await fetch(`http://${at}/json`)).json()).find(t => t.type === "page");
	const ws = new WebSocket(tab.webSocketDebuggerUrl), waiting = new Map();
	await new Promise(r => ws.onopen = r);
	let n = 0;
	ws.onmessage = m => { const d = JSON.parse(m.data); waiting.get(d.id)?.(d.result); waiting.delete(d.id); };
	const send = (method, params) => new Promise(r => { waiting.set(++n, r); ws.send(JSON.stringify({id: n, method, params})); });
	page = {
		go: url => send("Page.navigate", {url}),
		run: async (expression, userGesture = false) =>
			(await send("Runtime.evaluate", {expression, userGesture, awaitPromise: true, returnByValue: true})).result.value,
	};
});

after(async () => {
	line?.server.close();
	browser?.kill();
	radio?.kill();
	await sleep(skip ? 0 : 1);
	rmSync(dir, {recursive: true, force: true, maxRetries: 5});
});

const text = () => page.run(`document.getElementById("state").textContent`);
const button = () => page.run(`document.getElementById("play").textContent`);
/** Whether there is sound now: the player's clock runs. */
async function sounds() {
	const t = await page.run("a.currentTime");
	await sleep(0.5);
	return !(await page.run("a.paused")) && await page.run("a.currentTime") > t;
}
/** For how long there was none, at most so many seconds. */
async function untilItSounds(most) {
	const t = Date.now();
	while (!(await sounds())) if (Date.now() - t > most * 1000) assert.fail(`silent for ${most} s, "${await text()}"`);
	return (Date.now() - t) / 1000;
}
async function play(seconds = 0) {
	line.asleep = false;
	await page.go(`http://127.0.0.1:${line.port}/`);
	await sleep(0.5);
	await page.run(`document.getElementById("play").click()`, true);
	await untilItSounds(5);
	await sleep(seconds);
	line.streams = 0;
}

// By itself the browser asks for more too, and then throws away as much as it has played already:
// after 12 s of radio 12 s of silence, and after an hour an hour.
test("it comes back when the line was cut for a moment", {skip}, async () => {
	await play(12);
	line.cut();
	await sleep(4);
	assert.equal(await sounds(), false);
	line.asleep = false;
	await untilItSounds(5);
	assert.match(await text(), /^Live/);
	assert.equal(await button(), "stop");
});

test("it is live again at once when the phone wakes up", {skip}, async () => {
	await play(12);
	line.cut();
	await page.run("for (const t = Date.now(); Date.now() - t < 6000;);");      // nothing on the page runs
	line.asleep = false;
	await untilItSounds(3);
	assert.ok(await page.run("a.currentTime") < 5);         // it has begun again
	const streams = line.streams;
	await sleep(4);
	assert.equal(line.streams, streams);                    // and that once
	assert.match(await text(), /^Live/);
});

test("after a pause that another app made it is live again, not where it was", {skip}, async () => {
	await play();
	await page.run("a.pause()");            // as the phone does it
	await sleep(4);
	assert.equal(await button(), "play");
	assert.equal(line.streams, 0);
	await page.run("a.play()");             // and this too
	await untilItSounds(4);
	assert.equal(line.streams, 1);          // from now on, not what has been kept for it
	assert.match(await text(), /^Live/);
	assert.equal(await button(), "stop");
	await sleep(3);
	assert.equal(line.streams, 1);
});

test("a quiet record can be made louder, and it stays so until the page is opened again", {skip}, async () => {
	const tap = what => page.run(`document.querySelector('input[name=g][value="${what}"]').click()`, true);
	const link = () => page.run(`document.getElementById("bare").getAttribute("href")`);
	await play();
	assert.match(line.asked, /^\/mix\.mp3\?gain=0&/);         // it begins as the record is
	assert.equal(await text(), "Live, a few seconds behind the needle.");
	await tap(12);
	await untilItSounds(5);
	assert.equal(line.streams, 1);
	assert.match(line.asked, /^\/mix\.mp3\?gain=12&/);
	assert.equal(await text(), "Live, a few seconds behind the needle, 12 dB louder.");
	assert.equal(await link(), "/mix.mp3?gain=12");
	await page.run(`document.querySelector("input[value=deck2]").click()`, true);
	await untilItSounds(5);
	assert.match(line.asked, /^\/deck2\.mp3\?gain=12&/);
	line.cut();                             // and when it comes back by itself
	await sleep(1);
	line.asleep = false;
	await untilItSounds(6);
	assert.match(line.asked, /^\/deck2\.mp3\?gain=12&/);
	await tap(0);
	await untilItSounds(5);
	assert.match(line.asked, /^\/deck2\.mp3\?gain=0&/);
	assert.equal(await text(), "Live, a few seconds behind the needle.");
	await tap(18);
	await play();
	assert.match(line.asked, /^\/mix\.mp3\?gain=0&/);
	// While it is stopped it only remembers.
	await page.run(`document.getElementById("play").click()`, true);
	line.streams = 0;
	await tap(6);
	await sleep(1);
	assert.equal(line.streams, 0);
	assert.equal(await link(), "/mix.mp3?gain=6");
	await page.run(`document.getElementById("play").click()`, true);
	await untilItSounds(5);
	assert.match(line.asked, /^\/mix\.mp3\?gain=6&/);
});

test("what the DJ has stopped stays stopped", {skip}, async () => {
	await play();
	await page.run(`document.getElementById("play").click()`, true);
	await sleep(6);
	assert.equal(line.streams, 0);
	assert.equal(await button(), "play");
	assert.equal(await text(), "Stopped.");
});

test("the screen stays on while it plays, and not after", {skip: skip || process.platform !== "darwin" && "asks macOS"}, async () => {
	const kept = () => new RegExp(`pid ${browser.pid}\\(.*NoDisplaySleepAssertion`).test(execFileSync("pmset", ["-g", "assertions"]));
	await play();
	await sleep(1.5);
	assert.equal(kept(), true);
	await page.run(`document.getElementById("play").click()`, true);
	await sleep(1.5);
	assert.equal(kept(), false);
});
