"""
RAG Studio - Browser Conversation Migration

Imports legacy browser conversations into SQLite
while preserving original IDs and timestamps.
"""

import math

from datetime import datetime, timezone
from uuid import UUID

from database import database_session


# =========================================
# MIGRATION CONFIGURATION
# =========================================

MAX_CONVERSATIONS = 100

MAX_MESSAGES_PER_CONVERSATION = 1000

MAX_MESSAGE_LENGTH = 50000

MAX_SOURCES_PER_MESSAGE = 100


# =========================================
# VALIDATE IDENTIFIER
# =========================================

def validate_id(value):

    if not isinstance(value, str):

        raise ValueError("Invalid identifier.")

    try:

        return str(UUID(value))

    except ValueError:

        raise ValueError("Invalid UUID.")


# =========================================
# VALIDATE TIMESTAMP
# =========================================

def validate_timestamp(value):

    if not isinstance(value, str):

        raise ValueError("Invalid timestamp.")

    try:

        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:

            raise ValueError("Timestamp requires timezone.")

        return parsed.astimezone(
            timezone.utc
        ).isoformat(timespec="microseconds")

    except ValueError:

        raise ValueError("Invalid timestamp format.")


# =========================================
# VALIDATE SOURCE
# =========================================

def validate_source(source):

    if not isinstance(source, dict):

        raise ValueError("Invalid source reference.")

    filename = source.get("source")

    if (
        not isinstance(filename, str)
        or not filename.strip()
        or len(filename) > 255
    ):

        raise ValueError("Invalid source filename.")

    page = source.get("page")

    chunk_id = source.get("chunk_id")

    if type(page) is not int or page <= 0:

        raise ValueError("Invalid page number.")

    if type(chunk_id) is not int or chunk_id <= 0:

        raise ValueError("Invalid chunk ID.")

    raw_score = source.get("score")

    if type(raw_score) not in (int, float):

        raise ValueError("Invalid similarity score.")

    score = float(raw_score)

    if not math.isfinite(score):

        raise ValueError("Invalid similarity score.")

    if not -1.000001 <= score <= 1.000001:

        raise ValueError("Similarity score out of range.")

    return {

        "source": filename,

        "page": page,

        "chunk_id": chunk_id,

        "score": score

    }


# =========================================
# VALIDATE MESSAGE
# =========================================

def validate_message(message):

    if not isinstance(message, dict):

        raise ValueError("Invalid message.")

    message_id = validate_id(
        message.get("id")
    )

    role = message.get("role")

    if role not in ("user", "assistant"):

        raise ValueError("Invalid message role.")

    text = message.get("text")

    if not isinstance(text, str) or not text.strip():

        raise ValueError("Message cannot be empty.")

    if len(text) > MAX_MESSAGE_LENGTH:

        raise ValueError("Message exceeds migration limit.")

    timestamp = validate_timestamp(
        message.get("timestamp")
    )

    sources = message.get("sources", [])

    if not isinstance(sources, list):

        raise ValueError("Invalid sources list.")

    if len(sources) > MAX_SOURCES_PER_MESSAGE:

        raise ValueError("Too many source references.")

    validated_sources = [

        validate_source(source)

        for source in sources

    ]

    return {

        "id": message_id,

        "role": role,

        "text": text,

        "timestamp": timestamp,

        "sources": validated_sources

    }


# =========================================
# VALIDATE CONVERSATION
# =========================================

def validate_conversation(conversation):

    if not isinstance(conversation, dict):

        raise ValueError("Invalid conversation.")

    conversation_id = validate_id(
        conversation.get("id")
    )

    title = conversation.get("title")

    if (
        not isinstance(title, str)
        or not title.strip()
        or len(title) > 80
    ):

        raise ValueError("Invalid conversation title.")

    created_at = validate_timestamp(
        conversation.get("createdAt")
    )

    updated_at = validate_timestamp(
        conversation.get("updatedAt")
    )

    messages = conversation.get("messages")

    if not isinstance(messages, list):

        raise ValueError("Invalid conversation messages.")

    if len(messages) > MAX_MESSAGES_PER_CONVERSATION:

        raise ValueError("Too many messages in conversation.")

    validated_messages = [

        validate_message(message)

        for message in messages

    ]

    message_ids = [

        message["id"]

        for message in validated_messages

    ]

    if len(message_ids) != len(set(message_ids)):

        raise ValueError("Duplicate message IDs.")

    return {

        "id": conversation_id,

        "title": title,

        "createdAt": created_at,

        "updatedAt": updated_at,

        "messages": validated_messages

    }


# =========================================
# MIGRATE SINGLE CONVERSATION
# =========================================

def migrate_conversation(conversation):

    conversation = validate_conversation(
        conversation
    )

    conversation_id = conversation["id"]

    with database_session() as connection:

        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute("""

            SELECT id

            FROM conversations

            WHERE id = ?

        """, (conversation_id,)).fetchone()

        deleted = connection.execute(
            "SELECT id FROM deleted_conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        if existing or deleted:

            return {

                "status": "skipped",

                "conversation_id": conversation_id,

                "messages": 0,

                "sources": 0

            }

        # Insert conversation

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

            conversation["title"],

            conversation["createdAt"],

            conversation["updatedAt"]

        ))

        imported_messages = 0

        imported_sources = 0

        # Insert original messages

        for message in conversation["messages"]:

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

                message["id"],

                conversation_id,

                message["role"],

                message["text"],

                message["timestamp"]

            ))

            imported_messages += 1

            # Insert source references

            for source in message["sources"]:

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

                    message["id"],

                    source["source"],

                    source["page"],

                    source["chunk_id"],

                    source["score"]

                ))

                imported_sources += 1

    return {

        "status": "imported",

        "conversation_id": conversation_id,

        "messages": imported_messages,

        "sources": imported_sources

    }


# =========================================
# MIGRATE MULTIPLE CONVERSATIONS
# =========================================

def migrate_browser_conversations(conversations):

    if not isinstance(conversations, list):

        raise ValueError(
            "Conversations must be a list."
        )

    if len(conversations) > MAX_CONVERSATIONS:

        raise ValueError(
            "Too many conversations in one request."
        )

    summary = {

        "imported_conversations": 0,

        "skipped_conversations": 0,

        "failed_conversations": 0,

        "imported_messages": 0,

        "imported_sources": 0,

        "errors": []

    }

    for conversation in conversations:

        try:

            result = migrate_conversation(
                conversation
            )

            if result["status"] == "skipped":

                summary["skipped_conversations"] += 1

                continue

            summary["imported_conversations"] += 1

            summary["imported_messages"] += (
                result["messages"]
            )

            summary["imported_sources"] += (
                result["sources"]
            )

        except Exception as error:

            summary["failed_conversations"] += 1

            conversation_id = (

                conversation.get("id")

                if isinstance(conversation, dict)

                else None

            )

            print(
                "Conversation migration failed:",
                type(error).__name__,
                str(error)
            )

            summary["errors"].append({

                "conversation_id": conversation_id,

                "message": (
                    str(error)
                    if isinstance(error, ValueError)
                    else "Database import failed."
                )

            })

    return summary
