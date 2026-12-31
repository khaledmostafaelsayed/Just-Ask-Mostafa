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
  const unavailable = t("الميكروفون مش متاح هنا. اكتب سؤالك.", "Microphone unavailable here. Type your question.");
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

  let active = false, silenceTimer, resumeTimer, restartCount = 0;
  const reviewText = t("راجع السؤال قبل الإرسال.", "Review your question before sending.");
  const listening = t("سامعك…", "Listening…");

  function refresh() {
    mic.title = active ? t("إيقاف الميكروفون", "Stop microphone") : t("تشغيل الميكروفون", "Start microphone");
    mic.setAttribute("aria-label", mic.title);
    mic.setAttribute("aria-pressed", String(active));
    listen.title = speaking ? t("إيقاف القراءة", "Stop reading") : t("اسمع الرد", "Read aloud");
    listen.setAttribute("aria-label", listen.title);
    listen.setAttribute("aria-pressed", String(!!speaking));
    draft.readOnly = active;
    send.disabled = !draft.value.trim() || draft.value.length > 350;
  }

  function stop(message = "") {
    active = false;
    window.clearTimeout?.(silenceTimer);
    window.clearTimeout?.(resumeTimer);
    const session = recording, reading = speaking;
    recording = speaking = null;
    if (session) session.abort();
    if (reading) synth.cancel();
    status.textContent = message;
    refresh();
  }

  function finish() {
    stop(draft.value.trim() ? reviewText : retry);
    if (draft.value) draft.focus();
  }

  function resetSilence() {
    window.clearTimeout?.(silenceTimer);
    silenceTimer = window.setTimeout?.(finish, 15000);
  }

  function capture() {
    if (!active) return;
    const previous = draft.value.trim();
    try {
      const session = new Recognition();
      recording = session;
      session.lang = locale(data.language);
      session.continuous = true;
      session.interimResults = true;
      session.onresult = event => {
        if (recording !== session) return;
        // Each event replaces the current session's interim results.
        const words = Array.from(event.results, item => item[0]?.transcript?.trim());
        const text = [previous, ...words].filter(Boolean).join(" ");
        if (!text) return;
        if (text.length > 350) {
          draft.value = text;
          review.hidden = false;
          stop(t("السؤال أطول من ٣٥٠ حرف. اختصره وحاول تاني.", "Over 350 characters. Shorten the question and retry."));
          return;
        }
        restartCount = 0;
        draft.value = text;
        review.hidden = false;
        status.textContent = listening;
        resetSilence();
        refresh();
      };
      session.onspeechstart = () => {
        if (recording === session) resetSilence();
      };
      session.onerror = event => {
        if (recording !== session || event.error === "no-speech") return;
        const denied = ["not-allowed", "service-not-allowed"].includes(event.error);
        stop(denied ? t("راجع إذن الميكروفون أو اكتب سؤالك.", "Check microphone permission or type your question.")
          : event.error === "network" ? t("خدمة الصوت مش متاحة دلوقتي.", "Speech service unavailable.") : retry);
      };
      session.onend = () => {
        if (recording !== session) return;
        recording = null;
        // Some browsers end a session at a pause even in continuous mode.
        // Keep the original silence deadline and limit empty restarts.
        if (++restartCount > 3 || !window.setTimeout) return finish();
        resumeTimer = window.setTimeout(capture, 300);
      };
      session.start();
    } catch {
      recording = null;
      stop(unavailable);
    }
  }

  mic.onclick = () => {
    if (mic.disabled) return;
    if (active) return finish();
    if (draft.value.length > 350) return draft.focus();
    stop();
    restartCount = 0;
    active = true;
    status.textContent = listening;
    resetSilence();
    refresh();
    capture();
  };

  draft.oninput = () => {
    status.textContent = draft.value.length > 350
      ? t("اختصر السؤال لـ٣٥٠ حرف.", "Shorten the question to 350 characters.") : "";
    refresh();
  };
  draft.onkeydown = event => {
    if (event.key === "Enter" && !event.isComposing) send.click();
  };
  send.onclick = () => {
    const question = draft.value.trim();
    if (!question || question.length > 350) return;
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
  return () => stop();
}
