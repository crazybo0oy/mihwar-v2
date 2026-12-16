import { t } from "../assets/js/i18n.js";
// New scenario: basic data only; the other tabs are filled from the card afterwards.
import { api, validationMessage } from "../assets/js/api.js";
import { collect, groupsHtml, linkParent, showErrors } from "../assets/js/forms.js";
import { esc, icons, setBusy, toast } from "../assets/js/ui.js";
import { BASIC } from "./scenario-fields.js";
import { fetchOptions } from "./scenarios.js";

let dirty = false;
export const isDirty = () => dirty;
export function destroy() { dirty = false; }

export async function render(el) {
  dirty = false;
  const options = await fetchOptions(["scenario_category", "scenario_subcategory", "training_type", "simulation_type", "operational_status"]);
  const lookups = { options, refs: {}, departments: [], deptLabels: {} };
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("إضافة سيناريو")}</h1>
      <p>${t("أدخل البيانات الأساسية ثم احفظ. يصدر النظام رقما مرجعيا تلقائيا، وتستكمل بقية التبويبات من بطاقة السيناريو.")}</p></div>
      <a class="btn btn-outline-secondary" href="#/scenarios"><i data-lucide="arrow-right"></i> ${t("العودة إلى السجل")}</a></div>
    <form class="mh-card p-3" id="n-form" novalidate>
      ${groupsHtml(BASIC, {}, lookups)}
      <div class="d-flex gap-2 justify-content-end border-top pt-3">
        <button class="btn btn-primary" type="submit" id="n-save"><i data-lucide="save"></i> ${t("حفظ وإنشاء البطاقة")}</button>
      </div>
    </form>`;
  icons(el);
  const form = el.querySelector("#n-form");
  linkParent(form, "main_category_id", "sub_category_id");
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!form.querySelector('[name="name_ar"]').value.trim()) {
      showErrors(form, { details: [{ field: "body.name_ar", message: t("اسم السيناريو بالعربية مطلوب") }] });
      form.querySelector('[name="name_ar"]').focus();
      return;
    }
    const btn = form.querySelector("#n-save");
    setBusy(btn, true);
    try {
      const res = await api("/scenarios", { method: "POST", body: collect(form, BASIC) });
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
