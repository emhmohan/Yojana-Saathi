// Speech in and out using the browser's built-in engines. Support varies by browser.
const LOCALES = { English: "en-IN", Tamil: "ta-IN", Hindi: "hi-IN" };
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export const canListen = !!Recognition;
export const canSpeak = "speechSynthesis" in window;

export function listen(language, onText, onEnd) {
  const r = new Recognition();
  r.lang = LOCALES[language] || "en-IN";
  r.interimResults = false;
  r.onresult = (e) => onText(e.results[0][0].transcript);
  r.onerror = (e) => onEnd(e.error === "not-allowed" ? "Allow the microphone to speak your question." : "I could not hear that. Try again.");
  r.onend = () => onEnd("");
  r.start();
  return r;
}

/** Reads the text aloud; calling it again while speaking stops it. */
export function speak(text, language) {
  if (speechSynthesis.speaking) return speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = LOCALES[language] || "en-IN";
  const voice = speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-") === u.lang);
  if (voice) u.voice = voice;
  speechSynthesis.speak(u);
}
