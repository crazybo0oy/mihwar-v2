import { t } from "./i18n.js";
// Applies the administrator's UI customisation (colours, font, logo, menu names) from /api/ui-config.
// Only CSSOM setProperty is used (no inline <style>), so the strict CSP stays intact.
import { api } from "./api.js";

const VARS = { navy: "--mh-navy", blue: "--mh-blue", gold: "--mh-gold", red: "--mh-red", bg: "--mh-bg", sidebar: "--mh-sidebar-bg" };
const FONTS = {
  "IBM Plex Sans Arabic": '"IBM Plex Sans Arabic", "Segoe UI", Tahoma, sans-serif',
  Tahoma: 'Tahoma, "Segoe UI", sans-serif',
  "Segoe UI": '"Segoe UI", Tahoma, sans-serif',
  Arial: "Arial, Tahoma, sans-serif",
};
const HEX = /^#[0-9A-Fa-f]{6}$/;

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return `${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}`;
}

export function applyTheme(cfg) {
  if (!cfg) return;
  const root = document.documentElement.style;
  Object.entries(VARS).forEach(([k, v]) => {
    const c = cfg.colors && cfg.colors[k];
    if (c && HEX.test(c)) root.setProperty(v, c);
  });
  if (cfg.colors && HEX.test(cfg.colors.blue || "")) root.setProperty("--bs-primary-rgb", rgb(cfg.colors.blue));
  if (cfg.font) {
    if (FONTS[cfg.font.family]) root.setProperty("--mh-font", FONTS[cfg.font.family]);
    const size = Number(cfg.font.size);
    if (size >= 13 && size <= 18) root.setProperty("--mh-font-size", size + "px");
  }
  document.querySelectorAll(".mh-brand-mark").forEach((mark) => {
    if (cfg.has_logo) {
      const img = document.createElement("img");
      img.src = "/api/branding/logo?v=" + Date.now();
      img.alt = t("الشعار المعتمد");
      mark.replaceChildren(img);
      mark.classList.add("has-logo");
    } else {
      mark.textContent = t("م");
      mark.classList.remove("has-logo");
    }
  });
}

export async function loadTheme() {
  try {
    const cfg = await api("/ui-config");
    applyTheme(cfg);
    return cfg;
  } catch {
    return null;
  }
}

export function resetThemeVars() {
  const root = document.documentElement.style;
  [...Object.values(VARS), "--bs-primary-rgb", "--mh-font", "--mh-font-size"].forEach((v) => root.removeProperty(v));
}
