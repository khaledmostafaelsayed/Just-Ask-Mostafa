import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import mount from "../voice.mjs";

function setup(language = "ar", enabled = true, overrides = {}) {
  const elements = {}, sent = [], speech = [], recordings = [];
  const html = readFileSync(new URL("../voice.html", import.meta.url), "utf8");
  for (const [, id] of html.matchAll(/id="([^"]+)"/g)) {
    elements[id] = {value: "", focus() {}, setAttribute() {}};
  }
  class Recognition {
    start() { recordings.push(this); }
    abort() { this.aborted = true; }
  }
  globalThis.window = enabled ? {
    webkitSpeechRecognition: Recognition,
    SpeechSynthesisUtterance: class {constructor(text) {this.text = text;}},
    speechSynthesis: {
      getVoices: () => [{lang:"en-US"}, {lang:"ar-SA"}, {lang:"ar-EG"}],
      speak: item => speech.push(item),
      cancel: () => speech.push("cancel")
    }
  } : {};
  const close = mount({
    parentElement: {querySelector: selector => elements[selector.slice(1)]},
    data: {language, answer: "Test reply", answerLanguage: language, ...overrides},
    setTriggerValue: (...args) => sent.push(args)
  });
  return {elements, sent, speech, recordings, close};
}

const result = text => ({results: [[{transcript:text}]]});
for (const [lang, locale, message] of [["ar","ar-EG","مدة الشحن كام؟"],["en","en-US","Shipping time?"]]) {
  test(lang + " dictation needs explicit review and send", () => {
    const {elements: e, recordings, sent} = setup(lang);
    assert.equal(recordings.length, 0);
    e.mic.onclick();
    assert.equal(recordings[0].lang, locale);
    recordings[0].onresult(result(message));
    assert.equal(e.draft.value, message);
    assert.deepEqual(sent, []);
    e.draft.value = message + " edited";
    e.submitVoice.onclick();
    e.submitVoice.onclick();
    assert.deepEqual(sent, [["question", message + " edited"]]);
  });
  test(lang + " playback selects a matching voice and can stop", () => {
    const {elements: e, speech} = setup(lang);
    assert.equal(speech.length, 0);
    e.listen.onclick();
    assert.equal(speech[0].text, "Test reply");
    assert.equal(speech[0].voice.lang, locale);
    e.listen.onclick();
    assert.equal(speech.at(-1), "cancel");
  });
}
test("unsupported browser keeps a text fallback", () => {
  const {elements: e} = setup("en", false);
  assert.ok(e.mic.disabled && e.listen.disabled);
  assert.match(e.voiceStatus.textContent, /typ/i);
});
test("cancel and unmount ignore stale recognition results", () => {
  const {elements: e, recordings, sent, close} = setup();
  e.mic.onclick();
  e.mic.onclick();
  assert.equal(recordings[0].aborted, true);
  recordings[0].onresult(result("stale"));
  e.mic.onclick();
  close();
  assert.equal(recordings[1].aborted, true);
  recordings[1].onresult(result("stale"));
  assert.equal(e.draft.value, "");
  assert.deepEqual(sent, []);
});
test("permission errors allow retry without disclosing engine details", () => {
  const {elements: e, recordings} = setup("en");
  e.mic.onclick();
  recordings[0].onerror({error:"not-allowed", message:"test-marker"});
  assert.match(e.voiceStatus.textContent, /permission/i);
  assert.doesNotMatch(e.voiceStatus.textContent, /test-marker/);
  e.mic.onclick();
  assert.equal(recordings.length, 2);
});

test("disabled preview never opens a microphone", () => {
  const {elements: e, recordings} = setup("ar", true, {preview:true});
  e.mic.onclick();
  assert.equal(recordings.length, 0);
  assert.ok(e.listen.disabled);
});

test("an English-only device does not read Arabic in English", () => {
  const {elements: e, speech} = setup("en", true, {answerLanguage:"ar"});
  window.speechSynthesis.getVoices = () => [{lang:"en-US"}];
  e.listen.onclick();
  assert.equal(speech.length, 0);
  assert.match(e.voiceStatus.textContent, /no voice/i);
});

test("speech and dictation cannot run together", () => {
  const {elements: e, recordings, speech} = setup("en");
  e.listen.onclick();
  e.mic.onclick();
  assert.equal(speech.at(-1), "cancel");
  e.listen.onclick();
  assert.ok(recordings[0].aborted);
});

test("microphone uses an icon and accessible name without visible instructions", () => {
  const {elements: e} = setup();
  assert.equal(e.mic.textContent || "", "");
  assert.ok(e.mic.title);
  assert.match(readFileSync(new URL("../voice.html", import.meta.url), "utf8"), /id="mic"[^>]*>\s*<svg/);
});

for (const [language, first, second] of [["ar","مدة","الشحن"],["en","when","will it ship"]]) {
  test(language + " pauses and cumulative interim events keep all words once", () => {
    const {elements:e, recordings, sent} = setup(language);
    e.mic.onclick();
    const session = recordings[0];
    assert.equal(session.continuous, true);
    const parts = [Object.assign([{transcript:first}], {isFinal:true})];
    session.onresult({results:parts});
    parts.push(Object.assign([{transcript:"..."}], {isFinal:false}));
    session.onresult({results:parts});
    parts[1] = Object.assign([{transcript:second}], {isFinal:true});
    session.onresult({results:parts});
    assert.equal(e.draft.value, first + " " + second);
    assert.deepEqual(sent, []);
    e.mic.onclick();
    assert.equal(e.draft.readOnly, false);
    e.mic.onclick();
    recordings[1].onresult(result("ORD1001"));
    e.mic.onclick();
    e.submitVoice.onclick();
    assert.deepEqual(sent, [["question", first+" "+second+" ORD1001"]]);
  });
}

test("browser pause restarts briefly, user stop cancels pending restarts", () => {
  const {elements:e, recordings, sent} = setup();
  const timers = new Map();
  window.setTimeout = (fn,ms) => {timers.set(ms,fn);return ms};
  window.clearTimeout = id => timers.delete(id);
  e.mic.onclick();
  recordings[0].onresult(result("طلب"));
  recordings[0].onend();
  const resume = timers.get(300);
  assert.equal(typeof resume,"function");
  resume();
  recordings[1].onresult(result("جديد"));
  recordings[1].onend();
  e.mic.onclick();
  assert.equal(timers.size,0);
  assert.equal(e.draft.value,"طلب جديد");
  assert.deepEqual(sent,[]);
});

test("a network failure preserves existing text without automatic retry", () => {
  const {elements:e, recordings, sent} = setup("en");
  e.mic.onclick();
  recordings[0].onresult(result("hello"));
  recordings[0].onerror({error:"network"});
  recordings[0].onend();
  assert.equal(e.draft.value,"hello");
  assert.match(e.voiceStatus.textContent,/unavailable/);
  assert.equal(recordings.length,1);
  assert.deepEqual(sent,[]);
});

test("silence cap closes mic without sending, excessive length needs correction", () => {
  const {elements:e, recordings, sent} = setup("en");
  const timers = new Map();
  window.setTimeout = (fn,ms) => {timers.set(ms,fn);return ms};
  window.clearTimeout = id => timers.delete(id);
  e.mic.onclick();
  recordings[0].onresult(result("x".repeat(351)));
  assert.ok(e.submitVoice.disabled);
  e.submitVoice.onclick();
  assert.deepEqual(sent,[]);
  e.draft.value = "";
  e.draft.oninput();
  e.mic.onclick();
  timers.get(15000)();
  assert.ok(recordings[1].aborted);
  assert.deepEqual(sent,[]);
});

test("overflow after an interim phrase never sends a partial question", () => {
  const {elements:e, recordings, sent} = setup("en");
  e.mic.onclick();
  recordings[0].onresult(result("partial"));
  recordings[0].onresult(result("x".repeat(351)));
  e.submitVoice.onclick();
  assert.deepEqual(sent, []);
  assert.ok(e.submitVoice.disabled);
  e.draft.value = "edited question";
  e.draft.oninput();
  e.submitVoice.onclick();
  assert.deepEqual(sent,[["question","edited question"]]);
});
