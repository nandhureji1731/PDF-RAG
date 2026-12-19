const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const program = fs.readFileSync("static/js/conversation_api.js", "utf8");

function apiFor(message) {
    const bytes = new TextEncoder().encode(message);
    return vm.runInNewContext(program + "\nConversationAPI", {
        TextDecoder,
        fetch: async () => new Response(new ReadableStream({
            start(controller) {
                for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
                controller.close();
            }
        }), { headers: { "Content-Type": "text/event-stream" } })
    });
}

test("decodes split UTF-8 and CRLF frames", async () => {
    const text = "218 mm × 136 mm";
    const message = 'event: delta\r\ndata: {"text":"' + text + '"}\r\n\r\n' +
        'event: done\ndata: {"answer":"' + text + '","storage":{"persisted":true}}\n\n';
    const received = [];
    const done = await apiFor(message).streamMessage("id", "question", {
        onEvent: (event, payload) => received.push([event, payload.text])
    });
    assert.deepEqual(received, [["delta", text]]);
    assert.equal(done.answer, text);
});

test("rejects upstream errors and truncated responses", async () => {
    const options = { onEvent() {} };
    const error = apiFor('event: error\ndata: {"message":"upstream failed"}\n\n');
    await assert.rejects(error.streamMessage("id", "question", options), /upstream failed/);
    const truncated = apiFor('event: delta\ndata: {"text":"partial"}\n\n');
    await assert.rejects(truncated.streamMessage("id", "question", options), /before completion/);
});
