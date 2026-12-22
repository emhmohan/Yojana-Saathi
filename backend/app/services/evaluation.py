"""Accuracy test on labelled sample data.

Expected answers are written by hand from the published conditions, independently of the
rule data. The documents are generated (typed, clean) images, so real photographs will
score lower. Gemini extraction is left out so the result is repeatable.
"""
import io

from PIL import Image, ImageDraw, ImageFont

from ..db import get_db
from . import eligibility, extract, ocr, rag

FARMER = {"age": 30, "occupation": "farmer", "land_hectares": 1.5, "is_income_tax_payer": False, "is_govt_employee": False, "has_bank_account": True}
SC_STUDENT = {"age": 20, "gender": "female", "occupation": "student", "education_level": "undergraduate", "category": "sc", "annual_income": 180000, "state": "Tamil Nadu", "studied_govt_school": True}

ELIGIBILITY = [
    ("Small farmer", FARMER, "pm-kisan", "eligible"),
    ("Small farmer", FARMER, "pm-kisan-maandhan", "eligible"),
    ("Small farmer", FARMER, "post-matric-sc", "ineligible"),
    ("Farmer aged 45", {**FARMER, "age": 45}, "pm-kisan-maandhan", "ineligible"),
    ("Farmer paying income tax", {**FARMER, "is_income_tax_payer": True}, "pm-kisan", "ineligible"),
    ("Farmer, tax status unknown", {k: v for k, v in FARMER.items() if k != "is_income_tax_payer"}, "pm-kisan", "potentially_eligible"),
    ("SC woman student", SC_STUDENT, "post-matric-sc", "eligible"),
    ("SC woman student", SC_STUDENT, "post-matric-st", "ineligible"),
    ("SC woman student", SC_STUDENT, "tn-pudhumai-penn", "eligible"),
    ("SC woman student", SC_STUDENT, "tn-tamil-pudhalvan", "ineligible"),
    ("Student above income limit", {**SC_STUDENT, "annual_income": 300000}, "post-matric-sc", "ineligible"),
    ("Student, income unknown", {k: v for k, v in SC_STUDENT.items() if k != "annual_income"}, "post-matric-sc", "potentially_eligible"),
    ("Student from Kerala", {**SC_STUDENT, "state": "Kerala"}, "tn-pudhumai-penn", "ineligible"),
    ("Age 72", {"age": 72}, "pm-jay", "eligible"),
    ("Age 40, list unknown", {"age": 40}, "pm-jay", "potentially_eligible"),
    ("Girl aged 6", {"age": 6, "gender": "female"}, "sukanya-samriddhi", "eligible"),
    ("Girl aged 14", {"age": 14, "gender": "female"}, "sukanya-samriddhi", "ineligible"),
    ("No bank account", {"age": 25, "has_bank_account": False}, "pm-jan-dhan", "eligible"),
    ("Woman entrepreneur", {"age": 30, "gender": "female", "occupation": "entrepreneur"}, "stand-up-india", "eligible"),
    ("General category man", {"age": 30, "gender": "male", "category": "general", "occupation": "entrepreneur"}, "stand-up-india", "ineligible"),
]

DOCUMENTS = [
    (["INCOME CERTIFICATE", "Name: Ravi Kumar", "Annual family income: Rs. 180000"], "income_certificate", {"annual_income": 180000}),
    (["INCOME CERTIFICATE", "Total annual income of the family Rs 96,000"], "income_certificate", {"annual_income": 96000}),
    (["COMMUNITY CERTIFICATE", "Name: Meena Devi", "belongs to Scheduled Caste community"], "caste_certificate", {"category": "sc"}),
    (["CASTE CERTIFICATE", "The holder belongs to a Backward Class"], "caste_certificate", {"category": "obc"}),
    (["STATEMENT OF MARKS", "Marks obtained 432 of 500", "Percentage: 86.4"], "marksheet", {"marks_percent": 86.4}),
    (["LAND RECORD (PATTA)", "Survey number 114/2", "Extent 1.25 hectare"], "land_record", {"land_hectares": 1.25}),
    (["Government of India", "Aadhaar", "DOB: 05/03/2004", "FEMALE"], "aadhaar", {"gender": "female"}),
]

SEARCH = [
    ("money for farmers every year", "pm-kisan"),
    ("scholarship for scheduled caste college students", "post-matric-sc"),
    ("loan for a small shop business", "pm-mudra"),
    ("free gas connection for poor women", "pm-ujjwala"),
    ("hospital treatment insurance for elderly", "pm-jay"),
    ("savings account for my baby girl", "sukanya-samriddhi"),
    ("help to build a house in the city", "pmay-urban"),
    ("loan for street vendors", "pm-svanidhi"),
    ("open a bank account with no money", "pm-jan-dhan"),
    ("training and tools for traditional craftsmen", "pm-vishwakarma"),
]


def _image(lines):
    image = Image.new("RGB", (1600, 120 + 110 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((60, 60 + i * 110), line, fill="black", font=ImageFont.load_default(size=56))
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def _section(name, outcomes):
    passed = sum(1 for ok, _ in outcomes if ok)
    return {"name": name, "passed": passed, "total": len(outcomes), "failures": [detail for ok, detail in outcomes if not ok]}


def run():
    schemes = {s["slug"]: s for s in get_db().schemes.find()}

    rules = []
    for who, profile, slug, expected in ELIGIBILITY:
        got = eligibility.evaluate_scheme(schemes[slug], profile)["status"] if slug in schemes else "missing"
        rules.append((got == expected, f"{who}, {slug}: expected {expected}, got {got}"))

    kinds, fields = [], []
    for lines, kind, expected in DOCUMENTS:
        text, _ = ocr.read_text(_image(lines), False)
        got_kind = extract.classify(text)
        kinds.append((got_kind == kind, f"{lines[0]}: read as {got_kind}"))
        found = extract.extract_fields(text, kind)
        fields += [(found.get(k) == v, f"{lines[0]}: {k} read as {found.get(k)}, expected {v}") for k, v in expected.items()]

    search = []
    for query, slug in SEARCH:
        top = list(dict.fromkeys(h["slug"] for h in rag.retrieve(query, k=12)))[:5]
        search.append((slug in top, f"'{query}': {slug} not in top 5"))

    return {
        "search_mode": rag.mode(),
        "sections": [
            _section("Eligibility decisions", rules),
            _section("Document type recognition", kinds),
            _section("Values read from documents", fields),
            _section("Search finds the scheme in the top 5", search),
        ],
    }
