import csv
import json
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JD_PATH = os.path.join(BASE_DIR, "data", "job-descriptions-tagged.csv")
SKILL_LIST_PATH = os.path.join(BASE_DIR, "data", "skill-list.csv")
AUDIT_CSV_PATH = os.path.join(BASE_DIR, "outputs", "skill_audit.csv")
METRICS_PATH = os.path.join(BASE_DIR, "outputs", "metrics.json")
FA_PATH = os.path.join(BASE_DIR, "outputs", "failure_analysis.md")
PDF_PATH = os.path.join(BASE_DIR, "outputs", "insiderone_work_sample.pdf")

UNAMBIGUOUS = {
    "Excel": "Microsoft Excel",
    "Financial Modeling": "Financial Modelling",
    "JS": "JavaScript",
    "ML": "Machine Learning",
    "Node": "Node.js",
    "Postgres": "PostgreSQL",
}
CONTEXT_DEP = {
    "API": "REST APIs",
    "Social Media": "Social Media Marketing",
}

with open(JD_PATH, newline="", encoding="utf-8") as f:
    src_jds = {r["jd_id"]: r for r in csv.DictReader(f)}

with open(SKILL_LIST_PATH, newline="", encoding="utf-8") as f:
    taxonomy = {r["skill"].strip() for r in csv.DictReader(f)}

with open(AUDIT_CSV_PATH, newline="", encoding="utf-8") as f:
    audit_rows = list(csv.DictReader(f))

with open(METRICS_PATH, encoding="utf-8") as f:
    metrics = json.load(f)

def check(cond, msg):
    if not cond:
        raise ValueError(msg)

check(len(audit_rows) == 50, f"Expected 50 rows, got {len(audit_rows)}")
check({r["jd_id"] for r in audit_rows} == set(src_jds.keys()), "JD ID mismatch!")

tp_a = fp_a = fn_a = 0
tp_b = fp_b = fn_b = 0
tp_c = fp_c = fn_c = 0
tp_d = fp_d = fn_d = 0

for r in audit_rows:
    jd_id = r["jd_id"]
    desc = src_jds[jd_id]["description"]
    title = src_jds[jd_id]["title"]
    pred = [x.strip() for x in r["original_predicted_tags"].split(";") if x.strip()]
    tp_list = [x.strip() for x in r["correct_predicted_tags"].split(";") if x.strip()]
    fp_list = [x.strip() for x in r["incorrect_predicted_tags"].split(";") if x.strip()]
    fn_list = [x.strip() for x in r["missing_skills"].split(";") if x.strip()]
    gt_set = {x.strip() for x in r["ground_truth_skills"].split(";") if x.strip()}

    check(len(tp_list) == int(r["tp_count"]), f"TP count mismatch in {jd_id}")
    check(len(fp_list) == int(r["fp_count"]), f"FP count mismatch in {jd_id}")
    check(len(fn_list) == int(r["fn_count"]), f"FN count mismatch in {jd_id}")
    check(set(tp_list).issubset(taxonomy), f"Non-taxonomy TP in {jd_id}")
    check(gt_set.issubset(taxonomy), f"Non-taxonomy GT in {jd_id}")
    check(set(tp_list) | set(fn_list) == gt_set, f"TP+FN != GT in {jd_id}")

    tp_a += len(tp_list)
    fp_a += len(fp_list)
    fn_a += len(fn_list)

    # Independent recalculation of Scenarios B, C, D
    pred_b = []
    for t in pred:
        if t in UNAMBIGUOUS:
            pred_b.append(UNAMBIGUOUS[t])
        elif t == "API" and "REST APIs" in desc:
            pred_b.append("REST APIs")
        elif t == "Social Media" and ("Marketing" in title or "campaigns" in desc.lower()) and "Social Media Marketing" in desc:
            pred_b.append("Social Media Marketing")
        else:
            pred_b.append(t)
    s_b = set(pred_b)
    tp_b += len(s_b & gt_set)
    fp_b += len(s_b - gt_set)
    fn_b += len(gt_set - s_b)

    pred_c = [UNAMBIGUOUS.get(t, t) for t in pred]
    s_c = set(pred_c)
    tp_c += len(s_c & gt_set)
    fp_c += len(s_c - gt_set)
    fn_c += len(gt_set - s_c)

    s_d = {t for t in pred_c if t in taxonomy}
    tp_d += len(s_d & gt_set)
    fp_d += len(s_d - gt_set)
    fn_d += len(gt_set - s_d)

    # Verify row-level scenario columns in skill_audit.csv match
    check(int(r["scen_b_tp"]) == len(s_b & gt_set) and int(r["scen_b_fp"]) == len(s_b - gt_set) and int(r["scen_b_fn"]) == len(gt_set - s_b), f"scen_b mismatch in {jd_id}")
    check(int(r["scen_c_tp"]) == len(s_c & gt_set) and int(r["scen_c_fp"]) == len(s_c - gt_set) and int(r["scen_c_fn"]) == len(gt_set - s_c), f"scen_c mismatch in {jd_id}")
    check(int(r["scen_d_tp"]) == len(s_d & gt_set) and int(r["scen_d_fp"]) == len(s_d - gt_set) and int(r["scen_d_fn"]) == len(gt_set - s_d), f"scen_d mismatch in {jd_id}")

def verify_scen(key, tp, fp, fn):
    s = metrics["evaluation_scenarios"][key]
    p = round(tp / (tp + fp) * 100, 2)
    r_v = round(tp / (tp + fn) * 100, 2)
    f1_v = round((2 * (tp / (tp + fp)) * (tp / (tp + fn)) / ((tp / (tp + fp)) + (tp / (tp + fn)))) * 100, 2)
    check(s["tp"] == tp and s["fp"] == fp and s["fn"] == fn, f"{key} counts mismatch: {(tp,fp,fn)} vs {s}")
    check(s["precision_pct"] == p and s["recall_pct"] == r_v and s["f1_pct"] == f1_v, f"{key} metrics mismatch: {(p,r_v,f1_v)} vs {s}")

verify_scen("scenario_A_baseline_observed", tp_a, fp_a, fn_a)
verify_scen("scenario_B_alias_normalization_all_accepted", tp_b, fp_b, fn_b)
verify_scen("scenario_C_conservative_alias_normalization", tp_c, fp_c, fn_c)
verify_scen("scenario_D_combined_conservative_fix", tp_d, fp_d, fn_d)

# Check baseline matches strict constants
check(tp_a == 154 and fp_a == 46 and fn_a == 73, "Baseline counts changed!")

fa_text = open(FA_PATH, encoding="utf-8").read()
cited_ids = set(re.findall(r"JD\d{3}", fa_text))
check(cited_ids.issubset(set(src_jds.keys())), f"Unknown cited JD IDs: {cited_ids - set(src_jds.keys())}")

pdf_bytes = open(PDF_PATH, "rb").read()
pages = re.findall(rb"/Type\s*/Page\b", pdf_bytes)
check(len(pages) == 1, f"PDF page count is {len(pages)}, expected 1")

print("QUALITY CONTROL PASSED:")
print(f"  - 50/50 JD IDs verified in outputs/skill_audit.csv")
print(f"  - Scenario A (Baseline): TP={tp_a}, FP={fp_a}, FN={fn_a}")
print(f"  - Scenario B (All Accepted Aliases): TP={tp_b}, FP={fp_b}, FN={fn_b}")
print(f"  - Scenario C (Conservative Aliases Only): TP={tp_c}, FP={fp_c}, FN={fn_c}")
print(f"  - Scenario D (Combined Conservative Fix): TP={tp_d}, FP={fp_d}, FN={fn_d}")
print(f"  - {len(cited_ids)} cited JD IDs in failure_analysis.md verified in source dataset")
print(f"  - outputs/insiderone_work_sample.pdf verified (1 page, {len(pdf_bytes)} bytes)")
