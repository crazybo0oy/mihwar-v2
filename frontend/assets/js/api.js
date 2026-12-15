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
      if (v !== undefined && v !== null && v !== "") qs.append(k, v);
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
    throw new ApiError(0, "network", "تعذر الاتصال بالخادم. تحقق من تشغيل النظام.");
  }
  let data = null;
  const text = await res.text();
  if (text) {
    try { data = JSON.parse(text); } catch { data = null; }
  }
  if (!res.ok) {
    const err = (data && data.error) || {};
    const e = new ApiError(res.status, err.code || "http_error", err.message || "حدث خطأ غير متوقع.", err.details);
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
    return err.message + " " + err.details.map((d) => d.message).join("، ");
  }
  return err.message;
}
