from contextlib import contextmanager
from pathlib import Path
import sqlite3


def get_connection(db_path: str) -> sqlite3.Connection:
    """Create a SQLite3 connection with Row factory and foreign keys enabled."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: str):
    """Context manager yielding a SQLite3 connection with commit/rollback handling."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Initialize baseline SQLite3 schema and safe migrations for Scriptoria."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                session_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);"
        )

        user_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users);").fetchall()
        }
        if "session_version" not in user_cols:
            conn.execute(
                "ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 1;"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                token_type TEXT NOT NULL DEFAULT 'otp',
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT NOT NULL,
                used_at TEXT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_reset_tokens_user_id ON password_reset_tokens(user_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_reset_tokens_token_hash ON password_reset_tokens(token_hash);"
        )

        reset_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(password_reset_tokens);").fetchall()
        }
        for col_name, col_def in [
            ("token_type", "TEXT NOT NULL DEFAULT 'otp'"),
            ("failed_attempts", "INTEGER NOT NULL DEFAULT 0"),
        ]:
            if col_name not in reset_cols:
                conn.execute(
                    f"ALTER TABLE password_reset_tokens ADD COLUMN {col_name} {col_def};"
                )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                logline TEXT DEFAULT '',
                genre TEXT DEFAULT '',
                format TEXT DEFAULT 'Feature Film (110 min)',
                tone TEXT DEFAULT '',
                visual_style TEXT DEFAULT '',
                stage TEXT DEFAULT 'Concept & Setup',
                progress INTEGER DEFAULT 12,
                scenes_count INTEGER DEFAULT 0,
                characters_count INTEGER DEFAULT 0,
                shoot_days INTEGER DEFAULT 14,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # Safely migrate an existing projects table created with fewer columns
        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(projects);").fetchall()
        }
        migrations = [
            ("format", "TEXT DEFAULT 'Feature Film (110 min)'"),
            ("tone", "TEXT DEFAULT ''"),
            ("visual_style", "TEXT DEFAULT ''"),
            ("stage", "TEXT DEFAULT 'Concept & Setup'"),
            ("progress", "INTEGER DEFAULT 12"),
            ("scenes_count", "INTEGER DEFAULT 0"),
            ("characters_count", "INTEGER DEFAULT 0"),
            ("shoot_days", "INTEGER DEFAULT 14"),
            ("language", "TEXT NOT NULL DEFAULT 'English'"),
            ("user_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL"),
        ]
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE projects ADD COLUMN {col_name} {col_def};")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                title TEXT NOT NULL,
                premise TEXT NOT NULL,
                synopsis TEXT DEFAULT '',
                structure TEXT DEFAULT '',
                pacing TEXT DEFAULT '',
                genre TEXT DEFAULT '',
                tone TEXT DEFAULT '',
                model TEXT DEFAULT '',
                language TEXT NOT NULL DEFAULT 'English',
                story_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """
        )
        story_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(stories);").fetchall()
        }
        if "language" not in story_cols:
            conn.execute(
                "ALTER TABLE stories ADD COLUMN language TEXT NOT NULL DEFAULT 'English';"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS screenplays (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                story_id INTEGER,
                title TEXT NOT NULL,
                model TEXT DEFAULT '',
                scenes_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE SET NULL
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                story_id INTEGER,
                name TEXT NOT NULL,
                age TEXT DEFAULT '',
                gender TEXT DEFAULT '',
                role TEXT DEFAULT 'Supporting',
                appearance TEXT DEFAULT '',
                traits_json TEXT DEFAULT '[]',
                backstory TEXT DEFAULT '',
                motivation TEXT DEFAULT '',
                goals TEXT DEFAULT '',
                strengths TEXT DEFAULT '',
                weaknesses TEXT DEFAULT '',
                fears TEXT DEFAULT '',
                relationships TEXT DEFAULT '',
                arc TEXT DEFAULT '',
                source TEXT DEFAULT 'manual',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE SET NULL
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS character_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                project_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                fact TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scene_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                screenplay_id INTEGER NOT NULL,
                scene_id TEXT NOT NULL,
                scene_number TEXT DEFAULT '',
                scene_heading TEXT DEFAULT '',
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS production_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                currency TEXT DEFAULT 'USD',
                target_budget TEXT DEFAULT '',
                model TEXT DEFAULT '',
                plan_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vfx_videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                stored_path TEXT NOT NULL,
                mime_type TEXT DEFAULT '',
                file_size_bytes INTEGER DEFAULT 0,
                duration_seconds REAL DEFAULT 0,
                fps REAL DEFAULT 0,
                width INTEGER DEFAULT 0,
                height INTEGER DEFAULT 0,
                frame_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vfx_videos_project_id ON vfx_videos(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vfx_videos_screenplay_id ON vfx_videos(screenplay_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vfx_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER,
                video_id INTEGER,
                analysis_mode TEXT NOT NULL CHECK (analysis_mode IN ('screenplay', 'video', 'combined')),
                currency TEXT DEFAULT 'INR',
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE SET NULL,
                FOREIGN KEY (video_id) REFERENCES vfx_videos(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_project_id ON vfx_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_screenplay_id ON vfx_analyses(screenplay_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vfx_analyses_video_id ON vfx_analyses(video_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS director_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                analysis_mode TEXT NOT NULL CHECK (analysis_mode IN ('scene', 'screenplay')),
                scene_id TEXT,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_director_analyses_project_id ON director_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_director_analyses_screenplay_id ON director_analyses(screenplay_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_director_analyses_mode ON director_analyses(analysis_mode);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emotion_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                analysis_mode TEXT NOT NULL CHECK (analysis_mode IN ('dialogue', 'scene', 'screenplay')),
                scene_id TEXT,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_project_id ON emotion_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_screenplay_id ON emotion_analyses(screenplay_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_emotion_analyses_mode ON emotion_analyses(analysis_mode);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS character_relationship_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rel_analyses_project_id ON character_relationship_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rel_analyses_screenplay_id ON character_relationship_analyses(screenplay_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS costume_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_costume_analyses_project_id ON costume_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_costume_analyses_screenplay_id ON costume_analyses(screenplay_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prop_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                model TEXT DEFAULT '',
                analysis_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_prop_analyses_project_id ON prop_analyses(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_prop_analyses_screenplay_id ON prop_analyses(screenplay_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cinematic_previews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                screenplay_id INTEGER NOT NULL,
                model TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'analyzed',
                scenes_json TEXT NOT NULL,
                duration_seconds REAL DEFAULT 60.0,
                resolution TEXT DEFAULT '1920x1080',
                fps INTEGER DEFAULT 24,
                video_filename TEXT DEFAULT '',
                video_path TEXT DEFAULT '',
                audio_filename TEXT DEFAULT '',
                audio_path TEXT DEFAULT '',
                audio_enabled INTEGER NOT NULL DEFAULT 0,
                render_metadata_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (screenplay_id) REFERENCES screenplays(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cinematic_previews_project_id ON cinematic_previews(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cinematic_previews_screenplay_id ON cinematic_previews(screenplay_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cinematic_scene_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                preview_id INTEGER NOT NULL,
                scene_number TEXT NOT NULL,
                scene_heading TEXT DEFAULT '',
                image_filename TEXT DEFAULT '',
                image_path TEXT DEFAULT '',
                image_prompt TEXT DEFAULT '',
                movement_type TEXT DEFAULT 'slow_zoom_in',
                transition_type TEXT DEFAULT 'crossfade',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (preview_id) REFERENCES cinematic_previews(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cinematic_assets_preview_id ON cinematic_scene_assets(preview_id);"
        )

        # Safe additive migrations for cinematic_scene_assets
        asset_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(cinematic_scene_assets);").fetchall()
        }
        for col_name, col_def in [
            ("character_reference_ids_json", "TEXT DEFAULT '[]'"),
            ("image_generation_status", "TEXT DEFAULT 'pending'"),
            ("image_generation_provider", "TEXT DEFAULT ''"),
            ("generation_metadata_json", "TEXT DEFAULT '{}'"),
        ]:
            if col_name not in asset_cols:
                conn.execute(
                    f"ALTER TABLE cinematic_scene_assets ADD COLUMN {col_name} {col_def};"
                )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS character_visual_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                character_id INTEGER,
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
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_char_visuals_project_id ON character_visual_profiles(project_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_char_visuals_character_id ON character_visual_profiles(character_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS image_generation_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT '',
                target_type TEXT NOT NULL,
                target_id INTEGER,
                status TEXT NOT NULL,
                estimated_neurons INTEGER NOT NULL DEFAULT 0,
                error_message TEXT NOT NULL DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_img_usage_user_day ON image_generation_usage(user_id, created_at);"
        )
