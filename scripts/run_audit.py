import csv
import json
import os
import sys
from collections import Counter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
from scripts.verify_parsing import parse_jd_skills, taxonomy

OUT_DIR = os.path.join(BASE_DIR, "outputs")
JD_PATH = os.path.join(BASE_DIR, "data", "job-descriptions-tagged.csv")
os.makedirs(OUT_DIR, exist_ok=True)
taxonomy_set = set(taxonomy)

# Category 1: Unambiguous aliases (safe spelling variants and exact 1-to-1 synonyms)
UNAMBIGUOUS_ALIAS_MAP = {
    "Excel": "Microsoft Excel",
    "Financial Modeling": "Financial Modelling",
    "JS": "JavaScript",
    "ML": "Machine Learning",
    "Node": "Node.js",
    "Postgres": "PostgreSQL",
}

# Category 2: Context-dependent aliases (require explicit JD evidence; rejected in conservative mode)
CONTEXT_DEPENDENT_ALIAS_MAP = {
    "API": "REST APIs",
    "Social Media": "Social Media Marketing",
}

ALL_OBSERVED_ALIASES = {**UNAMBIGUOUS_ALIAS_MAP, **CONTEXT_DEPENDENT_ALIAS_MAP}

# Category 3: Invalid / rejected out-of-taxonomy soft skills (no canonical taxonomy equivalent)
SOFT_SKILLS = {"Communication", "Leadership", "Problem Solving", "Teamwork", "Time Management"}

SUSPECTED_DOMAIN_LEAKAGE = {
    "Lumen Cloud Systems": {"Kubernetes"},
    "Orbit Logistics": {"SAP"},
    "Kosha Fintech": {"Blockchain"},
    "Nimbus AI Labs": {"Machine Learning"},
}

def has_context_evidence(tag, desc, title):
    """Verify whether JD text explicitly supports a context-dependent alias."""
    if tag == "API":
        return "REST APIs" in desc
    if tag == "Social Media":
        return ("Marketing" in title or "campaigns" in desc.lower()) and "Social Media Marketing" in desc
    return False

def score_predictions(pred_tags, gt_set):
    """Compute row-level TP, FP, FN sets for a given list of predicted tags."""
    pred_set = set(pred_tags)
    tp = sorted(pred_set & gt_set)
    fp = sorted(pred_set - gt_set)
    fn = sorted(gt_set - pred_set)
    return tp, fp, fn

with open(JD_PATH, newline="", encoding="utf-8") as f:
    jds = list(csv.DictReader(f))

if len(jds) != 50:
    raise ValueError(f"Expected 50 job descriptions, found {len(jds)}")

audit_rows = []
total_req = 0
total_pref = 0
fn_req_count = 0
fn_pref_count = 0

fp_categories = Counter()
fp_details = Counter()
unambiguous_alias_hits = 0
context_dependent_alias_hits = 0

# Accumulators for Scenarios A, B, C, D calculated directly from row-level predictions
scen_counts = {
    "A_baseline": {"tp": 0, "fp": 0, "fn": 0},
    "B_all_accepted_aliases": {"tp": 0, "fp": 0, "fn": 0},
    "C_conservative_aliases_only": {"tp": 0, "fp": 0, "fn": 0},
    "D_combined_conservative_fix": {"tp": 0, "fp": 0, "fn": 0},
}

for r in jds:
    jd_id = r["jd_id"].strip()
    title = r["title"].strip()
    company = r["company"].strip()
    desc = r["description"].strip()
    pred = [t.strip() for t in r["model_tags"].split(";") if t.strip()]

    if len(pred) != len(set(pred)):
        raise ValueError(f"Duplicate predicted tags in {jd_id}: {pred}")

    req_skills, pref_skills, _, _ = parse_jd_skills(desc, jd_id=jd_id)
    gt_set = set(req_skills) | set(pref_skills)

    # Scenario A: Baseline (observed)
    tp, fp, fn = score_predictions(pred, gt_set)
    scen_counts["A_baseline"]["tp"] += len(tp)
    scen_counts["A_baseline"]["fp"] += len(fp)
    scen_counts["A_baseline"]["fn"] += len(fn)

    # Scenario B: All accepted aliases (unambiguous + context-verified), out-of-taxonomy kept
    pred_b = []
    for t in pred:
        if t in UNAMBIGUOUS_ALIAS_MAP:
            pred_b.append(UNAMBIGUOUS_ALIAS_MAP[t])
        elif t in CONTEXT_DEPENDENT_ALIAS_MAP and has_context_evidence(t, desc, title):
            pred_b.append(CONTEXT_DEPENDENT_ALIAS_MAP[t])
        else:
            pred_b.append(t)
    tp_b, fp_b, fn_b = score_predictions(pred_b, gt_set)
    scen_counts["B_all_accepted_aliases"]["tp"] += len(tp_b)
    scen_counts["B_all_accepted_aliases"]["fp"] += len(fp_b)
    scen_counts["B_all_accepted_aliases"]["fn"] += len(fn_b)

    # Scenario C: Conservative alias normalization (unambiguous only), out-of-taxonomy kept
    pred_c = [UNAMBIGUOUS_ALIAS_MAP.get(t, t) for t in pred]
    tp_c, fp_c, fn_c = score_predictions(pred_c, gt_set)
    scen_counts["C_conservative_aliases_only"]["tp"] += len(tp_c)
    scen_counts["C_conservative_aliases_only"]["fp"] += len(fp_c)
    scen_counts["C_conservative_aliases_only"]["fn"] += len(fn_c)

    # Scenario D: Combined conservative fix (unambiguous aliases normalized + out-of-taxonomy rejected)
    pred_d = [t for t in pred_c if t in taxonomy_set]
    tp_d, fp_d, fn_d = score_predictions(pred_d, gt_set)
    scen_counts["D_combined_conservative_fix"]["tp"] += len(tp_d)
    scen_counts["D_combined_conservative_fix"]["fp"] += len(fp_d)
    scen_counts["D_combined_conservative_fix"]["fn"] += len(fn_d)

    fn_req = [s for s in fn if s in req_skills]
    fn_pref = [s for s in fn if s in pref_skills]

    total_req += len(req_skills)
    total_pref += len(pref_skills)
    fn_req_count += len(fn_req)
    fn_pref_count += len(fn_pref)

    notes = []
    for tag in fp:
        if tag in UNAMBIGUOUS_ALIAS_MAP:
            canon = UNAMBIGUOUS_ALIAS_MAP[tag]
            fp_categories["non_canonical_alias"] += 1
            fp_details[(tag, canon)] += 1
            unambiguous_alias_hits += 1
            notes.append(f"FP '{tag}': unambiguous non-canonical variant of '{canon}'")
        elif tag in CONTEXT_DEPENDENT_ALIAS_MAP:
            canon = CONTEXT_DEPENDENT_ALIAS_MAP[tag]
            fp_categories["non_canonical_alias"] += 1
            fp_details[(tag, canon)] += 1
            context_dependent_alias_hits += 1
            notes.append(
                f"FP '{tag}': context-dependent abbreviation (supported as '{canon}' by JD context; rejected in conservative mode)"
            )
        elif tag in SOFT_SKILLS:
            fp_categories["out_of_taxonomy_soft_skill"] += 1
            fp_details[(tag, "OUT_OF_TAXONOMY")] += 1
            notes.append(f"FP '{tag}': invalid out-of-taxonomy soft skill (not in skill-list.csv)")
        elif tag in SUSPECTED_DOMAIN_LEAKAGE.get(company, set()):
            fp_categories["suspected_domain_leakage"] += 1
            fp_details[(tag, company)] += 1
            notes.append(f"FP '{tag}': absent from JD; suspected domain/company-keyword leakage associated with '{company}'")
        elif tag in taxonomy_set:
            fp_categories["role_plausible_hallucination"] += 1
            fp_details[(tag, title)] += 1
            notes.append(f"FP '{tag}': role-plausible taxonomy skill not requested in JD")
        else:
            fp_categories["other_out_of_taxonomy"] += 1
            notes.append(f"FP '{tag}': unknown out-of-taxonomy tag")

    for s in fn:
        tier = "required" if s in req_skills else "preferred"
        if s in ALL_OBSERVED_ALIASES.values():
            matching_aliases = [k for k, v in ALL_OBSERVED_ALIASES.items() if v == s and k in fp]
            if matching_aliases:
                notes.append(f"FN '{s}' ({tier}): missed canonical tag because model output '{matching_aliases[0]}'")
            else:
                notes.append(f"FN '{s}' ({tier}): explicitly in JD but omitted by model")
        else:
            notes.append(f"FN '{s}' ({tier}): explicitly in JD but omitted by model")

    if not notes:
        notes.append("Exact match: all required and preferred skills predicted with zero errors.")

    p_jd = len(tp) / len(pred) if pred else 0.0
    r_jd = len(tp) / len(gt_set) if gt_set else 0.0
    f1_jd = (2 * p_jd * r_jd / (p_jd + r_jd)) if (p_jd + r_jd) > 0 else 0.0

    audit_rows.append({
        "jd_id": jd_id,
        "title": title,
        "company": company,
        "original_predicted_tags": "; ".join(pred),
        "required_skills": "; ".join(req_skills),
        "preferred_skills": "; ".join(pref_skills),
        "ground_truth_skills": "; ".join(sorted(gt_set)),
        "correct_predicted_tags": "; ".join(tp),
        "incorrect_predicted_tags": "; ".join([t for t in pred if t not in gt_set]),
        "missing_skills": "; ".join(fn),
        "missing_required_skills": "; ".join(fn_req),
        "missing_preferred_skills": "; ".join(fn_pref),
        "tp_count": len(tp),
        "fp_count": len(fp),
        "fn_count": len(fn),
        "total_errors": len(fp) + len(fn),
        "scen_b_tp": len(tp_b),
        "scen_b_fp": len(fp_b),
        "scen_b_fn": len(fn_b),
        "scen_c_tp": len(tp_c),
        "scen_c_fp": len(fp_c),
        "scen_c_fn": len(fn_c),
        "scen_d_tp": len(tp_d),
        "scen_d_fp": len(fp_d),
        "scen_d_fn": len(fn_d),
        "jd_precision": round(p_jd, 4),
        "jd_recall": round(r_jd, 4),
        "jd_f1": round(f1_jd, 4),
        "evidence_notes": " | ".join(notes),
    })

audit_csv_path = os.path.join(OUT_DIR, "skill_audit.csv")
with open(audit_csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(audit_rows[0].keys()))
    writer.writeheader()
    writer.writerows(audit_rows)

def compute_metrics_block(tp, fp, fn):
    p = tp / (tp + fp)
    r = tp / (tp + fn)
    f1_val = 2 * p * r / (p + r)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(p, 4),
        "precision_pct": round(p * 100, 2),
        "precision_denominator": tp + fp,
        "recall": round(r, 4),
        "recall_pct": round(r * 100, 2),
        "recall_denominator": tp + fn,
        "f1": round(f1_val, 4),
        "f1_pct": round(f1_val * 100, 2),
    }

base = compute_metrics_block(**scen_counts["A_baseline"])
scen_b = compute_metrics_block(**scen_counts["B_all_accepted_aliases"])
scen_c = compute_metrics_block(**scen_counts["C_conservative_aliases_only"])
scen_d = compute_metrics_block(**scen_counts["D_combined_conservative_fix"])

exact_match_jds = sum(1 for r in audit_rows if r["total_errors"] == 0)
jds_with_fp = sum(1 for r in audit_rows if r["fp_count"] > 0)
jds_with_fn = sum(1 for r in audit_rows if r["fn_count"] > 0)

metrics = {
    "dataset_summary": {
        "total_job_descriptions": len(jds),
        "taxonomy_size": len(taxonomy_set),
        "total_predicted_tags": base["precision_denominator"],
        "total_ground_truth_skills": base["recall_denominator"],
        "total_required_skills": total_req,
        "total_preferred_skills": total_pref,
    },
    "micro_averaged_metrics": {
        "true_positives": base["tp"],
        "false_positives": base["fp"],
        "false_negatives": base["fn"],
        "tag_precision": base["precision"],
        "tag_precision_pct": base["precision_pct"],
        "precision_denominator": base["precision_denominator"],
        "skill_recall": base["recall"],
        "skill_recall_pct": base["recall_pct"],
        "recall_denominator": base["recall_denominator"],
        "f1_score": base["f1"],
        "f1_score_pct": base["f1_pct"],
    },
    "job_level_summary": {
        "exact_match_jobs": exact_match_jds,
        "jobs_with_at_least_one_fp": jds_with_fp,
        "jobs_with_at_least_one_fn": jds_with_fn,
        "mean_fp_per_job": round(base["fp"] / len(jds), 2),
        "mean_fn_per_job": round(base["fn"] / len(jds), 2),
        "mean_errors_per_job": round((base["fp"] + base["fn"]) / len(jds), 2),
        "per_job_error_counts": [
            {"jd_id": r["jd_id"], "tp": r["tp_count"], "fp": r["fp_count"], "fn": r["fn_count"], "total_errors": r["total_errors"]}
            for r in audit_rows
        ],
    },
    "error_breakdown": {
        "false_positive_categories": dict(fp_categories),
        "alias_classification": {
            "unambiguous_aliases": {
                "count": unambiguous_alias_hits,
                "mappings": UNAMBIGUOUS_ALIAS_MAP,
            },
            "context_dependent_aliases": {
                "count": context_dependent_alias_hits,
                "mappings": CONTEXT_DEPENDENT_ALIAS_MAP,
                "note": "Require explicit JD context; excluded in conservative Scenarios C and D.",
            },
            "invalid_rejected_soft_skills": {
                "count": fp_categories["out_of_taxonomy_soft_skill"],
                "tags": sorted(SOFT_SKILLS),
            },
        },
        "false_negatives_by_tier": {
            "required_missed": fn_req_count,
            "required_total": total_req,
            "required_recall_pct": round((total_req - fn_req_count) / total_req * 100, 2),
            "preferred_missed": fn_pref_count,
            "preferred_total": total_pref,
            "preferred_recall_pct": round((total_pref - fn_pref_count) / total_pref * 100, 2),
        },
    },
    "evaluation_scenarios": {
        "note": "Scenarios B, C, and D are counterfactual projections recalculated row-by-row on the 50 fictional JDs, not experimentally measured results on a held-out test set.",
        "scenario_A_baseline_observed": base,
        "scenario_B_alias_normalization_all_accepted": {
            "description": "Unambiguous (16) + context-verified (2: API in JD023, Social Media in JD045); out-of-taxonomy soft skills retained",
            **scen_b,
        },
        "scenario_C_conservative_alias_normalization": {
            "description": "Unambiguous aliases only (16); context-dependent (API, Social Media) and soft skills retained as FPs",
            **scen_c,
        },
        "scenario_D_combined_conservative_fix": {
            "description": "Unambiguous aliases normalized (16) + all remaining out-of-taxonomy tags rejected (16 soft skills + 2 unmapped context-dependent tags)",
            **scen_d,
        },
    },
}

metrics_path = os.path.join(OUT_DIR, "metrics.json")
with open(metrics_path, "w", encoding="utf-8") as f:
    json.dump(metrics, f, indent=2)

print("Audit complete. Recalculated scenarios:")
for k, v in metrics["evaluation_scenarios"].items():
    if isinstance(v, dict):
        print(f"  {k}: TP={v['tp']}, FP={v['fp']}, FN={v['fn']}, P={v['precision_pct']}%, R={v['recall_pct']}%, F1={v['f1_pct']}%")
