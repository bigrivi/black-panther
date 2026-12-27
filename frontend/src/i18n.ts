import i18n from "i18next";
import detector from "i18next-browser-languagedetector";
import { initReactI18next } from "react-i18next";

import en from "../public/locales/en.json";
import zh from "../public/locales/zh.json";

// Bundled statically: the XHR backend finished loading after the first
// render, which froze baked-in labels (menus, tabs) as raw keys.
i18n.use(detector)
    .use(initReactI18next)
    .init({
        supportedLngs: ["en", "zh"],
        fallbackLng: ["en", "zh"],
        resources: {
            en: { translation: en },
            zh: { translation: zh },
        },
    });

export default i18n;
