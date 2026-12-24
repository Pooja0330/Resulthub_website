/* GoResultHub: optional translation of notice titles into English.
 * Nothing loads from Google until the visitor presses the footer button, so the
 * Google bar no longer opens on every visit. Official links are never changed.
 */
(() => {
  "use strict";
  document.documentElement.lang = "en";
  const expire = "=; path=/; max-age=0; SameSite=Lax";
  // Clear the cookie that older versions of this file set for every visitor.
  try {
    document.cookie = "googtrans" + expire;
    document.cookie = "googtrans=; domain=" + location.hostname + "; path=/; max-age=0; SameSite=Lax";
  } catch (_) {}

  const button = document.createElement("button");
  button.type = "button";
  button.className = "grh-translate";
  button.textContent = "Translate to English";
  (document.querySelector("footer .footlinks") || document.body).appendChild(button);

  button.addEventListener("click", () => {
    button.disabled = true;
    button.textContent = "Translating\u2026";
    try { document.cookie = "googtrans=/auto/en; path=/; SameSite=Lax"; } catch (_) {}
    const holder = document.createElement("div");
    holder.id = "google_translate_element";
    holder.hidden = true;
    document.body.appendChild(holder);
    window.googleTranslateElementInit = () => {
      new google.translate.TranslateElement({ pageLanguage: "auto", includedLanguages: "en" }, "google_translate_element");
      button.textContent = "Translation on";
    };
    const script = document.createElement("script");
    script.src = "https://translate.google.com/translate_a/element.js?cb=googleTranslateElementInit";
    script.async = true;
    script.onerror = () => { button.textContent = "Translation unavailable"; button.disabled = false; };
    document.head.appendChild(script);
  });
})();
