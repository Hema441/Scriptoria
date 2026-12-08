"""PostgreSQL adapter providing sqlite3-compatible db_session and idempotent init_db."""

from contextlib import contextmanager
import re
import sqlite3


def _replace_placeholders_outside_literals(sql: str) -> str:
    """Replace '?' with '%s' only outside single/double quotes and SQL comments."""
    out = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if in_line_comment:
            out.append(ch)
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            out.append(ch)
            if ch == "*" and nxt == "/":
                out.append(nxt)
                in_block_comment = False
                i += 1
        elif in_single:
            out.append(ch)
            if ch == "'" and nxt == "'":
                out.append(nxt)
                i += 1
            elif ch == "'":
                in_single = False
        elif in_double:
            out.append(ch)
            if ch == '"' and nxt == '"':
                out.append(nxt)
                i += 1
            elif ch == '"':
                in_double = False
        else:
            if ch == "-" and nxt == "-":
                out.append(ch)
                out.append(nxt)
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                out.append(ch)
                out.append(nxt)
                in_block_comment = True
                i += 1
            elif ch == "'":
                out.append(ch)
                in_single = True
            elif ch == '"':
                out.append(ch)
                in_double = True
            elif ch == "?":
                out.append("%s")
            else:
                out.append(ch)
        i += 1

    return "".join(out)


def _translate_sql(sql: str) -> tuple[str, bool]:
    """Translate sqlite3 '?' placeholders to psycopg '%s' and add RETURNING id on INSERT."""
    translated = _replace_placeholders_outside_literals(sql)
    stripped = translated.strip().rstrip(";")
    is_insert = bool(re.match(r"^INSERT\s+INTO\s+", stripped, re.IGNORECASE))
    has_returning = bool(re.search(r"\bRETURNING\b", stripped, re.IGNORECASE))
    if is_insert and not has_returning:
        translated = f"{stripped} RETURNING id;"
        return translated, True
    return translated, False


class PostgresCursorWrapper:
    def __init__(self, cursor, lastrowid=None):
        self._cursor = cursor
        self.lastrowid = lastrowid

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()


class PostgresConnectionWrapper:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql: str, params=()):
        import psycopg

        translated, added_returning = _translate_sql(sql)
        try:
            cur = self._conn.execute(translated, params)
            lastrowid = None
            if added_returning:
                row = cur.fetchone()
                if row and "id" in row:
                    lastrowid = row["id"]
            return PostgresCursorWrapper(cur, lastrowid=lastrowid)
        except psycopg.Error as exc:
            # Raise sqlite3.DatabaseError (subclass of sqlite3.Error) so existing
            # route handlers' `except sqlite3.Error:` blocks handle PG errors uniformly.
            raise sqlite3.DatabaseError(str(exc)) from exc

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


@contextmanager
def postgres_db_session(database_url: str):
    """Context manager yielding a PostgreSQL connection with automatic commit/rollback."""
    import psycopg
    from psycopg.rows import dict_row

    conn = psycopg.connect(database_url, row_factory=dict_row)
    wrapper = PostgresConnectionWrapper(conn)
    try:
        yield wrapper
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migration_001_initial_schema(conn) -> None:
    """Create all 16 baseline Scriptoria tables and indexes."""
    statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                session_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);",
            """
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                token_type TEXT NOT NULL DEFAULT 'otp',
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT NOT NULL,
                used_at TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            "CREATE INDEX IF NOT EXISTS idx_reset_tokens_user_id ON password_reset_tokens(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_reset_tokens_token_hash ON password_reset_tokens(token_hash);",
            """
            CREATE TABLE IF NOT EXISTS projects (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                logline TEXT DEFAULT '',
                genre TEXT DEFAULT '',
                format TEXT DEFAULT 'Feature Film',
                tone TEXT DEFAULT '',
                language TEXT NOT NULL DEFAULT 'English',
                visual_style TEXT DEFAULT '',
                stage TEXT DEFAULT 'Concept & Setup',
                progress INTEGER DEFAULT 12,
                scenes_count INTEGER DEFAULT 0,
                characters_count INTEGER DEFAULT 0,
                shoot_days INTEGER DEFAULT 14,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            "CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);",
            """
            CREATE TABLE IF NOT EXISTS stories (
                id SERIAL PRIMARY KEY,
                project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                premise TEXT NOT NULL,
                synopsis TEXT DEFAULT '',
                structure TEXT DEFAULT '',
                pacing TEXT DEFAULT '',
                genre TEXT DEFAULT '',
                tone TEXT DEFAULT '',
                language TEXT NOT NULL DEFAULT 'English',
                model TEXT DEFAULT '',
                story_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS screenplays (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                story_id INTEGER REFERENCES stories(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                model TEXT DEFAULT '',
                scenes_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS characters (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                age TEXT DEFAULT '',
                role TEXT DEFAULT '',
                personality TEXT DEFAULT '',
                backstory TEXT DEFAULT '',
                appearance TEXT DEFAULT '',
                arc TEXT DEFAULT '',
                relationships TEXT DEFAULT '',
                source TEXT DEFAULT 'manual',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS character_memories (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                character_id INTEGER REFERENCES characters(id) ON DELETE CASCADE,
                character_name TEXT NOT NULL,
                memory_text TEXT NOT NULL,
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS scene_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                scene_number TEXT NOT NULL,
                scene_heading TEXT NOT NULL,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS production_plans (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER REFERENCES screenplays(id) ON DELETE SET NULL,
                model TEXT DEFAULT '',
                plan_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS vfx_videos (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER REFERENCES screenplays(id) ON DELETE SET NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL DEFAULT 0,
                duration_seconds REAL NOT NULL DEFAULT 0.0,
                fps REAL NOT NULL DEFAULT 0.0,
                frame_count INTEGER NOT NULL DEFAULT 0,
                width INTEGER NOT NULL DEFAULT 0,
                height INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS vfx_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER REFERENCES screenplays(id) ON DELETE SET NULL,
                video_id INTEGER REFERENCES vfx_videos(id) ON DELETE SET NULL,
                analysis_mode TEXT NOT NULL,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS director_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                analysis_mode TEXT NOT NULL,
                scene_number TEXT DEFAULT '',
                scene_heading TEXT DEFAULT '',
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS emotion_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                analysis_mode TEXT NOT NULL,
                scene_number TEXT DEFAULT '',
                scene_heading TEXT DEFAULT '',
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS character_relationship_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS costume_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS prop_analyses (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """,
        ]
    for stmt in statements:
        conn.execute(stmt)


def _migration_002_remaining_tables_and_indexes(conn: PostgresConnectionWrapper) -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS character_visual_profiles (
            id SERIAL PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            character_id INTEGER REFERENCES characters(id) ON DELETE SET NULL,
            character_name TEXT NOT NULL,
            visual_description TEXT DEFAULT '',
            visual_prompt TEXT NOT NULL,
            negative_prompt TEXT DEFAULT '',
            reference_image_filename TEXT DEFAULT '',
            reference_image_path TEXT DEFAULT '',
            visual_style TEXT DEFAULT 'Stylized 3D Animated Feature Film',
            approval_status TEXT NOT NULL DEFAULT 'draft' CHECK (approval_status IN ('draft', 'approved', 'locked')),
            provider TEXT DEFAULT '',
            scenes_appearing_json TEXT DEFAULT '[]',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS cinematic_previews (
            id SERIAL PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            screenplay_id INTEGER NOT NULL REFERENCES screenplays(id) ON DELETE CASCADE,
            model TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'analyzed',
            scenes_json TEXT NOT NULL,
            duration_seconds DOUBLE PRECISION DEFAULT 60.0,
            resolution TEXT DEFAULT '1920x1080',
            fps INTEGER DEFAULT 24,
            video_filename TEXT DEFAULT '',
            video_path TEXT DEFAULT '',
            audio_filename TEXT DEFAULT '',
            audio_path TEXT DEFAULT '',
            audio_enabled INTEGER NOT NULL DEFAULT 0,
            render_metadata_json TEXT DEFAULT '{}',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS cinematic_scene_assets (
            id SERIAL PRIMARY KEY,
            preview_id INTEGER NOT NULL REFERENCES cinematic_previews(id) ON DELETE CASCADE,
            scene_number TEXT NOT NULL,
            scene_heading TEXT DEFAULT '',
            image_filename TEXT DEFAULT '',
            image_path TEXT DEFAULT '',
            image_prompt TEXT DEFAULT '',
            movement_type TEXT DEFAULT 'slow_zoom_in',
            transition_type TEXT DEFAULT 'crossfade',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            character_reference_ids_json TEXT DEFAULT '[]',
            image_generation_status TEXT DEFAULT 'pending',
            image_generation_provider TEXT DEFAULT '',
            generation_metadata_json TEXT DEFAULT '{}'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS image_generation_usage (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            provider TEXT NOT NULL,
            model TEXT NOT NULL DEFAULT '',
            target_type TEXT NOT NULL,
            target_id INTEGER,
            status TEXT NOT NULL,
            estimated_neurons INTEGER NOT NULL DEFAULT 0,
            error_message TEXT NOT NULL DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_rel_analyses_project_id ON character_relationship_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_rel_analyses_screenplay_id ON character_relationship_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_char_visuals_character_id ON character_visual_profiles(character_id);",
        "CREATE INDEX IF NOT EXISTS idx_char_visuals_project_id ON character_visual_profiles(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_cinematic_previews_project_id ON cinematic_previews(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_cinematic_previews_screenplay_id ON cinematic_previews(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_cinematic_assets_preview_id ON cinematic_scene_assets(preview_id);",
        "CREATE INDEX IF NOT EXISTS idx_costume_analyses_project_id ON costume_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_costume_analyses_screenplay_id ON costume_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_director_analyses_mode ON director_analyses(analysis_mode);",
        "CREATE INDEX IF NOT EXISTS idx_director_analyses_project_id ON director_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_director_analyses_screenplay_id ON director_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_mode ON emotion_analyses(analysis_mode);",
        "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_project_id ON emotion_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_screenplay_id ON emotion_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_img_usage_user_day ON image_generation_usage(user_id, created_at);",
        "CREATE INDEX IF NOT EXISTS idx_prop_analyses_project_id ON prop_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_prop_analyses_screenplay_id ON prop_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_project_id ON vfx_analyses(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_screenplay_id ON vfx_analyses(screenplay_id);",
        "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_video_id ON vfx_analyses(video_id);",
        "CREATE INDEX IF NOT EXISTS idx_vfx_videos_project_id ON vfx_videos(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_vfx_videos_screenplay_id ON vfx_videos(screenplay_id);",
    ]
    for stmt in statements:
        conn.execute(stmt)


def _migration_003_align_11_tables(conn: PostgresConnectionWrapper) -> None:
    statements = [
        "ALTER TABLE character_memories ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT '';",
        "ALTER TABLE character_memories ADD COLUMN IF NOT EXISTS fact TEXT NOT NULL DEFAULT '';",
        "ALTER TABLE character_relationship_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS story_id INTEGER REFERENCES stories(id) ON DELETE SET NULL;",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS gender TEXT DEFAULT '';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS traits_json TEXT DEFAULT '[]';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS motivation TEXT DEFAULT '';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS goals TEXT DEFAULT '';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS strengths TEXT DEFAULT '';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS weaknesses TEXT DEFAULT '';",
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS fears TEXT DEFAULT '';",
        "ALTER TABLE costume_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE director_analyses ADD COLUMN IF NOT EXISTS scene_id TEXT;",
        "ALTER TABLE director_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE emotion_analyses ADD COLUMN IF NOT EXISTS scene_id TEXT;",
        "ALTER TABLE emotion_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE production_plans ADD COLUMN IF NOT EXISTS title TEXT NOT NULL DEFAULT '';",
        "ALTER TABLE production_plans ADD COLUMN IF NOT EXISTS currency TEXT DEFAULT 'USD';",
        "ALTER TABLE production_plans ADD COLUMN IF NOT EXISTS target_budget TEXT DEFAULT '';",
        "ALTER TABLE production_plans ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE prop_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE scene_analyses ADD COLUMN IF NOT EXISTS scene_id TEXT NOT NULL DEFAULT '';",
        "ALTER TABLE scene_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE vfx_analyses ADD COLUMN IF NOT EXISTS currency TEXT DEFAULT 'INR';",
        "ALTER TABLE vfx_analyses ADD COLUMN IF NOT EXISTS updated_at TEXT DEFAULT CURRENT_TIMESTAMP;",
        "ALTER TABLE vfx_videos ADD COLUMN IF NOT EXISTS stored_path TEXT NOT NULL DEFAULT '';",
        "ALTER TABLE vfx_videos ADD COLUMN IF NOT EXISTS mime_type TEXT DEFAULT '';",
    ]
    for stmt in statements:
        conn.execute(stmt)


def _migration_004_legacy_columns_nullable(conn: PostgresConnectionWrapper) -> None:
    statements = [
        "ALTER TABLE character_memories ALTER COLUMN character_name DROP NOT NULL;",
        "ALTER TABLE character_memories ALTER COLUMN memory_text DROP NOT NULL;",
        "ALTER TABLE scene_analyses ALTER COLUMN project_id DROP NOT NULL;",
        "ALTER TABLE vfx_videos ALTER COLUMN file_path DROP NOT NULL;",
    ]
    for stmt in statements:
        conn.execute(stmt)


POSTGRES_MIGRATIONS = [
    (1, "initial_16_tables", _migration_001_initial_schema),
    (2, "remaining_4_tables_and_23_indexes", _migration_002_remaining_tables_and_indexes),
    (3, "align_11_tables_columns", _migration_003_align_11_tables),
    (4, "legacy_columns_nullable_for_sqlite_compatibility", _migration_004_legacy_columns_nullable),
]


def init_postgres_db(database_url: str) -> None:
    """Run ordered, transactional, idempotent PostgreSQL schema migrations."""
    with postgres_db_session(database_url) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        applied = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations;").fetchall()
        }

    for version, description, migration_fn in sorted(POSTGRES_MIGRATIONS, key=lambda m: m[0]):
        if version in applied:
            continue
        with postgres_db_session(database_url) as conn:
            migration_fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, description) VALUES (?, ?) RETURNING version;",
                (version, description),
            )
