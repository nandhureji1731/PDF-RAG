from contextlib import closing
from collections import deque
from hmac import compare_digest
import json
import os
from urllib.parse import urlsplit
from uuid import UUID
from time import perf_counter

from flask import Flask, Response, jsonify, request, render_template
from werkzeug.utils import secure_filename
from retriever import load_vector_store
from rag_pipeline import answer_question, stream_question
from document_manager import UPLOAD_FOLDER, save_uploaded_file
from ingestion import ingest_document
from vector_store import add_documents, save_index, remove_document
import pymupdf
from threading import Lock
from conversation_memory import prepare_memory
from database import initialize_database

from conversation_routes import conversation_bp
app = Flask(__name__)

from conversation_repository import (
    CancelledChatRequest,
    DuplicateChatRequest,
    cancel_chat_request,
    get_conversation,
    get_recent_history,
    reserve_chat_retry,
    save_message
)
# Initialize SQLite database

initialize_database()

# Register conversation API routes

app.register_blueprint(conversation_bp)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

app.config["TRUSTED_HOSTS"] = os.getenv(
    "RAG_TRUSTED_HOSTS", "localhost,127.0.0.1,[::1]"
).split(",")
owner_username = os.getenv("RAG_OWNER_USERNAME")
owner_password = os.getenv("RAG_OWNER_PASSWORD")
if bool(owner_username) != bool(owner_password):
    raise RuntimeError("Configure both RAG_OWNER_USERNAME and RAG_OWNER_PASSWORD.")

generation_limit = int(os.getenv("RAG_GENERATION_LIMIT_PER_MINUTE", "12"))
if generation_limit < 1:
    raise ValueError("The generation limit must be positive.")
recent_generations = deque()
generation_lock = Lock()


@app.before_request
def protect_owner_workspace():
    if not owner_username:
        return None
    # This endpoint exposes application liveness only.
    if request.path == "/healthz" and request.method in {"GET", "HEAD"}:
        return None
    hostname = urlsplit(request.host_url).hostname
    if not request.is_secure and hostname not in {"localhost", "127.0.0.1", "::1"}:
        return jsonify(status="error", message="HTTPS is required."), 403

    credentials = request.authorization
    if credentials is None or credentials.type != "basic":
        authenticated = False
    else:
        username_matches = compare_digest(
            (credentials.username or "").encode(), owner_username.encode()
        )
        password_matches = compare_digest(
            (credentials.password or "").encode(), owner_password.encode()
        )
        authenticated = username_matches and password_matches

    if not authenticated:
        return (
            jsonify(status="error", message="Workspace sign-in required."),
            401,
            {"WWW-Authenticate": 'Basic realm="RAG Studio", charset="UTF-8"'},
        )
    return None


@app.before_request
def reject_cross_origin_writes():
    if request.method in {"POST", "PATCH", "DELETE"}:
        origin = request.headers.get("Origin")
        if origin is not None and origin != request.host_url.rstrip("/"):
            return jsonify(status="error", message="Cross-origin write denied."), 403


@app.after_request
def add_security_headers(response):
    if owner_username:
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
        "style-src 'self' https://cdn.jsdelivr.net; img-src 'self' data:; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    )
    return response


# Load existing vector store
index, chunks = load_vector_store()

# Protect shared resources
store_lock = Lock()


@app.route("/")
def home():

    return render_template("index.html")


@app.get("/healthz")
def liveness():
    return jsonify(status="ok")

@app.route("/api/health", methods=["GET"])
def health():

    with store_lock:

        total_vectors = index.ntotal

        total_documents = len({
            chunk["source"] for chunk in chunks
        })

    return jsonify({
        "status": "success",
        "message": "RAG Server is running",
        "version": "1.0",
        "total_vectors": total_vectors,
        "total_documents": total_documents
    })


@app.route("/api/documents", methods=["GET"])
def get_documents():

    documents = {}

    with store_lock:

        for chunk in chunks:

            source = chunk["source"]

            if source not in documents:

                documents[source] = {
                    "filename": source,
                    "total_chunks": 0,
                    "pages": set()
                }

            documents[source]["total_chunks"] += 1

            documents[source]["pages"].add(
                chunk["page"]
            )

    document_list = []

    for document in documents.values():

        document_list.append({
            "filename": document["filename"],
            "total_chunks": document["total_chunks"],
            "total_pages": len(document["pages"])
        })

    return jsonify({
        "status": "success",
        "total_documents": len(document_list),
        "documents": document_list
    }), 200

# =========================================
# CONVERSATIONAL CHAT API
# =========================================

def sse(event, payload):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def parse_chat_request_id(value):
    if not isinstance(value, str) or len(value) != 36:
        raise ValueError
    return str(UUID(value))


@app.route("/api/chat/stream/cancel", methods=["POST"])
def cancel_stream():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("conversation_id"), str):
        return jsonify(status="error", message="Invalid conversation ID."), 400
    try:
        request_id = parse_chat_request_id(data.get("request_id"))
    except ValueError:
        return jsonify(status="error", message="Invalid chat request ID."), 400
    status = cancel_chat_request(data["conversation_id"], request_id)
    if status is None:
        return jsonify(status="error", message="Conversation not found."), 404
    return jsonify(status="success", generation_status=status)


@app.route("/api/chat/stream", methods=["POST"])
def chat_stream():
    return chat(streaming=True)


@app.route("/api/chat", methods=["POST"])
def chat(streaming=False):

    try:
        if owner_username:
            with generation_lock:
                now = perf_counter()
                while recent_generations and now - recent_generations[0] >= 60:
                    recent_generations.popleft()
                if len(recent_generations) >= generation_limit:
                    retry_after = 60 - int(now - recent_generations[0])
                    return (
                        jsonify(status="error", message="Chat rate limit reached."),
                        429,
                        {"Retry-After": str(retry_after)},
                    )
                recent_generations.append(now)

        # =================================
        # VALIDATE REQUEST
        # =================================

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({
                "status": "error",
                "message": "Invalid JSON request."
            }), 400


        question = data.get("question")

        if not isinstance(question, str):

            return jsonify({
                "status": "error",
                "message": "Question must be a string."
            }), 400


        question = question.strip()

        if not question:

            return jsonify({
                "status": "error",
                "message": "Question cannot be empty."
            }), 400


        if len(question) > 4000:

            return jsonify({
                "status": "error",
                "message": "Question is too long."
            }), 400


        # =================================
        # GET CONVERSATION ID
        # =================================

        conversation_id = data.get("conversation_id")
        retry_message_id = data.get("retry_message_id")

        use_database = conversation_id is not None
        request_id = data.get("request_id")
        if request_id is not None:
            try:
                if not use_database:
                    raise ValueError
                request_id = parse_chat_request_id(request_id)
            except ValueError:
                return jsonify(status="error", message="Invalid chat request ID."), 400
        if retry_message_id is not None and (
            not streaming or not request_id or not isinstance(retry_message_id, str)
            or len(retry_message_id) != 36
        ):
            return jsonify(status="error", message="Invalid retry message ID."), 400

        saved_user_message = None



        # =================================
        # DATABASE CONVERSATION MEMORY
        # =================================

        if use_database:

            if (
                not isinstance(conversation_id, str)
                or not conversation_id.strip()
            ):

                return jsonify({
                    "status": "error",
                    "message": "Invalid conversation ID."
                }), 400


            conversation = get_conversation(
                conversation_id, message_limit=0
            )


            if conversation is None:

                return jsonify({
                    "status": "error",
                    "message": "Conversation not found."
                }), 404


            # Retrieve history before saving
            # the current user question

            history = get_recent_history(
                conversation_id,
                limit=10,
                exclude_id=retry_message_id,
            )


            print("\nUsing SQLite conversation memory")


        # =================================
        # LEGACY BROWSER MEMORY
        # =================================

        else:

            history = data.get("history", [])


            if not isinstance(history, list):

                return jsonify({
                    "status": "error",
                    "message": "History must be a list."
                }), 400


            print("\nUsing browser conversation memory")


        # =================================
        # PREPARE CONVERSATION MEMORY
        # =================================

        memory = prepare_memory(history)


        print(
            "History messages:",
            memory["message_count"]
        )

        print(
            "History characters:",
            memory["total_characters"]
        )


        # =================================
        # SAVE USER MESSAGE
        # =================================

        if retry_message_id is not None:
            saved_user_message = reserve_chat_retry(conversation_id, request_id, retry_message_id, question)
        elif use_database:

            saved_user_message = save_message(

                conversation_id,

                "user",

                question,
                request_id=request_id

            )

            print("User message saved to SQLite.")


        # =================================
        # VECTOR STORE SNAPSHOT
        # =================================

        with store_lock:

            current_index = index

            current_chunks = chunks


        # =================================
        # EXECUTE RAG PIPELINE
        # =================================

        def complete_answer(answer, results):
            sources = [

                {

                    "chunk_id": result["chunk_id"],

                    "source": result["source"],

                    "page": result["page"],

                    "score": float(result["score"])

                }

                for result in results

            ]


            # =================================
            # SAVE ASSISTANT RESPONSE
            # =================================

            saved_assistant_message = None
            if use_database:

                saved_assistant_message = save_message(

                    conversation_id,

                    "assistant",

                    answer,

                    sources=sources,
                    request_id=request_id,
                    reply_to=saved_user_message["id"],

                )


                print("Assistant message saved to SQLite.")

                print("Saved source references:", len(sources))


            # =================================
            # RETURN RESPONSE
            # =================================

            return {

                "status": "success",

                "conversation_id": conversation_id,

                "question": question,

                "answer": answer,

                "sources": sources,

                "user_message": saved_user_message,

                "assistant_message": saved_assistant_message,

                "storage": {

                    "type": (
                        "sqlite"
                        if use_database
                        else "browser"
                    ),

                    "persisted": use_database

                },

                "memory": {

                    "enabled": memory["message_count"] > 0,

                    "messages_used": memory["message_count"],

                    "characters_used": memory["total_characters"]

                }

            }


        if streaming:
            def generate_events():
                started = perf_counter()
                first_text_ms = None
                fragments = []
                results = []
                try:
                    yield sse("metadata", {
                        "conversation_id": conversation_id,
                        "user_message": saved_user_message,
                    })
                    with closing(stream_question(
                        question, current_index, current_chunks, memory["messages"]
                    )) as events:
                        for event, payload in events:
                            if event == "sources":
                                results = payload
                                continue
                            if event == "delta":
                                if first_text_ms is None:
                                    first_text_ms = round((perf_counter() - started) * 1000)
                                fragments.append(payload["text"])
                            yield sse(event, payload)
                    response = complete_answer("".join(fragments), results)
                    response["timing"] = {
                        "first_text_ms": first_text_ms,
                        "total_ms": round((perf_counter() - started) * 1000),
                    }
                    yield sse("sources", response["sources"])
                    yield sse("done", response)
                except (CancelledChatRequest, DuplicateChatRequest) as error:
                    yield sse("error", {"message": str(error)})
                except Exception as error:
                    app.logger.warning("Chat stream failed (%s)", type(error).__name__)
                    yield sse("error", {"message": "Unable to complete the streamed answer."})

            return Response(
                generate_events(),
                mimetype="text/event-stream",
                headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
            )

        answer, results = answer_question(

            question,

            current_index,

            current_chunks,

            history=memory["messages"]

        )


        # =================================
        # HANDLE LLM FAILURES
        # =================================

        if answer in {

            "Unable to generate an answer. Please try again.",

            "The model did not generate a text response.",

            "Answer generation cancelled by user.",

            "Unable to prepare the answer context."

        }:

            return jsonify({

                "status": "error",

                "message": answer,

                "conversation_id": conversation_id

            }), 502

        return jsonify(complete_answer(answer, results)), 200

    except (DuplicateChatRequest, CancelledChatRequest) as error:
        return jsonify(status="error", message=str(error)), 409
    except Exception as error:
        app.logger.warning("Chat API failed (%s)", type(error).__name__)


        return jsonify({

            "status": "error",

            "message": "Unable to process your question."

        }), 500


@app.route("/api/documents/<filename>", methods=["DELETE"])
def delete_document(filename):

    global index, chunks

    # Validate filename
    if not filename or secure_filename(filename) != filename:

        return jsonify({
            "status": "error",
            "message": "Invalid filename"
        }), 400

    file_path = UPLOAD_FOLDER / filename

    try:

        with store_lock:

            # Check whether the document exists
            document_exists = any(
                chunk["source"] == filename
                for chunk in chunks
            )

            if not document_exists:

                return jsonify({
                    "status": "error",
                    "message": "Document not found"
                }), 404

            previous_vectors = index.ntotal

            # Remove vectors and metadata
            updated_index, updated_chunks, removed_vectors = (
                remove_document(
                    index,
                    chunks,
                    filename
                )
            )

            # Save updated vector store
            save_index(
                updated_index,
                updated_chunks
            )

            # Activate updated knowledge base
            index = updated_index
            chunks = updated_chunks

            # Remove the stored PDF
            file_removed = False
            cleanup_warning = None

            try:

                if file_path.exists():

                    file_path.unlink()
                    file_removed = True

            except OSError:

                app.logger.exception("PDF file cleanup failed")

                cleanup_warning = (
                    "Document removed from index, "
                    "but PDF file could not be deleted"
                )

            total_vectors = index.ntotal

            total_documents = len({
                chunk["source"] for chunk in chunks
            })

        return jsonify({
            "status": "success",
            "message": "Document removed from knowledge base",
            "filename": filename,
            "removed_vectors": removed_vectors,
            "previous_vectors": previous_vectors,
            "total_vectors": total_vectors,
            "total_documents": total_documents,
            "file_removed": file_removed,
            "warning": cleanup_warning
        }), 200

    except Exception:

        app.logger.exception("Document deletion failed")

        return jsonify({
            "status": "error",
            "message": "Unable to delete document"
        }), 500





@app.route("/api/upload", methods=["POST"])
def upload():

    global index, chunks

    file = request.files.get("file")

    file_path = None

    try:

        file_path = save_uploaded_file(file)

        # Process only the new document
        new_chunks, new_embeddings = ingest_document(
            file_path
        )

        # Add new vectors to existing knowledge base
        with store_lock:

            if any(chunk.get("document_hash") == new_chunks[0]["document_hash"] for chunk in chunks):
                raise ValueError("An identical PDF is already indexed.")

            previous_vectors = index.ntotal

            updated_index, updated_chunks = add_documents(
                index,
                chunks,
                new_chunks,
                new_embeddings
            )

            save_index(
                updated_index,
                updated_chunks
            )

            index = updated_index
            chunks = updated_chunks

            total_vectors = index.ntotal

            total_documents = len({
                chunk["source"] for chunk in chunks
            })

        return jsonify({
            "status": "success",
            "message": "PDF added to knowledge base successfully",
            "filename": file_path.name,
            "new_chunks": len(new_chunks),
            "previous_vectors": previous_vectors,
            "total_vectors": total_vectors,
            "total_documents": total_documents,
            "vector_dimensions": updated_index.d
        }), 201

    except ValueError as error:

        if file_path is not None:
            file_path.unlink(missing_ok=True)

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 400

    except pymupdf.FileDataError:

        if file_path is not None:
            file_path.unlink(missing_ok=True)

        return jsonify({
            "status": "error",
            "message": "Invalid or corrupted PDF"
        }), 400

    except Exception:

        if file_path is not None:
            file_path.unlink(missing_ok=True)

        app.logger.exception("PDF upload failed")

        return jsonify({
            "status": "error",
            "message": "Unable to process uploaded PDF"
        }), 500


@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "status": "error",
        "message": "Maximum upload request size is 10 MB"
    }), 413


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        debug=False,
        use_reloader=False
    )
