"""ML & LLM pipeline for RootFix: multilingual embeddings, clustering, repeat detection, resolution scoring, and evaluation."""
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import train_test_split

from llm_service import generate_cluster_insight, score_resolution_batch_with_gemini

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

_embedder = None
_embedder_type = "none"


def get_embedder():
    """Load sentence-transformers multilingual model lazily (or TF-IDF on low-RAM free hosts)."""
    global _embedder, _embedder_type
    if _embedder is not None:
        return _embedder, _embedder_type
    use_lite = os.getenv("USE_LIGHTWEIGHT_EMBEDDINGS", "").strip().lower() in ("1", "true", "yes")
    if not use_lite:
        try:
            from sentence_transformers import SentenceTransformer

            _embedder = SentenceTransformer(MODEL_NAME)
            _embedder_type = MODEL_NAME
            return _embedder, _embedder_type
        except Exception:
            pass
    _embedder = TfidfVectorizer(max_features=512, ngram_range=(1, 2))
    _embedder_type = "tfidf-fallback"
    return _embedder, _embedder_type


def encode_texts(texts: List[str]) -> np.ndarray:
    """Encode multilingual texts into dense normalized embeddings."""
    model, mtype = get_embedder()
    if mtype == MODEL_NAME:
        embs = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        return np.asarray(embs, dtype=np.float32)
    else:
        mat = model.fit_transform(texts).toarray()
        norms = np.linalg.norm(mat, axis=1, keepdims=True) + 1e-9
        return (mat / norms).astype(np.float32)


VAGUE_TERMS = {
    "resolved",
    "done",
    "checked",
    "ok",
    "thik kar diya",
    "issue solved",
    "closed as per report",
    "dekh liya gaya",
    "fixed",
    "closed",
}

CONCRETE_TERMS = [
    "replaced",
    "repaired",
    "installed",
    "synced",
    "desilted",
    "tested",
    "verified",
    "upgraded",
    "restored",
    "welded",
    "flushed",
    "suspended",
    "audited",
    "balanced",
    "rebuilt",
    "deployed",
    "valve",
    "transformer",
    "pipeline",
    "cable",
    "pos",
]


def score_resolution_note(note: str, status: str) -> Tuple[float, int]:
    """
    Rule-based closure note scoring from 0 to 100.
    Returns (score, is_vague_closure).
    """
    if status != "Closed":
        return 0.0, 0
    cleaned = (note or "").strip().lower()
    if not cleaned:
        return 12.0, 1
    if cleaned in VAGUE_TERMS or len(cleaned) <= 18:
        return round(15.0 + min(len(cleaned), 15), 1), 1

    hits = sum(1 for kw in CONCRETE_TERMS if kw in cleaned)
    length_bonus = min(35.0, len(cleaned) * 0.45)
    keyword_bonus = min(50.0, hits * 14.0)
    score = min(98.0, 15.0 + length_bonus + keyword_bonus)
    is_vague = 1 if score < 45.0 else 0
    return round(score, 1), is_vague


def _top_closure_words(notes: List[str], limit: int = 6) -> List[str]:
    words: List[str] = []
    stop = {"the", "and", "to", "in", "of", "for", "with", "as", "per", "all", "on"}
    for n in notes:
        for w in re.findall(r"[a-zA-Z]{3,}", (n or "").lower()):
            if w not in stop:
                words.append(w)
    return [w for w, _ in Counter(words).most_common(limit)]


def run_full_ml_pipeline(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Run embeddings, clustering, resolution scoring, repeat detection, and classification evaluation.
    """
    texts = df["text"].tolist()
    embeddings = encode_texts(texts)

    n_clusters = min(10, max(2, len(df) // 50))
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(embeddings)
    df = df.copy()
    df["cluster_id"] = cluster_labels + 1

    # Resolution quality scoring (rule-based baseline + optional Gemini batch refinement)
    scores = []
    vague_flags = []
    for note, status in zip(df["resolution_note"], df["status"]):
        sc, vg = score_resolution_note(note, status)
        scores.append(sc)
        vague_flags.append(vg)
    df["resolution_quality_score"] = scores
    df["is_vague_closure"] = vague_flags

    closed_sample = df[df["status"] == "Closed"].head(25)
    if len(closed_sample) > 0:
        batch_items = [
            {"id": str(r["id"]), "text": str(r["text"]), "resolution_note": str(r["resolution_note"])}
            for _, r in closed_sample.iterrows()
        ]
        gemini_scores = score_resolution_batch_with_gemini(batch_items)
        if gemini_scores:
            for idx, r in df.iterrows():
                rid = str(r["id"])
                if rid in gemini_scores:
                    g_score, _ = gemini_scores[rid]
                    df.at[idx, "resolution_quality_score"] = round(g_score, 1)
                    df.at[idx, "is_vague_closure"] = 1 if g_score < 45.0 else 0

    # Classification evaluation (honest stratified split on imbalanced data)
    y = df["category"].tolist()
    X_train, X_test, y_train, y_test = train_test_split(
        embeddings, y, test_size=0.2, random_state=42, stratify=y
    )
    clf = LogisticRegression(max_iter=1000, random_state=42)
    clf.fit(X_train, y_train)
    y_pred_test = clf.predict(X_test)
    df["predicted_category"] = clf.predict(embeddings)

    macro_f1 = round(float(f1_score(y_test, y_pred_test, average="macro")), 3)
    weighted_f1 = round(float(f1_score(y_test, y_pred_test, average="weighted")), 3)
    report = classification_report(y_test, y_pred_test, output_dict=True, zero_division=0)
    per_class = []
    for cls_name in sorted(df["category"].unique()):
        if cls_name in report:
            per_class.append({
                "category": cls_name,
                "precision": round(float(report[cls_name]["precision"]), 3),
                "recall": round(float(report[cls_name]["recall"]), 3),
                "f1": round(float(report[cls_name]["f1-score"]), 3),
                "support": int(report[cls_name]["support"]),
            })

    # Build cluster summaries & recommendations
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    clusters_out: List[Dict[str, Any]] = []
    recs_out: List[Dict[str, Any]] = []

    for cid, grp in df.groupby("cluster_id"):
        dom_cat = grp["category"].mode().iloc[0]
        dom_dept = grp["department"].mode().iloc[0]
        dom_dist = grp["district"].mode().iloc[0]
        dom_block = grp["block"].mode().iloc[0]
        count = int(len(grp))
        repeat_count = int((grp["reopened"] == "yes").sum())
        repeat_rate = round((repeat_count / count) * 100, 1) if count else 0.0
        closed_grp = grp[grp["status"] == "Closed"]
        avg_res = round(float(closed_grp["resolution_quality_score"].mean()), 1) if len(closed_grp) else 50.0
        samples = grp["text"].head(15).tolist()
        common_words = _top_closure_words(closed_grp["resolution_note"].tolist())

        insight, llm_source = generate_cluster_insight(
            category=dom_cat,
            block=dom_block,
            district=dom_dist,
            count=count,
            repeat_count=repeat_count,
            repeat_rate=repeat_rate,
            avg_score=avg_res,
            samples=samples,
            common_closure_words=common_words,
        )
        clusters_out.append({
            "id": int(cid),
            "title": insight["title"],
            "title_hi": insight["title_hi"],
            "root_cause": insight["root_cause"],
            "root_cause_hi": insight["root_cause_hi"],
            "department": dom_dept,
            "category": dom_cat,
            "district": dom_dist,
            "block": dom_block,
            "complaint_count": count,
            "repeat_count": repeat_count,
            "repeat_rate": repeat_rate,
            "avg_resolution_score": avg_res,
            "sample_texts": json.dumps(samples[:4], ensure_ascii=False),
            "created_at": now_str,
        })

        priority = "High" if (repeat_rate >= 25 or count >= 140) else ("Medium" if repeat_rate >= 15 else "Low")
        recs_out.append({
            "cluster_id": int(cid),
            "rec_type": dom_cat,
            "action_en": insight["action_en"],
            "action_hi": insight["action_hi"],
            "why_en": insight["why_en"],
            "why_hi": insight["why_hi"],
            "priority": priority,
            "status": "pending",
            "llm_source": llm_source,
            "created_at": now_str,
        })

    sim_pairs = 0
    for (_, _), grp in df.groupby(["block", "category"]):
        if len(grp) >= 2:
            idx = grp.index.to_numpy()[:30]
            sub_emb = embeddings[idx]
            sim = cosine_similarity(sub_emb)
            np.fill_diagonal(sim, 0)
            sim_pairs += int((sim >= 0.82).sum() // 2)

    return {
        "df": df,
        "clusters": clusters_out,
        "recommendations": recs_out,
        "evaluation": {
            "model_name": _embedder_type,
            "macro_f1": macro_f1,
            "weighted_f1": weighted_f1,
            "per_class": per_class,
            "semantic_duplicate_pairs": sim_pairs,
            "synthetic_note": "Evaluated on 20% stratified holdout of synthetic multilingual grievances (imbalanced classes). Real-world accuracy depends on field data quality.",
        },
    }
