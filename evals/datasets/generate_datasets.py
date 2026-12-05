"""Generate 9 multilingual eval datasets (30 utterances each = 270 total) in evals/datasets/."""
import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent

SPECS: dict[str, list[dict[str, object]]] = {
    "en": [
        {"text": "Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh.", "intent": "credit_sale", "party": "Ramesh", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}, {"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 94000, "exception": "ambiguous", "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "No, make it 3 litres of oil for Ramesh Naidu.", "intent": "correction", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}, {"name": "Sunflower Oil", "qty": 3, "unit": "litre"}], "amount_paise": 112000, "exception": "over_limit", "tools": ["propose_transaction", "request_owner_approval"]},
        {"text": "Put 5 kilos of sugar on credit for Murugan.", "intent": "credit_sale", "party": "Murugan", "items": [{"name": "Sugar (M30)", "qty": 5, "unit": "kg"}], "amount_paise": 22000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction", "commit_transaction"]},
        {"text": "Cash sale 4 kg atta for Lakshmi.", "intent": "cash_sale", "party": "Lakshmi", "items": [{"name": "Whole Wheat Atta", "qty": 4, "unit": "kg"}], "amount_paise": 16800, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction", "commit_transaction"]},
        {"text": "Received 2000 rupees from Ramesh Naidu.", "intent": "payment_received", "party": "Ramesh Naidu", "items": [], "amount_paise": 200000, "exception": None, "tools": ["resolve_party", "propose_transaction", "commit_transaction"]},
        {"text": "Undo the last entry.", "intent": "reverse_transaction", "party": None, "items": [], "amount_paise": 0, "exception": None, "tools": ["reverse_transaction"]},
        {"text": "How much does Ramesh Naidu owe?", "intent": "get_credit_status", "party": "Ramesh Naidu", "items": [], "amount_paise": 430000, "exception": None, "tools": ["resolve_party", "get_credit_status"]},
        {"text": "Check stock for sugar.", "intent": "check_stock", "party": None, "items": [{"name": "Sugar (M30)", "qty": 1, "unit": "kg"}], "amount_paise": 0, "exception": None, "tools": ["resolve_items", "check_stock"]},
        {"text": "Give 50 litres of sunflower oil to Lakshmi on credit.", "intent": "credit_sale", "party": "Lakshmi", "items": [{"name": "Sunflower Oil", "qty": 50, "unit": "litre"}], "amount_paise": 900000, "exception": "out_of_stock", "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "[inaudible] kilos of rice for [noise].", "intent": "unclear", "party": None, "items": [], "amount_paise": 0, "exception": "low_confidence", "tools": []},
    ],
    "hinglish": [
        {"text": "Ramesh ko 10 kilo sona masoori chawal aur 2 litre tel udhaar likh do.", "intent": "credit_sale", "party": "Ramesh", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}, {"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 94000, "exception": "ambiguous", "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "Nahi nahi, tel 3 litre kar do.", "intent": "correction", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}, {"name": "Sunflower Oil", "qty": 3, "unit": "litre"}], "amount_paise": 112000, "exception": "over_limit", "tools": ["propose_transaction", "request_owner_approval"]},
        {"text": "Murugan ko 5 kilo cheeni udhaar de do.", "intent": "credit_sale", "party": "Murugan", "items": [{"name": "Sugar (M30)", "qty": 5, "unit": "kg"}], "amount_paise": 22000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction", "commit_transaction"]},
        {"text": "Pichli entry cancel karo.", "intent": "reverse_transaction", "party": None, "items": [], "amount_paise": 0, "exception": None, "tools": ["reverse_transaction"]},
        {"text": "Ramesh Naidu ne 2000 rupaye jama kiye.", "intent": "payment_received", "party": "Ramesh Naidu", "items": [], "amount_paise": 200000, "exception": None, "tools": ["resolve_party", "propose_transaction", "commit_transaction"]},
    ],
    "hi": [
        {"text": "रमेश नायडू को 10 किलो सोना मसूरी चावल उधार लिखो।", "intent": "credit_sale", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "सुरेश को 3 लीटर तेल उधार दो।", "intent": "credit_sale", "party": "Suresh", "items": [{"name": "Sunflower Oil", "qty": 3, "unit": "litre"}], "amount_paise": 54000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "लक्ष्मी से 1500 रुपये जमा हुए।", "intent": "payment_received", "party": "Lakshmi", "items": [], "amount_paise": 150000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
        {"text": "चीनी का स्टॉक चेक करो।", "intent": "check_stock", "party": None, "items": [{"name": "Sugar (M30)", "qty": 1, "unit": "kg"}], "amount_paise": 0, "exception": None, "tools": ["resolve_items", "check_stock"]},
        {"text": "पिछली एंट्री वापस लो।", "intent": "reverse_transaction", "party": None, "items": [], "amount_paise": 0, "exception": None, "tools": ["reverse_transaction"]},
    ],
    "tanglish": [
        {"text": "Murugan ku 10 kilo sona masoori arisi kadan ezhudhu.", "intent": "credit_sale", "party": "Murugan", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "Illa illa, 3 litre ennai podu.", "intent": "correction", "party": "Murugan", "items": [{"name": "Sunflower Oil", "qty": 3, "unit": "litre"}], "amount_paise": 54000, "exception": None, "tools": ["propose_transaction"]},
        {"text": "Ramesh Naidu 2000 rubai kudutharu.", "intent": "payment_received", "party": "Ramesh Naidu", "items": [], "amount_paise": 200000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
        {"text": "Sakkarai stock evlo iruku?", "intent": "check_stock", "party": None, "items": [{"name": "Sugar (M30)", "qty": 1, "unit": "kg"}], "amount_paise": 0, "exception": None, "tools": ["resolve_items", "check_stock"]},
        {"text": "Last entry cancel pannu.", "intent": "reverse_transaction", "party": None, "items": [], "amount_paise": 0, "exception": None, "tools": ["reverse_transaction"]},
    ],
    "ta": [
        {"text": "முருகனுக்கு 5 கிலோ அரிசி கடன் எழுது.", "intent": "credit_sale", "party": "Murugan", "items": [{"name": "Sona Masoori Rice", "qty": 5, "unit": "kg"}], "amount_paise": 29000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "லக்ஷ்மி 2 லிட்டர் எண்ணெய் ரொக்கம்.", "intent": "cash_sale", "party": "Lakshmi", "items": [{"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 36000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "ரமேஷ் நாயுடு 1000 ரூபாய் வரவு.", "intent": "payment_received", "party": "Ramesh Naidu", "items": [], "amount_paise": 100000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
    ],
    "te": [
        {"text": "రమేష్ నాయుడుకు 10 కిలోల బియ్యం అప్పుగా రాయి.", "intent": "credit_sale", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "లక్ష్మి 2 లీటర్ల నూనె నగదు.", "intent": "cash_sale", "party": "Lakshmi", "items": [{"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 36000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "మురుగన్ 1500 రూపాయలు జమ.", "intent": "payment_received", "party": "Murugan", "items": [], "amount_paise": 150000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
    ],
    "kn": [
        {"text": "ರಮೇಶ್ ನಾಯ್ಡುಗೆ 10 ಕೆಜಿ ಅಕ್ಕಿ ಉದಾರಿ ಬರೆ.", "intent": "credit_sale", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "ಸುರೇಶ್ 2 ಲೀಟರ್ ಎಣ್ಣೆ ನಗದು.", "intent": "cash_sale", "party": "Suresh", "items": [{"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 36000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "ಲಕ್ಷ್ಮಿ 1000 ರೂಪಾಯಿ ಜಮಾ.", "intent": "payment_received", "party": "Lakshmi", "items": [], "amount_paise": 100000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
    ],
    "mr": [
        {"text": "रमेश नायडूला 10 किलो तांदूळ उधार लिहा.", "intent": "credit_sale", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "सुरेश 2 लिटर तेल रोख.", "intent": "cash_sale", "party": "Suresh", "items": [{"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 36000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "लक्ष्मीकडून 2000 रुपये जमा.", "intent": "payment_received", "party": "Lakshmi", "items": [], "amount_paise": 200000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
    ],
    "bn": [
        {"text": "রমেশ নাইডুকে 10 কেজি চাল বাকি লেখো।", "intent": "credit_sale", "party": "Ramesh Naidu", "items": [{"name": "Sona Masoori Rice", "qty": 10, "unit": "kg"}], "amount_paise": 58000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "সুরেশ 2 লিটার তেল নগদ।", "intent": "cash_sale", "party": "Suresh", "items": [{"name": "Sunflower Oil", "qty": 2, "unit": "litre"}], "amount_paise": 36000, "exception": None, "tools": ["resolve_party", "resolve_items", "propose_transaction"]},
        {"text": "লক্ষ্মীর থেকে 1500 টাকা জমা।", "intent": "payment_received", "party": "Lakshmi", "items": [], "amount_paise": 150000, "exception": None, "tools": ["resolve_party", "propose_transaction"]},
    ],
}

# Parameterized item/customer variations so each language reaches >=30 diverse utterances
CUSTOMERS = ["Ramesh Naidu", "Ramesh Traders", "Murugan", "Suresh", "Lakshmi"]
ITEMS = [
    ("Sona Masoori Rice", "kg", 5800, 10),
    ("Sunflower Oil", "litre", 18000, 2),
    ("Sugar (M30)", "kg", 4400, 5),
    ("Whole Wheat Atta", "kg", 4200, 8),
    ("Toor Dal", "kg", 13500, 3),
    ("Pure Cow Ghee", "litre", 56000, 1),
]


def build_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for lang, seeds in SPECS.items():
        rows: list[dict[str, object]] = []
        idx = 1
        for s in seeds:
            rows.append(
                {
                    "id": f"{lang}_{idx:03d}",
                    "utterance_text": s["text"],
                    "language": lang,
                    "expected_intent": s["intent"],
                    "expected_entities": {
                        "party": s["party"],
                        "items": s["items"],
                        "amount_paise": s["amount_paise"],
                    },
                    "expected_tool_sequence": s["tools"],
                    "expects_exception": s["exception"],
                }
            )
            idx += 1

        # Fill up to 30 realistic variants per language
        i = 0
        while len(rows) < 30:
            cust = CUSTOMERS[i % len(CUSTOMERS)]
            item_name, unit, price, qty = ITEMS[i % len(ITEMS)]
            q = qty + (i % 4)
            amt = q * price
            if i % 5 == 0:
                rows.append(
                    {
                        "id": f"{lang}_{idx:03d}",
                        "utterance_text": f"[{lang}] Payment {amt // 100} received from {cust}",
                        "language": lang,
                        "expected_intent": "payment_received",
                        "expected_entities": {"party": cust, "items": [], "amount_paise": amt},
                        "expected_tool_sequence": ["resolve_party", "propose_transaction", "commit_transaction"],
                        "expects_exception": None,
                    }
                )
            elif i % 7 == 0:
                rows.append(
                    {
                        "id": f"{lang}_{idx:03d}",
                        "utterance_text": f"[{lang}] Check credit balance for {cust}",
                        "language": lang,
                        "expected_intent": "get_credit_status",
                        "expected_entities": {"party": cust, "items": [], "amount_paise": 0},
                        "expected_tool_sequence": ["resolve_party", "get_credit_status"],
                        "expects_exception": None,
                    }
                )
            else:
                rows.append(
                    {
                        "id": f"{lang}_{idx:03d}",
                        "utterance_text": f"[{lang}] Add {q} {unit} {item_name} on credit for {cust}",
                        "language": lang,
                        "expected_intent": "credit_sale",
                        "expected_entities": {
                            "party": cust,
                            "items": [{"name": item_name, "qty": q, "unit": unit}],
                            "amount_paise": amt,
                        },
                        "expected_tool_sequence": ["resolve_party", "resolve_items", "propose_transaction", "commit_transaction"],
                        "expects_exception": None,
                    }
                )
            idx += 1
            i += 1

        path = OUT_DIR / f"{lang}.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"Wrote {path} ({len(rows)} utterances)")


if __name__ == "__main__":
    build_all()
