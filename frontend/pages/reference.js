// Reference data management: lookup lists and the organisation structure. Items are deactivated, never deleted.
import { api, validationMessage } from "../assets/js/api.js";
import {
  closeModal, emptyState, esc, formData, guardModalForm, icons, openModal, setBusy, toast,
} from "../assets/js/ui.js";

const LEVELS = { sector: "قطاع", department: "إدارة", section: "قسم" };
const PARENT_LEVEL = { department: "sector", section: "department" };
let current = "org";
let cats = [];

export async function render(el) {
  cats = await api("/reference/categories");
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>إدارة البيانات المرجعية</h1>
      <p>تعدل القوائم من هنا دون تعديل الشفرة. لا تحذف العناصر بل تعطل، حتى تبقى السجلات السابقة مقروءة.</p></div></div>
    <div class="row g-3">
      <div class="col-lg-3"><div class="mh-card"><div class="list-group list-group-flush mh-ref-cats" id="r-cats">
        <button type="button" class="list-group-item list-group-item-action" data-cat="org"><i data-lucide="network"></i> الهيكل التنظيمي</button>
        ${cats.map((c) => `<button type="button" class="list-group-item list-group-item-action d-flex justify-content-between" data-cat="${esc(c.code)}">
          <span>${esc(c.name_ar)}</span><span class="badge text-bg-light">${c.count}</span></button>`).join("")}
      </div></div></div>
      <div class="col-lg-9"><div class="mh-card" id="r-body"></div></div>
    </div>`;
  icons(el);
  el.querySelectorAll("[data-cat]").forEach((b) => b.addEventListener("click", () => select(b.dataset.cat)));
  await select(current);
}

async function select(cat) {
  current = cat;
  document.querySelectorAll("#r-cats [data-cat]").forEach((b) => {
    b.classList.toggle("active", b.dataset.cat === cat);
    b.setAttribute("aria-current", b.dataset.cat === cat ? "true" : "false");
  });
  if (cat === "org") return renderOrg();
  return renderCategory(cat);
}

async function renderCategory(code) {
  const body = document.getElementById("r-body");
  const cat = cats.find((c) => c.code === code);
  const items = await api("/reference/items", { query: { category: code } });
  const parents = cat.parent_category ? await api("/reference/items", { query: { category: cat.parent_category } }) : [];
  const pname = Object.fromEntries(parents.map((p) => [p.id, p.name_ar]));
  body.innerHTML = `
    <div class="mh-card-head"><h2>${esc(cat.name_ar)}</h2>
      <button type="button" class="btn btn-sm btn-primary" id="r-add"><i data-lucide="plus"></i> إضافة عنصر</button></div>
    <div class="table-responsive"><table class="table mh-table"><thead><tr><th>الاسم</th><th>الاسم بالإنجليزية</th>
      ${cat.parent_category ? "<th>يتبع</th>" : ""}<th>الترتيب</th><th>الحالة</th><th></th></tr></thead>
    <tbody>${items.length ? items.map((r, i) => `<tr>
      <td>${esc(r.name_ar)}${r.is_system ? ' <span class="mh-badge role">نظامي</span>' : ""}${r.is_demo ? ' <span class="mh-badge demo">تجريبي</span>' : ""}
        ${r.description ? `<div class="small text-muted">${esc(r.description)}</div>` : ""}</td>
      <td dir="ltr" class="text-end">${esc(r.name_en || "—")}</td>
      ${cat.parent_category ? `<td>${esc(pname[r.parent_id] || "—")}</td>` : ""}
      <td>${r.sort_order}</td>
      <td>${r.is_active ? '<span class="mh-badge ok">فعال</span>' : '<span class="mh-badge off">معطل</span>'}</td>
      <td class="text-nowrap"><button type="button" class="btn btn-sm btn-link" data-edit="${i}">تعديل</button>
        <button type="button" class="btn btn-sm btn-link ${r.is_active ? "text-danger" : ""}" data-toggle="${i}">${r.is_active ? "تعطيل" : "تفعيل"}</button></td>
    </tr>`).join("") : `<tr><td colspan="6">${emptyState("لا توجد عناصر في هذه القائمة بعد.", "database")}</td></tr>`}</tbody></table></div>`;
  icons(body);
  body.querySelector("#r-add").addEventListener("click", () => itemModal(cat, null, parents));
  body.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => itemModal(cat, items[Number(b.dataset.edit)], parents)));
  body.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", async () => {
    const r = items[Number(b.dataset.toggle)];
    try {
      await api(`/reference/items/${r.id}`, { method: "PUT", body: { ...pick(r), is_active: !r.is_active } });
      toast(r.is_active ? "تم تعطيل العنصر. يبقى ظاهرا في السجلات السابقة." : "تم تفعيل العنصر.");
      await refreshCounts();
    } catch (err) { toast(validationMessage(err), "error"); }
  }));
}

const pick = (r) => ({ name_ar: r.name_ar, name_en: r.name_en, description: r.description, parent_id: r.parent_id,
  sort_order: r.sort_order, is_active: r.is_active, version: r.version });

async function refreshCounts() {
  cats = await api("/reference/categories");
  cats.forEach((c) => {
    const b = document.querySelector(`#r-cats [data-cat="${c.code}"] .badge`);
    if (b) b.textContent = c.count;
  });
  await select(current);
}

function itemModal(cat, item, parents) {
  const content = openModal({
    title: item ? `تعديل: ${item.name_ar}` : `إضافة إلى ${cat.name_ar}`,
    body: `<form id="ri-form" novalidate class="row g-3">
      <div class="col-12"><label class="form-label" for="ri-name">الاسم بالعربية *</label><input class="form-control" id="ri-name" name="name_ar" required maxlength="200" value="${esc(item?.name_ar)}"></div>
      <div class="col-12"><label class="form-label" for="ri-en">الاسم بالإنجليزية</label><input class="form-control" id="ri-en" name="name_en" dir="ltr" maxlength="200" value="${esc(item?.name_en)}"></div>
      ${cat.parent_category ? `<div class="col-12"><label class="form-label" for="ri-parent">يتبع</label><select class="form-select" id="ri-parent" name="parent_id">
        <option value="">— بدون —</option>${parents.map((p) => `<option value="${esc(p.id)}" ${item?.parent_id === p.id ? "selected" : ""}>${esc(p.name_ar)}${p.is_active ? "" : " (معطل)"}</option>`).join("")}</select></div>` : ""}
      ${item ? "" : '<div class="col-md-6"><label class="form-label" for="ri-code">الرمز (اختياري)</label><input class="form-control" id="ri-code" name="code" dir="ltr" maxlength="60" placeholder="يولد تلقائيا"></div>'}
      <div class="col-md-6"><label class="form-label" for="ri-sort">ترتيب العرض</label><input class="form-control" id="ri-sort" name="sort_order" type="number" min="0" value="${item?.sort_order ?? 0}"></div>
      <div class="col-12"><label class="form-label" for="ri-desc">الوصف</label><textarea class="form-control" id="ri-desc" name="description" rows="2" maxlength="2000">${esc(item?.description)}</textarea></div>
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">إلغاء</button>
      <button type="submit" form="ri-form" class="btn btn-primary" id="ri-save">حفظ</button>`,
  });
  const form = content.querySelector("#ri-form");
  const guard = guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = formData(form);
    const body = { name_ar: d.name_ar, name_en: d.name_en || null, description: d.description || null,
      parent_id: d.parent_id || null, sort_order: Number(d.sort_order || 0) };
    if (!body.name_ar) { toast("الاسم بالعربية مطلوب.", "error"); return; }
    const btn = content.querySelector("#ri-save");
    setBusy(btn, true);
    try {
      if (item) await api(`/reference/items/${item.id}`, { method: "PUT", body: { ...body, is_active: item.is_active, version: item.version } });
      else await api("/reference/items", { method: "POST", body: { ...body, category: cat.code, code: d.code || null } });
      guard.reset();
      closeModal();
      toast("تم الحفظ.");
      await refreshCounts();
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}

// ---------------- organisation structure ----------------
async function renderOrg() {
  const body = document.getElementById("r-body");
  const deps = await api("/departments", { query: { include_inactive: true } });
  const byParent = {};
  deps.forEach((d) => { (byParent[d.parent_id || "root"] ||= []).push(d); });
  const rowsFor = (pid, depth) => (byParent[pid] || []).map((d) => `
    <tr><td><span class="mh-indent-${depth}">${esc(d.name_ar)}</span>${d.is_demo ? ' <span class="mh-badge demo">تجريبي</span>' : ""}</td>
      <td>${LEVELS[d.level_code]}</td><td dir="ltr" class="text-end small">${esc(d.code)}</td>
      <td>${d.is_active ? '<span class="mh-badge ok">فعال</span>' : '<span class="mh-badge off">معطل</span>'}</td>
      <td class="text-nowrap"><button type="button" class="btn btn-sm btn-link" data-dep="${esc(d.id)}">تعديل</button></td></tr>
    ${rowsFor(d.id, depth + 1)}`).join("");
  body.innerHTML = `
    <div class="mh-card-head"><h2>الهيكل التنظيمي (القطاعات والإدارات والأقسام)</h2>
      <button type="button" class="btn btn-sm btn-primary" id="r-add-dep"><i data-lucide="plus"></i> إضافة جهة</button></div>
    <div class="table-responsive"><table class="table mh-table"><thead><tr><th>الاسم</th><th>المستوى</th><th>الرمز</th><th>الحالة</th><th></th></tr></thead>
    <tbody>${deps.length ? rowsFor("root", 0) : `<tr><td colspan="5">${emptyState("لم تضف جهات بعد.", "network")}</td></tr>`}</tbody></table></div>`;
  icons(body);
  body.querySelector("#r-add-dep").addEventListener("click", () => depModal(null, deps));
  body.querySelectorAll("[data-dep]").forEach((b) => b.addEventListener("click", () => depModal(deps.find((d) => d.id === b.dataset.dep), deps)));
}

function depModal(dep, deps) {
  const level = dep ? dep.level_code : "sector";
  const content = openModal({
    title: dep ? `تعديل: ${dep.name_ar}` : "إضافة جهة تنظيمية",
    body: `<form id="rd-form" novalidate class="row g-3">
      <div class="col-md-6"><label class="form-label" for="rd-level">المستوى</label><select class="form-select" id="rd-level" name="level_code" ${dep ? "disabled" : ""}>
        ${Object.entries(LEVELS).map(([k, l]) => `<option value="${k}" ${k === level ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="col-md-6"><label class="form-label" for="rd-parent">تتبع</label><select class="form-select" id="rd-parent" name="parent_id"></select></div>
      <div class="col-12"><label class="form-label" for="rd-name">الاسم بالعربية *</label><input class="form-control" id="rd-name" name="name_ar" required maxlength="150" value="${esc(dep?.name_ar)}"></div>
      <div class="col-12"><label class="form-label" for="rd-en">الاسم بالإنجليزية</label><input class="form-control" id="rd-en" name="name_en" dir="ltr" maxlength="150" value="${esc(dep?.name_en)}"></div>
      ${dep ? `<div class="col-12"><div class="form-check"><input class="form-check-input" type="checkbox" id="rd-active" name="is_active" ${dep.is_active ? "checked" : ""}>
        <label class="form-check-label" for="rd-active">فعالة</label></div></div>` : ""}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">إلغاء</button>
      <button type="submit" form="rd-form" class="btn btn-primary" id="rd-save">حفظ</button>`,
  });
  const form = content.querySelector("#rd-form");
  const guard = guardModalForm(form);
  const lvl = form.querySelector("#rd-level");
  const par = form.querySelector("#rd-parent");
  const fillParents = () => {
    const want = PARENT_LEVEL[lvl.value];
    par.disabled = !want;
    par.innerHTML = want ? deps.filter((d) => d.level_code === want && d.is_active).map((d) =>
      `<option value="${esc(d.id)}" ${dep?.parent_id === d.id ? "selected" : ""}>${esc(d.name_ar)}</option>`).join("") : '<option value="">— لا يوجد —</option>';
  };
  lvl.addEventListener("change", fillParents);
  fillParents();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = { name_ar: form.querySelector("#rd-name").value.trim(), name_en: form.querySelector("#rd-en").value.trim() || null,
      level_code: lvl.value, parent_id: par.disabled ? null : (par.value || null) };
    if (!body.name_ar) { toast("الاسم بالعربية مطلوب.", "error"); return; }
    const btn = content.querySelector("#rd-save");
    setBusy(btn, true);
    try {
      if (dep) await api(`/departments/${dep.id}`, { method: "PUT", body: { ...body, is_active: form.querySelector("#rd-active").checked, version: dep.version } });
      else await api("/departments", { method: "POST", body });
      guard.reset();
      closeModal();
      toast("تم الحفظ.");
      await renderOrg();
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}
