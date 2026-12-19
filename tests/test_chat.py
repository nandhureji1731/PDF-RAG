import json
import base64
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import faiss
import numpy as np

import database


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(TemporaryDirectory())
        folder = Path(self.temp)
        self.enterContext(patch.multiple(
            database, DATABASE_FOLDER=folder, DATABASE_PATH=folder / "test.db"
        ))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "offline-fixture"}))
        self.vector = np.zeros((1, 384), dtype=np.float32)
        self.vector[0, 0] = 1
        index = faiss.IndexFlatIP(384)
        index.add(self.vector)
        chunks = [{"source": "synthetic.pdf", "page": 1, "chunk_id": 1, "text": "The code is 218."}]
        import retriever
        with patch.object(retriever, "load_vector_store", return_value=(index, chunks)):
            import app
        import embeddings
        self.enterContext(patch.object(embeddings, "model", SimpleNamespace(encode=lambda *a, **k: self.vector)))
        self.enterContext(patch.multiple(app, index=index, chunks=chunks))
        database.initialize_database()
        self.client = app.app.test_client()
        from conversation_repository import create_conversation
        self.id = create_conversation()["id"]
        self.closed = False

    def upstream(self, finish_reason="STOP", fail=False, empty=False):
        try:
            if not empty:
                yield SimpleNamespace(text="Code ", candidates=[])
                if fail:
                    raise OSError("simulated upstream failure")
            yield SimpleNamespace(
                text=None if empty else "218.",
                candidates=[SimpleNamespace(finish_reason=finish_reason)],
            )
        finally:
            self.closed = True

    def messages(self):
        from conversation_repository import get_conversation_messages
        return get_conversation_messages(self.id)

    def stream(self, generator, request_id=None):
        from llm_stream import client
        self.enterContext(patch.object(client.models, "generate_content_stream", return_value=generator))
        return self.client.post("/api/chat/stream", json={
            "conversation_id": self.id, "question": "What is the code?", "request_id": request_id
        }, buffered=False)

    def events(self, response):
        self.addCleanup(response.close)
        return [
            (frame.splitlines()[0][7:], json.loads(frame.splitlines()[1][6:]))
            for frame in (item.decode("utf-8") for item in response.response)
        ]

    def test_stream_commits_answer_and_sources_once(self):
        response = self.stream(self.upstream())
        self.assertEqual(response.mimetype, "text/event-stream")
        self.assertEqual([m["role"] for m in self.messages()], ["user"])
        events = self.events(response)
        self.assertEqual([event for event, _ in events], [
            "metadata", "status", "status", "delta", "delta", "sources", "done"
        ])
        self.assertEqual(events[-1][1]["answer"], "Code 218.")
        self.assertEqual(events[-2][1][0]["source"], "synthetic.pdf")
        self.assertEqual([m["role"] for m in self.messages()], ["user", "assistant"])
        self.assertEqual(self.messages()[-1]["sources"][0]["page"], 1)
        self.assertTrue(self.closed)

    def test_disconnect_closes_upstream_and_keeps_question(self):
        response = self.stream(self.upstream())
        for event in response.response:
            if event.startswith(b"event: delta"):
                break
        response.close()
        self.assertTrue(self.closed)
        self.assertEqual([m["role"] for m in self.messages()], ["user"])

    def test_upstream_error_keeps_question(self):
        events = self.events(self.stream(self.upstream(fail=True)))
        self.assertEqual(events[-1][0], "error")
        self.assertEqual([m["role"] for m in self.messages()], ["user"])
        self.assertTrue(self.closed)

    def test_truncated_answer_keeps_question(self):
        events = self.events(self.stream(self.upstream(finish_reason="MAX_TOKENS")))
        self.assertEqual(events[-1][0], "error")
        self.assertEqual([m["role"] for m in self.messages()], ["user"])

    def test_empty_upstream_keeps_question(self):
        events = self.events(self.stream(self.upstream(empty=True)))
        self.assertEqual(events[-1][0], "error")
        self.assertEqual([m["role"] for m in self.messages()], ["user"])

    def test_validation_and_legacy_chat(self):
        with patch("rag_pipeline.generate_answer", return_value="Code 218."):
            response = self.client.post("/api/chat", json={
                "conversation_id": self.id, "question": "What is the code?"
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["answer"], "Code 218.")
        self.assertEqual(len(self.messages()), 2)
        self.assertEqual(self.client.post("/api/chat/stream", json={"question": ""}).status_code, 400)
        self.assertEqual(self.client.post("/api/chat/stream", json={
            "question": "A question", "conversation_id": "missing"
        }).status_code, 404)

    def test_request_key_blocks_duplicates_and_cross_origin_writes(self):
        payload = {
            "conversation_id": self.id,
            "question": "What is the code?",
            "request_id": "e64f8a07-2b3a-4bc8-b8db-928733a29efd",
        }
        denied = self.client.post("/api/chat", json=payload, headers={"Origin": "https://example.invalid"})
        self.assertEqual(denied.status_code, 403)
        with patch("rag_pipeline.generate_answer", return_value="Code 218."):
            self.assertEqual(self.client.post("/api/chat", json=payload).status_code, 200)
        self.assertEqual(self.client.post("/api/chat/stream", json=payload).status_code, 409)
        self.assertEqual(len(self.messages()), 2)


    def test_stop_prevents_commit_even_if_the_server_consumes_the_full_stream(self):
        request_id = "71dee702-39f2-4bd0-8498-8b88c6a63132"
        response = self.stream(self.upstream(), request_id=request_id)
        cancellation = self.client.post("/api/chat/stream/cancel", json={
            "conversation_id": self.id, "request_id": request_id
        })
        self.assertEqual(cancellation.json["generation_status"], "cancelled")
        self.assertEqual(self.events(response)[-1], ("error", {"message": "Generation stopped."}))
        self.assertEqual([m["role"] for m in self.messages()], ["user"])

    def test_retry_reuses_original_question_and_refuses_an_answered_retry(self):
        self.events(self.stream(self.upstream(fail=True)))
        original = self.messages()[0]
        from llm_stream import client
        payload = {
            "conversation_id": self.id,
            "question": original["text"],
            "retry_message_id": original["id"],
            "request_id": "b5b8db72-4cc3-4e67-8404-ca7735847364",
        }
        with patch.object(client.models, "generate_content_stream", return_value=self.upstream()):
            events = self.events(self.client.post("/api/chat/stream", json=payload, buffered=False))
        self.assertEqual(events[-1][0], "done")
        self.assertEqual(events[-1][1]["user_message"]["id"], original["id"])
        self.assertEqual([message["role"] for message in self.messages()], ["user", "assistant"])
        payload["request_id"] = "9f458ae4-63d9-4958-835e-34b23134cd99"
        self.assertEqual(self.client.post("/api/chat/stream", json=payload).status_code, 409)

    def test_only_one_assistant_reply_can_commit_for_the_same_question(self):
        from conversation_repository import DuplicateChatRequest, save_message
        original = save_message(self.id, "user", "Question")
        save_message(self.id, "assistant", "First answer", reply_to=original["id"])
        with self.assertRaises(DuplicateChatRequest):
            save_message(self.id, "assistant", "Late answer", reply_to=original["id"])
        self.assertEqual([message["text"] for message in self.messages()], ["Question", "First answer"])

    def test_owner_mode_protects_workspace_and_limits_generation(self):
        from collections import deque
        import app
        authorization = base64.b64encode(b"owner:synthetic-test-password").decode()
        headers = {"Authorization": f"Basic {authorization}"}
        with patch.multiple(
            app, owner_username="owner", owner_password="synthetic-test-password",
            generation_limit=1, recent_generations=deque(),
        ):
            self.assertEqual(self.client.get("/healthz").status_code, 200)
            for path in ("/", "/api/health", "/api/conversations", "/api/documents"):
                self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get("/api/conversations", headers=headers).status_code, 200)
            with patch("rag_pipeline.generate_answer", return_value="Code 218."):
                self.assertEqual(self.client.post(
                    "/api/chat", headers=headers, json={"question": "What is the code?"}
                ).status_code, 200)
            self.assertEqual(self.client.post(
                "/api/chat/stream", headers=headers, json={"question": "What is the code?"}
            ).status_code, 429)

    def test_legacy_migration_skips_a_deleted_conversation(self):
        from conversation_repository import delete_conversation, get_conversation
        from conversation_migration import migrate_conversation
        self.assertTrue(delete_conversation(self.id))
        result = migrate_conversation({
            "id": self.id,
            "title": "Synthetic archived conversation",
            "createdAt": "2026-01-01T00:00:00Z",
            "updatedAt": "2026-01-01T00:00:00Z",
            "messages": [],
        })
        self.assertEqual(result["status"], "skipped")
        self.assertIsNone(get_conversation(self.id))

    def test_follow_up_uses_history_and_keeps_the_original_question(self):
        from conversation_repository import save_message
        save_message(self.id, "user", "Tell me about the Orchid controller.")
        with patch("rag_pipeline.rewrite_query", return_value="What is the Orchid code?") as rewrite:
            with patch("rag_pipeline.generate_answer", return_value="Code 218.") as generate:
                response = self.client.post("/api/chat", json={
                    "conversation_id": self.id, "question": "What is its code?"
                })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rewrite.call_args.args[1][0]["text"], "Tell me about the Orchid controller.")
        payload = json.loads(generate.call_args.args[1])
        self.assertEqual(payload["question"], "What is its code?")
        self.assertEqual(payload["resolved_query"], "What is the Orchid code?")

    def test_missing_evidence_skips_gemini(self):
        with patch("rag_pipeline.retrieve_documents", return_value=[]):
            with patch("rag_pipeline.stream_answer") as stream:
                events = self.events(self.client.post("/api/chat/stream", json={
                    "conversation_id": self.id, "question": "What is the unrelated value?"
                }, buffered=False))
        stream.assert_not_called()
        self.assertEqual(events[-1][0], "done")
        self.assertEqual(events[-1][1]["sources"], [])
        self.assertIn("No relevant information", events[-1][1]["answer"])

    def test_conversation_and_message_pagination(self):
        from conversation_repository import create_conversation, save_message
        create_conversation("Second test conversation")
        save_message(self.id, "user", "First message")
        save_message(self.id, "assistant", "Second message", sources=[
            {"source": "synthetic.pdf", "page": 2, "chunk_id": 1, "score": 0.9}
        ])
        page = self.client.get("/api/conversations?limit=1").json
        self.assertEqual(page["total_conversations"], 2)
        self.assertEqual(len(page["conversations"]), 1)
        self.assertEqual(page["pagination"]["next_offset"], 1)
        url = f"/api/conversations/{self.id}"
        page = self.client.get(f"{url}?limit=1&offset=1").json
        self.assertEqual([item["text"] for item in page["conversation"]["messages"]], ["Second message"])
        self.assertEqual(page["conversation"]["messages"][0]["sources"][0]["page"], 2)
        self.assertIsNone(page["pagination"]["next_offset"])
        self.assertEqual(self.client.get(f"{url}?limit=-1").status_code, 400)


if __name__ == "__main__":
    unittest.main()
