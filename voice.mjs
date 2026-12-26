// Audio is opt-in. Only reviewed text is submitted to the agent.
export default function mountVoice({parentElement, data, setTriggerValue}) {
  const get = id => parentElement.querySelector("#" + id);
  const mic = get("mic"), listen = get("listen"), draft = get("draft");
  const send = get("submitVoice"), review = get("reviewVoice");
  const status = get("voiceStatus"), box = get("voiceBox");
  const arabic = data.language === "ar";
  const t = (ar, en) => arabic ? ar : en;
  const locale = lang => lang === "ar" ? "ar-EG" : "en-US";
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const unavailable = t("الإملاء غير متاح هنا. اكتب سؤالك.", "Dictation unavailable here. Type your question.");
  const noVoice = t("صوت اللغة دي غير متاح على جهازك.", "No voice is available for this language.");
  const retry = t("مش قادر أسمعك. جرّب تاني أو اكتب سؤالك.", "Could not hear you. Retry or type your question.");
  let recording = null, speaking = null;

  box.dir = arabic ? "rtl" : "ltr";
  box.lang = data.language;
  get("voiceNotice").textContent = t(
    "المتصفح ممكن يرسل الصوت أو نص الرد لخدمة صوت خارجية. استخدم أمثلة خيالية فقط.",
    "Your browser may send audio or reply text to a speech service. Use fictional examples only."
  );
  draft.setAttribute("aria-label", t("راجع النص قبل الإرسال", "Review transcript before sending"));
  send.textContent = t("إرسال السؤال", "Send question");
  mic.disabled = !Recognition || data.preview === true;
  listen.disabled = !synth || !window.SpeechSynthesisUtterance || !data.answer || data.preview === true;
  status.textContent = data.preview ? t("جرّب الصوت في الصفحة المستقلة.", "Try voice on the standalone page.")
    : !Recognition ? unavailable : "";
  review.hidden = true;
  draft.value = "";

  function refresh() {
    mic.textContent = recording ? t("إلغاء الإملاء", "Cancel dictation") : t("🎙 إملاء", "🎙 Dictate");
    listen.textContent = speaking ? t("إيقاف القراءة", "Stop reading") : t("🔊 اسمع الرد", "🔊 Read aloud");
    mic.setAttribute("aria-pressed", String(!!recording));
    listen.setAttribute("aria-pressed", String(!!speaking));
    send.disabled = !!recording || !draft.value.trim();
  }

  function stop() {
    const active = recording, reading = speaking;
    recording = speaking = null;
    if (active) active.abort();
    if (reading) synth.cancel();
    status.textContent = "";
    refresh();
  }

  mic.onclick = () => {
    if (mic.disabled) return;
    const cancel = !!recording;
    stop();
    if (cancel) return;
    try {
      const session = new Recognition();
      recording = session;
      session.lang = locale(data.language);
      session.continuous = false;
      session.interimResults = false;
      session.onresult = event => {
        if (recording !== session) return;
        recording = null;
        const text = event.results[0]?.[0]?.transcript?.trim();
        if (text && text.length <= 350) {
          draft.value = text;
          review.hidden = false;
          status.textContent = t("راجع السؤال ورقم الطلب قبل الإرسال.", "Review the question and order ID before sending.");
          draft.focus();
        } else {
          status.textContent = text ? t("اختصر السؤال لـ٣٥٠ حرف.", "Keep it under 351 characters.") : retry;
        }
        refresh();
      };
      session.onerror = event => {
        if (recording !== session) return;
        recording = null;
        status.textContent = ["not-allowed", "service-not-allowed"].includes(event.error)
          ? t("راجع إذن الميكروفون أو اكتب سؤالك.", "Check microphone permission or type your question.")
          : event.error === "network" ? t("خدمة الصوت غير متاحة دلوقتي.", "Speech service unavailable.") : retry;
        refresh();
      };
      session.onend = () => {
        if (recording === session) session.onerror({error: "no-speech"});
      };
      status.textContent = t("سامعك…", "Listening…");
      refresh();
      session.start();
    } catch {
      recording = null;
      status.textContent = unavailable;
      refresh();
    }
  };

  draft.oninput = refresh;
  draft.onkeydown = event => {
    if (event.key === "Enter" && !event.isComposing) send.click();
  };
  send.onclick = () => {
    const question = draft.value.trim();
    if (recording || !question || question.length > 350) return;
    draft.value = "";
    review.hidden = true;
    stop();
    setTriggerValue("question", question);
  };

  listen.onclick = () => {
    if (listen.disabled) return;
    const cancel = !!speaking;
    stop();
    if (cancel) return;
    try {
      const utterance = new window.SpeechSynthesisUtterance(data.answer);
      const target = locale(data.answerLanguage || data.language);
      const voices = synth.getVoices();
      const voice = voices.find(v => v.lang.toLowerCase() === target.toLowerCase())
        || voices.find(v => v.lang.split(/[-_]/)[0].toLowerCase() === target.slice(0, 2));
      if (!voice && voices.length) {
        status.textContent = noVoice;
        return;
      }
      utterance.lang = voice?.lang || target;
      if (voice) utterance.voice = voice;
      utterance.onend = utterance.onerror = event => {
        if (speaking !== utterance) return;
        speaking = null;
        status.textContent = event.type === "error" ? noVoice : "";
        refresh();
      };
      speaking = utterance;
      refresh();
      synth.speak(utterance);
    } catch {
      speaking = null;
      status.textContent = noVoice;
      refresh();
    }
  };
  refresh();
  return stop;
}
