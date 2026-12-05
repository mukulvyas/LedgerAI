import en from "./en.json";
import hi from "./hi.json";
import ta from "./ta.json";
import te from "./te.json";
import kn from "./kn.json";
import mr from "./mr.json";
import bn from "./bn.json";

export type TranslationDict = typeof en;

export type SupportedLang = "en" | "hi" | "ta" | "te" | "kn" | "mr" | "bn";

export const LANGUAGE_OPTIONS: Array<{
  code: SupportedLang;
  nativeName: string;
  englishName: string;
  isDefault?: boolean;
}> = [
  { code: "en", nativeName: "English", englishName: "Simple English", isDefault: true },
  { code: "hi", nativeName: "हिंदी", englishName: "Hindi" },
  { code: "ta", nativeName: "தமிழ்", englishName: "Tamil" },
  { code: "te", nativeName: "తెలుగు", englishName: "Telugu" },
  { code: "kn", nativeName: "ಕನ್ನಡ", englishName: "Kannada" },
  { code: "mr", nativeName: "मराठी", englishName: "Marathi" },
  { code: "bn", nativeName: "বাংলা", englishName: "Bengali" },
];

const DICTS: Record<SupportedLang, TranslationDict> = {
  en,
  hi,
  ta,
  te,
  kn,
  mr,
  bn,
};

export function getDict(lang: string): TranslationDict {
  const key = (lang in DICTS ? lang : "en") as SupportedLang;
  return DICTS[key];
}
