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

if (params.get("reason") === "expired") showAlert("انتهت جلستك بسبب عدم النشاط. يرجى تسجيل الدخول مرة أخرى.", "warning");
if (params.get("reason") === "logout") showAlert("تم تسجيل الخروج بنجاح.", "success");

api("/public-settings").then((s) => {
  document.querySelectorAll("[data-setting]").forEach((el) => {
    const v = s[el.dataset.setting];
    if (v) el.textContent = v;
  });
  if (s.system_name_ar) document.title = "تسجيل الدخول – " + s.system_name_ar;
}).catch(() => {});

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const username = form.username.value.trim();
  const password = form.password.value;
  if (!username || !password) {
    showAlert("يرجى إدخال اسم المستخدم وكلمة المرور.");
    return;
  }
  btn.disabled = true;
  btn.textContent = "جار التحقق...";
  try {
    await api("/auth/login", { method: "POST", body: { username, password } });
    const next = params.get("next");
    window.location.replace("index.html" + (next && next.startsWith("#/") ? next : ""));
  } catch (e) {
    showAlert(e.message);
    form.password.value = "";
    form.password.focus();
  } finally {
    btn.disabled = false;
    btn.textContent = "دخول";
  }
});
