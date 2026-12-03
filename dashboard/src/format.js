// Money, number and wording formats. The active dataset (simulated INR or real Olist BRL) sets the currency once at start-up.
const DEFAULT = { symbol: "₹", locale: "en-IN", code: "INR", riskLabel: "Revenue at risk", exposure: false };
export const CUR = { ...DEFAULT };
/** Called once with the dataset card from /datasets (the page reloads when the dataset is switched). */
export function applyDataset(card) {
  Object.assign(CUR, DEFAULT, card ? { symbol: card.currency_symbol || "₹", locale: card.locale === "pt-BR" ? "en-US" : card.locale || "en-IN", code: card.currency || "INR",
    riskLabel: card.risk_label || "Revenue at risk", exposure: card.risk_label === "Revenue exposed" } : {});
}
export const riskShort = () => (CUR.exposure ? "Exposed" : "At risk");
export const inr = (v) => (v == null ? "–" : CUR.symbol + Math.round(v).toLocaleString(CUR.locale));
export const compactInr = (v) => {
  if (v == null) return "–";
  if (v < 0) return "−" + compactInr(-v);
  if (CUR.code === "INR") {
    if (v >= 1e7) return CUR.symbol + (v / 1e7).toFixed(2) + " Cr";
    if (v >= 1e5) return CUR.symbol + (v / 1e5).toFixed(2) + " L";
  } else {
    if (v >= 1e9) return CUR.symbol + (v / 1e9).toFixed(2) + "B";
    if (v >= 1e6) return CUR.symbol + (v / 1e6).toFixed(2) + "M";
    if (v >= 1e4) return CUR.symbol + (v / 1e3).toFixed(1) + "K";
  }
  return inr(v);
};
export function fmt(v, unit) {
  if (v == null || Number.isNaN(v)) return "–";
  if (unit === "percent") return v.toFixed(1) + "%";
  if (unit === "INR") return compactInr(v);
  if (unit === "stars") return v.toFixed(2);
  if (unit === "hours") return v.toFixed(1) + " h";
  return Number(v).toFixed(2);
}
export const pct = (v, d = 1) => (v == null ? "–" : v.toFixed(d) + "%");
export const int = (v) => (v == null ? "–" : Math.round(v).toLocaleString(CUR.locale));
export const monthLabel = (ym) => {
  const [y, m] = ym.split("-");
  return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+m - 1] + " " + y.slice(2);
};

export const LANG_NAMES = {
  en: "English", hinglish: "Hinglish", hi: "Hindi · हिन्दी", bn: "Bengali · বাংলা", mr: "Marathi · मराठी", te: "Telugu · తెలుగు",
  ta: "Tamil · தமிழ்", gu: "Gujarati · ગુજરાતી", ur: "Urdu · اردو", kn: "Kannada · ಕನ್ನಡ", or: "Odia · ଓଡ଼ିଆ",
  ml: "Malayalam · മലയാളം", pa: "Punjabi · ਪੰਜਾਬੀ", pt: "Portuguese · Português",
};
export const langName = (c) => LANG_NAMES[c] ?? c;
