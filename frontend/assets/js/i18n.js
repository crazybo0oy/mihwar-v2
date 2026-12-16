// MIHWAR interface language: Arabic (RTL, default) or English (LTR).
// Source strings stay in Arabic in the code and pass through t(); the English text comes from
// i18n-en.js. A string without a translation is shown in Arabic (never blank). Data entered by
// users is never translated. Changing language reloads the page so every module starts in it.
import EN from "./i18n-en.js";

const KEY = "mihwar.lang";
export const LANG = (() => { try { return localStorage.getItem(KEY) === "en" ? "en" : "ar"; } catch { return "ar"; } })();
export const IS_EN = LANG === "en";
export const LOCALE = IS_EN ? "en-GB" : "ar-AE-u-nu-latn";

// Texts the server builds with numbers inside them (dashboard hints and the like).
const PATTERNS = [
  [/^(\d+) معتمد من (\d+)$/, "$1 approved of $2"],
  [/^([\d.]+)٪ من الإجمالي$/, "$1% of the total"],
  [/^لم تحدد لـ (\d+)$/, "Not set for $1"],
];

function lookup(s) {
  const v = EN[s];
  if (v !== undefined) return v;
  for (const [re, en] of PATTERNS) if (re.test(s)) return s.replace(re, en);
  return undefined;
}

export function t(s) {
  if (!IS_EN || typeof s !== "string") return s;
  const v = lookup(s);
  if (v !== undefined) return v;
  const trimmed = s.trim();
  const w = lookup(trimmed);
  return w !== undefined ? s.replace(trimmed, w) : s;
}

/** Name of a reference item / role / record in the current language (English name when recorded). */
export function nameOf(o, ar = "name_ar", en = "name_en") {
  if (!o) return "";
  return (IS_EN && o[en]) || o[ar] || o[en] || "";
}

export function storedLang() { return LANG; }

export function setLang(lang) {
  try { localStorage.setItem(KEY, lang === "en" ? "en" : "ar"); } catch { /* private mode */ }
}

const ARABIC = /[\u0600-\u06FF]/;
const SKIP = new Set(["TEXTAREA", "SCRIPT", "STYLE", "INPUT"]);
const ATTRS = ["title", "aria-label", "placeholder", "alt"];

// Translates interface texts that reach the page without passing through t(), mainly fixed
// labels sent by the server (KPI formulas, report groups, section names). Only a text that matches
// a dictionary entry exactly is replaced, so names and notes typed by users stay as written.
// Text inside form fields is never touched.
function translateNode(n) {
  const s = n.nodeValue.trim();
  if (!s || !ARABIC.test(s)) return;
  const p = n.parentElement;
  if (!p || SKIP.has(p.tagName) || p.closest("[contenteditable],[data-no-i18n]")) return;
  const v = lookup(s);
  if (v !== undefined) n.nodeValue = n.nodeValue.replace(s, v);
}

function translateAttrs(el) {
  ATTRS.forEach((a) => {
    const v = el.getAttribute(a);
    if (v && ARABIC.test(v)) { const w = lookup(v.trim()); if (w !== undefined) el.setAttribute(a, w); }
  });
}

function translateStatic(root) {
  if (root.nodeType === Node.TEXT_NODE) { translateNode(root); return; }
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(translateNode);
  translateAttrs(root);
  root.querySelectorAll("[title],[aria-label],[placeholder],[alt]").forEach(translateAttrs);
}

// Applied as soon as this module runs (module scripts run after the static page is parsed).
document.documentElement.lang = LANG;
document.documentElement.dir = IS_EN ? "ltr" : "rtl";
if (IS_EN) {
  const css = document.querySelector('link[href*="bootstrap.rtl.min.css"]');
  if (css) css.setAttribute("href", css.getAttribute("href").replace("bootstrap.rtl.min.css", "bootstrap.min.css"));
  translateStatic(document.body);
  if (EN[document.title]) document.title = EN[document.title];
  new MutationObserver((list) => list.forEach((m) => {
    if (m.type === "childList") m.addedNodes.forEach(translateStatic);
    else if (m.type === "characterData") translateNode(m.target);
    else if (m.type === "attributes") translateAttrs(m.target);
  })).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
}

/** Display name of a server record: English name when recorded, otherwise the translated Arabic name. */
export function tn(o) {
  if (!o) return "";
  if (!IS_EN) return o.name_ar ?? "";
  return o.name_en || t(o.name_ar ?? "");
}
