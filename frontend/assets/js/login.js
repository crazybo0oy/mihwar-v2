import { IS_EN, LANG, setLang, t } from "./i18n.js";
import { api } from "./api.js";
import { loadTheme } from "./theme.js";

loadTheme();

const form = document.getElementById("login-form");
const alertBox = document.getElementById("login-alert");
const btn = document.getElementById("login-btn");
const params = new URLSearchParams(location.search);

function showAlert(msg, kind = "danger") {
  alertBox.className = "alert alert-" + kind;
  alertBox.textContent = msg;
}

if (params.get("reason") === "expired") showAlert(t("انتهت جلستك بسبب عدم النشاط. يرجى تسجيل الدخول مرة أخرى."), "warning");
if (params.get("reason") === "logout") showAlert(t("تم تسجيل الخروج بنجاح."), "success");

const CHOSEN = "mihwar.lang.chosen";
const langBtn = document.getElementById("login-lang");
langBtn.textContent = IS_EN ? "عربي" : "English";
langBtn.setAttribute("lang", IS_EN ? "ar" : "en");
langBtn.addEventListener("click", () => {
  setLang(IS_EN ? "ar" : "en");
  try { sessionStorage.setItem(CHOSEN, "1"); } catch { /* ignore */ }
  location.reload();
});

api("/public-settings").then((s) => {
  document.querySelectorAll("[data-setting]").forEach((el) => {
    let key = el.dataset.setting;
    if (IS_EN && key === "system_name_ar" && s.system_name_en) key = "system_name_en";
    const v = s[key];
    if (v) el.textContent = t(v);
  });
  const name = (IS_EN && s.system_name_en) || s.system_name_ar;
  if (name) document.title = t("تسجيل الدخول – ") + name;
}).catch(() => {});

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const username = form.username.value.trim();
  const password = form.password.value;
  if (!username || !password) {
    showAlert(t("يرجى إدخال اسم المستخدم وكلمة المرور."));
    return;
  }
  btn.disabled = true;
  btn.textContent = t("جار التحقق...");
  try {
    const me = await api("/auth/login", { method: "POST", body: { username, password } });
    let chosen = false;
    try { chosen = sessionStorage.getItem(CHOSEN) === "1"; sessionStorage.removeItem(CHOSEN); } catch { /* ignore */ }
    if (chosen && me.preferred_language !== LANG) {
      await api("/auth/language", { method: "PUT", body: { language: LANG } }).catch(() => {});
    }
    const next = params.get("next");
    window.location.replace("index.html" + (next && next.startsWith("#/") ? next : ""));
  } catch (e) {
    showAlert(e.message);
    form.password.value = "";
    form.password.focus();
  } finally {
    btn.disabled = false;
    btn.textContent = t("دخول");
  }
});

// 2.1.0 «نسيت كلمة المرور»: username + recovery code (set by the administrator in Settings) + new password.
const rform = document.getElementById("recover-form");
const rbtn = document.getElementById("recover-btn");
function showRecover(on) {
  form.classList.toggle("d-none", on);
  rform.classList.toggle("d-none", !on);
  document.getElementById("login-head").classList.toggle("d-none", on);
  alertBox.className = "alert d-none";
  if (on) { rform.username.value = form.username.value.trim(); (rform.username.value ? rform.code : rform.username).focus(); }
  else form.username.focus();
}
document.getElementById("forgot-link").addEventListener("click", () => showRecover(true));
document.getElementById("back-login").addEventListener("click", () => showRecover(false));
rform.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const username = rform.username.value.trim();
  const code = rform.code.value.trim();
  const newPw = rform.new_password.value;
  if (!username || !code || !newPw) { showAlert(t("يرجى تعبئة جميع الحقول.")); return; }
  if (newPw !== rform.confirm.value) { showAlert(t("كلمتا المرور غير متطابقتين.")); return; }
  rbtn.disabled = true;
  try {
    const r = await api("/auth/recover", { method: "POST", body: { username, code, new_password: newPw } });
    rform.reset();
    showRecover(false);
    form.username.value = username;
    form.password.focus();
    showAlert(r.message, "success");
  } catch (e) {
    showAlert(e.message);
    rform.code.value = "";
  } finally {
    rbtn.disabled = false;
  }
});
