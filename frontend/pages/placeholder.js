import { MODULE_SCOPE, PHASE_NAMES } from "../assets/js/menu.js";
import { esc } from "../assets/js/ui.js";

export async function render(el, { item }) {
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${esc(item.label)}</h1></div></div>
    <div class="mh-card mh-placeholder">
      <div class="mh-ph-icon"><i data-lucide="${esc(item.icon)}"></i></div>
      <h2 class="h5 text-body">هذه الوحدة قيد التطوير</h2>
      <p class="text-muted mb-2">تسلم ضمن ${esc(PHASE_NAMES[item.phase] || "مرحلة لاحقة")}.</p>
      <p class="mx-auto mb-0">${esc(MODULE_SCOPE[item.id] || "")}</p>
    </div>`;
}
