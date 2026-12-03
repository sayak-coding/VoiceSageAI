"""Sentiment stems for ten Indian languages in their own scripts.

Indian languages attach suffixes to words (Tamil, Telugu, Kannada, Malayalam, Marathi most of all), so these are matched
as word PREFIXES, not whole words. Short, clear stems only; the learned model does the heavy lifting and this is the
baseline it must beat. Every entry is NFKC-normalised on load so it matches normalised text.
"""

from __future__ import annotations

import unicodedata

_POS = {
    "bn": "দারুণ চমৎকার ভালো খুশি অসাধারণ মুগ্ধ দ্রুত ধন্যবাদ সন্তুষ্ট সহায়ক",
    "mr": "उत्कृष्ट छान खूश खूष आवडले उत्तम समाधानी जलद धन्यवाद भन्नाट मदत",
    "te": "అద్భుత బాగుంది సంతోష సంతృప్తి నచ్చింది వేగ ధన్యవాదాలు మంచి చక్కగా",
    "ta": "அருமை மகிழ்ச்சி திருப்தி நன்று நல்ல பிடித்தது வேகம் நன்றி சிறப்பு",
    "gu": "ઉત્તમ સરસ ખુશ ગમ્યું સંતુષ્ટ ઝડપી આભાર શ્રેષ્ઠ સારી સારું જબરદસ્ત",
    "ur": "شاندار بہترین اچھا اچھی خوش پسند لاجواب شکریہ تیز مطمئن مددگار",
    "kn": "ಅದ್ಭುತ ಚೆನ್ನಾಗಿ ಖುಷಿ ತೃಪ್ತಿ ಇಷ್ಟ ವೇಗ ಧನ್ಯವಾದ ಉತ್ತಮ ಅತ್ಯುತ್ತಮ ಸಹಾಯಕ",
    "or": "ଚମତ୍କାର ଭଲ ଖୁସି ସନ୍ତୁଷ୍ଟ ଉତ୍ତମ ଦ୍ରୁତ ଧନ୍ୟବାଦ ଅତ୍ୟୁତ୍ତମ ସହାୟକ",
    "ml": "മികച്ച സന്തോഷ തൃപ്ത ഇഷ്ട വേഗ നന്ദി നല്ല അസാധാരണ സഹായക",
    "pa": "ਸ਼ਾਨਦਾਰ ਵਧੀਆ ਖੁਸ਼ ਪਸੰਦ ਸੰਤੁਸ਼ਟ ਤੇਜ਼ ਧੰਨਵਾਦ ਲਾਜਵਾਬ ਮਦਦਗਾਰ",
}
_NEG = {
    "bn": "খারাপ হতাশ দেরি ভাঙা ভুল বাজে ব্যর্থ অভদ্র রূঢ় মেয়াদোত্তীর্ণ বাসি দুর্গন্ধ",
    "mr": "वाईट निराश उशिरा तुटले तुटलेल्या चुकीचे चुकीची खराब उद्धट असभ्य शिळा सदोष",
    "te": "చెత్త దారుణం ఆలస్య విరిగ పగిలి తప్పు నిరాశ అసభ్య లోపం గడువు ఫెయిల విఫల లేకుండా",
    "ta": "மோசம் ஏமாற்ற தாமத உடைந் தவறான தவறு முரட்டு கெட்டு காலாவதி குறை",
    "gu": "ખરાબ નિરાશ મોડું તૂટેલી ખોટી ખોટું ઉદ્ધત અસભ્ય વાસી ખામી",
    "ur": "خراب مایوس دیر ٹوٹی ٹوٹا غلط بدتمیز باسی ناکام خرابی",
    "kn": "ಕೆಟ್ಟ ನಿರಾಶ ತಡ ಒಡೆದ ಮುರಿ ತಪ್ಪು ತಪ್ಪಾ ಅಸಭ್ಯ ಒರಟ ಹಳಸಿದ ದೋಷ ವಿಫಲ",
    "or": "ଖରାପ ନିରାଶ ଡେରି ଭାଙ୍ଗି ଭୁଲ ଅଭଦ୍ର ରୁକ୍ଷ ବାସି ତ୍ରୁଟି ବିଫଳ",
    "ml": "മോശ നിരാശ വൈകി പൊട്ടി ഒടിഞ്ഞ തെറ്റായ തെറ്റാണ് പരുഷ പഴകിയ തകരാർ പരാജയ",
    "pa": "ਮਾੜਾ ਮਾੜੀ ਨਿਰਾਸ਼ ਦੇਰ ਟੁੱਟੀ ਗਲਤ ਬਦਤਮੀਜ਼ ਬਾਸੀ ਨੁਕਸ ਫੇਲ੍ਹ ਰੁੱਖੇ",
}
_NEGATORS = {
    "bn": "নেই না নয় নি",
    "mr": "नाही नको",
    "te": "లేదు లేకుండా కాదు లేవు",
    "ta": "இல்லை இல்லாமல் மாட்டேன்",
    "gu": "નથી નહીં ના",
    "ur": "نہیں نہ مت",
    "kn": "ಇಲ್ಲ ಇಲ್ಲದೆ ಅಲ್ಲ",
    "or": "ନାହିଁ ନୁହେଁ ବିନା",
    "ml": "ഇല്ല ഇല്ലാതെ അല്ല",
    "pa": "ਨਹੀਂ ਨਾ",
}


def _stems(table: dict[str, str]) -> tuple[str, ...]:
    return tuple(sorted({unicodedata.normalize("NFKC", w).lower() for v in table.values() for w in v.split()}))


POS_STEMS = _stems(_POS)
NEG_STEMS = _stems(_NEG)
NEGATORS = frozenset(_stems(_NEGATORS))


def polarity(word: str) -> float:
    """+1 / -1 / 0 for a normalised token, by stem prefix. Only non-ASCII tokens are considered."""
    if not word or word.isascii():
        return 0.0
    if word.startswith(POS_STEMS):
        return 1.0
    if word.startswith(NEG_STEMS):
        return -1.0
    return 0.0
