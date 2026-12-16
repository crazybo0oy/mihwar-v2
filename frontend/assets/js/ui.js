import { LOCALE, t as tr } from "./i18n.js";
// Shared UI helpers: escaping, icons, toasts, modals, dates, pagination, dirty-form guard.

export const TZ = "Asia/Dubai";

export function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function icons(root) {
  if (window.lucide) window.lucide.createIcons({ attrs: { "aria-hidden": "true" }, root: root || document });
}

const dtFmt = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
const dFmt = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" });

export function fmtDateTime(iso) { return iso ? dtFmt.format(new Date(iso)) : "—"; }
export function fmtDate(iso) { return iso ? dFmt.format(new Date(iso)) : "—"; }
export function fmtNumber(n) { return n === null || n === undefined ? tr("غير متوفر") : new Intl.NumberFormat(LOCALE).format(n); }

export function toast(message, kind = "success") {
  const wrap = document.getElementById("mh-toasts");
  const el = document.createElement("div");
  el.className = "mh-toast " + kind;
  el.setAttribute("role", kind === "error" ? "alert" : "status");
  const icon = kind === "error" ? "circle-alert" : kind === "info" ? "info" : "circle-check";
  el.innerHTML = `<i data-lucide="${icon}"></i><div>${esc(message)}</div>`;
  wrap.appendChild(el);
  icons(el);
  setTimeout(() => el.remove(), kind === "error" ? 7000 : 4000);
}

let modalInstance = null;
let modalDirtyGuard = null;

export function openModal({ title, body, footer = "", size = "", onShown } = {}) {
  const dialog = document.getElementById("mh-modal-dialog");
  dialog.className = "modal-dialog modal-dialog-centered modal-dialog-scrollable" + (size ? " modal-" + size : "");
  const content = document.getElementById("mh-modal-content");
  content.innerHTML = `
    <div class="modal-header"><h5 class="modal-title" id="mh-modal-title">${esc(title)}</h5>
      <button type="button" class="btn-close ms-0 me-auto" data-bs-dismiss="modal" aria-label="${tr("إغلاق")}"></button></div>
    <div class="modal-body">${body}</div>
    ${footer ? `<div class="modal-footer">${footer}</div>` : ""}`;
  icons(content);
  const el = document.getElementById("mh-modal");
  modalInstance = window.bootstrap.Modal.getOrCreateInstance(el, { backdrop: "static" });
  modalDirtyGuard = null;
  if (onShown) el.addEventListener("shown.bs.modal", () => onShown(content), { once: true });
  modalInstance.show();
  return content;
}

export function closeModal() {
  modalDirtyGuard = null;
  if (modalInstance) modalInstance.hide();
}

// Warn before closing a modal that holds unsaved edits.
document.addEventListener("DOMContentLoaded", () => {
  const el = document.getElementById("mh-modal");
  if (!el) return;
  el.addEventListener("hide.bs.modal", (ev) => {
    if (modalDirtyGuard && modalDirtyGuard() && !window.confirm(tr("لديك تعديلات غير محفوظة. هل تريد الإغلاق دون حفظ؟"))) {
      ev.preventDefault();
    }
  });
});

export function guardModalForm(form) {
  let dirty = false;
  form.addEventListener("input", () => { dirty = true; });
  modalDirtyGuard = () => dirty;
  return { reset: () => { dirty = false; } };
}

export function confirmDialog({ title, message, confirmText = tr("تأكيد"), danger = false }) {
  return new Promise((resolve) => {
    let decided = false;
    const content = openModal({
      title,
      body: `<p class="mb-0">${esc(message)}</p>`,
      footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
               <button type="button" class="btn ${danger ? "btn-danger-mh" : "btn-primary"}" id="mh-confirm-ok">${esc(confirmText)}</button>`,
    });
    content.querySelector("#mh-confirm-ok").addEventListener("click", () => { decided = true; closeModal(); resolve(true); });
    document.getElementById("mh-modal").addEventListener("hidden.bs.modal", () => { if (!decided) resolve(false); }, { once: true });
  });
}

export function pager({ total, page, pageSize, onPage }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  const div = document.createElement("div");
  div.className = "mh-pager";
  div.innerHTML = `<span>${tr("عرض")} ${fmtNumber(from)}–${fmtNumber(to)} ${tr("من")} ${fmtNumber(total)}</span>
    <div class="btn-group btn-group-sm" role="group" aria-label="${tr("التنقل بين الصفحات")}">
      <button type="button" class="btn btn-outline-primary" data-p="prev" ${page <= 1 ? "disabled" : ""}>${tr("السابق")}</button>
      <span class="btn btn-outline-primary disabled">${tr("صفحة")} ${fmtNumber(page)} ${tr("من")} ${fmtNumber(pages)}</span>
      <button type="button" class="btn btn-outline-primary" data-p="next" ${page >= pages ? "disabled" : ""}>${tr("التالي")}</button>
    </div>`;
  div.querySelector('[data-p="prev"]').addEventListener("click", () => onPage(page - 1));
  div.querySelector('[data-p="next"]').addEventListener("click", () => onPage(page + 1));
  return div;
}

export function emptyState(message, icon = "inbox") {
  return `<div class="mh-empty"><i data-lucide="${icon}"></i><div>${esc(message)}</div></div>`;
}

export function debounce(fn, ms = 350) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export function formData(form) {
  const out = {};
  new FormData(form).forEach((v, k) => { out[k] = typeof v === "string" ? v.trim() : v; });
  return out;
}

export function setBusy(btn, busy, text) {
  if (!btn) return;
  if (busy) { btn.dataset.label = btn.innerHTML; btn.disabled = true; btn.textContent = text || tr("جار الحفظ..."); }
  else { btn.disabled = false; if (btn.dataset.label) btn.innerHTML = btn.dataset.label; }
}
