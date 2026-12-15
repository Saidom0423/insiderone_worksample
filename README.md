# AI & ML Skill-Tagging Audit: How Often Are These Skill Tags Right?

## 1. Project Introduction
A job-matching platform relies on an automated skill-tagging model to extract required and preferred skills from job descriptions (`data/job-descriptions-tagged.csv`) against an official 54-skill taxonomy (`data/skill-list.csv`). Incorrect tags route students to roles they cannot perform, while missed tags hide roles they are qualified for.

This repository presents a complete, reproducible data-quality and error audit of **50 fictional job descriptions** (`JD001`–`JD050`, **200 predicted tags** total), quantifying baseline accuracy, classifying non-canonical aliases by ambiguity, diagnosing three recurring failure modes, and evaluating a conservative taxonomy-constrained fix.

---

## 2. Repository Structure
```text
.
├── data/
│   ├── job-descriptions-tagged.csv   # 50 job descriptions with model_tags
│   └── skill-list.csv                # 54 canonical taxonomy skills
├── outputs/
│   ├── skill_audit.csv               # Row-level audit for all 50 JDs (TP/FP/FN, req/pref, evidence)
│   ├── metrics.json                  # Micro-averaged metrics, denominators, and 4 evaluation scenarios
│   ├── failure_analysis.md           # Three recurring error patterns + alias policy + fix
│   └── insiderone_work_sample.pdf    # One-page A4 executive summary report
├── scripts/
│   ├── inspect_data.py               # Schema, missing-value, duplicate, and taxonomy checks
│   ├── verify_parsing.py             # Parses required vs. preferred clauses; checks 0 leftover tokens
│   ├── run_audit.py                  # Produces outputs/skill_audit.csv and outputs/metrics.json
│   ├── generate_pdf.py               # Generates outputs/insiderone_work_sample.pdf (A4, 1 page)
│   └── verify_outputs.py             # Independent QC recalculation of all 4 scenarios and outputs
├── requirements.txt                  # Python dependencies
└── README.md
```

---

## 3. Audit Methodology
1. **Taxonomy Constraint:** Ground-truth skills are restricted exclusively to the **54 canonical strings** in `data/skill-list.csv` explicitly requested in each JD's requirement or preference clauses. Irrelevant taxonomy skills are **not** counted as True Negatives.
2. **Required vs. Preferred Skills:** Both required (`177` total) and explicitly stated preferred/nice-to-have (`50` total) taxonomy skills are included in ground truth (`227` expected skills total) because both represent valid matching signals. Both tiers are tracked separately in `outputs/skill_audit.csv`.
3. **Exact Skill Equivalence & Alias Categories:** Downstream student-to-job matching joins on exact taxonomy identifiers. In the baseline audit, any non-canonical tag fails exact matching and is scored as both a **False Positive** and a **False Negative** (for the missed canonical skill). For remediation, non-taxonomy predictions are separated into three categories:
   - **Unambiguous aliases (`16` instances):** Safe spelling variants and exact 1-to-1 synonyms (`Excel` → `Microsoft Excel` ×5, `Financial Modeling` → `Financial Modelling` ×4, `Node` → `Node.js` ×4, `JS` → `JavaScript` ×1, `ML` → `Machine Learning` ×1, `Postgres` → `PostgreSQL` ×1).
   - **Context-dependent aliases (`2` instances):** Terms that are general or related rather than inherently equivalent—`API` → `REST APIs` (`JD023`) and `Social Media` → `Social Media Marketing` (`JD045`). While `JD023` explicitly requests `REST APIs` and `JD045` explicitly establishes marketing responsibilities (`"run campaigns on two channels"`, daily `Social Media Marketing`), these mappings require contextual evidence and are **rejected** in conservative normalization scenarios.
   - **Invalid / rejected aliases (`16` instances):** Out-of-taxonomy soft skills (`Leadership`, `Teamwork`, `Problem Solving`, `Communication`, `Time Management`) with no canonical equivalent in `data/skill-list.csv`.
4. **Semantic Verification vs. String Matching:** Automated string matching against a taxonomy is **not** a sufficient ground-truth method for real-world JDs, where skills are often implied semantically without exact taxonomy labels. Here, all 50 JDs were manually read end-to-end to check whether generic task sentences (e.g., *"train and test models that rank products"*, *"close the books each month"*) implied any unstated taxonomy skill. Because this dataset is synthetically generated from explicit skill templates, every requested skill appears verbatim in the required/preferred clauses (e.g., in `JD013`, `"build and test the APIs behind the app"` is a generic role task while `REST APIs` is omitted from both Required and Preferred clauses, so it is not inferred). `scripts/verify_parsing.py` is used strictly as a **reproducible consistency and zero-leftover-token check** on this structured dataset, not as a substitute for semantic human judgment.
5. **Ambiguity Handling:** Generic team boilerplate (`"Good communication matters in this team."`, present in all 50 JDs) is excluded from ground truth because no soft skills exist in `data/skill-list.csv`.

---

## 4. Evaluation Metrics (Baseline Observed)
| Metric | Formula & Denominator | Observed Value |
|---|---|---|
| **True Positives (TP)** | Exact canonical matches requested in JD | **154** |
| **False Positives (FP)** | Out-of-taxonomy or unrequested tags | **46** |
| **False Negatives (FN)** | Requested canonical skills missed | **73** |
| **Tag Precision** | `TP / (TP + FP) = 154 / 200` (predicted tags) | **77.00%** |
| **Skill Recall** | `TP / (TP + FN) = 154 / 227` (expected skills) | **67.84%** |
| **Micro F1 Score** | `2 × P × R / (P + R)` | **72.13%** |

- **Job-Level Summary:** Only **2 / 50** JDs have zero errors (`33 / 50` have ≥ 1 FP; `42 / 50` have ≥ 1 FN; mean `2.38` errors/JD).
- **Tier-Level Recall:** Required-skill recall is **75.71%** (`134 / 177`), whereas preferred-skill recall drops to **40.00%** (`20 / 50`).

---

## 5. Failure Analysis
All 46 False Positives fall cleanly into three recurring patterns (verified `jd_id` examples in [outputs/failure_analysis.md](outputs/failure_analysis.md)):

1. **Non-Canonical Skill Aliases & Spelling Variants (`18` FPs + `18` FNs):** `16` unambiguous variants (`Financial Modeling` in `JD007`, `Excel` in `JD020`, `Node` in `JD003`, `ML` in `JD048`, `JS` in `JD022`, `Postgres` in `JD033`) plus `2` context-dependent abbreviations (`API` in `JD023`, `Social Media` in `JD045`).
2. **Out-of-Taxonomy Soft-Skill Hallucinations (`16` FPs):** `Leadership`, `Teamwork`, `Problem Solving`, `Communication`, and `Time Management` (e.g., `Teamwork` in `JD001`, `Leadership` in `JD003`, `Communication` in `JD023`).
3. **Suspected Company-Name / Domain-Keyword Leakage (`12` FPs):** Without access to internal model weights we cannot prove causality, but we observe a consistent association where `Kubernetes` appears only at *Lumen Cloud Systems* (`JD007`, `JD012`, `JD025`), `SAP` only at *Orbit Logistics* (`JD004`, `JD040`, `JD044`, `JD047`), `Blockchain` only at *Kosha Fintech* (`JD018`, `JD030`, `JD035`), and `Machine Learning` at *Nimbus AI Labs* (`JD005`, `JD041`) despite being absent from the JD text.

---

## 6. Proposed Solution & Recalculated Evaluation Scenarios
**Why Exact Skill Equivalence Matters:** In an ML tagging pipeline, over-normalizing related terms (`API` → `REST APIs`, `Social Media` → `Social Media Marketing`) without contextual evidence risks false-positive skill matches and breaks taxonomy consistency. A production-safe first fix should:
1. Enforce **taxonomy-constrained output** (`skill-list.csv` `enum`), rejecting unmapped out-of-taxonomy tags (`16` soft skills + any unverified abbreviations).
2. Apply deterministic normalization **only** to unambiguous 1-to-1 equivalents (`16` instances), preserving a clean precision–recall balance.

**Comparison of All Four Evaluation Scenarios** *(Scenarios B, C, and D are counterfactual calculations recalculated row-by-row on the 50 fictional JDs, not experimentally measured improvements from a retrained model)*:

| Scenario | TP | FP | FN | Precision | Recall | F1 Score |
|---|---:|---:|---:|---:|---:|---:|
| **A. Baseline (Observed)** | 154 | 46 | 73 | 77.00% | 67.84% | 72.13% |
| **B. All Accepted Aliases** *(16 unambiguous + 2 context-verified; soft skills kept)* | 172 | 28 | 55 | 86.00% | 75.77% | 80.56% |
| **C. Conservative Aliases Only** *(16 unambiguous only; API & Social Media kept as FP)* | 170 | 30 | 57 | 85.00% | 74.89% | 79.63% |
| **D. Combined Conservative Fix** *(16 unambiguous normalized + 18 unmapped rejected)* | **170** | **12** | **57** | **93.41%** | **74.89%** | **83.13%** |

**Validation Plan:** Evaluate baseline vs. constrained+normalized tagger on an unseen, stratified validation set (100–200 human-audited JDs) measuring micro Precision, Recall, F1, Out-of-Taxonomy Rate (target: `0.0%`), and Required/Preferred Recall using paired bootstrap resampling.

---

## 7. Reproducibility Instructions
From the repository root:
```bash
python scripts/inspect_data.py
python scripts/verify_parsing.py
python scripts/run_audit.py
python scripts/generate_pdf.py
python scripts/verify_outputs.py
```

---

## 8. Python Requirements
- Python 3.10+
- Install dependencies:
```bash
pip install -r requirements.txt
```

---

## 9. AI Assistance & Manual Verification Disclosure
- **AI-assisted:** Initial Python scaffolding for CSV inspection, regex-based clause parsing, metric aggregation, and ReportLab PDF layout.
- **Manually reviewed & corrected:**
  - Caught and fixed a regex boundary bug where trailing periods (e.g., `Microsoft Excel.`) caused skills to be missed, and where role titles in the intro sentence bled into required-skill extraction.
  - Audited every alias mapping against the full JD text, separating unambiguous equivalents (`16`) from context-dependent abbreviations (`API` in `JD023`, `Social Media` in `JD045`) and invalid soft skills (`16`).
  - Added row-by-row recalculation and independent verification in `scripts/run_audit.py` and `scripts/verify_outputs.py`.

---

## 10. Limitations & Future Improvements
- **Synthetic & small dataset:** The 50 JDs follow a uniform template; real-world JDs contain noisier phrasing and implicit requirements where string-matching checks cannot replace human semantic annotation (or rubric-guided LLM-as-judge evaluation with human spot-checks).
- **No model-internals access:** Suspected company-name leakage cannot be causally verified without attention/saliency inspection or counterfactual perturbations.
- **Next steps:** (1) Mask `company` metadata from the tagger prompt to mitigate suspected domain leakage; (2) improve preferred-skill recall (`40.00%` baseline) via section-aware prompting or fine-tuning on nice-to-have clauses.
