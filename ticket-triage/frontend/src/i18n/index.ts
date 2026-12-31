import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import pt from "./pt-BR/ui.json";
import en from "./en-US/ui.json";
import ptServices from "./pt-BR/services.json";
import enServices from "./en-US/services.json";

export type Language = "pt-BR" | "en-US";
export function detect(languages: readonly string[]): Language {
  for (const item of languages) {
    const base = item.toLowerCase().split("-")[0];
    if (base === "en") return "en-US";
    if (base === "pt") return "pt-BR";
  }
  return "pt-BR";
}
function initial(): Language {
  try {
    const saved = localStorage.getItem("ta.language");
    if (saved === "pt-BR" || saved === "en-US") return saved;
  } catch {}
  return detect(globalThis.navigator?.languages ?? []);
}
const lng = initial();
void i18n.use(initReactI18next).init({
  lng,
  fallbackLng: "pt-BR",
  initAsync: false,
  resources: {
    "pt-BR": { translation: { ui: pt, services: ptServices } },
    "en-US": { translation: { ui: en, services: enServices } },
  },
  interpolation: { escapeValue: false },
});
export const locale = () => i18n.language as Language;
export const t = (key: string): string => i18n.t(key);
export function analysisLanguage(
  value?: Language | null,
  scope: "analysis" | "batch" = "analysis",
) {
  if (value === "en-US") return t(`ui.${scope}English`);
  if (value === "pt-BR") return t(`ui.${scope}Portuguese`);
  return t(`ui.${scope}LanguageUnknown`);
}
const lookup = new Map(Object.entries(pt).map(([key, value]) => [value, key]));
export function display(value: string) {
  const key = lookup.get(value);
  return key ? t("ui." + key) : value;
}
if (typeof document !== "undefined") document.documentElement.lang = lng;
export function changeLanguage(value: string) {
  const language = detect([value]);
  try {
    localStorage.setItem("ta.language", language);
  } catch {}
  document.documentElement.lang = language;
  void i18n.changeLanguage(language);
}
