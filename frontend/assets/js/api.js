import { t as tr } from "./i18n.js";
// MIHWAR API client: same-origin fetch with CSRF header and uniform error handling.

function readCookie(name) {
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details || [];
  }
}

const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);
let csrfToken = null;
export function setCsrfToken(t) { csrfToken = t; }

export async function api(path, { method = "GET", body, query } = {}) {
  let url = "/api" + path;
  if (query) {
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => {
      if (Array.isArray(v)) v.forEach((x) => qs.append(k, x));
      else if (v !== undefined && v !== null && v !== "") qs.append(k, v);
    });
    const s = qs.toString();
    if (s) url += "?" + s;
  }
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (UNSAFE.has(method)) headers["X-CSRF-Token"] = csrfToken || readCookie("mihwar_csrf") || "";
  let res;
  try {
    res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined, credentials: "same-origin" });
  } catch (e) {
    throw new ApiError(0, "network", tr("تعذر الاتصال بالخادم. تحقق من تشغيل النظام."));
  }
  let data = null;
  const text = await res.text();
  if (text) {
    try { data = JSON.parse(text); } catch { data = null; }
  }
  if (!res.ok) {
    const err = (data && data.error) || {};
    const e = new ApiError(res.status, err.code || "http_error", (err.message && tr(err.message)) || tr("حدث خطأ غير متوقع."), err.details);
    if (res.status === 401 && !path.startsWith("/auth/login")) {
      const reason = err.code === "session_expired" ? "expired" : "auth";
      window.location.replace("login.html?reason=" + reason + "&next=" + encodeURIComponent(location.hash || ""));
    }
    throw e;
  }
  return data;
}

export function validationMessage(err) {
  if (err.details && err.details.length) {
    return err.message + " " + err.details.map((d) => String(d.message || "").replace(/^Value error, /, "")).join(tr("، "));
  }
  return err.message;
}

// Multipart upload (attachments). Same error handling as api().
export async function upload(path, formData) {
  let res;
  try {
    res = await fetch("/api" + path, {
      method: "POST", body: formData, credentials: "same-origin",
      headers: { Accept: "application/json", "X-CSRF-Token": csrfToken || readCookie("mihwar_csrf") || "" },
    });
  } catch {
    throw new ApiError(0, "network", tr("تعذر الاتصال بالخادم. تحقق من تشغيل النظام."));
  }
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) {
    const err = (data && data.error) || {};
    if (res.status === 413 && !err.message) throw new ApiError(413, "file_too_large", tr("حجم الملف يتجاوز الحد المسموح."));
    if (res.status === 401) window.location.replace("login.html?reason=auth");
    throw new ApiError(res.status, err.code || "http_error", (err.message && tr(err.message)) || tr("حدث خطأ غير متوقع."), err.details);
  }
  return data;
}

// Download a generated file (report export, template, full export) as a blob so errors show as messages.
export async function download(path, query, post) {
  let url = "/api" + path;
  if (query && !post) {
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") qs.append(k, v); });
    if (qs.toString()) url += "?" + qs.toString();
  }
  let res;
  try {
    res = await fetch(url, post
      ? { method: "POST", credentials: "same-origin", body: JSON.stringify(post),
        headers: { Accept: "*/*", "Content-Type": "application/json", "X-CSRF-Token": csrfToken || readCookie("mihwar_csrf") || "" } }
      : { credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network", tr("تعذر الاتصال بالخادم. تحقق من تشغيل النظام."));
  }
  if (!res.ok) {
    let data = null;
    try { data = await res.json(); } catch { data = null; }
    const err = (data && data.error) || {};
    throw new ApiError(res.status, err.code || "http_error", (err.message && tr(err.message)) || tr("تعذر تنزيل الملف."));
  }
  const disp = res.headers.get("Content-Disposition") || "";
  const m = disp.match(/filename\*=UTF-8''([^;]+)/);
  const name = m ? decodeURIComponent(m[1]) : "mihwar-download";
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  return name;
}
