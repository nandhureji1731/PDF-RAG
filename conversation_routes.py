"""
RAG Studio - Conversation REST APIs

Provides Flask API endpoints for managing
persistent SQLite conversations.
"""

from flask import Blueprint, jsonify, request
from conversation_migration import (
    migrate_browser_conversations
)

from conversation_repository import (
    create_conversation,
    get_all_conversations,
    get_conversation,
    rename_conversation,
    delete_conversation
)

from database import (
    check_database_health,
    get_database_stats
)


# =========================================
# CREATE FLASK BLUEPRINT
# =========================================

conversation_bp = Blueprint(
    "conversations",
    __name__,
    url_prefix="/api"
)


def requested_page():
    if "limit" not in request.args and "offset" not in request.args:
        return None, 0
    limit = int(request.args.get("limit", "50"))
    offset = int(request.args.get("offset", "0"))
    if not 1 <= limit <= 100 or not 0 <= offset < 2**63 - 100:
        raise ValueError
    return limit, offset


def split_page(items, limit, offset):
    if limit is None:
        return items, {}
    return items[:limit], {
        "pagination": {
            "limit": limit,
            "offset": offset,
            "next_offset": offset + limit if len(items) > limit else None,
        }
    }


# =========================================
# GET ALL CONVERSATIONS
# =========================================

@conversation_bp.route(
    "/conversations",
    methods=["GET"]
)
def list_conversations():
    try:
        limit, offset = requested_page()
    except ValueError:
        return jsonify(status="error", message="Invalid conversation page."), 400

    try:

        rows = get_all_conversations(None if limit is None else limit + 1, offset)
        conversations, pagination = split_page(rows, limit, offset)
        total = len(conversations) if limit is None else get_database_stats()["total_conversations"]

        return jsonify({

            "status": "success",

            "total_conversations": total,

            "conversations": conversations,
            **pagination,

        }), 200

    except Exception as error:

        print("List conversations error:", error)

        return jsonify({

            "status": "error",

            "message": "Unable to retrieve conversations."

        }), 500


# =========================================
# CREATE CONVERSATION
# =========================================

@conversation_bp.route(
    "/conversations",
    methods=["POST"]
)
def create_conversation_api():

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({

                "status": "error",

                "message": "Invalid JSON request."

            }), 400

        title = data.get(
            "title",
            "New conversation"
        )

        conversation = create_conversation(title)

        return jsonify({

            "status": "success",

            "message": "Conversation created.",

            "conversation": conversation

        }), 201

    except ValueError as error:

        return jsonify({

            "status": "error",

            "message": str(error)

        }), 400

    except Exception as error:

        print("Create conversation error:", error)

        return jsonify({

            "status": "error",

            "message": "Unable to create conversation."

        }), 500


# =========================================
# GET SINGLE CONVERSATION
# =========================================

@conversation_bp.route(
    "/conversations/<conversation_id>",
    methods=["GET"]
)
def get_conversation_api(conversation_id):
    try:
        limit, offset = requested_page()
    except ValueError:
        return jsonify(status="error", message="Invalid message page."), 400

    try:

        conversation = get_conversation(
            conversation_id, message_limit=None if limit is None else limit + 1,
            message_offset=offset,
        )

        if conversation is None:

            return jsonify({

                "status": "error",

                "message": "Conversation not found."

            }), 404

        conversation["messages"], pagination = split_page(conversation["messages"], limit, offset)
        return jsonify({

            "status": "success",

            "conversation": conversation,
            **pagination,

        }), 200

    except Exception as error:

        print("Get conversation error:", error)

        return jsonify({

            "status": "error",

            "message": "Unable to retrieve conversation."

        }), 500


# =========================================
# RENAME CONVERSATION
# =========================================

@conversation_bp.route(
    "/conversations/<conversation_id>",
    methods=["PATCH"]
)
def rename_conversation_api(conversation_id):

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({

                "status": "error",

                "message": "Invalid JSON request."

            }), 400

        title = data.get("title")

        renamed = rename_conversation(
            conversation_id,
            title
        )

        if not renamed:

            return jsonify({

                "status": "error",

                "message": "Conversation not found."

            }), 404

        return jsonify({

            "status": "success",

            "message": "Conversation renamed.",

            "conversation": get_conversation(
                conversation_id
            )

        }), 200

    except ValueError as error:

        return jsonify({

            "status": "error",

            "message": str(error)

        }), 400

    except Exception as error:

        print("Rename conversation error:", error)

        return jsonify({

            "status": "error",

            "message": "Unable to rename conversation."

        }), 500


# =========================================
# DELETE CONVERSATION
# =========================================

@conversation_bp.route(
    "/conversations/<conversation_id>",
    methods=["DELETE"]
)
def delete_conversation_api(conversation_id):

    try:

        deleted = delete_conversation(
            conversation_id
        )

        if not deleted:

            return jsonify({

                "status": "error",

                "message": "Conversation not found."

            }), 404

        return jsonify({

            "status": "success",

            "message": "Conversation deleted.",

            "conversation_id": conversation_id

        }), 200

    except Exception as error:

        print("Delete conversation error:", error)

        return jsonify({

            "status": "error",

            "message": "Unable to delete conversation."

        }), 500


# =========================================
# DATABASE HEALTH API
# =========================================

@conversation_bp.route(
    "/database/health",
    methods=["GET"]
)
def database_health_api():

    try:

        healthy = check_database_health()

        if not healthy:

            return jsonify({

                "status": "error",

                "message": "Database is unhealthy."

            }), 503

        stats = get_database_stats()

        return jsonify({

            "status": "success",

            "message": "SQLite database is running.",

            "database": "SQLite",

            "healthy": True,

            "statistics": stats

        }), 200

    except Exception as error:

        print("Database health API error:", error)

        return jsonify({

            "status": "error",

            "message": "Database health check failed."

        }), 500

# =========================================
# MIGRATE LEGACY BROWSER CONVERSATIONS
# =========================================

@conversation_bp.route(
    "/conversations/migrate",
    methods=["POST"]
)
def migrate_conversations_api():

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({
                "status": "error",
                "message": "Invalid JSON request."
            }), 400

        conversations = data.get("conversations")

        if not isinstance(conversations, list):

            return jsonify({
                "status": "error",
                "message": "Conversations must be a list."
            }), 400

        summary = migrate_browser_conversations(
            conversations
        )

        return jsonify({
            "status": "success",
            "message": "Migration process completed.",
            "migration": summary
        }), 200

    except ValueError as error:

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 400

    except Exception as error:

        print("Migration API error:", error)

        return jsonify({
            "status": "error",
            "message": "Unable to migrate conversations."
        }), 500
