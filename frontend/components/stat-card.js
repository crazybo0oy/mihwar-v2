import { esc, fmtNumber } from "../assets/js/ui.js";

// value === null/undefined renders "غير متوفر" rather than zero (no fabricated values).
export function statCard({ label, value, icon, alert = false, hint = "" }) {
  return `<div class="mh-stat ${alert ? "is-alert" : ""}">
    <div class="mh-stat-icon"><i data-lucide="${esc(icon)}"></i></div>
    <div><div class="mh-stat-value">${typeof value === "string" ? esc(value) : fmtNumber(value)}</div>
    <div class="mh-stat-label">${esc(label)}</div>${hint ? `<div class="small text-muted">${esc(hint)}</div>` : ""}</div>
  </div>`;
}
