"""
RAG Studio - SQLite Database Module

Responsible for database connections,
schema initialization and database statistics.
"""

import sqlite3
import os

from pathlib import Path

from contextlib import contextmanager


# =========================================
# DATABASE CONFIGURATION
# =========================================

BASE_DIR = Path(__file__).resolve().parent

DATABASE_FOLDER = Path(os.getenv("RAG_DATA_DIR", BASE_DIR / "data"))

DATABASE_PATH = DATABASE_FOLDER / "rag_studio.db"


# =========================================
# DATABASE CONNECTION
# =========================================

def get_connection():

    DATABASE_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    # Enable foreign key constraints

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    # Wait briefly if the database is locked

    connection.execute(
        "PRAGMA busy_timeout = 5000"
    )

    return connection


# =========================================
# DATABASE TRANSACTION MANAGER
# =========================================

@contextmanager
def database_session():

    connection = get_connection()

    try:

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# =========================================
# INITIALIZE DATABASE
# =========================================

def initialize_database():

    print("\nInitializing SQLite database...")

    with database_session() as connection:

        # Enable Write-Ahead Logging

        connection.execute(
            "PRAGMA journal_mode = WAL"
        )
        connection.execute("BEGIN IMMEDIATE")


        # =================================
        # CONVERSATIONS TABLE
        # =================================

        connection.execute("""

            CREATE TABLE IF NOT EXISTS conversations (

                id TEXT PRIMARY KEY,

                title TEXT NOT NULL,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL

            )

        """)


        # =================================
        # MESSAGES TABLE
        # =================================

        connection.execute("""

            CREATE TABLE IF NOT EXISTS messages (

                id TEXT PRIMARY KEY,

                conversation_id TEXT NOT NULL,

                role TEXT NOT NULL
                    CHECK(role IN ('user', 'assistant')),

                content TEXT NOT NULL,

                timestamp TEXT NOT NULL,

                FOREIGN KEY(conversation_id)

                    REFERENCES conversations(id)

                    ON DELETE CASCADE

            )

        """)


        # =================================
        # MESSAGE SOURCES TABLE
        # =================================

        connection.execute("""

            CREATE TABLE IF NOT EXISTS message_sources (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                message_id TEXT NOT NULL,

                source TEXT NOT NULL,

                page INTEGER NOT NULL,

                chunk_id INTEGER NOT NULL,

                similarity_score REAL NOT NULL,

                FOREIGN KEY(message_id)

                    REFERENCES messages(id)

                    ON DELETE CASCADE

            )

        """)


        # =================================
        # DATABASE INDEXES
        # =================================

        connection.execute("""

            CREATE INDEX IF NOT EXISTS

                idx_messages_conversation_id

            ON messages(conversation_id)

        """)


        connection.execute("""

            CREATE INDEX IF NOT EXISTS

                idx_message_sources_message_id

            ON message_sources(message_id)

        """)


        connection.execute("""

            CREATE INDEX IF NOT EXISTS

                idx_conversations_updated_at

            ON conversations(updated_at DESC)

        """)


        connection.execute("""

            CREATE INDEX IF NOT EXISTS

                idx_messages_timestamp

            ON messages(conversation_id, timestamp)

        """)


        # Additive migration for idempotent chat submissions.
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS chat_requests (
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    request_id TEXT NOT NULL,
                    PRIMARY KEY (conversation_id, request_id)
                )
            """)
            connection.execute("PRAGMA user_version = 1")
        if version < 2:
            connection.execute("""
                ALTER TABLE chat_requests ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'cancelled', 'completed'))
            """)
            connection.execute("PRAGMA user_version = 2")
        if version < 3:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS deleted_conversations (id TEXT PRIMARY KEY)
            """)
            connection.execute("PRAGMA user_version = 3")
        if version < 4:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS message_replies (
                    user_message_id TEXT PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
                    assistant_message_id TEXT NOT NULL UNIQUE REFERENCES messages(id) ON DELETE CASCADE
                )
            """)
            connection.execute("PRAGMA user_version = 4")

    print("SQLite database initialized successfully.")

    print("Database path:", DATABASE_PATH)


# =========================================
# GET DATABASE TABLES
# =========================================

def get_database_tables():

    with database_session() as connection:

        rows = connection.execute("""

            SELECT name

            FROM sqlite_master

            WHERE type = 'table'

            AND name NOT LIKE 'sqlite_%'

            ORDER BY name

        """).fetchall()

        return [

            row["name"]

            for row in rows

        ]


# =========================================
# DATABASE STATISTICS
# =========================================

def get_database_stats():

    with database_session() as connection:

        total_conversations = connection.execute("""

            SELECT COUNT(*) AS total

            FROM conversations

        """).fetchone()["total"]


        total_messages = connection.execute("""

            SELECT COUNT(*) AS total

            FROM messages

        """).fetchone()["total"]


        total_sources = connection.execute("""

            SELECT COUNT(*) AS total

            FROM message_sources

        """).fetchone()["total"]


        return {

            "total_conversations": total_conversations,

            "total_messages": total_messages,

            "total_sources": total_sources

        }


# =========================================
# DATABASE HEALTH CHECK
# =========================================

def check_database_health():

    try:

        with database_session() as connection:

            result = connection.execute(

                "PRAGMA quick_check"

            ).fetchone()

            return result[0] == "ok"

    except sqlite3.Error as error:

        print("Database health check failed:", error)

        return False


# =========================================
# INDEPENDENT DATABASE TEST
# =========================================

if __name__ == "__main__":

    print("=" * 60)

    print("RAG STUDIO - SQLITE DATABASE TEST")

    print("=" * 60)


    initialize_database()


    tables = get_database_tables()


    print("\nAvailable tables:")

    for table in tables:

        print("-", table)


    stats = get_database_stats()


    print("\nDatabase statistics:")

    print(

        "Total conversations:",

        stats["total_conversations"]

    )

    print(

        "Total messages:",

        stats["total_messages"]

    )

    print(

        "Total sources:",

        stats["total_sources"]

    )


    print(

        "\nDatabase health:",

        "Healthy" if check_database_health()

        else "Unhealthy"

    )


    print("=" * 60)
