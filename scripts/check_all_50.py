import csv
import json
import re
from collections import Counter

with open("data/skill-list.csv", newline="", encoding="utf-8") as f:
    taxonomy = [row["skill"].strip() for row in csv.DictReader(f)]
taxonomy_set = set(taxonomy)

# Sort taxonomy by length descending so multi-word skills match before substrings
taxonomy_sorted = sorted(taxonomy, key=len, reverse=True)

rows = []
with open("data/job-descriptions-tagged.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        rows.append(row)

def extract_skills_from_text(text):
    """Find exact taxonomy skills mentioned in text (case-sensitive whole-token/phrase match)."""
    found = []
    # Use regex with word boundaries (handling C++, Node.js, etc.)
    remaining = text
    for skill in taxonomy_sorted:
        escaped = re.escape(skill)
        # Ensure we don't match partial words like 'R' inside 'React' or 'Research'
        pattern = rf"(?<![A-Za-z0-9_+#.]){escaped}(?![A-Za-z0-9_+#.])"
        if re.search(pattern, remaining):
            found.append(skill)
            remaining = re.sub(pattern, " ", remaining)
    return sorted(found)

def split_req_pref(desc):
    """Split description into required part and preferred/nice-to-have part."""
    # Sentences in these JDs:
    # Core sentence ends before "Nice to have:", "Bonus if you have used", or "<Skill> is a plus, not a must."
    # Let's split into sentences carefully.
    # Note: Node.js has a dot, so split on '. ' or end of string.
    sentences = re.split(r"\.\s+", desc.strip())
    req_sents = []
    pref_sents = []
    for s in sentences:
        s_clean = s.strip()
        if (
            s_clean.startswith("Nice to have:")
            or s_clean.startswith("Bonus if you have used")
            or "is a plus, not a must" in s_clean
        ):
            pref_sents.append(s_clean)
        else:
            req_sents.append(s_clean)
    return ". ".join(req_sents), ". ".join(pref_sents)

for r in rows:
    req_text, pref_text = split_req_pref(r["description"])
    req_skills = extract_skills_from_text(req_text)
    pref_skills = extract_skills_from_text(pref_text)
    gt = sorted(set(req_skills) | set(pref_skills))
    pred = [t.strip() for t in r["model_tags"].split(";") if t.strip()]
    pred_set = set(pred)
    gt_set = set(gt)
    tp = sorted(pred_set & gt_set)
    fp = [t for t in pred if t not in gt_set]
    fn = sorted(gt_set - pred_set)
    print(f"{r['jd_id']} ({r['title']} @ {r['company']}):")
    print(f"  REQ: {req_skills} | PREF: {pref_skills}")
    print(f"  PRED: {pred}")
    print(f"  TP({len(tp)}): {tp} | FP({len(fp)}): {fp} | FN({len(fn)}): {fn}")
