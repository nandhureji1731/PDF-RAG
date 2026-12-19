"""
RAG Studio - Conversation Repository

Handles conversation CRUD operations,
message persistence and source references.
"""

import uuid

from datetime import datetime, timezone

from database import (
    database_session,
    initialize_database,
    get_database_stats
)


# =========================================
# UTILITY FUNCTIONS
# =========================================

def generate_id():

    return str(uuid.uuid4())


def get_current_timestamp():

    return datetime.now(timezone.utc).isoformat()


# =========================================
# CREATE CONVERSATION
# =========================================

def create_conversation(title="New conversation"):

    if not isinstance(title, str) or not title.strip():

        raise ValueError("Conversation title is required.")

    conversation_id = generate_id()

    timestamp = get_current_timestamp()

    title = title.strip()[:80]

    with database_session() as connection:

        connection.execute("""

            INSERT INTO conversations (
                id,
                title,
                created_at,
                updated_at
            )

            VALUES (?, ?, ?, ?)

        """, (
            conversation_id,
            title,
            timestamp,
            timestamp
        ))

    return {
        "id": conversation_id,
        "title": title,
        "createdAt": timestamp,
        "updatedAt": timestamp,
        "messages": []
    }


# =========================================
# GET ALL CONVERSATIONS
# =========================================

def get_all_conversations(limit=None, offset=0):

    with database_session() as connection:

        rows = connection.execute("""

            SELECT
                c.id,
                c.title,
                c.created_at,
                c.updated_at,
                COUNT(m.id) AS message_count

            FROM conversations AS c

            LEFT JOIN messages AS m

                ON c.id = m.conversation_id

            GROUP BY c.id

            ORDER BY c.updated_at DESC, c.id DESC
            LIMIT ? OFFSET ?

        """, (-1 if limit is None else limit, offset)).fetchall()

        return [

            {
                "id": row["id"],
                "title": row["title"],
                "createdAt": row["created_at"],
                "updatedAt": row["updated_at"],
                "messageCount": row["message_count"]
            }

            for row in rows

        ]


# =========================================
# GET CONVERSATION MESSAGES
# =========================================

def get_conversation_messages(
    conversation_id,
    connection=None,
    *,
    limit=None,
    offset=0,
):

    if connection is None:

        with database_session() as connection:

            return get_conversation_messages(
                conversation_id,
                connection, limit=limit, offset=offset,
            )

    rows = connection.execute("""

        SELECT
            id,
            role,
            content,
            timestamp

        FROM messages

        WHERE conversation_id = ?

        ORDER BY timestamp ASC, rowid ASC
        LIMIT ? OFFSET ?

    """, (conversation_id, -1 if limit is None else limit, offset)).fetchall()

    if not rows:
        return []

    source_rows = connection.execute("""

        SELECT
            s.message_id,
            s.source,
            s.page,
            s.chunk_id,
            s.similarity_score

        FROM message_sources AS s

        WHERE s.message_id IN (
            SELECT id FROM messages WHERE conversation_id = ?
            ORDER BY timestamp ASC, rowid ASC
            LIMIT ? OFFSET ?
        )

        ORDER BY s.id ASC

    """, (conversation_id, -1 if limit is None else limit, offset)).fetchall()

    sources_by_message = {}

    for source in source_rows:

        message_id = source["message_id"]

        sources_by_message.setdefault(
            message_id,
            []
        ).append({

            "source": source["source"],

            "page": source["page"],

            "chunk_id": source["chunk_id"],

            "score": source["similarity_score"]

        })

    return [

        {
            "id": row["id"],

            "role": row["role"],

            "text": row["content"],

            "timestamp": row["timestamp"],

            "sources": sources_by_message.get(
                row["id"],
                []
            )
        }

        for row in rows

    ]


# =========================================
# GET SINGLE CONVERSATION
# =========================================

def get_conversation(conversation_id, *, message_limit=None, message_offset=0):

    with database_session() as connection:

        # Consistent read transaction

        connection.execute("BEGIN")

        row = connection.execute("""

            SELECT
                id,
                title,
                created_at,
                updated_at

            FROM conversations

            WHERE id = ?

        """, (conversation_id,)).fetchone()

        if row is None:

            return None

        messages = get_conversation_messages(
            conversation_id,
            connection, limit=message_limit, offset=message_offset,
        )

        return {

            "id": row["id"],

            "title": row["title"],

            "createdAt": row["created_at"],

            "updatedAt": row["updated_at"],

            "messages": messages

        }


# =========================================
# RENAME CONVERSATION
# =========================================

def rename_conversation(conversation_id, title):

    if not isinstance(title, str):

        raise ValueError("Title must be a string.")

    title = title.strip()

    if not title:

        raise ValueError("Title cannot be empty.")

    title = title[:80]

    timestamp = get_current_timestamp()

    with database_session() as connection:

        cursor = connection.execute("""

            UPDATE conversations

            SET
                title = ?,
                updated_at = ?

            WHERE id = ?

        """, (
            title,
            timestamp,
            conversation_id
        ))

        return cursor.rowcount > 0


# =========================================
# DELETE CONVERSATION
# =========================================

def delete_conversation(conversation_id):

    with database_session() as connection:

        cursor = connection.execute("""

            DELETE FROM conversations

            WHERE id = ?

        """, (conversation_id,))

        if cursor.rowcount:
            connection.execute(
                "INSERT OR IGNORE INTO deleted_conversations (id) VALUES (?)",
                (conversation_id,),
            )
        return cursor.rowcount > 0


# =========================================
# GENERATE AUTOMATIC TITLE
# =========================================

def generate_title(text):

    title = " ".join(text.split())

    if len(title) > 45:

        return title[:45] + "..."

    return title or "New conversation"


# =========================================
# SAVE MESSAGE
# =========================================

class DuplicateChatRequest(ValueError):
    """This conversation already received the supplied request identifier."""


class CancelledChatRequest(ValueError):
    """The browser cancelled this attempt before it committed."""


def reserve_chat_retry(conversation_id, request_id, user_message_id, question):
    with database_session() as connection:
        connection.execute("BEGIN IMMEDIATE")
        latest = connection.execute("""
            SELECT id, role, content, timestamp
            FROM messages WHERE conversation_id = ?
            ORDER BY timestamp DESC, rowid DESC LIMIT 1
        """, (conversation_id,)).fetchone()
        if (
            latest is None or latest["id"] != user_message_id or latest["role"] != "user"
            or latest["content"] != question
        ):
            raise DuplicateChatRequest("This question is no longer the latest unanswered message.")
        inserted = connection.execute("""
            INSERT INTO chat_requests (conversation_id, request_id)
            VALUES (?, ?) ON CONFLICT DO NOTHING
        """, (conversation_id, request_id))
        if not inserted.rowcount:
            raise DuplicateChatRequest("This chat request has already been submitted.")
        return {
            "id": latest["id"], "role": "user", "text": latest["content"],
            "timestamp": latest["timestamp"], "sources": [],
        }


def cancel_chat_request(conversation_id, request_id):
    with database_session() as connection:
        connection.execute("BEGIN IMMEDIATE")
        exists = connection.execute(
            "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        if not exists:
            return None
        connection.execute("""
            INSERT INTO chat_requests (conversation_id, request_id, status)
            VALUES (?, ?, 'cancelled')
            ON CONFLICT (conversation_id, request_id) DO UPDATE SET status = 'cancelled'
            WHERE chat_requests.status = 'pending'
        """, (conversation_id, request_id))
        return connection.execute("""
            SELECT status FROM chat_requests WHERE conversation_id = ? AND request_id = ?
        """, (conversation_id, request_id)).fetchone()["status"]


def save_message(
    conversation_id,
    role,
    text,
    sources=None,
    *,
    request_id=None,
    reply_to=None,
):

    if role not in {"user", "assistant"}:

        raise ValueError("Invalid message role.")

    if not isinstance(text, str) or not text.strip():

        raise ValueError("Message cannot be empty.")

    text = text.strip()

    if sources is None:

        sources = []

    if not isinstance(sources, list):

        raise ValueError("Sources must be a list.")

    message_id = generate_id()

    timestamp = get_current_timestamp()

    saved_sources = []

    with database_session() as connection:

        # Start a write transaction

        connection.execute("BEGIN IMMEDIATE")

        conversation = connection.execute("""

            SELECT id, title

            FROM conversations

            WHERE id = ?

        """, (conversation_id,)).fetchone()

        if conversation is None:

            raise ValueError("Conversation not found.")

        if request_id is not None and role == "user":
            reservation = connection.execute("""
                INSERT INTO chat_requests (conversation_id, request_id)
                VALUES (?, ?) ON CONFLICT DO NOTHING
            """, (conversation_id, request_id))
            if reservation.rowcount == 0:
                raise DuplicateChatRequest("This chat request has already been submitted.")
        if request_id is not None and role == "assistant":
            completion = connection.execute("""
                UPDATE chat_requests SET status = 'completed'
                WHERE conversation_id = ? AND request_id = ? AND status = 'pending'
            """, (conversation_id, request_id))
            if completion.rowcount == 0:
                raise CancelledChatRequest("Generation stopped.")

        # Save the message

        connection.execute("""

            INSERT INTO messages (
                id,
                conversation_id,
                role,
                content,
                timestamp
            )

            VALUES (?, ?, ?, ?, ?)

        """, (
            message_id,
            conversation_id,
            role,
            text,
            timestamp
        ))

        if reply_to is not None:
            inserted = connection.execute("""
                INSERT INTO message_replies (user_message_id, assistant_message_id)
                VALUES (?, ?) ON CONFLICT DO NOTHING
            """, (reply_to, message_id))
            if not inserted.rowcount:
                raise DuplicateChatRequest("An answer is already saved for this question.")

        # Save retrieved source references

        for source in sources:

            source_name = source["source"]

            page = int(source["page"])

            chunk_id = int(source["chunk_id"])

            score = float(source["score"])

            connection.execute("""

                INSERT INTO message_sources (
                    message_id,
                    source,
                    page,
                    chunk_id,
                    similarity_score
                )

                VALUES (?, ?, ?, ?, ?)

            """, (
                message_id,
                source_name,
                page,
                chunk_id,
                score
            ))

            saved_sources.append({

                "source": source_name,

                "page": page,

                "chunk_id": chunk_id,

                "score": score

            })

        # Automatically generate title
        # from the first user message

        title = conversation["title"]

        if role == "user" and title == "New conversation":

            title = generate_title(text)

        # Update conversation metadata

        connection.execute("""

            UPDATE conversations

            SET
                title = ?,
                updated_at = ?

            WHERE id = ?

        """, (
            title,
            timestamp,
            conversation_id
        ))

    return {

        "id": message_id,

        "role": role,

        "text": text,

        "timestamp": timestamp,

        "sources": saved_sources

    }


# =========================================
# GET RECENT CONVERSATION HISTORY
# =========================================

def get_recent_history(
    conversation_id,
    limit=10,
    *,
    exclude_id=None,
):

    if not isinstance(limit, int) or limit <= 0:

        return []

    limit = min(limit, 100)

    with database_session() as connection:

        rows = connection.execute("""

            SELECT
                role,
                content

            FROM messages

            WHERE conversation_id = ? AND (? IS NULL OR id != ?)

            ORDER BY timestamp DESC, rowid DESC

            LIMIT ?

        """, (
            conversation_id,
            exclude_id,
            exclude_id,
            limit
        )).fetchall()

    return [

        {
            "role": row["role"],
            "text": row["content"]
        }

        for row in reversed(rows)

    ]


# =========================================
# INDEPENDENT REPOSITORY TEST
# =========================================

if __name__ == "__main__":

    print("=" * 60)

    print("RAG STUDIO - CONVERSATION REPOSITORY TEST")

    print("=" * 60)

    initialize_database()

    conversation = create_conversation()

    conversation_id = conversation["id"]

    print("\nCreated conversation:")

    print(conversation)

    try:

        user_message = save_message(

            conversation_id,

            "user",

            "What is the display size of OPTIMUS?"

        )

        print("\nUser message saved:")

        print(user_message)

        assistant_message = save_message(

            conversation_id,

            "assistant",

            "The display size is 218 mm x 136 mm.",

            sources=[

                {
                    "source": "sample.pdf",
                    "page": 1,
                    "chunk_id": 56,
                    "score": 0.85
                }

            ]

        )

        print("\nAssistant message saved:")

        print(assistant_message)

        print("\nAll conversations:")

        print(get_all_conversations())

        print("\nComplete conversation:")

        print(get_conversation(conversation_id))

        print("\nRecent history:")

        print(get_recent_history(conversation_id))

        rename_conversation(

            conversation_id,

            "OPTIMUS Display Analysis"

        )

        print("\nRenamed conversation:")

        print(
            get_conversation(conversation_id)["title"]
        )

        print("\nDatabase statistics:")

        print(get_database_stats())

    finally:

        # Remove only the temporary test conversation

        deleted = delete_conversation(conversation_id)

        print("\nTest conversation deleted:", deleted)

        print("\nFinal database statistics:")

        print(get_database_stats())

    print("\nRepository test completed.")

    print("=" * 60)
