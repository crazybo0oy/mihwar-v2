import { t, tn } from "../assets/js/i18n.js";
import { api, validationMessage } from "../assets/js/api.js";
import { refreshMe } from "../assets/js/app.js";
import { esc, fmtDateTime, setBusy, toast } from "../assets/js/ui.js";

export async function render(el, { ctx }) {
  const me = ctx.me;
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("الملف الشخصي")}</h1><p>${t("بيانات حسابك وتغيير كلمة المرور.")}</p></div></div>
    ${me.must_change_password ? `<div class="alert alert-warning d-flex gap-2" role="alert"><i data-lucide="key-round"></i>
      <div>${t("يجب تغيير كلمة المرور المؤقتة قبل استخدام النظام.")}</div></div>` : ""}
    <div class="row g-3">
      <div class="col-lg-5">
        <div class="mh-card h-100"><div class="mh-card-head"><h2>${t("بيانات الحساب")}</h2></div>
          <div class="mh-card-body"><dl class="row mb-0">
            <dt class="col-5 fw-normal text-muted">${t("الاسم")}</dt><dd class="col-7">${esc(me.full_name)}</dd>
            <dt class="col-5 fw-normal text-muted">${t("اسم المستخدم")}</dt><dd class="col-7" dir="ltr">${esc(me.username)}</dd>
            <dt class="col-5 fw-normal text-muted">${t("البريد الإلكتروني")}</dt><dd class="col-7" dir="ltr">${esc(me.email || "—")}</dd>
            <dt class="col-5 fw-normal text-muted">${t("المسمى الوظيفي")}</dt><dd class="col-7">${esc(me.job_title || "—")}</dd>
            <dt class="col-5 fw-normal text-muted">${t("الجهة")}</dt><dd class="col-7">${esc(me.department_name || "—")}</dd>
            <dt class="col-5 fw-normal text-muted">${t("الأدوار")}</dt><dd class="col-7">${me.roles.map((r) => `<span class="mh-badge role">${esc(tn(r))}</span>`).join("") || "—"}</dd>
            <dt class="col-5 fw-normal text-muted">${t("آخر دخول")}</dt><dd class="col-7">${fmtDateTime(me.last_login_at)}</dd>
          </dl></div></div>
      </div>
      <div class="col-lg-7">
        <div class="mh-card"><div class="mh-card-head"><h2>${t("تغيير كلمة المرور")}</h2></div>
          <div class="mh-card-body">
            <form id="pw-form" novalidate>
              <div class="mb-3"><label class="form-label mh-required" for="pw-current">${t("كلمة المرور الحالية")}</label>
                <input type="password" class="form-control" id="pw-current" name="current_password" autocomplete="current-password" dir="ltr" required></div>
              <div class="mb-3"><label class="form-label mh-required" for="pw-new">${t("كلمة المرور الجديدة")}</label>
                <input type="password" class="form-control" id="pw-new" name="new_password" autocomplete="new-password" dir="ltr" required minlength="10">
                <div class="form-text">${t("10 أحرف على الأقل، وتتضمن حرفا ورقما، ولا تتضمن اسم المستخدم.")}</div></div>
              <div class="mb-3"><label class="form-label mh-required" for="pw-confirm">${t("تأكيد كلمة المرور الجديدة")}</label>
                <input type="password" class="form-control" id="pw-confirm" name="confirm" autocomplete="new-password" dir="ltr" required></div>
              <div id="pw-error" class="alert alert-danger d-none" role="alert"></div>
              <button type="submit" class="btn btn-primary" id="pw-save"><i data-lucide="save"></i> ${t("حفظ كلمة المرور")}</button>
            </form>
          </div></div>
      </div>
    </div>`;

  const form = el.querySelector("#pw-form");
  const err = el.querySelector("#pw-error");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    err.classList.add("d-none");
    const cur = form.current_password.value, nw = form.new_password.value, cf = form.confirm.value;
    if (!cur || !nw) { err.textContent = t("يرجى تعبئة الحقول الإلزامية."); err.classList.remove("d-none"); return; }
    if (nw !== cf) { err.textContent = t("كلمتا المرور غير متطابقتين."); err.classList.remove("d-none"); return; }
    const btn = el.querySelector("#pw-save");
    setBusy(btn, true);
    try {
      await api("/auth/change-password", { method: "POST", body: { current_password: cur, new_password: nw } });
      toast(t("تم تغيير كلمة المرور بنجاح."));
      const wasForced = ctx.me.must_change_password;
      await refreshMe();
      if (wasForced) { location.replace("index.html"); return; }
      form.reset();
    } catch (e) {
      err.textContent = validationMessage(e);
      err.classList.remove("d-none");
    } finally {
      setBusy(btn, false);
    }
  });
}
