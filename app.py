from flask import Flask, jsonify, request, render_template
from pathlib import Path
from werkzeug.utils import secure_filename
from retriever import load_vector_store
from rag_pipeline import answer_question
from document_manager import save_uploaded_file
from ingestion import ingest_document
from vector_store import add_documents, save_index, remove_document
import pymupdf
from threading import Lock


app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

# Load existing vector store
index, chunks = load_vector_store()

# Protect shared resources
store_lock = Lock()


@app.route("/")
def home():

    return render_template("index.html")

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

@app.route("/api/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "status": "error",
            "message": "Invalid JSON request"
        }), 400

    question = data.get("question", "")

    if not isinstance(question, str) or not question.strip():

        return jsonify({
            "status": "error",
            "message": "Question cannot be empty"
        }), 400

    question = question.strip()

    try:

        with store_lock:

            current_index = index
            current_chunks = chunks

        answer, results = answer_question(
            question,
            current_index,
            current_chunks
        )

        sources = []

        for result in results:

            sources.append({
                "chunk_id": result["chunk_id"],
                "source": result["source"],
                "page": result["page"],
                "score": result["score"]
            })

        return jsonify({
            "status": "success",
            "question": question,
            "answer": answer,
            "sources": sources
        }), 200

    except Exception:

        app.logger.exception("RAG processing failed")

        return jsonify({
            "status": "error",
            "message": "Unable to process your question"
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

    file_path = Path("documents") / filename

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

        # Validate PDF content
        with pymupdf.open(file_path) as document:

            if not document.is_pdf:
                raise ValueError("Invalid PDF document")

            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported"
                )

            if not any(
                page.get_text().strip()
                for page in document
            ):
                raise ValueError(
                    "PDF contains no extractable text"
                )

        # Process only the new document
        new_chunks, new_embeddings = ingest_document(
            file_path
        )

        # Add new vectors to existing knowledge base
        with store_lock:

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
        debug=True,
        use_reloader=False
    )