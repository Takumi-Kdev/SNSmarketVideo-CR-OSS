import aiosqlite
import os
from pathlib import Path


DB_PATH: Path = Path(os.environ.get("APP_DATA_DIR", Path(__file__).parent.parent / "data")) / "short_video_maker.db"


async def get_db() -> aiosqlite.Connection:
    db_path = DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(db_path))
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA journal_mode=WAL;")
    await conn.execute("PRAGMA foreign_keys=ON;")
    return conn


async def init_db(conn: aiosqlite.Connection):
    await conn.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces (
            id TEXT PRIMARY KEY NOT NULL,
            name TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'short',
            description TEXT NOT NULL DEFAULT '',
            settings TEXT NOT NULL DEFAULT '',
            video_style TEXT NOT NULL DEFAULT 'telop',
            bgm_mode TEXT NOT NULL DEFAULT 'none',
            tts_engine TEXT NOT NULL DEFAULT 'auto',
            sub_mode TEXT NOT NULL DEFAULT '',
            output_dir TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            thumbnail TEXT
        );

        CREATE TABLE IF NOT EXISTS workspace_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'info',
            agent TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS video_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            path TEXT NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            video_id TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            views INTEGER NOT NULL DEFAULT 0,
            likes INTEGER NOT NULL DEFAULT 0,
            comments INTEGER NOT NULL DEFAULT 0,
            published_at TEXT NOT NULL DEFAULT '',
            thumbnail TEXT NOT NULL DEFAULT '',
            collected_at TEXT NOT NULL,
            UNIQUE(platform, video_id, collected_at)
        );

        CREATE INDEX IF NOT EXISTS idx_workspace_logs_ws ON workspace_logs(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_video_files_ws ON video_files(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_analytics_platform ON analytics(platform);
        CREATE INDEX IF NOT EXISTS idx_analytics_video ON analytics(platform, video_id);
    """)

    # Migration: add new columns if they don't exist
    for col, default in [("video_style", "telop"), ("bgm_mode", "none"), ("tts_engine", "auto"), ("sub_mode", ""), ("output_dir", "")]:
        try:
            await conn.execute(f"SELECT {col} FROM workspaces LIMIT 1")
        except Exception:
            await conn.execute(f"ALTER TABLE workspaces ADD COLUMN {col} TEXT NOT NULL DEFAULT '{default}'")

    await conn.commit()


async def ensure_db():
    conn = await get_db()
    await init_db(conn)
    await conn.close()
