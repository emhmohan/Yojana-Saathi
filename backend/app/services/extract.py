"""Rule-based NLP over OCR text: classify the document and pull out profile fields.

Aadhaar and PAN numbers are masked before anything is stored.
"""
import re
from datetime import date

KEYWORDS = {
    "income_certificate": ["income certificate", "annual income", "annual family income", "வருமான"],
    "caste_certificate": ["caste certificate", "community certificate", "scheduled caste", "scheduled tribe", "backward class", "சாதி"],
    "marksheet": ["marksheet", "mark sheet", "statement of marks", "percentage", "marks obtained"],
    "pan": ["permanent account number", "income tax department"],
    "bank_passbook": ["passbook", "ifsc", "account no", "savings account"],
    "land_record": ["land record", "patta", "khasra", "survey number", "hectare"],
    "ration_card": ["ration card", "below poverty"],
    "disability_certificate": ["disability certificate", "percentage of disability", "udid"],
    "domicile": ["domicile", "residence certificate", "nativity"],
    "aadhaar": ["aadhaar", "unique identification authority", "government of india"],
}

AADHAAR_RE = re.compile(r"\b(\d{4})[ -]?(\d{4})[ -]?(\d{4})\b")
PAN_RE = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b")


def classify(text):
    low = text.lower()
    scores = {doc: sum(k in low for k in words) for doc, words in KEYWORDS.items()}
    if PAN_RE.search(text):
        scores["pan"] += 2
    if AADHAAR_RE.search(text):
        scores["aadhaar"] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"


def mask(text):
    text = AADHAAR_RE.sub(lambda m: f"XXXX XXXX {m.group(3)}", text)
    return PAN_RE.sub(lambda m: f"XXXXX{m.group(2)}X", text)


def expiry_date(text):
    """ISO date after 'valid until' and similar, or None."""
    m = re.search(r"(?:valid (?:up ?to|until|till)|expiry date|date of expiry)\D{0,10}(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", text.lower())
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return None


def extract_fields(text, doc_type=None):
    """Returns only the profile fields that were clearly found."""
    doc_type = doc_type or classify(text)
    low = text.lower()
    fields = {}

    m = re.search(r"(?:annual|family|total)[^\n]{0,40}?income[^\d\n]{0,40}?(?:rs\.?|inr|₹)?\s*([\d,]{4,})", low)
    if m:
        fields["annual_income"] = int(m.group(1).replace(",", ""))

    if "annual_income" not in fields:  # Tamil certificates
        m = re.search(r"வருமானம்[^\d\n]{0,40}?([\d,]{4,})", text)
        if m:
            fields["annual_income"] = int(m.group(1).replace(",", ""))

    m = re.search(r"(?:dob|date of birth)\D{0,10}(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", low)
    if m:
        try:
            born = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            today = date.today()
            age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
            if 0 <= age <= 120:
                fields["age"] = age
        except ValueError:
            pass

    if re.search(r"\bfemale\b", low):
        fields["gender"] = "female"
    elif re.search(r"\bmale\b", low):
        fields["gender"] = "male"

    if doc_type == "caste_certificate":
        if "scheduled caste" in low:
            fields["category"] = "sc"
        elif "scheduled tribe" in low:
            fields["category"] = "st"
        elif "backward class" in low:
            fields["category"] = "obc"

    if doc_type == "marksheet":
        m = re.search(r"percentage\D{0,15}(\d{2}(?:\.\d+)?)", low)
        if m:
            fields["marks_percent"] = float(m.group(1))

    if doc_type == "land_record":
        m = re.search(r"(\d+(?:\.\d+)?)\s*hectare", low)
        if m:
            fields["land_hectares"] = float(m.group(1))

    m = re.search(r"\bname\s*[:\-]\s*([A-Za-z][A-Za-z .]{2,60})", text, re.IGNORECASE)
    if m:
        fields["full_name"] = m.group(1).strip()

    return fields
