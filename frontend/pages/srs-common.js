import { IS_EN, t as tr } from "../assets/js/i18n.js";
// 2.1.0: the owner's SRS template: chapters, numbering 1.1 / 1.2 ..., and where each section's text comes from.
// Mirrors backend services/srs_catalog.py (chapter per section code); sections added by the administrator go to chapter 3.

export const CHAPTERS = { 1: [tr("المقدمة"), "Introduction"], 2: [tr("الوصف العام"), "Overall Description"],
  3: [tr("مواصفات المتطلبات"), "Requirements Specification"] };
export const SOURCE = {
  card: [tr("من بطاقة السيناريو"), "role"], fixed: [tr("نص ثابت قابل للتعديل"), ""], user: [tr("يكتبه المستخدم"), "warn"],
};

/** Group the sections by chapter with their number ("1.1"), in the document's order. */
export function numbered(sections) {
  const by = new Map();
  sections.forEach((s) => {
    const ch = s.chapter || 3;
    if (!by.has(ch)) by.set(ch, []);
    by.get(ch).push(s);
  });
  return [...by.keys()].sort((a, b) => a - b).map((ch) => ({
    chapter: ch, title: CHAPTERS[ch] ? CHAPTERS[ch][0] : "", title_en: CHAPTERS[ch] ? CHAPTERS[ch][1] : "",
    sections: by.get(ch).map((s, i) => ({ ...s, no: `${ch}.${i + 1}` })),
  }));
}

/** Section title shown in the interface: Arabic name, with the English template heading beside it. */
export function sectionLabel(s) {
  const ar = tr(s.title);
  return IS_EN ? (s.title_en || ar) : `${ar}${s.title_en ? ` · ${s.title_en}` : ""}`;
}
