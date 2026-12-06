"""Multilingual digit/word normalization, intent detection, and localized replies across 7 Indian languages."""
import re

_INDIC_DIGIT_TRANS = str.maketrans(
    "०१२३४५६७८९"  # Devanagari (hi, mr)
    "௦௧௨௩௪௫௬௭௮௯"  # Tamil (ta)
    "౦౧౨౩౪౫౬౭౮౯"  # Telugu (te)
    "೦೧೨೩೪೫೬೭೮೯"  # Kannada (kn)
    "০১২৩৪৫৬৭৮৯",  # Bengali (bn)
    "0123456789" * 5,
)

_LATIN_NUMBERS: dict[str, str] = {
    "half": "0.5",
    "aadha": "0.5",
    "adha": "0.5",
    "ardha": "0.5",
    "arai": "0.5",
    "dedh": "1.5",
    "dhai": "2.5",
    "one": "1",
    "ek": "1",
    "onnu": "1",
    "oru": "1",
    "okati": "1",
    "ondu": "1",
    "two": "2",
    "do": "2",
    "don": "2",
    "rendu": "2",
    "eradu": "2",
    "dui": "2",
    "three": "3",
    "teen": "3",
    "moonu": "3",
    "moodu": "3",
    "mooru": "3",
    "tin": "3",
    "four": "4",
    "char": "4",
    "naalu": "4",
    "nalugu": "4",
    "naalku": "4",
    "five": "5",
    "paanch": "5",
    "panch": "5",
    "anju": "5",
    "aidu": "5",
    "six": "6",
    "chhe": "6",
    "che": "6",
    "aaru": "6",
    "chhoy": "6",
    "seven": "7",
    "saat": "7",
    "ezhu": "7",
    "yedu": "7",
    "elu": "7",
    "eight": "8",
    "aath": "8",
    "ettu": "8",
    "enimidi": "8",
    "entu": "8",
    "nine": "9",
    "nau": "9",
    "ombathu": "9",
    "ombattu": "9",
    "noy": "9",
    "ten": "10",
    "das": "10",
    "daha": "10",
    "patthu": "10",
    "padi": "10",
    "hattu": "10",
    "dosh": "10",
    "eleven": "11",
    "gyarah": "11",
    "twelve": "12",
    "barah": "12",
    "fifteen": "15",
    "pandrah": "15",
    "twenty": "20",
    "bees": "20",
    "iruvathu": "20",
    "iravai": "20",
    "ippattu": "20",
    "kuri": "20",
    "bish": "20",
    "twenty five": "25",
    "pachees": "25",
    "pachis": "25",
    "thirty": "30",
    "tees": "30",
    "forty": "40",
    "chalis": "40",
    "fifty": "50",
    "pachas": "50",
    "aimbathu": "50",
    "yaabhai": "50",
    "aivattu": "50",
    "ponchash": "50",
    "hundred": "100",
    "sau": "100",
    "nooru": "100",
    "vanda": "100",
    "eksho": "100",
}

_INDIC_NUMBERS: dict[str, str] = {
    "एक": "1",
    "ஒன்று": "1",
    "ஒரு": "1",
    "ఒకటి": "1",
    "ಒಂದು": "1",
    "এক": "1",
    "दो": "2",
    "दोन": "2",
    "இரண்டு": "2",
    "రెండు": "2",
    "ಎರಡು": "2",
    "দুই": "2",
    "तीन": "3",
    "மூன்று": "3",
    "మూడు": "3",
    "ಮೂರು": "3",
    "তিন": "3",
    "चार": "4",
    "நான்கு": "4",
    "నాలుగు": "4",
    "ನಾಲ್ಕು": "4",
    "চার": "4",
    "पांच": "5",
    "पाँच": "5",
    "पाच": "5",
    "ஐந்து": "5",
    "ఐదు": "5",
    "ಐದು": "5",
    "পাঁচ": "5",
    "छह": "6",
    "सहा": "6",
    "ஆறு": "6",
    "ಆರು": "6",
    "ছয়": "6",
    "सात": "7",
    "ஏழு": "7",
    "ఏడు": "7",
    "ಏಳು": "7",
    "সাত": "7",
    "आठ": "8",
    "எட்டு": "8",
    "ఎనిమిది": "8",
    "ಎಂಟು": "8",
    "আট": "8",
    "नौ": "9",
    "नऊ": "9",
    "ஒன்பது": "9",
    "తొమ్మిది": "9",
    "ಒಂಬತ್ತು": "9",
    "নয়": "9",
    "दस": "10",
    "दहा": "10",
    "பத்து": "10",
    "పది": "10",
    "ಹತ್ತು": "10",
    "দশ": "10",
    "बीस": "20",
    "वीस": "20",
    "இருபது": "20",
    "ఇరవై": "20",
    "ಇಪ್ಪತ್ತು": "20",
    "বিশ": "20",
    "पचास": "50",
    "पन्नास": "50",
    "ஐம்பது": "50",
    "యాభై": "50",
    "ಐವತ್ತು": "50",
    "পঞ্চাশ": "50",
    "सौ": "100",
    "शंभर": "100",
    "நூறு": "100",
    "వంద": "100",
    "ನೂರು": "100",
    "একশ": "100",
}

DRAFT_CORRECTION_LATIN_RE = re.compile(
    r"\b(make\s+it|change|nahi|nahin|no|instead|actually|kar\s*do|kardo|karo|karna|"
    r"hona\s+tha|galat|wrong|update|edit|replace|add|also|aur|bhi|remove|hata|"
    r"without|rate|price|bhav|hisab|illa|maathu|pannu|kaadu|maarchu|cheyyi|"
    r"alla|badalisu|maadu|badla|kara|naa|bodlao|koro)\b",
    re.I,
)

DRAFT_CORRECTION_INDIC_RE = re.compile(
    r"(नहीं|नाही|बदला|बदलो|गलत|करो|कर\s*दो|हटा|भाव|रेट|"
    r"இல்லை|மாத்து|பண்ணு|தப்பு|வேண்டாம்|விலை|"
    r"కాదు|మార్చు|చేయి|తప్పు|రేటు|"
    r"ಅಲ್ಲ|ಬದಲಿಸು|ಮಾಡು|ತಪ್ಪು|ಬೆಲೆ|"
    r"(?<![\u0980-\u09FF])না(?![\u0980-\u09FF])|বদলাও|ভুল|করো|দাম)"
)

POST_SAVE_AMEND_LATIN_RE = re.compile(
    r"\b(hona\s+tha|make\s+it|instead|galat|wrong|update|edit|replace|change|"
    r"kar\s*do|kardo|karo|badlo|badla|rate|price|bhav|nahi|nahin|"
    r"maathu|maarchu|badalisu|bodlao)\b",
    re.I,
)

POST_SAVE_AMEND_INDIC_RE = re.compile(
    r"(गलत|बदलो|बदला|होना\s*था|रेट|भाव|"
    r"மாத்து|தப்பு|மாற்று|"
    r"మార్చు|తప్పు|కావాల్సింది|"
    r"ಬದಲಿಸು|ತಪ್ಪು|"
    r"বদলাও|ভুল|সংশোধন)"
)

CANCEL_LATIN_RE = re.compile(
    r"\b(cancel|mat\s+likho|rehne\s+do|chhodo|nahi\s+chahiye|na\s+likho|delete|"
    r"vendaam|vendam|rattu|vaddu|oddu|beda|batil|nako)\b",
    re.I,
)

CANCEL_INDIC_RE = re.compile(
    r"(रद्द|मत\s*लिखो|रहने\s*दो|नहीं\s*चाहिए|नको|राहू\s*दे|"
    r"வேண்டாம்|ரத்து|"
    r"వద్దు|రద్దు|"
    r"ಬೇಡ|ರದ್ದು|"
    r"বাতিল|লাগবে\s*না)"
)

UNDO_LATIN_RE = re.compile(
    r"\b(undo|cancel\s+last|reverse|wapas|thirumbu|venakki|vapas|ferot)\b",
    re.I,
)

UNDO_INDIC_RE = re.compile(r"(वापस|उल्टा|मागे|திரும்ப|వెనక్కి|ವಾಪಸ್|ফেরত)")

PAYMENT_RE = re.compile(
    r"(?:\b(?:paid|payment|received|jama|gave|varavu|kodutha|kudutharu|kottaru|joma|diyeche)\b|"
    r"(?:जमा|दिया|दिले|पेमेंट|வரவு|கொடுத்தார்|கொடுத்த|చెల్లింపు|ఇచ్చారు|జమ|జమా|ಪಾವತಿ|ಜಮಾ|জমা|দিয়েছে|দিয়েছে))",
    re.I,
)

CASH_RE = re.compile(
    r"(?:\b(?:cash|nakad|rokkam|nagadu|nogod)\b|(?:नकद|रोख|ரொக்கம்|నగదు|ನಗದು|নগদ))",
    re.I,
)

CREDIT_RE = re.compile(
    r"(?:\b(?:credit|udhaar|udhar|kadan|appu|udhari|baki)\b|(?:उधार|बाकी|கடன்|అప్పు|అప్పుగా|ಉದ್ರಿ|ಉದಾರಿ|বাকি))",
    re.I,
)

GREETING_RE = re.compile(
    r"(?:\b(?:hello|hi|namaste|hey|vanakkam|namaskaram|namaskara|nomoshkar)\b|"
    r"(?:नमस्ते|नमस्कार|வணக்கம்|నమస్కారం|ನಮಸ್ಕಾರ|নমস্কার))",
    re.I,
)

LOW_STOCK_RE = re.compile(
    r"(?:\b(?:low\s+stock|running\s+low|reorder|kam\s+hai|stock\s+check|check\s+stock|stock)\b|"
    r"(?:कम\s*स्टॉक|स्टॉक|ஸ்டாக்|స్టాక్|ಸ್ಟಾಕ್|স্টক))",
    re.I,
)

BALANCE_RE = re.compile(
    r"(?:\b(?:balance|owe|due|khata|baaki|hisaab|collect|kadan|appu|udhari|baki|evlo|entha|eshtu|kiti|koto)\b|"
    r"(?:बाकी|बकाया|खाता|हिसाब|பாக்கி|బాకీ|బకాయి|ಬಾಕಿ|বাকি|বকেয়া|कितना|எவ்வளவு|ఎంత|ಎಷ್ಟು|কত))",
    re.I,
)

_UNIT_TOKENS = (
    r"kilos?|kgs?|kilograms?|litres?|liters?|ltr|l|bags?|bori|packets?|pkt|"
    r"किलो|किलोग्राम|किग्रा|लीटर|लिटर|बोरी|"
    r"கிலோ|லிட்டர்|"
    r"కిలోలు?|కిలోల|లీటర్లు?|లీటర్ల|"
    r"ಕೆಜಿ|ಕಿಲೋ|ಲೀಟರ್|"
    r"কেজি|কিলো|লিটার"
)

_STOP_WORDS = (
    r"and|aur|on|for|to|credit|cash|udhaar|rokkam|kadan|ezhudhu|pannu|podu|hona|par|make|kar|kardo|"
    r"ko|se|ka|ki|ke|mein|paid|payment|jama|write|add|give|"
    r"और|को|से|का|की|के|में|उधार|नकद|रोख|आणि|साठी|लिखो|लिख|दे|दो|लिहा|"
    r"மற்றும்|கடன்|ரொக்கம்|இல்லை|எழுது|போடு|"
    r"మరియు|కోసం|అప్పుగా|అప్పు|నగదు|కాదు|రాయి|"
    r"ಮತ್ತು|ಗೆ|ಉದ್ರಿ|ಉದಾರಿ|ನಗದು|ಬೇಡ|ಬರೆ|"
    r"এবং|আর|জন্য|বাকি|নগদ|না|লেখো"
)

LINE_PATTERN_QTY_FIRST = re.compile(
    rf"(\d+(?:\.\d+)?)\s*({_UNIT_TOKENS})?\s*(?:of\s+)?([a-zA-Z\u0900-\u0DFF\s]{{2,35}}?)(?=\s+(?:{_STOP_WORDS})(?:\s|$)|[,.।]|$)",
    re.I,
)

LINE_PATTERN_ITEM_FIRST = re.compile(
    rf"([a-zA-Z\u0900-\u0DFF\s]{{2,30}}?)\s+(\d+(?:\.\d+)?)\s*({_UNIT_TOKENS})(?=\s+(?:{_STOP_WORDS})(?:\s|$)|[,.।]|$)",
    re.I,
)


def normalize_lang(language: str) -> str:
    lang = (language or "en").lower()
    if lang == "hinglish":
        return "hi"
    if lang == "tanglish":
        return "ta"
    return lang if lang in {"en", "hi", "ta", "te", "kn", "mr", "bn"} else "en"


def normalize_multilingual_text(text: str) -> str:
    """Translate native Indic digits and spoken number words across 7 Indian languages to ASCII digits."""
    out = text.translate(_INDIC_DIGIT_TRANS)
    for word, digit in sorted(_LATIN_NUMBERS.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"\b{re.escape(word)}\b", digit, out, flags=re.I)
    for word, digit in sorted(_INDIC_NUMBERS.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"(^|\s){re.escape(word)}(?=\s|$|[,.])", rf"\g<1>{digit}", out)
    return out


def strip_wrong_old_clauses(text: str) -> str:
    """Remove mistaken 'old value' fragments across languages so intended target numbers win."""
    cleaned = re.sub(
        rf"\bpar\s+\d+(?:\.\d+)?(?:\s*(?:{_UNIT_TOKENS}|rupees|rs))?(?:\s+(?:hi|hai|tha|likh\s+diya|likha|bhi))?\b",
        " ",
        text,
        flags=re.I,
    )
    cleaned = re.sub(
        rf"(^|\s)\d+(?:\.\d+)?(?:\s*(?:{_UNIT_TOKENS}))?\s*(?:nahi|nahin|galat|wrong|नहीं|नाही|இல்லை|కాదు|ಅಲ್ಲ|না)(?=\s|$|[,.])",
        " ",
        cleaned,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", cleaned).strip()


_MESSAGES: dict[str, dict[str, str]] = {
    "ready": {
        "en": "Ready. Tap and speak your ledger entry, payment, or stock check.",
        "hi": "तैयार हूँ। बोलिए — उधार, पेमेंट या स्टॉक लिखें।",
        "ta": "தயார். வரவு, கடன் அல்லது ஸ்டாக் சொல்லுங்கள்.",
        "te": "సిద్ధంగా ఉంది. ఖాతా, చెల్లింపు లేదా స్టాక్ చెప్పండి.",
        "kn": "ಸಿದ್ಧವಾಗಿದೆ. ಉದ್ರಿ, ಪಾವತಿ ಅಥವಾ ಸ್ಟಾಕ್ ಹೇಳಿ.",
        "mr": "तयार आहे. उधार, पेमेंट किंवा स्टॉक सांगा.",
        "bn": "প্রস্তুত। বাকি, জমা বা স্টক বলুন।",
    },
    "namaste": {
        "en": "Namaste! Tell me a sale, payment received, customer balance, or low stock question.",
        "hi": "नमस्ते! बोलिए — उधार, पेमेंट, खाता बाकी या कम स्टॉक पूछें।",
        "ta": "வணக்கம்! கடன், வரவு, பாக்கி அல்லது ஸ்டாக் பற்றி சொல்லுங்கள்.",
        "te": "నమస్కారం! అప్పు, చెల్లింపు, బాకీ లేదా స్టాక్ గురించి చెప్పండి.",
        "kn": "ನಮಸ್ಕಾರ! ಉದ್ರಿ, ಜಮಾ, ಬಾಕಿ ಅಥವಾ ಸ್ಟಾಕ್ ಬಗ್ಗೆ ಹೇಳಿ.",
        "mr": "नमस्कार! उधार, पेमेंट, बाकी किंवा स्टॉक सांगा.",
        "bn": "নমস্কার! বাকি, জমা, বকেয়া বা স্টক বলুন।",
    },
    "cancelled_unsaved": {
        "en": "Cancelled. Nothing was saved.",
        "hi": "रद्द कर दिया। कुछ भी सेव नहीं हुआ।",
        "ta": "ரத்து செய்யப்பட்டது. எதுவும் சேமிக்கப்படவில்லை.",
        "te": "రద్దు చేయబడింది. ఏదీ సేవ్ కాలేదు.",
        "kn": "ರದ್ದುಗೊಳಿಸಲಾಗಿದೆ. ಏನೂ ಉಳಿಸಲಾಗಿಲ್ಲ.",
        "mr": "रद्द केले. काहीही सेव्ह केले नाही.",
        "bn": "বাতিল করা হয়েছে। কিছুই সেভ হয়নি।",
    },
    "already_cancelled": {
        "en": "That recent entry for {party} is already cancelled.",
        "hi": "{party} की यह एंट्री पहले से रद्द है।",
        "ta": "{party} அவர்களின் இந்த பதிவு ஏற்கனவே ரத்து செய்யப்பட்டது.",
        "te": "{party} యొక్క ఈ ఎంట్రీ ఇప్పటికే రద్దు చేయబడింది.",
        "kn": "{party} ಅವರ ಈ ನಮೂದು ಈಗಾಗಲೇ ರದ್ದುಗೊಂಡಿದೆ.",
        "mr": "{party} ची ही नोंद आधीच रद्द झाली आहे.",
        "bn": "{party}-এর এই এন্ট্রি আগেই বাতিল হয়েছে।",
    },
    "no_active_cancel": {
        "en": "There is no active entry for {party} to cancel.",
        "hi": "{party} की कोई सक्रिय एंट्री रद्द करने के लिए नहीं है।",
        "ta": "{party} க்கு ரத்து செய்ய செயலில் உள்ள பதிவு இல்லை.",
        "te": "{party} కు రద్దు చేయడానికి యాక్టివ్ ఎంట్రీ లేదు.",
        "kn": "{party} ಅವರಿಗೆ ರದ್ದುಗೊಳಿಸಲು ಯಾವುದೇ ನಮೂದು ಇಲ್ಲ.",
        "mr": "{party} ची रद्द करण्यासाठी कोणतीही सक्रिय नोंद नाही.",
        "bn": "{party}-এর বাতিল করার মতো কোনো সক্রিয় এন্ট্রি নেই।",
    },
    "no_saved_to_cancel": {
        "en": "There is no active saved entry to cancel.",
        "hi": "रद्द करने के लिए कोई सक्रिय एंट्री नहीं है।",
        "ta": "ரத்து செய்ய எந்த பதிவும் இல்லை.",
        "te": "రద్దు చేయడానికి యాక్టివ్ ఎంట్రీ లేదు.",
        "kn": "ರದ್ದುಗೊಳಿಸಲು ಯಾವುದೇ ಸಕ್ರಿಯ ನಮೂದು ಇಲ್ಲ.",
        "mr": "रद्द करण्यासाठी कोणतीही सक्रिय नोंद नाही.",
        "bn": "বাতিল করার মতো কোনো সক্রিয় এন্ট্রি নেই।",
    },
    "no_saved_to_amend": {
        "en": "I couldn't find an active saved entry to update.",
        "hi": "बदलने के लिए कोई सक्रिय सेव एंट्री नहीं मिली।",
        "ta": "மாற்ற வேண்டிய சேமித்த பதிவு கிடைக்கவில்லை.",
        "te": "మార్చడానికి సేవ్ చేసిన ఎంట్రీ దొరకలేదు.",
        "kn": "ಬದಲಾಯಿಸಲು ಉಳಿಸಿದ ನಮೂದು ಕಂಡುಬಂದಿಲ್ಲ.",
        "mr": "बदलण्यासाठी सेव्ह केलेली नोंद सापडली नाही.",
        "bn": "আপডেট করার মতো কোনো সেভ করা এন্ট্রি পাওয়া যায়নি।",
    },
    "ask_party": {
        "en": "Got the items. Which customer is this for?",
        "hi": "सामान समझ गया। यह किस ग्राहक के लिए है?",
        "ta": "பொருட்கள் குறிக்கப்பட்டது. எந்த வாடிக்கையாளருக்கு?",
        "te": "సరుకులు తీసుకున్నాను. ఏ కస్టమర్ కోసం?",
        "kn": "ಸಾಮಾನು ಗುರುತಿಸಲಾಗಿದೆ. ಯಾವ ಗ್ರಾಹಕರಿಗೆ?",
        "mr": "माल समजला. कोणत्या ग्राहकासाठी आहे?",
        "bn": "জিনিসগুলো বুঝেছি। এটি কোন গ্রাহকের জন্য?",
    },
    "ask_items": {
        "en": "Got it, {party}. How much or which items would you like to add?",
        "hi": "ठीक है, {party}। कौन-सा सामान या कितनी रकम लिखनी है?",
        "ta": "சரி, {party}. என்ன பொருள் அல்லது எவ்வளவு தொகை?",
        "te": "సరే, {party}. ఏ సరుకులు లేదా ఎంత మొత్తం?",
        "kn": "ಸರಿ, {party}. ಯಾವ ಸಾಮಾನು ಅಥವಾ ಎಷ್ಟು ಮೊತ್ತ?",
        "mr": "ठीक आहे, {party}. कोणता माल किंवा किती रक्कम?",
        "bn": "ঠিক আছে, {party}। কী জিনিস বা কত টাকা লিখতে হবে?",
    },
    "ask_help": {
        "en": "Please tell me the customer name, items or amount — for example: 10 kg rice for Ramesh, or check low stock.",
        "hi": "कृपया ग्राहक का नाम, सामान या रकम बोलें — जैसे: रमेश को 10 किलो चावल।",
        "ta": "வாடிக்கையாளர் பெயர், பொருள் அல்லது தொகையை சொல்லுங்கள்.",
        "te": "దయచేసి కస్టమర్ పేరు, సరుకు లేదా మొత్తం చెప్పండి.",
        "kn": "ದಯವಿಟ್ಟು ಗ್ರಾಹಕರ ಹೆಸರು, ಸಾಮಾನು ಅಥವಾ ಮೊತ್ತ ಹೇಳಿ.",
        "mr": "कृपया ग्राहकाचे नाव, माल किंवा रक्कम सांगा.",
        "bn": "অনুগ্রহ করে গ্রাহকের নাম, জিনিস বা টাকার অঙ্ক বলুন।",
    },
    "updating_prefix": {
        "en": "Updating earlier entry: ",
        "hi": "पुरानी एंट्री बदल रहे हैं: ",
        "ta": "முந்தைய பதிவை மாற்றுகிறோம்: ",
        "te": "మునుపటి ఎంట్రీని మారుస్తున్నాము: ",
        "kn": "ಹಿಂದಿನ ನಮೂದನ್ನು ಬದಲಾಯಿಸಲಾಗುತ್ತಿದೆ: ",
        "mr": "पूर्वीची नोंद बदलत आहोत: ",
        "bn": "আগের এন্ট্রি আপডেট করা হচ্ছে: ",
    },
    "entry_saved": {
        "en": "Entry saved for {party}. Invoice {inv} sent on WhatsApp.",
        "hi": "{party} की एंट्री सेव हो गई। बिल {inv} WhatsApp पर भेज दिया।",
        "ta": "{party} பதிவு சேமிக்கப்பட்டது. பில் {inv} WhatsApp-ல் அனுப்பப்பட்டது.",
        "te": "{party} ఎంట్రీ సేవ్ అయింది. బిల్లు {inv} WhatsAppలో పంపబడింది.",
        "kn": "{party} ನಮೂದು ಉಳಿಸಲಾಗಿದೆ. ಬಿಲ್ {inv} WhatsApp ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
        "mr": "{party} ची नोंद सेव्ह झाली. बिल {inv} WhatsApp वर पाठवले.",
        "bn": "{party}-এর এন্ট্রি সেভ হয়েছে। বিল {inv} WhatsApp-এ পাঠানো হয়েছে।",
    },
    "entry_updated": {
        "en": "Entry updated for {party}. Invoice {inv} sent on WhatsApp.",
        "hi": "{party} की एंट्री अपडेट हो गई। नया बिल {inv} WhatsApp पर भेज दिया।",
        "ta": "{party} பதிவு மாற்றப்பட்டது. புதிய பில் {inv} WhatsApp-ல் அனுப்பப்பட்டது.",
        "te": "{party} ఎంట్రీ అప్డేట్ అయింది. కొత్త బిల్లు {inv} WhatsAppలో పంపబడింది.",
        "kn": "{party} ನಮೂದು ಅಪ್ಡೇಟ್ ಆಗಿದೆ. ಹೊಸ ಬಿಲ್ {inv} WhatsApp ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
        "mr": "{party} ची नोंद अपडेट झाली. नवीन बिल {inv} WhatsApp वर पाठवले.",
        "bn": "{party}-এর এন্ট্রি আপডেট হয়েছে। নতুন বিল {inv} WhatsApp-এ পাঠানো হয়েছে।",
    },
    "entry_reversed": {
        "en": "Cancelled. {party} balance is now {balance}.",
        "hi": "रद्द हो गया। {party} का बाकी अब {balance} है।",
        "ta": "ரத்து செய்யப்பட்டது. {party} பாக்கி இப்போது {balance}.",
        "te": "రద్దు చేయబడింది. {party} బాకీ ఇప్పుడు {balance}.",
        "kn": "ರದ್ದುಗೊಳಿಸಲಾಗಿದೆ. {party} ಬಾಕಿ ಈಗ {balance}.",
        "mr": "रद्द झाले. {party} ची बाकी आता {balance} आहे.",
        "bn": "বাতিল হয়েছে। {party}-এর বকেয়া এখন {balance}।",
    },
}


def localized_phrase(language: str, key: str, **kwargs: str) -> str:
    """Return localized response string for the active language, falling back safely to English."""
    lang = normalize_lang(language)
    template = _MESSAGES.get(key, {}).get(lang) or _MESSAGES.get(key, {}).get("en", "")
    return template.format(**kwargs) if kwargs else template


_STANDALONE_CORRECTION_LATIN_RE = re.compile(
    r"\b(make\s+it|change|nahi|nahin|instead|actually|galat|wrong|update|edit|replace|"
    r"badlo|badla|maathu|maarchu|badalisu|bodlao|illa\s+illa|no,)\b",
    re.I,
)

_STANDALONE_CORRECTION_INDIC_RE = re.compile(
    r"(नहीं|नाही|बदला|बदलो|गलत|இல்லை|மாத்து|தப்பு|కాదు|మార్చు|తప్పు|ಅಲ್ಲ|ಬದಲಿಸು|ತಪ್ಪು|"
    r"(?<![\u0980-\u09FF])না(?![\u0980-\u09FF])|বদলাও|ভুল)"
)


def classify_utterance_intent(text: str) -> str:
    """Deterministic multilingual intent classifier across all 7 Indian languages + Hinglish/Tanglish."""
    from ledgerai.guardrails.sanity import is_low_confidence_audio

    if is_low_confidence_audio(text):
        return "unclear"
    norm = normalize_multilingual_text(text)
    low = norm.lower().strip()

    if UNDO_LATIN_RE.search(low) or UNDO_INDIC_RE.search(norm) or (
        (CANCEL_LATIN_RE.search(low) or CANCEL_INDIC_RE.search(norm)) and not re.search(r"\d", low)
    ):
        return "reverse_transaction"
    if (
        _STANDALONE_CORRECTION_LATIN_RE.search(low)
        or _STANDALONE_CORRECTION_INDIC_RE.search(norm)
    ) and not re.search(r"\b(add|put|give)\b", low):
        return "correction"
    if LOW_STOCK_RE.search(low) and not re.search(r"\d", low):
        return "check_stock"
    if PAYMENT_RE.search(norm):
        return "payment_received"
    if (
        BALANCE_RE.search(low)
        and not re.search(r"\d", low)
        and not any(w in low for w in ("add", "give", "sold"))
    ):
        return "get_credit_status"
    if CASH_RE.search(norm):
        return "cash_sale"
    if CREDIT_RE.search(norm) or re.search(r"\d", low):
        return "credit_sale"
    return "unclear"
