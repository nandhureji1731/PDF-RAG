/* =========================================
   RAG STUDIO
   BACKEND CONVERSATION API SERVICE
========================================= */

"use strict";

const ConversationAPI = (() => {

    const BASE_URL = "/api/conversations";

    const CHAT_URL = "/api/chat";

    const HEALTH_URL = "/api/database/health";


    /* =====================================
       REUSABLE HTTP REQUEST
    ===================================== */

    async function request(url, options = {}) {

        const response = await fetch(url, options);

        let data;

        try {

            data = await response.json();

        } catch {

            throw new Error(
                "Invalid response from the server."
            );

        }

        if (!response.ok || data.status === "error") {

            const error = new Error(

                data.message ||
                `Request failed: ${response.status}`

            );

            error.status = response.status;

            throw error;

        }

        return data;

    }


    /* =====================================
       GET ALL CONVERSATIONS
    ===================================== */

    async function getAllConversations() {

        const data = await request(BASE_URL);

        return data.conversations;

    }


    /* =====================================
       CREATE CONVERSATION
    ===================================== */

    async function createConversation(
        title = "New conversation"
    ) {

        const data = await request(BASE_URL, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                title: title

            })

        });

        return data.conversation;

    }


    /* =====================================
       GET SINGLE CONVERSATION
    ===================================== */

    async function getConversation(conversationId) {

        const endpoint =

            `${BASE_URL}/${encodeURIComponent(conversationId)}`;

        const data = await request(endpoint);

        return data.conversation;

    }


    /* =====================================
       RENAME CONVERSATION
    ===================================== */

    async function renameConversation(
        conversationId,
        title
    ) {

        const endpoint =

            `${BASE_URL}/${encodeURIComponent(conversationId)}`;

        const data = await request(endpoint, {

            method: "PATCH",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                title: title

            })

        });

        return data.conversation;

    }


    /* =====================================
       DELETE CONVERSATION
    ===================================== */

    async function deleteConversation(conversationId) {

        const endpoint =

            `${BASE_URL}/${encodeURIComponent(conversationId)}`;

        return await request(endpoint, {

            method: "DELETE"

        });

    }


    /* =====================================
       SEND CHAT MESSAGE
    ===================================== */

    async function sendMessage(
        conversationId,
        question
    ) {

        if (
            typeof conversationId !== "string" ||
            !conversationId.trim()
        ) {

            throw new Error(
                "Conversation ID is required."
            );

        }

        if (
            typeof question !== "string" ||
            !question.trim()
        ) {

            throw new Error(
                "Question cannot be empty."
            );

        }

        const data = await request(CHAT_URL, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                conversation_id: conversationId,

                question: question.trim()

            })

        });

        if (
            data.storage?.type !== "sqlite" ||
            data.storage?.persisted !== true
        ) {

            throw new Error(
                "The response was not persisted to SQLite."
            );

        }

        return data;

    }


    /* =====================================
       DATABASE HEALTH
    ===================================== */

    async function cancelMessage(conversationId, requestId) {
        return request(`${CHAT_URL}/stream/cancel`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ conversation_id: conversationId, request_id: requestId })
        });
    }

    async function streamMessage(conversationId, question, { signal, onEvent, requestId, retryMessageId }) {
        const response = await fetch(`${CHAT_URL}/stream`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
            body: JSON.stringify({
                conversation_id: conversationId,
                question,
                request_id: requestId,
                retry_message_id: retryMessageId
            }),
            signal
        });
        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.message || "Unable to start the streamed answer.");
        }
        if (!response.body || !response.headers.get("Content-Type")?.startsWith("text/event-stream")) {
            throw new Error("The server did not return an answer stream.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder("utf-8", { fatal: true });
        let buffer = "";
        try {
            while (true) {
                const { done, value } = await reader.read();
                if (done) throw new Error("The answer stream ended before completion.");
                buffer += decoder.decode(value, { stream: true });
                let separator;
                while ((separator = /\r?\n\r?\n/.exec(buffer))) {
                    const lines = buffer.slice(0, separator.index).split(/\r?\n/);
                    buffer = buffer.slice(separator.index + separator[0].length);
                    const event = lines.find(line => line.startsWith("event:"))?.slice(6).trim();
                    const data = lines.filter(line => line.startsWith("data:"))
                        .map(line => line.slice(5).replace(/^ /, "")).join("\n");
                    if (!data) continue;
                    const payload = JSON.parse(data);
                    if (event === "error") throw new Error(payload.message);
                    if (event === "done") {
                        if (!payload.storage?.persisted || typeof payload.answer !== "string") {
                            throw new Error("The response was not persisted to SQLite.");
                        }
                        return payload;
                    }
                    onEvent(event, payload);
                }
            }
        } finally {
            await reader.cancel().catch(() => {});
            reader.releaseLock();
        }
    }

    async function getDatabaseHealth() {

        return await request(HEALTH_URL);

    }
    
    /* =====================================
   MIGRATE LEGACY CONVERSATIONS
===================================== */

async function migrateConversations(conversations) {

    if (!Array.isArray(conversations)) {

        throw new Error(
            "Invalid conversations list."
        );

    }

    return await request(
        `${BASE_URL}/migrate`,
        {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                conversations: conversations

            })

        }
    );

}

    /* =====================================
       PUBLIC API
    ===================================== */

   return Object.freeze({

    getAllConversations,

    createConversation,

    getConversation,

    renameConversation,

    deleteConversation,

        sendMessage,
        streamMessage,
        cancelMessage,

    getDatabaseHealth,

    migrateConversations

});

})();
