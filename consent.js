// Cookie consent for docs.actual.ai, shared with actual.ai through the actual_cookie_consent cookie on .actual.ai.
// Mintlify starts PostHog and its own analytics only when localStorage holds actual_cookie_consent=accepted
// (integrations.cookies in docs.json) and reads that flag once per page load, so the page reloads when the flag changes.
(() => {
  const NAME = "actual_cookie_consent";
  const ACCEPTED = "accepted";
  const DECLINED = "declined";
  const MAX_AGE_SECONDS = 60 * 60 * 24 * 180;
  const PRIVACY_URL = "https://actual.ai/privacy";
  const host = location.hostname;
  // A browser refuses Domain=.actual.ai on a local or Mintlify preview, so the cookie stays on the host there.
  const domain = host === "actual.ai" || host.endsWith(".actual.ai") ? "; domain=.actual.ai" : "";

  let banner = null;
  let opener = null;

  function readDecision() {
    try {
      for (const part of document.cookie.split(";")) {
        const [name, ...rest] = part.split("=");
        if (name.trim() !== NAME) continue;
        const value = rest.join("=").trim();
        return value === ACCEPTED || value === DECLINED ? value : "pending";
      }
    } catch {
      // Cookies blocked: the visitor is asked on every page.
    }
    return "pending";
  }

  function writeDecision(decision) {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    try {
      document.cookie = `${NAME}=${decision}; max-age=${MAX_AGE_SECONDS}; path=/${domain}; SameSite=Lax${secure}`;
    } catch {
      // Cookies blocked: nothing is stored, and analytics stay off.
    }
  }

  // Copies the cookie's answer into Mintlify's flag and returns true when the page reloads to apply it.
  // The reload waits for the flag to read back, so blocked storage leaves analytics off instead of looping.
  function syncFlag() {
    const wanted = readDecision() === ACCEPTED;
    try {
      if ((localStorage.getItem(NAME) === ACCEPTED) === wanted) return false;
      if (wanted) localStorage.setItem(NAME, ACCEPTED);
      else localStorage.removeItem(NAME);
      if ((localStorage.getItem(NAME) === ACCEPTED) !== wanted) return false;
    } catch {
      return false;
    }
    location.reload();
    return true;
  }

  function buildBanner() {
    const section = document.createElement("section");
    section.className = "actual-consent";
    section.setAttribute("role", "dialog");
    section.setAttribute("aria-labelledby", "actual-consent-title");
    section.setAttribute("aria-describedby", "actual-consent-body");
    section.tabIndex = -1;
    section.innerHTML = `
      <h2 id="actual-consent-title" class="actual-consent-title">Cookies on docs.actual.ai</h2>
      <p id="actual-consent-body" class="actual-consent-body">We use analytics cookies to understand how our sites are used and to improve them. None are set until you accept, and one choice covers actual.ai and docs.actual.ai. You can change it any time from the footer. See our <a href="${PRIVACY_URL}">Privacy Policy</a>.</p>
      <div class="actual-consent-actions">
        <button type="button" class="actual-consent-button actual-consent-decline" data-decision="${DECLINED}">Decline</button>
        <button type="button" class="actual-consent-button actual-consent-accept" data-decision="${ACCEPTED}">Accept</button>
      </div>`;
    for (const button of section.querySelectorAll("button[data-decision]")) {
      button.addEventListener("click", () => decide(button.dataset.decision));
    }
    document.body.append(section);
    return section;
  }

  // Shown on a first visit, and again from the footer's "Cookie preferences", which moves focus into it.
  function openBanner(from) {
    banner = banner || buildBanner();
    banner.hidden = false;
    opener = from || null;
    if (from) banner.focus();
  }

  function decide(decision) {
    writeDecision(decision);
    banner.hidden = true;
    if (syncFlag()) return;
    if (opener && opener.isConnected) opener.focus();
    opener = null;
  }

  // Puts "Privacy" and "Cookie preferences" beside the footer's GitHub icon. Mintlify can render a new footer
  // on navigation, so this runs again after each one and skips a footer that already has them.
  function addFooterLinks() {
    const footer = document.getElementById("footer");
    if (!footer || footer.querySelector("[data-actual-consent]")) return;
    const github = footer.querySelector('a[href^="https://github.com/"]');
    const row = github ? github.parentElement : footer;

    const privacy = document.createElement("a");
    privacy.href = PRIVACY_URL;
    privacy.textContent = "Privacy";

    const preferences = document.createElement("button");
    preferences.type = "button";
    preferences.textContent = "Cookie preferences";
    preferences.addEventListener("click", () => openBanner(preferences));

    for (const link of [privacy, preferences]) {
      link.className = "actual-consent-footer-link";
      link.dataset.actualConsent = "";
    }
    row.append(privacy, preferences);
  }

  // A choice made on actual.ai in another tab, or a page restored from the back-forward cache, is picked up here.
  function refresh() {
    addFooterLinks();
    if (syncFlag()) return;
    if (banner && !banner.hidden && !opener && readDecision() !== "pending") banner.hidden = true;
  }

  function start() {
    addFooterLinks();
    if (syncFlag()) return;
    if (readDecision() === "pending") openBanner();
    window.addEventListener("mintlify:navigate", refresh);
    window.addEventListener("pageshow", (event) => {
      if (event.persisted) refresh();
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
