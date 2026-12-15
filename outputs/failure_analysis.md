# Failure Analysis & First Recommended Fix

## Overview
Across 50 job descriptions (`JD001`–`JD050`) and 200 predicted tags evaluated against the 54-skill canonical taxonomy (`data/skill-list.csv`), the baseline tagging model achieved:
- **True Positives (TP):** 154
- **False Positives (FP):** 46
- **False Negatives (FN):** 73
- **Tag Precision:** 77.00% (`154 / 200`)
- **Skill Recall:** 67.84% (`154 / 227`)
- **Micro F1 Score:** 72.13%

All 46 False Positives fall into three recurring error patterns, while False Negatives stem from non-canonical aliases (18 FNs) and omitted explicit skills—most notably preferred/nice-to-have skills (`30 / 50` missed; 40.00% recall vs. 75.71% for required skills).

---

## Pattern 1: Non-Canonical Skill Aliases and Spelling Variants
- **Underlying Failure:** The model emits informal abbreviations, shortened tool names, or US-English spelling variants instead of the exact canonical strings defined in `data/skill-list.csv`. Because downstream job matching joins on exact taxonomy identifiers, each non-canonical tag simultaneously produces a **False Positive** (invalid tag) and a **False Negative** (missed canonical skill).
- **Frequency:** 18 of 46 FPs (39.1%) and 18 of 73 FNs (24.7%).

### Alias Classification Policy (Three Distinct Categories)
To avoid over-normalization and false-positive skill matches, non-taxonomy predictions are partitioned into three strict categories:

1. **Unambiguous Aliases (16 instances — safe for automatic normalization):**
   - `Excel` → `Microsoft Excel` (5: `JD020`, `JD030`, `JD031`, `JD047`, `JD050`) — exact shorthand; only Excel skill in taxonomy.
   - `Financial Modeling` → `Financial Modelling` (4: `JD007`, `JD017`, `JD027`, `JD047`) — US vs. UK spelling of the exact same skill.
   - `Node` → `Node.js` (4: `JD003`, `JD013`, `JD023`, `JD043`) — standard shorthand in backend web JDs.
   - `JS` → `JavaScript` (1: `JD022`) — standard abbreviation.
   - `ML` → `Machine Learning` (1: `JD048`) — standard abbreviation.
   - `Postgres` → `PostgreSQL` (1: `JD033`) — standard shorthand.

2. **Context-Dependent Aliases (2 instances — require explicit JD evidence; rejected in conservative mode):**
   - `API` → `REST APIs` (`JD023`): `API` is a general term (could mean GraphQL, gRPC, SOAP, etc.), whereas `REST APIs` is specific. In `JD023` (*Backend Developer Intern*), the description explicitly requests `"Python, Docker, Node.js and REST APIs"`, providing direct evidence. However, `API` must **not** be automatically mapped to `REST APIs` without verifying JD context.
   - `Social Media` → `Social Media Marketing` (`JD045`): `"Social Media"` (general platform usage or moderation) is related to but not inherently equivalent to `"Social Media Marketing"`. In `JD045` (*Marketing Intern*), the JD explicitly states `"You will run campaigns on two channels. You will use Copywriting, Email Marketing and Social Media Marketing every day"`, establishing marketing responsibilities. Without such explicit context, `Social Media` must be rejected rather than over-normalized.

3. **Invalid / Rejected Aliases (16 instances — never mapped to any taxonomy skill):**
   - Out-of-taxonomy soft skills (`Leadership`, `Teamwork`, `Problem Solving`, `Communication`, `Time Management`) have no equivalent in `data/skill-list.csv` and are always rejected.

- **Impact on Job Matching:** Students whose profiles use official taxonomy labels (`Microsoft Excel`, `Node.js`, `Financial Modelling`, `Machine Learning`) fail exact-match filtering and are hidden from valid internships. Conversely, blindly over-normalizing ambiguous terms (`API`, `Social Media`) risks creating false-positive matches on non-REST or non-marketing roles.

---

## Pattern 2: Out-of-Taxonomy Soft-Skill Hallucinations
- **Underlying Failure:** The model predicts generic soft-skill labels (`Leadership`, `Teamwork`, `Problem Solving`, `Communication`, `Time Management`) that do not exist anywhere in the 54-skill taxonomy. `Communication` (`JD023`, `JD031`) aligns with the boilerplate sentence `"Good communication matters in this team."` present in every JD, whereas `Leadership`, `Teamwork`, and `Problem Solving` are absent from the JD text.
- **Frequency:** 16 of 46 FPs (34.8%).
- **Verified Examples:**
  - **`JD001` (Data Analyst Intern, Kite Learning):** Predicted `Teamwork` (absent from JD and `skill-list.csv`).
  - **`JD003` (Backend Developer Intern, Vayu Mobility):** Predicted `Leadership` (absent from JD and `skill-list.csv`).
  - **`JD023` (Backend Developer Intern, Pebble Health):** Predicted `Communication` (not in `skill-list.csv`).
- **Impact on Job Matching:** Pollutes the job-tag index with unindexed labels that cannot match student taxonomy profiles, degrading precision.

---

## Pattern 3: Suspected Company-Name and Domain-Keyword Leakage
- **Underlying Failure:** Without access to internal model weights or attention maps, we cannot prove causality directly; however, there is a **consistent, recurring association** between certain company names and specific out-of-context taxonomy skills absent from the JD text:
  - `Kubernetes` appears as an FP exclusively at **Lumen Cloud Systems** (`JD007`, `JD012`, `JD025`).
  - `SAP` appears as an FP exclusively at **Orbit Logistics** (`JD004`, `JD040`, `JD044`, `JD047`).
  - `Blockchain` appears as an FP exclusively at **Kosha Fintech** (`JD018`, `JD030`, `JD035`).
  - `Machine Learning` appears as an FP at **Nimbus AI Labs** on non-ML roles (`JD005`, `JD041`).
- **Frequency:** 12 of 46 FPs (26.1%).
- **Verified Examples:**
  - **`JD007` (Finance Intern, Lumen Cloud Systems):** Predicted `Kubernetes`; JD asks only for monthly book-closing finance skills.
  - **`JD004` (Content Writer Intern, Orbit Logistics):** Predicted `SAP`; JD asks only for `Content Writing`, `Research`, `WordPress`, and `SEO`.
  - **`JD030` (HR Intern, Kosha Fintech):** Predicted `Blockchain`; JD asks only for `HR Operations`, `Microsoft Excel`, `Recruiting`, and `Interviewing`.
- **Impact on Job Matching:** Routes students with specialized technical skills (`Kubernetes`, `SAP`, `Blockchain`) to unrelated non-technical roles, eroding trust.

---

## First Recommended Fix & Recalculated Evaluation Scenarios

### Why Exact Skill Equivalence Matters
In an automated job-matching pipeline, taxonomy consistency is the contract between job tagging and candidate profiles:
- **Avoiding false-positive skill matches:** Over-normalizing related but non-equivalent terms (e.g., `API` → `REST APIs`, `Social Media` → `Social Media Marketing`) without contextual evidence inflates recall artificially at the cost of sending candidates to mismatched roles.
- **Balancing precision and recall:** A conservative pipeline should normalize **only** unambiguous 1-to-1 equivalents automatically, require contextual verification (or human/LLM-judge confirmation) for ambiguous abbreviations, and reject all unmapped out-of-taxonomy tags.

### Comparison of Evaluation Scenarios (Recalculated Row-by-Row)
*Note: Scenarios B, C, and D are **counterfactual projections** recalculated on the 50 fictional JDs, not experimentally measured improvements from a retrained model on a held-out test set.*

| Scenario | TP | FP | FN | Precision | Recall | F1 Score |
|---|---:|---:|---:|---:|---:|---:|
| **A. Baseline (Observed)** | 154 | 46 | 73 | 77.00% | 67.84% | 72.13% |
| **B. All Accepted Aliases** *(16 unambiguous + 2 context-verified: `API` in `JD023`, `Social Media` in `JD045`; soft skills kept)* | 172 | 28 | 55 | 86.00% | 75.77% | 80.56% |
| **C. Conservative Aliases Only** *(16 unambiguous mappings only; `API`, `Social Media`, and soft skills kept as FPs)* | 170 | 30 | 57 | 85.00% | 74.89% | 79.63% |
| **D. Combined Conservative Fix** *(16 unambiguous aliases normalized + 18 unmapped out-of-taxonomy tags rejected: 16 soft skills + `API` + `Social Media`)* | **170** | **12** | **57** | **93.41%** | **74.89%** | **83.13%** |

### Validation Plan
1. Curate an unseen, stratified validation set (100–200 human-audited JDs across all role families and companies, held out from alias-dictionary construction).
2. Evaluate the baseline vs. constrained+normalized tagger on micro Precision, Recall, F1, Out-of-Taxonomy Rate (target: `0.0%`), and Required/Preferred Recall using paired bootstrap resampling.
