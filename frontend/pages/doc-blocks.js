// 2.1.0: content blocks shared by the stage print, the complete scenario file and its Word export
// (backend/app/services/dossier_export.py writes the same blocks to Word). Every value is escaped here.
import { esc } from "../assets/js/ui.js";

const dash = (v) => (v === null || v === undefined || v === "" ? "—" : String(v));
const str = (v) => (v === null || v === undefined ? "" : String(v));

export const B = {
  sec: (text) => ({ t: "sec", text: str(text) }),
  kv: (pairs) => ({ t: "kv", rows: pairs.map(([k, v]) => [str(k), str(v)]) }),
  box: (text) => ({ t: "box", text: str(text).trim() }),
  grid: (heads, list, empty) => ({ t: "grid", heads: heads.map(str), rows: list.map((r) => r.map(str)), text: str(empty) }),
  dec: (items) => ({ t: "dec", heads: items.map(([l]) => str(l)), on: items.map(([, on]) => !!on) }),
  sigs: (names) => ({ t: "sigs", heads: names.map(str) }),
  note: (text) => ({ t: "note", text: str(text) }),
  // rows: [label, start ISO date, end ISO date, state] – state: done | late | active | planned
  gantt: (rows) => ({ t: "gantt", rows: rows.map((r) => r.map(str)) }),
};

const DAY = 86400000;
const toDay = (iso) => { const d = iso ? Date.parse(`${iso.slice(0, 10)}T00:00:00Z`) : NaN; return Number.isNaN(d) ? null : d; };
const MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"];

/** Month columns covering every dated row (at most 24). Shared rule with the Word export. */
export function ganttMonths(rows) {
  const days = rows.flatMap((r) => [toDay(r[1]), toDay(r[2])]).filter((x) => x !== null);
  if (!days.length) return [];
  const a = new Date(Math.min(...days)); const b = new Date(Math.max(...days));
  const out = [];
  for (let y = a.getUTCFullYear(), m = a.getUTCMonth(); (y < b.getUTCFullYear() || (y === b.getUTCFullYear() && m <= b.getUTCMonth())) && out.length < 24; m === 11 ? (y += 1, m = 0) : (m += 1)) {
    out.push({ y, m, start: Date.UTC(y, m, 1), end: Date.UTC(y, m + 1, 1) - DAY, label: `${MONTHS[m]} ${String(y).slice(2)}` });
  }
  return out;
}

function renderGantt(b) {
  const months = ganttMonths(b.rows);
  if (!months.length) return "";
  const lo = months[0].start; const hi = months[months.length - 1].end + DAY;
  const pct = (d) => Math.max(0, Math.min(100, ((d - lo) / (hi - lo)) * 100));
  return `<div class="mh-gantt"><div class="mh-gantt-row head"><div></div><div class="mh-gantt-track">${months.map((m) => `<span data-w="${(100 / months.length).toFixed(3)}">${esc(m.label)}</span>`).join("")}</div></div>
    ${b.rows.map(([label, s, e, state]) => {
      const a = toDay(s) ?? toDay(e); const z = toDay(e) ?? toDay(s);
      const bar = a === null ? "" : `<i class="mh-gantt-bar ${esc(state)}" data-x="${pct(a).toFixed(2)}" data-w="${Math.max(1.5, pct(z + DAY) - pct(a)).toFixed(2)}"></i>`;
      return `<div class="mh-gantt-row"><div dir="auto">${esc(label)}</div><div class="mh-gantt-track">${bar}</div></div>`;
    }).join("")}</div>`;
}

export function renderBlock(b) {
  switch (b.t) {
    case "sec": return `<h3 class="mh-doc-sec">${esc(b.text)}</h3>`;
    case "kv": return `<table class="mh-doc-table"><tbody>${b.rows.map(([k, v]) => `<tr><th>${esc(k)}</th><td dir="auto">${esc(dash(v))}</td></tr>`).join("")}</tbody></table>`;
    case "box": return `<div class="mh-doc-box" dir="auto">${esc(dash(b.text))}</div>`;
    case "grid": return b.rows.length
      ? `<table class="mh-doc-table grid"><thead><tr>${b.heads.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${b.rows.map((r) => `<tr>${r.map((c) => `<td dir="auto">${esc(dash(c))}</td>`).join("")}</tr>`).join("")}</tbody></table>`
      : (b.text ? `<p class="text-muted small">${esc(b.text)}</p>` : "");
    case "dec": return `<div class="mh-doc-dec">${b.heads.map((l, i) => `<div class="${b.on[i] ? "on" : ""}">${esc(l)}</div>`).join("")}</div>`;
    case "gantt": return renderGantt(b);
    case "note": return `<p class="text-muted">${esc(b.text)}</p>`;
    default: return "";
  }
}

export function renderBlocks(blocks, { sigTitle = "", dateLabel = "" } = {}) {
  return blocks.map((b) => (b.t === "sigs"
    ? `<h3 class="mh-doc-sec">${esc(sigTitle)}</h3><div class="mh-doc-sigs">${b.heads.map((n) => `<div><span></span>${esc(n)}<br><small>${esc(dateLabel)} ___ / ___ / ______</small></div>`).join("")}</div>`
    : renderBlock(b))).join("");
}

/** CSP forbids style attributes: position the Gantt bars after the HTML is in the page. */
export function applyGantt(root) {
  root.querySelectorAll(".mh-gantt [data-w]").forEach((n) => {
    n.style.width = `${n.dataset.w}%`;
    if (n.dataset.x !== undefined) n.style.insetInlineStart = `${n.dataset.x}%`;
  });
}
