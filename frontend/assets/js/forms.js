import { t, tn } from "./i18n.js";
// Declarative form builder used by the scenario card: render fields, collect values, show errors.
// Field: { name, label, type, ref?, level?, options?, req?, wide?, hint?, min?, max?, step? }
// type: text | textarea | date | int | dec | bool | ref | dept | enum
import { esc } from "./ui.js";

export const BOOL_OPTS = [["", t("غير محدد")], ["true", t("نعم")], ["false", t("لا")]];

function optionList(f, value, lookups) {
  const v = value === null || value === undefined ? "" : String(value);
  let opts = [];
  if (f.type === "ref") {
    opts = (lookups.options[f.ref] || []).map((o) => [o.id, tn(o), o.parent_id]);
    if (v && !opts.some((o) => o[0] === v)) {
      const r = lookups.refs[v];
      opts.push([v, r ? `${tn(r)} ${t("(غير فعال)")}` : t("قيمة غير متاحة"), null]);
    }
  } else if (f.type === "dept") {
    opts = lookups.departments.filter((d) => d.level_code === f.level).map((d) => [d.id, tn(d), d.parent_id]);
    if (v && !opts.some((o) => o[0] === v)) {
      const r = lookups.deptLabels[v];
      opts.push([v, r ? `${tn(r)} ${t("(غير فعال)")}` : t("قيمة غير متاحة"), null]);
    }
  } else if (f.type === "enum") {
    opts = f.options;
  }
  const first = f.type === "bool" ? "" : `<option value="">${t("— اختر —")}</option>`;
  const list = f.type === "bool" ? BOOL_OPTS : opts;
  return first + list.map(([id, label, parent]) =>
    `<option value="${esc(id)}" ${parent ? `data-parent="${esc(parent)}"` : ""} ${String(id) === v ? "selected" : ""}>${esc(label)}</option>`).join("");
}

export function fieldHtml(f, value, lookups, { prefix = "", readonly = false } = {}) {
  const id = `${prefix}${f.name}`;
  const v = value === null || value === undefined ? "" : value;
  const dis = readonly ? "disabled" : "";
  const req = f.req ? "required" : "";
  let control;
  switch (f.type) {
    case "textarea":
      control = `<textarea class="form-control" id="${id}" name="${f.name}" rows="${f.rows || 3}" ${dis} ${req} maxlength="${f.max || 10000}">${esc(v)}</textarea>`;
      break;
    case "date":
      control = `<input type="date" class="form-control" id="${id}" name="${f.name}" value="${esc(v)}" ${dis} ${req}>`;
      break;
    case "int": case "dec":
      control = `<input type="number" class="form-control" id="${id}" name="${f.name}" value="${esc(v)}" min="${f.min ?? 0}" ${f.maxv !== undefined ? `max="${f.maxv}"` : ""} step="${f.type === "int" ? 1 : (f.step || "0.01")}" inputmode="decimal" ${dis} ${req} dir="ltr">`;
      break;
    case "bool": {
      const bv = v === true ? "true" : v === false ? "false" : "";
      control = `<select class="form-select" id="${id}" name="${f.name}" data-type="bool" ${dis}>${optionList(f, bv, lookups)}</select>`;
      break;
    }
    case "ref": case "dept": case "enum":
      control = `<select class="form-select" id="${id}" name="${f.name}" ${dis} ${req}>${optionList(f, v, lookups)}</select>`;
      break;
    default:
      control = `<input type="text" class="form-control" id="${id}" name="${f.name}" value="${esc(v)}" maxlength="${f.max || 250}" ${dis} ${req} ${f.ltr ? 'dir="ltr"' : ""}>`;
  }
  const col = f.type === "textarea" || f.wide ? "col-12" : f.type === "bool" ? "col-sm-6 col-lg-3" : "col-md-6 col-lg-4";
  return `<div class="${col} mh-field" data-field="${f.name}">
    <label class="form-label" for="${id}">${esc(t(f.label))}${f.req ? ' <span class="text-danger" aria-hidden="true">*</span>' : ""}</label>
    ${control}${f.hint ? `<div class="form-text">${esc(f.hint)}</div>` : ""}
    <div class="invalid-feedback"></div></div>`;
}

export function groupsHtml(groups, data, lookups, opts) {
  return groups.map((g) => `
    <fieldset class="mh-fieldset"><legend>${esc(t(g.title))}</legend>
      <div class="row g-3">${g.fields.map((f) => fieldHtml(f, data[f.name], lookups, opts)).join("")}</div>
    </fieldset>`).join("");
}

export function readValue(el) {
  const v = el.value.trim();
  if (el.dataset.type === "bool") return v === "" ? null : v === "true";
  if (v === "") return null;
  return v;
}

export function collect(root, groups) {
  const out = {};
  groups.forEach((g) => g.fields.forEach((f) => {
    const el = root.querySelector(`[name="${f.name}"]`);
    if (el) out[f.name] = readValue(el);
  }));
  return out;
}

// ---- repeating child lists (objectives, skills, scenes, devices...) ----
export function listHtml(list, items, lookups, readonly) {
  const rows = (items || []).map((it, i) => listRow(list, it, lookups, readonly, i)).join("");
  return `<fieldset class="mh-fieldset" data-list="${list.name}"><legend>${esc(t(list.title))}</legend>
    <div class="mh-list-rows">${rows}</div>
    <div class="mh-list-empty text-muted small ${items && items.length ? "mh-hidden" : ""}">${t("لم تتم إضافة عناصر.")}</div>
    ${readonly ? "" : `<button type="button" class="btn btn-sm btn-outline-primary mt-2" data-add="${list.name}"><i data-lucide="plus"></i> ${esc(list.addLabel)}</button>`}
  </fieldset>`;
}

let rowSeq = 0;
export function listRow(list, item, lookups, readonly) {
  rowSeq += 1;
  const cells = list.fields.map((f) => {
    const html = fieldHtml({ ...f, wide: false }, item ? item[f.name] : null, lookups, { prefix: `r${rowSeq}-`, readonly });
    return html.replace(/class="col-[^"]*/, `class="col ${f.cls || ""}`);
  }).join("");
  const keep = list.keepId && item && item.id ? ` data-id="${esc(item.id)}"` : "";
  return `<div class="row g-2 align-items-end mh-list-row"${keep}>${cells}
    ${readonly ? "" : `<div class="col-auto"><button type="button" class="btn btn-sm btn-outline-danger" data-remove aria-label="${t("حذف العنصر")}"><i data-lucide="trash-2"></i></button></div>`}
  </div>`;
}

export function collectList(root, list) {
  const fs = root.querySelector(`[data-list="${list.name}"]`);
  if (!fs) return [];
  return [...fs.querySelectorAll(".mh-list-row")].map((row) => {
    const o = {};
    list.fields.forEach((f) => { o[f.name] = readValue(row.querySelector(`[name="${f.name}"]`)); });
    // 2.0.0-b3: lists with keepId (scenes) send the row id so the server keeps the row and its other fields
    if (list.keepId && row.dataset.id) Object.defineProperty(o, "id", { value: row.dataset.id, enumerable: false });
    return o;
  }).filter((o) => Object.values(o).some((v) => v !== null)).map((o) => (o.id ? { id: o.id, ...o } : o));
}

export function clearErrors(root) {
  root.querySelectorAll(".is-invalid").forEach((e) => e.classList.remove("is-invalid"));
}

// Map server validation details ({field: "body.name_ar"}) onto inputs.
export function showErrors(root, err) {
  clearErrors(root);
  (err.details || []).forEach((d) => {
    const parts = String(d.field || "").split(".");
    const name = parts[1];
    if (!name) return;
    const el = root.querySelector(`[name="${name}"]`);
    if (!el) return;
    el.classList.add("is-invalid");
    const fb = el.parentElement.querySelector(".invalid-feedback");
    if (fb) fb.textContent = String(d.message || "").replace(/^Value error, /, "");
  });
}

// Keep a sub-category select limited to children of the chosen main category.
export function linkParent(root, parentName, childName) {
  const p = root.querySelector(`[name="${parentName}"]`);
  const c = root.querySelector(`[name="${childName}"]`);
  if (!p || !c) return;
  const apply = () => {
    [...c.options].forEach((o) => {
      if (!o.dataset.parent) return;
      o.hidden = !!p.value && o.dataset.parent !== p.value;
    });
    const sel = c.selectedOptions[0];
    if (sel && sel.hidden) c.value = "";
  };
  p.addEventListener("change", apply);
  apply();
}
