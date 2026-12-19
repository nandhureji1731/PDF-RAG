"""Optional browser smoke test. Install Playwright and use an existing Chrome executable."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen
from types import SimpleNamespace
from unittest.mock import patch

import faiss
import numpy as np
from playwright.sync_api import sync_playwright
from waitress import create_server


def synthetic_stream(**kwargs):
    yield SimpleNamespace(text="The Orchid calibration code is **", candidates=[])
    sleep(2)
    yield SimpleNamespace(
        text="218**. [orchid-guide.pdf, p. 1]",
        candidates=[SimpleNamespace(finish_reason="STOP")],
    )


@contextmanager
def proxy_url(nginx, upstream, workspace):
    if not nginx:
        yield f"http://127.0.0.1:{upstream}/"
        return
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    config = Path("deploy/nginx.conf").read_text(encoding="utf-8")
    config = config.replace("127.0.0.1:8080", f"127.0.0.1:{port}")
    config = config.replace("127.0.0.1:8000", f"127.0.0.1:{upstream}")
    config_path = workspace / "nginx.conf"
    (workspace / "logs").mkdir()
    (workspace / "temp").mkdir()
    config_path.write_text(config, encoding="utf-8")
    url = f"http://127.0.0.1:{port}/"
    # NGINX needs a trailing slash on the prefix on Windows.
    command = [nginx, "-p", workspace.as_posix() + "/", "-c", config_path.as_posix()]
    with subprocess.Popen(command + ["-g", "daemon off; master_process off;"]) as process:
        try:
            for _ in range(50):
                try:
                    with urlopen(url + "healthz", timeout=1) as response:
                        if response.status == 200:
                            break
                except URLError:
                    sleep(0.1)
                if process.poll() is not None:
                    raise RuntimeError("NGINX exited during startup.")
            else:
                raise RuntimeError("NGINX did not become healthy.")
            yield url
        finally:
            process.terminate()
            process.wait(timeout=5)


def check_browser(url, chrome, screenshot, get_conversations, get_messages):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(10000)
        errors = []
        timings = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: timings.append(message.text)
                if message.text.startswith("First streamed text (ms)") else None)
        page.goto(url, wait_until="domcontentloaded")
        question = page.locator("#questionInput")
        source = page.locator(".source-card").get_by_text("orchid-guide.pdf", exact=True)
        preview = page.get_by_text("The Orchid calibration code is **", exact=True)
        send = page.get_by_role("button", name="Send message")
        stop = page.get_by_role("button", name="Stop generating")
        search = page.get_by_role("searchbox", name="Search conversations")

        question.fill("What is the Orchid calibration code?")
        send.click()
        preview.wait_for()
        stop.wait_for()
        page.locator(".sources-title").click()
        source.wait_for()
        assert "218" in page.locator(".message.assistant .message-text").inner_text()
        assert len(get_messages(get_conversations()[0]["id"])) == 2

        search.fill("missing conversation")
        page.get_by_text("No matching conversations", exact=True).wait_for()
        search.fill("")
        if screenshot:
            search.blur()
            page.get_by_text("Knowledge base connected successfully.", exact=True).wait_for(state="hidden")
            screenshot.parent.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=screenshot, animations="disabled")

        page.get_by_role("button", name="New conversation").click()
        page.get_by_text("New conversation started.", exact=True).wait_for()
        question.fill("What is the code?")
        send.click()
        preview.wait_for()
        stop.click()
        page.get_by_text("Generation stopped.", exact=True).wait_for()
        page.locator(".message.assistant .message-text").wait_for(state="detached")
        assert [message["role"] for message in get_messages(get_conversations()[0]["id"])] == ["user"]
        page.reload(wait_until="domcontentloaded")
        page.get_by_role("button", name="Retry answer").click()
        page.locator(".sources-title").wait_for()
        assert [message["role"] for message in get_messages(get_conversations()[0]["id"])] == ["user", "assistant"]
        page.locator(".conversation-rename-btn").first.click()
        dialog = page.get_by_role("dialog", name="Rename conversation")
        dialog.get_by_role("textbox", name="Conversation title").fill("Renamed test chat")
        dialog.get_by_role("button", name="Rename", exact=True).click()
        page.get_by_text("Renamed test chat", exact=True).wait_for()
        page.get_by_role("button", name="Delete Renamed test chat").click()
        dialog = page.get_by_role("dialog", name="Delete conversation?")
        dialog.get_by_role("button", name="Cancel").click()
        page.get_by_text("Renamed test chat", exact=True).wait_for()
        page.get_by_role("button", name="Delete Renamed test chat").click()
        dialog.get_by_role("button", name="Delete conversation").click()
        page.get_by_text("Renamed test chat", exact=True).wait_for(state="detached")
        assert not errors, errors
        assert timings, "No browser first-text measurement was recorded."
        print("Browser measured:", timings[0])
        browser.close()


def run(chrome, screenshot, nginx=None):
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        os.environ.update(
            GEMINI_API_KEY="offline-fixture",
            RAG_DATA_DIR=str(root / "data"),
            RAG_VECTOR_DIR=str(root / "vectors"),
        )
        from vector_store import save_index
        vector = np.eye(1, 384, dtype=np.float32)
        index = faiss.IndexFlatIP(384)
        index.add(vector)
        save_index(index, [{
            "source": "orchid-guide.pdf", "page": 1, "chunk_id": 1,
            "text": "The synthetic Orchid calibration code is 218.",
        }])
        from app import app
        from llm_stream import client
        from conversation_repository import get_all_conversations, get_conversation_messages

        server = create_server(app, host="127.0.0.1", port=0, threads=4)
        worker = Thread(target=server.run, daemon=True)
        worker.start()
        try:
            with patch("retriever.generate_embeddings", return_value=vector), patch.object(
                client.models, "generate_content_stream", side_effect=synthetic_stream
            ), proxy_url(nginx, server.effective_port, root) as url:
                check_browser(
                    url, chrome, screenshot,
                    get_all_conversations, get_conversation_messages,
                )
        finally:
            server.task_dispatcher.shutdown()
            server.close()
            worker.join(timeout=3)
    print("Browser smoke passed progressive text, sources, search, Stop, retry, rename and delete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--nginx", help="Path to a local NGINX executable for proxy testing")
    args = parser.parse_args()
    run(args.chrome, args.screenshot, args.nginx)
