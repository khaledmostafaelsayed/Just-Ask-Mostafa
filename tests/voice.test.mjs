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
