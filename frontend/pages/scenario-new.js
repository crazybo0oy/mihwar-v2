import { t } from "../assets/js/i18n.js";
// New scenario card. 2.0.0: adding a card IS the design request (default); the alternative registers an existing
// scenario for the inventory. A new request needs the requesting entity; the registrar is the signed-in user.
import { api, validationMessage } from "../assets/js/api.js";
import { collect, fieldHtml, groupsHtml, linkParent, readValue, showErrors } from "../assets/js/forms.js";
import { esc, icons, setBusy, toast } from "../assets/js/ui.js";
import { BASIC } from "./scenario-fields.js";
import { fetchOptions } from "./scenarios.js";

let dirty = false;
export const isDirty = () => dirty;
export function destroy() { dirty = false; }

export async function render(el) {
  dirty = false;
  const options = await fetchOptions(["scenario_category", "scenario_subcategory", "training_type", "simulation_type", "operational_status", "priority", "entity"]);
  const lookups = { options, refs: {}, departments: [], deptLabels: {} };
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("إضافة سيناريو")}</h1>
      <p>${t("اختر نوع التسجيل وأدخل البيانات الأساسية ثم احفظ. يصدر النظام رقما مرجعيا تلقائيا، وتستكمل بقية التبويبات من بطاقة السيناريو.")}</p></div>
      <a class="btn btn-outline-secondary" href="#/scenarios"><i data-lucide="arrow-right"></i> ${t("العودة إلى السجل")}</a></div>
    <form class="mh-card p-3" id="n-form" novalidate>
      <fieldset class="mh-fieldset mh-origin-choice"><legend>${t("نوع التسجيل")}</legend>
        <div class="row g-2">
          <div class="col-md-6"><div class="form-check"><input class="form-check-input" type="radio" name="origin" id="n-origin-request" value="request" checked>
            <label class="form-check-label" for="n-origin-request"><strong>${t("طلب جديد")}</strong><div class="small text-muted">${t("طلب تصميم سيناريو من جهة طالبة، يمر بالدراسة ثم القرار.")}</div></label></div></div>
          <div class="col-md-6"><div class="form-check"><input class="form-check-input" type="radio" name="origin" id="n-origin-inventory" value="inventory">
            <label class="form-check-label" for="n-origin-inventory"><strong>${t("سيناريو قائم (حصر)")}</strong><div class="small text-muted">${t("سيناريو موجود فعلا يسجل لأغراض الحصر.")}</div></label></div></div>
        </div>
        <div class="row g-3 mt-1">
          ${fieldHtml({ name: "requesting_entity_id", label: t("الجهة الطالبة"), type: "ref", ref: "entity", req: true }, null, lookups)}
        </div>
      </fieldset>
      ${groupsHtml(BASIC, {}, lookups)}
      <div class="d-flex gap-2 justify-content-end border-top pt-3">
        <button class="btn btn-primary" type="submit" id="n-save"><i data-lucide="save"></i> ${t("حفظ وإنشاء البطاقة")}</button>
      </div>
    </form>`;
  icons(el);
  const form = el.querySelector("#n-form");
  linkParent(form, "main_category_id", "sub_category_id");
  const entSel = form.querySelector('[name="requesting_entity_id"]');
  const entLabel = form.querySelector('[data-field="requesting_entity_id"] .text-danger');
  const syncOrigin = () => {
    const isReq = form.querySelector('[name="origin"]:checked').value === "request";
    entSel.required = isReq;
    if (entLabel) entLabel.classList.toggle("mh-hidden", !isReq);
  };
  form.querySelectorAll('[name="origin"]').forEach((r) => r.addEventListener("change", syncOrigin));
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!form.querySelector('[name="name_ar"]').value.trim()) {
      showErrors(form, { details: [{ field: "body.name_ar", message: t("اسم السيناريو بالعربية مطلوب") }] });
      form.querySelector('[name="name_ar"]').focus();
      return;
    }
    const origin = form.querySelector('[name="origin"]:checked').value;
    const requesting = readValue(entSel);
    if (origin === "request" && !requesting) {
      showErrors(form, { details: [{ field: "body.requesting_entity_id", message: t("الجهة الطالبة مطلوبة عند تسجيل طلب جديد") }] });
      entSel.focus();
      return;
    }
    const btn = form.querySelector("#n-save");
    setBusy(btn, true);
    try {
      const res = await api("/scenarios", { method: "POST", body: { ...collect(form, BASIC), origin, requesting_entity_id: requesting } });
      dirty = false;
      toast(`${t("تم إنشاء السيناريو برقم مرجعي")} ${res.reference_no}`);
      location.hash = `#/scenario?id=${esc(res.id)}`;
    } catch (err) {
      showErrors(form, err);
      toast(validationMessage(err), "error");
    } finally {
      setBusy(btn, false);
    }
  });
}
