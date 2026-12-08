"""Safe, non-destructive SQLite-to-PostgreSQL migration script for Scriptoria."""

import argparse
import sqlite3
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.db.postgres import init_postgres_db, postgres_db_session

TABLES_IN_ORDER = [
    "users",
    "password_reset_tokens",
    "projects",
    "stories",
    "screenplays",
    "characters",
    "character_memories",
    "scene_analyses",
    "production_plans",
    "vfx_videos",
    "vfx_analyses",
    "director_analyses",
    "emotion_analyses",
    "character_relationship_analyses",
    "costume_analyses",
    "prop_analyses",
    "character_visual_profiles",
    "cinematic_previews",
    "cinematic_scene_assets",
    "image_generation_usage",
]


def migrate(sqlite_path: str, postgres_url: str) -> None:
    if not Path(sqlite_path).exists():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    init_postgres_db(postgres_url)

    src = sqlite3.connect(sqlite_path)
    src.row_factory = sqlite3.Row
    try:
        with postgres_db_session(postgres_url) as dst:
            for table in TABLES_IN_ORDER:
                exists = src.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                    (table,),
                ).fetchone()
                if not exists:
                    continue

                rows = src.execute(f"SELECT * FROM {table} ORDER BY id ASC;").fetchall()
                if not rows:
                    print(f"{table}: 0 rows (skipped)")
                    continue

                cols = list(rows[0].keys())
                col_list = ", ".join(cols)
                placeholders = ", ".join(["?"] * len(cols))
                sql = (
                    f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) "
                    f"ON CONFLICT (id) DO NOTHING;"
                )
                for row in rows:
                    dst.execute(sql, tuple(row[c] for c in cols))

                # Advance PostgreSQL sequence past max(id)
                dst.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM {table}), 1), true);"
                )

                # Content-level verification (not just row counts)
                pg_rows = dst.execute(f"SELECT {col_list} FROM {table} ORDER BY id ASC;").fetchall()
                src_by_id = {row["id"]: {c: row[c] for c in cols} for row in rows}
                pg_by_id = {row["id"]: {c: row[c] for c in cols} for row in pg_rows}

                missing_ids = sorted(set(src_by_id) - set(pg_by_id))
                extra_ids = sorted(set(pg_by_id) - set(src_by_id))
                conflicting_ids = sorted(
                    rid for rid in (set(src_by_id) & set(pg_by_id)) if src_by_id[rid] != pg_by_id[rid]
                )

                status = "OK" if not missing_ids and not conflicting_ids else "MISMATCH"
                print(
                    f"{table}: source={len(rows)} dest={len(pg_rows)} "
                    f"missing={len(missing_ids)} extra={len(extra_ids)} "
                    f"conflicting={len(conflicting_ids)} status={status}"
                )
                if missing_ids or conflicting_ids:
                    raise RuntimeError(
                        f"Verification failed for {table}: missing={missing_ids[:10]}, "
                        f"conflicting={conflicting_ids[:10]}"
                    )
    finally:
        src.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate Scriptoria SQLite data to PostgreSQL.")
    parser.add_argument("--sqlite", default=str(BACKEND_DIR / "data" / "scriptoria.db"))
    parser.add_argument("--postgres-url", required=True)
    args = parser.parse_args()
    migrate(args.sqlite, args.postgres_url)
