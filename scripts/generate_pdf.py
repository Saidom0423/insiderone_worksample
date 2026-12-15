import json
import os
import re
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METRICS_PATH = os.path.join(BASE_DIR, "outputs", "metrics.json")
PDF_PATH = os.path.join(BASE_DIR, "outputs", "insiderone_work_sample.pdf")

with open(METRICS_PATH, encoding="utf-8") as f:
    m = json.load(f)

micro = m["micro_averaged_metrics"]
ds = m["dataset_summary"]
err = m["error_breakdown"]
fp_cat = err["false_positive_categories"]
fn_tier = err["false_negatives_by_tier"]
scens = m["evaluation_scenarios"]
sc_a = scens["scenario_A_baseline_observed"]
sc_b = scens["scenario_B_alias_normalization_all_accepted"]
sc_c = scens["scenario_C_conservative_alias_normalization"]
sc_d = scens["scenario_D_combined_conservative_fix"]

os.makedirs(os.path.dirname(PDF_PATH), exist_ok=True)

# A4 is 210mm x 297mm; with 13mm left/right margins, content width = 184mm
doc = SimpleDocTemplate(
    PDF_PATH,
    pagesize=A4,
    leftMargin=13 * mm,
    rightMargin=13 * mm,
    topMargin=10 * mm,
    bottomMargin=9 * mm,
)

NAVY = colors.HexColor("#0F2942")
BLUE = colors.HexColor("#1D4ED8")
SUBTLE_BG = colors.HexColor("#EFF6FF")
HEADER_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
TEXT = colors.HexColor("#1E293B")
MUTED = colors.HexColor("#475569")

styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    "TitleA4",
    parent=styles["Heading1"],
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=16.5,
    textColor=NAVY,
    spaceAfter=2,
)
subtitle_style = ParagraphStyle(
    "SubA4",
    parent=styles["Normal"],
    fontName="Helvetica",
    fontSize=8.3,
    leading=10.5,
    textColor=MUTED,
    spaceAfter=4,
)
h2_style = ParagraphStyle(
    "H2A4",
    parent=styles["Heading2"],
    fontName="Helvetica-Bold",
    fontSize=9.8,
    leading=11.5,
    textColor=NAVY,
    spaceBefore=5.5,
    spaceAfter=2.5,
)
body_style = ParagraphStyle(
    "BodyA4",
    parent=styles["Normal"],
    fontName="Helvetica",
    fontSize=8.1,
    leading=10.6,
    textColor=TEXT,
    spaceAfter=2,
)
bullet_style = ParagraphStyle(
    "BulletA4",
    parent=body_style,
    leftIndent=9,
    firstLineIndent=-7,
    spaceAfter=1.8,
)
cell_style = ParagraphStyle(
    "CellA4",
    parent=styles["Normal"],
    fontName="Helvetica",
    fontSize=7.8,
    leading=10.0,
    textColor=TEXT,
)
cell_bold = ParagraphStyle(
    "CellBoldA4",
    parent=cell_style,
    fontName="Helvetica-Bold",
    textColor=NAVY,
)

story = []

# Header
story.append(Paragraph("AI & ML Skill-Tagging Audit: How Often Are These Skill Tags Right?", title_style))
story.append(
    Paragraph(
        f"Audit of {ds['total_job_descriptions']} job descriptions ({ds['total_predicted_tags']} predicted tags, {ds['total_ground_truth_skills']} expected skills) against the {ds['taxonomy_size']}-skill official taxonomy",
        subtitle_style,
    )
)
story.append(HRFlowable(width="100%", thickness=1.2, color=NAVY, spaceAfter=4))

# 1. Audit Methodology
story.append(Paragraph("1. Audit Methodology (Human-Reference Standard)", h2_style))
story.append(
    Paragraph(
        "• <b>Taxonomy &amp; Ground Truth:</b> Ground-truth labels are restricted strictly to the 54 canonical strings in <i>skill-list.csv</i> explicitly requested in each JD's requirement or preference clauses. Irrelevant taxonomy skills are not counted as True Negatives.",
        bullet_style,
    )
)
story.append(
    Paragraph(
        f"• <b>Required vs. Preferred Skills:</b> Both required ({ds['total_required_skills']}) and explicitly stated preferred/nice-to-have ({ds['total_preferred_skills']}) taxonomy skills are included in ground truth ({ds['total_ground_truth_skills']} total) and tracked separately to measure tier-level recall.",
        bullet_style,
    )
)
story.append(
    Paragraph(
        "• <b>Exact Equivalence &amp; Alias Policy:</b> Non-canonical tags fail exact taxonomy joins (counted as FP + FN). For remediation, aliases are split into <b>unambiguous</b> (16), <b>context-dependent</b> (2: <i>API</i>, <i>Social Media</i>), and <b>invalid soft skills</b> (16). Generic boilerplate (<i>\"Good communication matters in this team\"</i>) is excluded.",
        bullet_style,
    )
)

# 2. Quantitative Results
story.append(Paragraph("2. Baseline Quantitative Results (Micro-Averaged)", h2_style))

kpi_data = [
    ["True Positives", "False Positives", "False Negatives", "Tag Precision", "Skill Recall", "Micro F1"],
    [
        str(micro["true_positives"]),
        str(micro["false_positives"]),
        str(micro["false_negatives"]),
        f"{micro['tag_precision_pct']:.2f}% ({micro['true_positives']}/{micro['precision_denominator']})",
        f"{micro['skill_recall_pct']:.2f}% ({micro['true_positives']}/{micro['recall_denominator']})",
        f"{micro['f1_score_pct']:.2f}%",
    ],
]
kpi_table = Table(kpi_data, colWidths=[26 * mm, 26 * mm, 26 * mm, 41 * mm, 41 * mm, 24 * mm])
kpi_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), NAVY),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.8),
            ("BACKGROUND", (0, 1), (-1, 1), SUBTLE_BG),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, 1), 8.5),
            ("TEXTCOLOR", (0, 1), (-1, 1), BLUE),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]
    )
)
story.append(kpi_table)
story.append(Spacer(1, 3))
story.append(
    Paragraph(
        f"<b>Diagnostics:</b> Only <b>2/50 JDs</b> have zero errors (33 JDs have ≥1 FP; 42 JDs have ≥1 FN; mean 2.38 errors/JD). "
        f"Recall drops sharply on preferred skills: <b>{fn_tier['required_recall_pct']:.2f}%</b> on required ({ds['total_required_skills']-fn_tier['required_missed']}/{ds['total_required_skills']}) "
        f"vs. <b>{fn_tier['preferred_recall_pct']:.2f}%</b> on preferred ({ds['total_preferred_skills']-fn_tier['preferred_missed']}/{ds['total_preferred_skills']}).",
        body_style,
    )
)

# 3. Three Recurring Failure Patterns
story.append(Paragraph("3. Three Recurring Failure Patterns (46/46 False Positives)", h2_style))

fp_table_data = [
    ["Failure Pattern", "Count", "Verified Examples (jd_id: Predicted vs. Expected)", "Job-Matching Impact"],
    [
        Paragraph("<b>1. Non-Canonical Aliases &amp; Variants</b>", cell_bold),
        Paragraph(f"<b>{fp_cat['non_canonical_alias']} FP</b><br/>(+{fp_cat['non_canonical_alias']} FN)", cell_style),
        Paragraph(
            "<b>Unambiguous (16):</b> <i>Financial Modeling</i> → <i>Financial Modelling</i> (JD007); <i>Excel</i> → <i>Microsoft Excel</i> (JD020); <i>Node</i> → <i>Node.js</i> (JD003); <i>ML</i> (JD048)<br/>"
            "<b>Context-dep. (2):</b> <i>API</i> (JD023), <i>Social Media</i> (JD045)",
            cell_style,
        ),
        Paragraph("Breaks exact-match taxonomy joins; over-normalizing ambiguous terms risks false matches.", cell_style),
    ],
    [
        Paragraph("<b>2. Out-of-Taxonomy Soft Skills</b>", cell_bold),
        Paragraph(f"<b>{fp_cat['out_of_taxonomy_soft_skill']} FP</b>", cell_style),
        Paragraph(
            "<b>JD001:</b> <i>Teamwork</i>; <b>JD003:</b> <i>Leadership</i> (absent from JD &amp; taxonomy)<br/>"
            "<b>JD023:</b> <i>Communication</i> (not in taxonomy; matches boilerplate)",
            cell_style,
        ),
        Paragraph("Pollutes tag index with unindexed labels that cannot match student profiles.", cell_style),
    ],
    [
        Paragraph("<b>3. Suspected Company / Domain Leakage</b>", cell_bold),
        Paragraph(f"<b>{fp_cat['suspected_domain_leakage']} FP</b>", cell_style),
        Paragraph(
            "<b>JD007</b> (Finance @ Lumen <i>Cloud</i>): <i>Kubernetes</i><br/>"
            "<b>JD004</b> (Writer @ Orbit <i>Logistics</i>): <i>SAP</i>; <b>JD030</b> (HR @ Kosha <i>Fintech</i>): <i>Blockchain</i>",
            cell_style,
        ),
        Paragraph("Routes specialized tech students to unrelated non-tech roles (Finance, Writing, HR).", cell_style),
    ],
]
fp_table = Table(fp_table_data, colWidths=[37 * mm, 17 * mm, 78 * mm, 52 * mm])
fp_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), NAVY),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (1, 1), (1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
story.append(fp_table)

# 4. Recommended First Fix & Projected Evaluation Scenarios
story.append(Paragraph("4. Recommended First Fix &amp; Evaluation Scenarios", h2_style))
story.append(
    Paragraph(
        "• <b>Proposed Change:</b> Enforce <b>taxonomy-constrained output</b> (<i>skill-list.csv</i>) and normalize <b>only unambiguous 1-to-1 synonyms</b> (16 instances). Ambiguous abbreviations (<i>API</i>, <i>Social Media</i>) require contextual evidence and are rejected in conservative mode to prevent over-normalization.",
        bullet_style,
    )
)

scen_data = [
    ["Evaluation Scenario (B–D are counterfactual projections on 50 JDs, not measured on a test set)", "TP", "FP", "FN", "Precision", "Recall", "F1"],
    ["A. Baseline (Observed)", str(sc_a["tp"]), str(sc_a["fp"]), str(sc_a["fn"]), f"{sc_a['precision_pct']:.2f}%", f"{sc_a['recall_pct']:.2f}%", f"{sc_a['f1_pct']:.2f}%"],
    ["B. All Accepted Aliases (16 unambiguous + 2 context-verified; soft skills kept)", str(sc_b["tp"]), str(sc_b["fp"]), str(sc_b["fn"]), f"{sc_b['precision_pct']:.2f}%", f"{sc_b['recall_pct']:.2f}%", f"{sc_b['f1_pct']:.2f}%"],
    ["C. Conservative Aliases Only (16 unambiguous only; API & Social Media kept as FP)", str(sc_c["tp"]), str(sc_c["fp"]), str(sc_c["fn"]), f"{sc_c['precision_pct']:.2f}%", f"{sc_c['recall_pct']:.2f}%", f"{sc_c['f1_pct']:.2f}%"],
    ["D. Combined Conservative Fix (16 unambiguous normalized + 18 unmapped rejected)", str(sc_d["tp"]), str(sc_d["fp"]), str(sc_d["fn"]), f"{sc_d['precision_pct']:.2f}%", f"{sc_d['recall_pct']:.2f}%", f"{sc_d['f1_pct']:.2f}%"],
]
scen_table = Table(scen_data, colWidths=[104 * mm, 11 * mm, 11 * mm, 11 * mm, 16.5 * mm, 15.5 * mm, 15 * mm])
scen_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), NAVY),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.6),
            ("BACKGROUND", (0, 4), (-1, 4), SUBTLE_BG),
            ("FONTNAME", (0, 4), (-1, 4), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 4), (-1, 4), NAVY),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 2.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
story.append(Spacer(1, 2))
story.append(scen_table)
story.append(Spacer(1, 3))
story.append(
    Paragraph(
        "• <b>Validation Plan:</b> Evaluate baseline vs. constrained+normalized tagger on an unseen, stratified validation set (100–200 human-audited JDs) measuring micro Precision, Recall, F1, Out-of-Taxonomy Rate (target: 0.0%), and Required/Preferred Recall via paired bootstrap resampling.",
        bullet_style,
    )
)

doc.build(story)

pdf_bytes = open(PDF_PATH, "rb").read()
pages = re.findall(rb"/Type\s*/Page\b", pdf_bytes)
if len(pages) != 1:
    raise ValueError(f"Expected 1-page PDF, but generated {len(pages)} pages!")

print(f"Generated 1-page A4 PDF: {PDF_PATH} ({len(pdf_bytes)} bytes)")
