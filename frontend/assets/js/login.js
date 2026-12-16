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
