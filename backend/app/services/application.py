"""Application pack: everything needed to fill the official form for one scheme.

Facts (details, documents, steps) come from the database and fixed text.
Gemini only writes the letter; a template is used when it is unavailable.
"""
from . import gemini

# (why it is asked, where to get it, what to check on the file)
DOC_GUIDE = {
    "aadhaar": ("Proves identity and links the benefit to you.", "Aadhaar enrolment centre, or download from the UIDAI website.", "Name and date of birth match your other papers."),
    "pan": ("Used for loans and financial checks.", "Apply online or at a PAN service centre.", "Name matches your Aadhaar."),
    "income_certificate": ("Shows the family is within the income limit.", "Revenue office or your state's e-Sevai / e-District service.", "Income amount is visible and the certificate is still valid."),
    "caste_certificate": ("Shows the community category.", "Revenue office or your state's e-Sevai / e-District service.", "Community name, your name and the seal are readable."),
    "marksheet": ("Shows your education and marks.", "Your school, college or examination board.", "All subjects, totals and your register number are visible."),
    "bank_passbook": ("The benefit is paid into this account.", "Your bank branch.", "Account holder name, account number and IFSC code are readable."),
    "land_record": ("Shows you hold cultivable land.", "Village office or your state's land records website.", "Survey number, area and owner name are visible."),
    "ration_card": ("Shows household members and economic status.", "Civil supplies office or your state's public distribution website.", "All family members are listed."),
    "disability_certificate": ("Proves disability for related benefits.", "Government medical board, or the UDID portal.", "Disability percentage is visible."),
    "domicile": ("Shows you live in the state.", "Revenue office or e-District service.", "Current address is shown."),
}

DETAILS = [
    ("full_name", "Full name"), ("age", "Age"), ("gender", "Gender"), ("state", "State"), ("district", "District"),
    ("category", "Category"), ("occupation", "Occupation"), ("education_level", "Education level"),
    ("annual_income", "Family annual income (Rs)"), ("land_hectares", "Farm land (hectares)"),
]


def _show(value):
    if isinstance(value, str) and value in ("sc", "st", "obc", "ews"):
        return value.upper()
    return value.replace("_", " ") if isinstance(value, str) else str(value)


def _template_letter(scheme, name):
    return (
        f"To\nThe [officer / department],\n{scheme['ministry']}\n\nSubject: Application for {scheme['name']}\n\n"
        f"Respected Sir/Madam,\n\nI, {name}, request to be considered for {scheme['name']}. "
        "[Say briefly why you need it.] I have enclosed the required documents. Kindly consider my application.\n\n"
        "Yours faithfully,\n[signature]\n[date] [mobile number] [address]"
    )


def build(scheme, result, profile, language="English"):
    name = profile.get("full_name") or "[your name]"
    facts = "\n".join(f"{label}: {_show(profile[key])}" for key, label in DETAILS if profile.get(key) is not None)
    letter = gemini.generate(
        f"Write a short, formal application letter for the government scheme '{scheme['name']}' ({scheme['ministry']}).\n"
        f"Applicant name: {name}. Use only these facts, and [square brackets] for anything unknown such as address or officer:\n{facts}\n"
        f"Benefit sought: {scheme['benefits']}\nPlain text without markdown, under 180 words. {gemini.in_language(language)}"
    )
    documents = []
    for d in result["documents"]:
        why, where, check = DOC_GUIDE.get(d["id"], ("", "", ""))
        documents.append({**d, "why": why, "where": where, "check": check})
    return {
        "slug": scheme["slug"],
        "name": scheme["name"],
        "status": result["status"],
        "source_url": result["source_url"],
        "details": [{"label": label, "value": _show(profile[key]) if profile.get(key) is not None else ""} for key, label in DETAILS],
        "problems": result["failed"],
        "to_confirm": result["unknown"],
        "documents": documents,
        "steps": result["steps"],
        "letter": letter or _template_letter(scheme, name),
        "ai_letter": bool(letter),
    }
