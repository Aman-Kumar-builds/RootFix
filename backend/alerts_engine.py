"""Rule-based emerging issue & repeat-reopen alert engine for RootFix."""
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from config import (
    ALERT_MIN_RECENT_COUNT,
    ALERT_PREV_DAYS,
    ALERT_RECENT_DAYS,
    ALERT_REPEAT_MIN_COUNT,
    ALERT_REPEAT_RATE_PCT,
    ALERT_SURGE_MULTIPLIER,
)
from database import db_session


def sync_alerts() -> List[Dict]:
    """Detect surge & repeat alerts from SQLite and upsert into alerts table."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    with db_session() as conn:
        max_date_row = conn.execute("SELECT MAX(created_date) FROM complaints").fetchone()
        max_date_str = (max_date_row[0] if max_date_row and max_date_row[0] else "2026-11-30")
        max_dt = datetime.strptime(max_date_str, "%Y-%m-%d")
        recent_start = (max_dt - timedelta(days=ALERT_RECENT_DAYS)).strftime("%Y-%m-%d")
        prev_start = (max_dt - timedelta(days=ALERT_RECENT_DAYS + ALERT_PREV_DAYS)).strftime("%Y-%m-%d")

        # 1. Surge alerts
        surge_rows = conn.execute(
            """
            SELECT district, block, category,
                   SUM(CASE WHEN created_date >= ? THEN 1 ELSE 0 END) AS recent_cnt,
                   SUM(CASE WHEN created_date >= ? AND created_date < ? THEN 1 ELSE 0 END) AS prev_cnt,
                   MAX(cluster_id) AS cluster_id
            FROM complaints
            GROUP BY district, block, category
            HAVING recent_cnt >= ?
            """,
            (recent_start, prev_start, recent_start, ALERT_MIN_RECENT_COUNT),
        ).fetchall()

        detected = []
        baseline_factor = max(1.0, ALERT_PREV_DAYS / float(ALERT_RECENT_DAYS))
        for r in surge_rows:
            baseline = max(1.0, r["prev_cnt"] / baseline_factor)
            ratio = round(r["recent_cnt"] / baseline, 1)
            if ratio >= ALERT_SURGE_MULTIPLIER:
                key = f"surge|{r['district']}|{r['block']}|{r['category']}"
                detected.append({
                    "alert_key": key,
                    "alert_type": "surge",
                    "district": r["district"],
                    "block": r["block"],
                    "category": r["category"],
                    "cluster_id": r["cluster_id"],
                    "change_summary": f"{ratio}x surge ({r['recent_cnt']} in {ALERT_RECENT_DAYS}d vs {round(baseline, 1)} baseline)",
                    "message_en": f"{r['category']} complaints in {r['block']} ({r['district']}) rose {ratio}x in the last {ALERT_RECENT_DAYS} days.",
                    "message_hi": f"{r['block']} ({r['district']}) में {r['category']} शिकायतें पिछले {ALERT_RECENT_DAYS} दिनों में {ratio}x बढ़ी हैं।",
                })

        # 2. Repeat-reopen alerts
        repeat_rows = conn.execute(
            """
            SELECT district, block, category,
                   COUNT(*) AS total_cnt,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_cnt,
                   ROUND(100.0 * SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate,
                   MAX(cluster_id) AS cluster_id
            FROM complaints
            GROUP BY district, block, category
            HAVING repeat_cnt >= ?
            """,
            (ALERT_REPEAT_MIN_COUNT,),
        ).fetchall()

        for r in repeat_rows:
            if r["repeat_rate"] >= ALERT_REPEAT_RATE_PCT:
                key = f"repeat|{r['district']}|{r['block']}|{r['category']}"
                detected.append({
                    "alert_key": key,
                    "alert_type": "repeat",
                    "district": r["district"],
                    "block": r["block"],
                    "category": r["category"],
                    "cluster_id": r["cluster_id"],
                    "change_summary": f"{r['repeat_rate']}% repeat rate ({r['repeat_cnt']}/{r['total_cnt']} reopened)",
                    "message_en": f"Closed {r['category']} complaints in {r['block']} ({r['district']}) are reopening repeatedly ({r['repeat_rate']}%).",
                    "message_hi": f"{r['block']} ({r['district']}) में {r['category']} की बंद शिकायतें बार-बार ({r['repeat_rate']}%) लौट रही हैं।",
                })

        for a in detected:
            existing = conn.execute(
                "SELECT id, status FROM alerts WHERE alert_key = ?", (a["alert_key"],)
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE alerts
                    SET change_summary = ?, message_en = ?, message_hi = ?, cluster_id = ?
                    WHERE id = ?
                    """,
                    (a["change_summary"], a["message_en"], a["message_hi"], a["cluster_id"], existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO alerts (
                        alert_key, alert_type, district, block, category, cluster_id,
                        change_summary, message_en, message_hi, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
                    """,
                    (
                        a["alert_key"], a["alert_type"], a["district"], a["block"],
                        a["category"], a["cluster_id"], a["change_summary"],
                        a["message_en"], a["message_hi"], now_str,
                    ),
                )

        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY CASE status WHEN 'active' THEN 1 WHEN 'seen' THEN 2 ELSE 3 END, id DESC"
        ).fetchall()
    return [dict(r) for r in rows]
