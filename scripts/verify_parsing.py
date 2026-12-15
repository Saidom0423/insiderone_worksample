import csv
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_LIST_PATH = os.path.join(BASE_DIR, "data", "skill-list.csv")
JD_PATH = os.path.join(BASE_DIR, "data", "job-descriptions-tagged.csv")

with open(SKILL_LIST_PATH, newline="", encoding="utf-8") as f:
    taxonomy = [row["skill"].strip() for row in csv.DictReader(f)]

if not taxonomy:
    raise ValueError(f"No skills loaded from {SKILL_LIST_PATH}")

taxonomy_sorted = sorted(taxonomy, key=len, reverse=True)

BOILERPLATE_TOKENS = [
    "We need someone who knows",
    "You will use",
    "every day",
    "You must be comfortable with",
    "Required:",
    "Nice to have:",
    "Bonus if you have used",
    "is a plus, not a must",
    "and",
    ",",
    ".",
]


def extract_skills(text):
    """Find exact canonical taxonomy skills in text without partial-word collisions."""
    found = []
    remaining = text
    for skill in taxonomy_sorted:
        escaped = re.escape(skill)
        pattern = rf"(?<![A-Za-z0-9_+#]){escaped}(?![A-Za-z0-9_+#])"
        if re.search(pattern, remaining):
            found.append(skill)
            remaining = re.sub(pattern, " ", remaining)
    return sorted(found)


def parse_jd_skills(desc, jd_id="UNKNOWN"):
    """Parse required and preferred skill clauses and validate zero unparsed tokens."""
    if not desc or not desc.strip():
        raise ValueError(f"{jd_id}: Empty description")

    # Protect 'Node.js' before splitting sentences on '. '
    safe_desc = desc.replace("Node.js", "Node_DOT_js")
    sentences = [s.strip().replace("Node_DOT_js", "Node.js") for s in safe_desc.split(". ") if s.strip()]

    req_sents = []
    pref_sents = []
    for s in sentences:
        if (
            s.startswith("We need someone who knows")
            or s.startswith("You will use")
            or s.startswith("You must be comfortable with")
            or s.startswith("Required:")
        ):
            req_sents.append(s)
        elif (
            s.startswith("Nice to have:")
            or s.startswith("Bonus if you have used")
            or "is a plus, not a must" in s
        ):
            pref_sents.append(s)

    if len(req_sents) != 1:
        raise ValueError(f"{jd_id}: Expected 1 required clause, found {len(req_sents)}: {req_sents}")
    if len(pref_sents) != 1:
        raise ValueError(f"{jd_id}: Expected 1 preferred clause, found {len(pref_sents)}: {pref_sents}")

    req_skills = extract_skills(req_sents[0])
    pref_skills = extract_skills(pref_sents[0])

    overlap = set(req_skills) & set(pref_skills)
    if overlap:
        raise ValueError(f"{jd_id}: Overlap between required and preferred skills: {overlap}")

    # Verify no unparsed skill tokens remain in either clause
    leftover = f"{req_sents[0]} {pref_sents[0]}"
    for s in sorted(req_skills + pref_skills, key=len, reverse=True):
        leftover = leftover.replace(s, "")
    for bp in BOILERPLATE_TOKENS:
        leftover = leftover.replace(bp, "")
    if leftover.strip():
        raise ValueError(f"{jd_id}: Unparsed leftover tokens in skill clauses: {leftover.strip()!r}")

    return req_skills, pref_skills, req_sents, pref_sents


if __name__ == "__main__":
    with open(JD_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if len(rows) != 50:
        raise ValueError(f"Expected 50 job descriptions, found {len(rows)}")

    for r in rows:
        req, pref, _, _ = parse_jd_skills(r["description"], jd_id=r["jd_id"])
        print(f"{r['jd_id']}: REQ={req} | PREF={pref}")

    print("\nALL 50 JDs parsed cleanly with 1 required clause, 1 preferred clause, and 0 unparsed tokens.")
