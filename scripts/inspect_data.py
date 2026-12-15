import os
from collections import Counter
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JD_PATH = os.path.join(BASE_DIR, "data", "job-descriptions-tagged.csv")
SKILL_LIST_PATH = os.path.join(BASE_DIR, "data", "skill-list.csv")

jd_df = pd.read_csv(JD_PATH)
skills_df = pd.read_csv(SKILL_LIST_PATH)

expected_jd_cols = ["jd_id", "title", "company", "description", "model_tags"]
if list(jd_df.columns) != expected_jd_cols:
    raise ValueError(f"Unexpected JD columns: {list(jd_df.columns)}")
if list(skills_df.columns) != ["skill"]:
    raise ValueError(f"Unexpected skill-list columns: {list(skills_df.columns)}")
if jd_df.isna().sum().sum() != 0 or skills_df.isna().sum().sum() != 0:
    raise ValueError("Missing values detected in input CSVs")
if jd_df["jd_id"].duplicated().sum() != 0 or skills_df["skill"].duplicated().sum() != 0:
    raise ValueError("Duplicate IDs or skills detected in input CSVs")

print("=== job-descriptions-tagged.csv ===")
print("Shape:", jd_df.shape)
print("Columns & Dtypes:\n", jd_df.dtypes)
print("\nMissing values:\n", jd_df.isna().sum())
print("\nDuplicate jd_id:", jd_df["jd_id"].duplicated().sum())
print("Unique titles:", sorted(jd_df["title"].unique()))
print("Unique companies:", sorted(jd_df["company"].unique()))

print("\n=== skill-list.csv ===")
print("Shape:", skills_df.shape)
print("Columns & Dtypes:\n", skills_df.dtypes)
print("\nMissing values:\n", skills_df.isna().sum())
print("Duplicate skills:", skills_df["skill"].duplicated().sum())

taxonomy = set(skills_df["skill"].str.strip())
print(f"\nTotal taxonomy skills: {len(taxonomy)}")

all_pred_tags = []
for _, row in jd_df.iterrows():
    tags = [t.strip() for t in str(row["model_tags"]).split(";") if t.strip()]
    all_pred_tags.extend(tags)

unique_pred = sorted(set(all_pred_tags))
non_taxonomy = sorted(set(all_pred_tags) - taxonomy)

print(f"Total predicted tag instances: {len(all_pred_tags)}")
print(f"Unique predicted tags: {len(unique_pred)}")
print("Predicted tags NOT in official taxonomy:", non_taxonomy)

cnt = Counter(all_pred_tags)
print("\nNon-taxonomy tag counts:")
for t in non_taxonomy:
    jds = jd_df[jd_df["model_tags"].str.contains(rf"(?:^|;\s*){t}(?:\s*;|$)", regex=True)]["jd_id"].tolist()
    print(f"  {t}: {cnt[t]} -> {jds}")
