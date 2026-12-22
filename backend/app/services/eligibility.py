"""Deterministic rule engine. No AI is involved in deciding eligibility.

Each rule evaluates to True, False or None (profile field not answered).
  any rule False            -> ineligible
  all rules True            -> eligible
  none False, some None     -> potentially_eligible
"""

DOCUMENT_LABELS = {
    "aadhaar": "Aadhaar card",
    "pan": "PAN card",
    "income_certificate": "Income certificate",
    "caste_certificate": "Caste / community certificate",
    "marksheet": "Previous year marksheet",
    "bank_passbook": "Bank passbook",
    "land_record": "Land ownership record",
    "ration_card": "Ration card / BPL card",
    "disability_certificate": "Disability certificate",
    "domicile": "Domicile certificate",
}


def _check(op, actual, expected):
    if isinstance(actual, str) and isinstance(expected, str):
        actual, expected = actual.strip().lower(), expected.strip().lower()
    if op == "eq":
        return actual == expected
    if op == "ne":
        return actual != expected
    if op == "in":
        return actual in expected
    if op == "lte":
        return actual <= expected
    if op == "gte":
        return actual >= expected
    if op == "gt":
        return actual > expected
    if op == "between":
        return expected[0] <= actual <= expected[1]
    raise ValueError(f"Unknown operator: {op}")


def evaluate_rule(rule, profile):
    if rule.get("any"):
        results = [evaluate_rule(r, profile) for r in rule["any"]]
        if True in results:
            return True
        return None if None in results else False
    actual = profile.get(rule["field"])
    if actual is None:
        return None
    return _check(rule["op"], actual, rule["value"])


def _missing_fields(rule, profile):
    if rule.get("any"):
        return [f for r in rule["any"] for f in _missing_fields(r, profile)]
    return [rule["field"]] if profile.get(rule["field"]) is None else []


FIELD_NAMES = {
    "age": "your age", "gender": "your gender", "state": "your state", "category": "your category",
    "annual_income": "your family income", "occupation": "your occupation", "education_level": "your education level",
    "marks_percent": "your marks", "land_hectares": "your farm land area",
}


def what_can_change(rules, profile, documents):
    """Plain statements about what would move this result. Derived only from the rules."""
    steps = []
    for rule in rules:
        result = evaluate_rule(rule, profile)
        if result is None:
            names = ", ".join(FIELD_NAMES.get(f, rule["label"].lower()) for f in dict.fromkeys(_missing_fields(rule, profile)))
            steps.append(f"Add {names} to confirm: {rule['label']}")
        elif result is False and not rule.get("any"):
            field, op, value = rule["field"], rule["op"], rule["value"]
            age = profile.get("age")
            if field == "age" and op in ("gte", "between"):
                start = value if op == "gte" else value[0]
                if age < start:
                    steps.append(f"Opens at age {start}, in {start - age} year(s)")
                    continue
            if field == "age":
                steps.append(f"The age limit has passed: {rule['label']}")
            elif field == "annual_income":
                steps.append(f"Applies if family income changes to meet: {rule['label']}")
            elif field == "has_bank_account" and value is True:
                steps.append("Open a bank account (see PM Jan Dhan Yojana)")
            else:
                steps.append(f"Not open to you unless this changes: {rule['label']}")
    steps += [f"Get and upload: {d['label']}" for d in documents if d["status"] in ("missing", "expired")]
    steps += [f"Check and confirm your {d['label']}" for d in documents if d["status"] == "unverified"]
    return steps


def evaluate_scheme(scheme, profile, uploaded_docs=()):
    passed, failed, unknown, missing_fields = [], [], [], []
    rules = list(scheme.get("rules", []))
    if scheme.get("state"):
        rules.insert(0, {"label": f"You live in {scheme['state']}", "field": "state", "op": "eq", "value": scheme["state"]})
    for rule in rules:
        result = evaluate_rule(rule, profile)
        if result is True:
            passed.append(rule["label"])
        elif result is False:
            failed.append(rule["label"])
        else:
            unknown.append(rule["label"])
            missing_fields += _missing_fields(rule, profile)

    status = "ineligible" if failed else "potentially_eligible" if unknown else "eligible"
    # uploaded_docs is {type: status}; a plain list of types counts as confirmed.
    have = uploaded_docs if isinstance(uploaded_docs, dict) else {d: "available" for d in uploaded_docs}
    documents = [
        {"id": d, "label": DOCUMENT_LABELS.get(d, d), "status": have.get(d, "missing"), "uploaded": have.get(d) in ("available", "unverified")}
        for d in scheme.get("documents", [])
    ]
    return {
        "next_steps": what_can_change(rules, profile, documents),
        "slug": scheme["slug"],
        "name": scheme["name"],
        "category": scheme["category"],
        "benefits": scheme["benefits"],
        "status": status,
        "level": scheme.get("level", "central"),
        "description": scheme.get("description", ""),
        "ministry": scheme.get("ministry", ""),
        "deadline": scheme.get("deadline", ""),
        "passed": passed,
        "failed": failed,
        "unknown": unknown,
        "missing_fields": sorted(set(missing_fields)),
        "documents": documents,
        "steps": scheme.get("steps", []),
        "source_url": scheme["source_url"],
        "last_verified": scheme.get("last_verified"),
        "notes": scheme.get("notes", ""),
    }


ORDER = {"eligible": 0, "potentially_eligible": 1, "ineligible": 2}


def evaluate_all(schemes, profile, uploaded_docs=()):
    results = [evaluate_scheme(s, profile, uploaded_docs) for s in schemes]
    # Within a status, schemes matching more conditions are more specific to this user.
    results.sort(key=lambda r: (ORDER[r["status"]], len(r["unknown"]), -len(r["passed"]), r["name"]))
    return results
