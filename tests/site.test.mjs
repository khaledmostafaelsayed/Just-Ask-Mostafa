import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";

const read = path => readFileSync(new URL("../" + path, import.meta.url), "utf8");
const page = read("Website/index.html");
const js = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const settings = JSON.parse(page.match(/id="settings" type="application\/json">(.+?)<\/script>/s)[1]);
test("standalone site embeds the tested controls and a matching logo", () => {
  for (const asset of ["voice.mjs","voice.html","voice.css"]) {
    assert.ok(page.includes(read(asset).replace("export default function mountVoice","function mountVoice")));
  }
  const logo=readFileSync(new URL("../assets/mustafa.png",import.meta.url)).toString("base64");
  assert.ok(page.includes(logo));
  assert.ok(page.includes("اسأل مصطفى") && page.includes("Just Ask Mustafa"));
  assert.doesNotMatch(page,/https?:\/\/(?!www\.w3\.org)|fetch\(|XMLHttpRequest|sendBeacon|<script src/);
  new vm.Script(js);
});
test("bilingual site handles unknown, specific and ambiguous questions", () => {
  const code=js.slice(js.indexOf("function clean("),js.indexOf("function day("));
  const match = vm.runInNewContext(code+"; match");
  for (const [q,i] of [["مدة الشحن",0],["How can I pay?",1],["تتبع طلبي",-3],["when will my refund arrive?",3],
    ["payroll",-1],["shipping or payment",-2],["track order ORD1001",-3]]) {
    assert.equal(match(q,settings.faq),i,q);
  }
});
