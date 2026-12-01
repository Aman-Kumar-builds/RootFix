"""Bootstrap script to initialize SQLite database, generate synthetic data, and run ML pipeline."""
import json
import os
from datetime import datetime, timezone

import pandas as pd

from auth import seed_demo_users
from data_generator import generate_synthetic_complaints
from database import db_session, init_db, log_audit
from ml_pipeline import run_full_ml_pipeline

EVAL_CACHE_PATH = os.path.join(os.path.dirname(__file__), "eval_cache.json")


def bootstrap_if_needed(force: bool = False) -> dict:
    """Populate SQLite DB if empty (or if force=True). Returns evaluation dict."""
    init_db()
    seed_demo_users()
    with db_session() as conn:
        count = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        if count > 0 and not force:
            if os.path.exists(EVAL_CACHE_PATH):
                with open(EVAL_CACHE_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            return {}

        if force:
            for tbl in [
                "complaints",
                "clusters",
                "recommendations",
                "officer_feedback",
                "interventions",
                "audit_log",
            ]:
                conn.execute(f"DELETE FROM {tbl}")

        records = generate_synthetic_complaints(total=1500, seed=42)
        df = pd.DataFrame(records)
        ml_res = run_full_ml_pipeline(df)
        proc_df = ml_res["df"]

        # Insert complaints
        conn.executemany(
            """
            INSERT INTO complaints (
                id, text, department, district, block, category, created_date,
                status, reopened, repeat_of, resolution_note, latitude, longitude,
                cluster_id, resolution_quality_score, is_vague_closure, predicted_category
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    r["id"], r["text"], r["department"], r["district"], r["block"],
                    r["category"], r["created_date"], r["status"], r["reopened"],
                    r["repeat_of"], r["resolution_note"], float(r["latitude"]),
                    float(r["longitude"]), int(r["cluster_id"]),
                    float(r["resolution_quality_score"]), int(r["is_vague_closure"]),
                    r["predicted_category"],
                )
                for _, r in proc_df.iterrows()
            ],
        )

        # Insert clusters
        conn.executemany(
            """
            INSERT INTO clusters (
                id, title, title_hi, root_cause, root_cause_hi, department, category,
                district, block, complaint_count, repeat_count, repeat_rate,
                avg_resolution_score, sample_texts, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["id"], c["title"], c["title_hi"], c["root_cause"], c["root_cause_hi"],
                    c["department"], c["category"], c["district"], c["block"],
                    c["complaint_count"], c["repeat_count"], c["repeat_rate"],
                    c["avg_resolution_score"], c["sample_texts"], c["created_at"],
                )
                for c in ml_res["clusters"]
            ],
        )

        # Insert recommendations
        conn.executemany(
            """
            INSERT INTO recommendations (
                cluster_id, rec_type, action_en, action_hi, why_en, why_hi, priority,
                status, llm_source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    rec["cluster_id"], rec.get("rec_type", "General"), rec["action_en"], rec["action_hi"],
                    rec["why_en"], rec["why_hi"], rec["priority"],
                    rec["status"], rec["llm_source"], rec["created_at"],
                )
                for rec in ml_res["recommendations"]
            ],
        )

        # Find Kolar Water cluster id for the ready-made demo intervention story
        kolar_row = conn.execute(
            "SELECT id FROM clusters WHERE block = 'Kolar' AND category = 'Water Supply' LIMIT 1"
        ).fetchone()
        kolar_cid = kolar_row["id"] if kolar_row else 1
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        conn.execute(
            """
            INSERT INTO interventions (
                cluster_id, district, block, department, action_taken, action_date,
                officer_name, user_id, username, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kolar_cid,
                "Bhopal",
                "Kolar",
                "PHE / Jal Nigam",
                "Replaced 120m corroded main distribution pipeline & sluice valve in Sector 4",
                "2026-09-01",
                "R. K. Patel (Block Officer)",
                2,
                "officer_demo",
                "40 water complaints in 3 months dropped to 4 minor cases in the following 3 months.",
                now_str,
            ),
        )

        # Initial audit log entries for model outputs and demo intervention
        log_audit(
            conn,
            "System",
            "PRIVACY_REDACTION",
            "complaints",
            "ALL",
            f"Redacted PII (names, phones, addresses) across {len(proc_df)} synthetic grievances before ML analysis.",
            "Rule: de-identified at ingestion; block-level geo only.",
            username="system",
        )
        log_audit(
            conn,
            "Model",
            "ML_CLUSTERING",
            "clusters",
            f"1-{len(ml_res['clusters'])}",
            f"Clustered {len(proc_df)} multilingual complaints using {ml_res['evaluation']['model_name']} + KMeans.",
            f"Macro F1: {ml_res['evaluation']['macro_f1']}",
            username="ml-pipeline",
        )
        for rec in ml_res["recommendations"]:
            log_audit(
                conn,
                "Model",
                "RECOMMENDATION_GENERATED",
                "cluster",
                str(rec["cluster_id"]),
                f"Generated preventive recommendation ({rec['llm_source']}) for Cluster #{rec['cluster_id']}",
                rec["action_en"],
                username="ml-pipeline",
            )
        log_audit(
            conn,
            "Officer",
            "INTERVENTION_LOGGED",
            "cluster",
            str(kolar_cid),
            "Officer logged pipeline replacement intervention in Kolar block, Bhopal.",
            "Action date: 2026-09-01",
            username="officer_demo",
        )

        with open(EVAL_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(ml_res["evaluation"], f, indent=2)

        return ml_res["evaluation"]


def recompute_all_from_complaints(actor_username: str = "system") -> dict:
    """Re-run embeddings, clustering, quality scoring, and recommendations on all complaints in SQLite."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, text, department, district, block, category, created_date,
                   status, reopened, repeat_of, resolution_note, latitude, longitude
            FROM complaints
            """
        ).fetchall()
        df = pd.DataFrame([dict(r) for r in rows])
        ml_res = run_full_ml_pipeline(df)
        proc_df = ml_res["df"]

        # Preserve prior recommendation statuses by rec_type if any
        prev_status = {}
        for r in conn.execute("SELECT rec_type, status FROM recommendations").fetchall():
            if r["status"] in ("accepted", "rejected"):
                prev_status[r["rec_type"]] = r["status"]

        conn.executemany(
            """
            UPDATE complaints
            SET cluster_id = ?, resolution_quality_score = ?, is_vague_closure = ?, predicted_category = ?
            WHERE id = ?
            """,
            [
                (
                    int(r["cluster_id"]),
                    float(r["resolution_quality_score"]),
                    int(r["is_vague_closure"]),
                    r["predicted_category"],
                    r["id"],
                )
                for _, r in proc_df.iterrows()
            ],
        )

        conn.execute("DELETE FROM clusters")
        conn.executemany(
            """
            INSERT INTO clusters (
                id, title, title_hi, root_cause, root_cause_hi, department, category,
                district, block, complaint_count, repeat_count, repeat_rate,
                avg_resolution_score, sample_texts, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["id"], c["title"], c["title_hi"], c["root_cause"], c["root_cause_hi"],
                    c["department"], c["category"], c["district"], c["block"],
                    c["complaint_count"], c["repeat_count"], c["repeat_rate"],
                    c["avg_resolution_score"], c["sample_texts"], c["created_at"],
                )
                for c in ml_res["clusters"]
            ],
        )

        conn.execute("DELETE FROM recommendations")
        conn.executemany(
            """
            INSERT INTO recommendations (
                cluster_id, rec_type, action_en, action_hi, why_en, why_hi, priority,
                status, llm_source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    rec["cluster_id"],
                    rec.get("rec_type", "General"),
                    rec["action_en"],
                    rec["action_hi"],
                    rec["why_en"],
                    rec["why_hi"],
                    rec["priority"],
                    prev_status.get(rec.get("rec_type", "General"), rec["status"]),
                    rec["llm_source"],
                    rec["created_at"],
                )
                for rec in ml_res["recommendations"]
            ],
        )

        log_audit(
            conn,
            "Model",
            "PIPELINE_RECOMPUTED",
            "clusters",
            f"1-{len(ml_res['clusters'])}",
            f"Re-ran ML clustering & scoring on {len(proc_df)} complaints triggered by {actor_username}.",
            f"Macro F1: {ml_res['evaluation']['macro_f1']}",
            username=actor_username,
        )

    with open(EVAL_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(ml_res["evaluation"], f, indent=2)

    return {
        "clusters_count": len(ml_res["clusters"]),
        "evaluation": ml_res["evaluation"],
    }


if __name__ == "__main__":
    ev = bootstrap_if_needed(force=True)
    print("Bootstrap complete:", json.dumps(ev, indent=2))
