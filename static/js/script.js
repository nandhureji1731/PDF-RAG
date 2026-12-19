/* =========================================
   RAG STUDIO
   FRONTEND APPLICATION
========================================= */

"use strict";


/* =========================================
   API ENDPOINTS
========================================= */

const API = Object.freeze({
    health: "/api/health",
    documents: "/api/documents",
    chat: "/api/chat",
    upload: "/api/upload"
});


/* =========================================
   DOM ELEMENTS
========================================= */

const elements = {

    appShell: document.querySelector(".app-shell"),

    sidebar: document.getElementById("sidebar"),

    sidebarToggle: document.getElementById("sidebarToggle"),

    serverBadge: document.getElementById("serverBadge"),

    serverStatus: document.getElementById("serverStatus"),

    sidebarStatus: document.getElementById("sidebarStatus"),

    sidebarStatusDot: document.getElementById("sidebarStatusDot"),

    totalDocuments: document.getElementById("totalDocuments"),

    totalVectors: document.getElementById("totalVectors"),

    documentCount: document.getElementById("documentCount"),

    documentList: document.getElementById("documentList"),

    toastContainer: document.getElementById("toastContainer"),

   chatForm: document.getElementById("chatForm"),

questionInput: document.getElementById("questionInput"),

sendBtn: document.getElementById("sendBtn"),

chatContainer: document.getElementById("chatContainer"),

messagesContainer: document.getElementById("messagesContainer"),

welcomeScreen: document.getElementById("welcomeScreen"),

newChatBtn: document.getElementById("newChatBtn"),

suggestionCards: document.querySelectorAll(".suggestion-card"),

uploadBtn: document.getElementById("uploadBtn"),

fileInput: document.getElementById("fileInput"),

deleteDialog: document.getElementById("deleteDialog"),

deleteDocumentName: document.getElementById("deleteDocumentName"),

cancelDeleteBtn: document.getElementById("cancelDeleteBtn"),

confirmDeleteBtn: document.getElementById("confirmDeleteBtn"),

conversationList: document.getElementById("conversationList"),
conversationSearch: document.getElementById("conversationSearch"),

conversationCount: document.getElementById("conversationCount")

};


/* =========================================
   APPLICATION STATE
========================================= */

const state = {

    serverOnline: false,

    documents: [],

    totalVectors: 0,

    isGenerating: false,

    isUploading: false,

    isDeleting: false,

    pendingDelete: null,

    isConversationBusy: false,

    conversationReady: false

};

/* =========================================
   REUSABLE API REQUEST FUNCTION
========================================= */

async function apiRequest(url, options = {}) {

    const response = await fetch(url, options);

    let data;

    try {

        data = await response.json();

    } catch {

        throw new Error("Invalid response from server");

    }

    if (!response.ok || data.status === "error") {

        throw new Error(
            data.message || `Request failed: ${response.status}`
        );

    }

    return data;

}


/* =========================================
   TOAST NOTIFICATIONS
========================================= */

function showToast(message, type = "success") {

    const toast = document.createElement("div");

    toast.className = `toast ${type}`;

    toast.textContent = message;

    elements.toastContainer.appendChild(toast);

    setTimeout(() => {

        toast.classList.add("removing");

        setTimeout(() => {

            toast.remove();

        }, 250);

    }, 3500);

}


/* =========================================
   SERVER STATUS
========================================= */

function updateServerStatus(isOnline) {

    state.serverOnline = isOnline;

    elements.serverBadge.classList.toggle(
        "online",
        isOnline
    );

    elements.serverBadge.classList.toggle(
        "offline",
        !isOnline
    );

    elements.sidebarStatusDot.classList.toggle(
        "online",
        isOnline
    );

    elements.sidebarStatusDot.classList.toggle(
        "offline",
        !isOnline
    );

    elements.serverStatus.textContent = isOnline
        ? "Online"
        : "Offline";

    elements.sidebarStatus.textContent = isOnline
        ? "Server connected"
        : "Server disconnected";

}


/* =========================================
   HEALTH API
========================================= */

async function checkServerHealth() {

    try {

        const data = await apiRequest(API.health);

        updateServerStatus(true);

        state.totalVectors = data.total_vectors;

        elements.totalDocuments.textContent =
            data.total_documents ?? "—";

        elements.totalVectors.textContent =
            data.total_vectors ?? "—";

        console.log("Server health:", data);

        return true;

    } catch (error) {

        updateServerStatus(false);

        elements.totalDocuments.textContent = "—";

        elements.totalVectors.textContent = "—";

        console.error("Health check failed:", error);

        return false;

    }

}


/* =========================================
   CREATE DOCUMENT CARD
========================================= */

function createDocumentCard(doc) {

    const card = document.createElement("div");

    card.className = "document-card";


    // PDF icon

    const icon = document.createElement("div");

    icon.className = "document-icon";

    icon.textContent = "PDF";


    // Document information

    const info = document.createElement("div");

    info.className = "document-info";


    const name = document.createElement("div");

    name.className = "document-name";

    name.textContent = doc.filename;

    name.title = doc.filename;


    const meta = document.createElement("div");

    meta.className = "document-meta";

    meta.textContent =

        `${doc.total_chunks} chunks · ` +

        `${doc.total_pages} pages`;


    // Delete button

    const deleteButton = document.createElement("button");

    deleteButton.type = "button";

    deleteButton.className = "delete-btn";

    deleteButton.title = "Delete document";

    deleteButton.setAttribute(

        "aria-label",

        `Delete ${doc.filename}`

    );

    deleteButton.disabled =

        state.isUploading || state.isDeleting;


    deleteButton.innerHTML = `

        <svg xmlns="http://www.w3.org/2000/svg"
             width="16"
             height="16"
             viewBox="0 0 24 24"
             fill="none"
             stroke="currentColor"
             stroke-width="1.7"
             stroke-linecap="round"
             stroke-linejoin="round"
             aria-hidden="true">

            <path d="M3 6h18"/>

            <path d="M8 6V4h8v2"/>

            <path d="M19 6l-1 14H6L5 6"/>

            <path d="M10 10v6"/>

            <path d="M14 10v6"/>

        </svg>

    `;


    deleteButton.addEventListener("click", () => {

        openDeleteDialog(doc.filename);

    });


    // Assemble document card

    info.append(name, meta);

    card.append(icon, info, deleteButton);

    return card;

}


/* =========================================
   RENDER DOCUMENTS
========================================= */

function renderDocuments() {

    elements.documentList.replaceChildren();

    elements.documentCount.textContent =
        state.documents.length;

    if (state.documents.length === 0) {

        const empty = document.createElement("div");

        empty.className = "empty-documents";

        empty.textContent = "No documents uploaded yet.";

        elements.documentList.appendChild(empty);

        return;

    }

    state.documents.forEach((doc, index) => {

        const card = createDocumentCard(doc);

        card.style.animationDelay =
            `${Math.min(index, 10) * 60}ms`;

        elements.documentList.appendChild(card);

    });

}


/* =========================================
   DOCUMENTS API
========================================= */

async function loadDocuments() {

    try {

        const data = await apiRequest(API.documents);

        state.documents = data.documents;

        renderDocuments();

        console.log("Indexed documents:", data);

    } catch (error) {

        elements.documentList.replaceChildren();

        const message = document.createElement("div");

        message.className = "empty-documents";

        message.textContent = "Unable to load documents.";

        elements.documentList.appendChild(message);

        showToast(error.message, "error");

        console.error("Document loading failed:", error);

    }

}


/* =========================================
   SIDEBAR TOGGLE
========================================= */

const mobileViewport = window.matchMedia(
    "(max-width: 768px)"
);


function syncSidebarAccessibility() {

    const isMobile = mobileViewport.matches;

    const isOpen = isMobile

        ? elements.appShell.classList.contains("sidebar-open")

        : !elements.appShell.classList.contains("sidebar-collapsed");

    elements.sidebarToggle.setAttribute(
        "aria-expanded",
        String(isOpen)
    );

    elements.sidebar.inert = !isOpen;

}


function toggleSidebar() {

    if (mobileViewport.matches) {

        elements.appShell.classList.toggle(
            "sidebar-open"
        );

    } else {

        elements.appShell.classList.toggle(
            "sidebar-collapsed"
        );

    }

    syncSidebarAccessibility();

}
/* =========================================
   CHAT — AUTOMATIC SCROLLING
========================================= */

function scrollToBottom() {

    requestAnimationFrame(() => {

        const reduceMotion = window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        ).matches;

        elements.chatContainer.scrollTo({

            top: elements.chatContainer.scrollHeight,

            behavior: reduceMotion ? "instant" : "smooth"

        });

    });

}


/* =========================================
   CHAT — INPUT AUTO RESIZE
========================================= */

function resizeInput() {

    elements.questionInput.style.height = "auto";

    elements.questionInput.style.height =

        `${Math.min(
            elements.questionInput.scrollHeight,
            160
        )}px`;

}


/* =========================================
   CHAT — BUTTON STATE
========================================= */
let activeAnswerController = null;
const retryAnswerButton = document.getElementById("retryAnswerBtn");

function getRetryableAnswer() {
    const conversation = ConversationStore.getActiveConversation();
    const message = conversation?.messages?.at(-1);
    if (message?.role !== "user" || !message.id || !globalThis.crypto?.randomUUID) return null;
    return { conversationId: conversation.id, question: message.text, messageId: message.id };
}

function updateChatControls() {

    const busy =

        state.isGenerating ||

        state.isConversationBusy ||

        !state.conversationReady;


    const canStop = Boolean(activeAnswerController);
    elements.sendBtn.type = canStop ? "button" : "submit";
    elements.sendBtn.textContent = canStop ? "■" : "↑";
    elements.sendBtn.setAttribute("aria-label", canStop ? "Stop generating" : "Send message");
    elements.sendBtn.title = canStop ? "Stop generating" : "Send message";
    elements.sendBtn.onclick = canStop ? () => activeAnswerController?.abort() : null;
    elements.sendBtn.disabled = canStop
        ? activeAnswerController.signal.aborted
        : busy || !elements.questionInput.value.trim();

    elements.newChatBtn.disabled = busy;
    retryAnswerButton.hidden = !getRetryableAnswer();
    retryAnswerButton.disabled = busy;


    elements.suggestionCards.forEach(card => {

        card.disabled = busy;

    });


    elements.conversationList
        .querySelectorAll("button")
        .forEach(button => {

            button.disabled = busy;

        });


    elements.chatForm.setAttribute(

        "aria-busy",

        String(
            state.isGenerating ||
            state.isConversationBusy
        )

    );

}

/* =========================================
   CHAT — CREATE MESSAGE
========================================= */

function createMessage(
    role,
    text = "",
    timestamp = new Date().toISOString()
) {

    elements.welcomeScreen.hidden = true;

    const message = document.createElement("article");

    message.className = `message ${role}`;


    // Avatar

    const avatar = document.createElement("div");

    avatar.className = "message-avatar";

    avatar.textContent = role === "user" ? "U" : "R";

    avatar.setAttribute("aria-hidden", "true");


    // Message content

    const content = document.createElement("div");

    content.className = "message-content";


    // Message header

    const header = document.createElement("div");

    header.className = "message-header";


    // Sender label

    const label = document.createElement("div");

    label.className = "message-label";

    label.textContent = role === "user"

        ? "You"

        : "RAG Studio";


    // Message time

    const time = document.createElement("span");

    time.className = "message-time";

    time.textContent = new Date(timestamp).toLocaleTimeString(

        [],

        {
            hour: "2-digit",
            minute: "2-digit"
        }

    );


    header.append(label, time);


    // Message text

    const messageText = document.createElement("div");

    messageText.className = "message-text";

    messageText.textContent = text;


    // Assemble message

    content.append(header, messageText);

    message.append(avatar, content);

    elements.messagesContainer.appendChild(message);

    scrollToBottom();


    return {

        message,

        content,

        messageText

    };

}


/* =========================================
   CHAT — THINKING INDICATOR
========================================= */

function showThinkingIndicator() {

    const message = document.createElement("article");

    message.className = "message assistant thinking-message";

    message.setAttribute("role", "status");


    const avatar = document.createElement("div");

    avatar.className = "message-avatar";

    avatar.textContent = "R";


    const content = document.createElement("div");

    content.className = "message-content";


    const label = document.createElement("div");

    label.className = "message-label";

    label.textContent = "RAG Studio";


    const indicator = document.createElement("div");

    indicator.className = "typing-indicator";

    indicator.setAttribute("aria-hidden", "true");


    for (let i = 0; i < 3; i++) {

        const dot = document.createElement("span");

        indicator.appendChild(dot);

    }


    const status = document.createElement("div");

    status.className = "thinking-text";

    status.textContent =

        "Searching your knowledge base...";


    content.append(label, indicator, status);

    message.append(avatar, content);

    elements.messagesContainer.appendChild(message);

    scrollToBottom();

    return message;

}


/* =========================================
   CHAT — SOURCE REFERENCES
========================================= */

function createSources(sources) {

    if (!Array.isArray(sources) || sources.length === 0) {

        return null;

    }


    const container = document.createElement("details");

    container.className = "sources-container";


    const title = document.createElement("summary");

    title.className = "sources-title";

    title.textContent =

        `Retrieved sources (${sources.length})`;


    const sourceList = document.createElement("div");

    sourceList.className = "source-list";


    sources.forEach(source => {

        const card = document.createElement("div");

        card.className = "source-card";


        const name = document.createElement("div");

        name.className = "source-name";

        name.textContent = source.source;


        const metadata = document.createElement("div");

        metadata.className = "source-meta";


        const numericScore = Number(source.score);

        const score = Number.isFinite(numericScore)

            ? numericScore.toFixed(4)

            : "Unavailable";


        metadata.textContent =

            `Page ${source.page} · ` +

            `Chunk ${source.chunk_id} · ` +

            `Similarity ${score}`;


        card.append(name, metadata);

        sourceList.appendChild(card);

    });


    container.append(title, sourceList);


    container.addEventListener("toggle", () => {

        if (container.open) {

            scrollToBottom();

        }

    });


    return container;

}


/* =========================================
   CHAT — MESSAGE ACTIONS
========================================= */

function createMessageActions(text) {

    const actions = document.createElement("div");

    actions.className = "message-actions";


    const copyButton = document.createElement("button");

    copyButton.type = "button";

    copyButton.className = "message-action-btn";

    copyButton.textContent = "Copy answer";


    copyButton.addEventListener("click", async () => {

        try {

            await navigator.clipboard.writeText(text);

            copyButton.textContent = "Copied!";

            showToast("Answer copied to clipboard.");

            setTimeout(() => {

                copyButton.textContent = "Copy answer";

            }, 1800);

        } catch (error) {

            showToast(

                "Unable to copy the answer.",

                "error"

            );

        }

    });


    actions.appendChild(copyButton);

    return actions;

}


/* =========================================
   CHAT — DISPLAY AI RESPONSE
========================================= */
/* =========================================
   MARKDOWN — SECURE RESPONSE RENDERING
========================================= */

function renderMarkdown(container, text) {

    // Fallback if external libraries are unavailable

    if (
        typeof window.marked === "undefined" ||
        typeof window.DOMPurify === "undefined"
    ) {

        container.textContent = text;

        console.warn(
            "Markdown libraries unavailable. Using plain text."
        );

        return;

    }


    try {

        // Convert Markdown to HTML

        const rawHTML = window.marked.parse(text, {

            gfm: true,

            breaks: true,

            async: false

        });


        // Sanitize generated HTML

        const safeHTML = window.DOMPurify.sanitize(
            rawHTML,
            {

                ALLOWED_TAGS: [

                    "h1", "h2", "h3", "h4", "h5", "h6",

                    "p", "br", "hr",

                    "strong", "em", "del",

                    "ul", "ol", "li",

                    "blockquote",

                    "pre", "code",

                    "table", "thead", "tbody",

                    "tr", "th", "td",

                    "a"

                ],

                ALLOWED_ATTR: [

                    "class",

                    "href",

                    "title",

                    "start"

                ],

                ALLOW_DATA_ATTR: false

            }
        );


        container.innerHTML = safeHTML;

        container.classList.add("markdown-content");


        // Configure external links

        container.querySelectorAll("a").forEach(link => {

            link.target = "_blank";

            link.rel = "noopener noreferrer";

        });


        // Format tables

        formatMarkdownTables(container);


        // Format code blocks

        formatCodeBlocks(container);


    } catch (error) {

        console.error("Markdown rendering failed:", error);

        container.classList.remove("markdown-content");

        container.textContent = text;

    }

}


/* =========================================
   MARKDOWN — RESPONSIVE TABLES
========================================= */

function formatMarkdownTables(container) {

    container.querySelectorAll("table").forEach(table => {

        const wrapper = document.createElement("div");

        wrapper.className = "markdown-table-wrapper";

        table.parentNode.insertBefore(wrapper, table);

        wrapper.appendChild(table);

    });

}


/* =========================================
   MARKDOWN — PROFESSIONAL CODE BLOCKS
========================================= */

function formatCodeBlocks(container) {

    container.querySelectorAll("pre").forEach(pre => {

        const code = pre.querySelector("code");

        if (!code) {

            return;

        }


        const originalCode = code.textContent;


        // Detect programming language

        const languageClass = Array.from(code.classList)

            .find(className =>

                className.startsWith("language-")

            );


        const language = languageClass

            ? languageClass.replace("language-", "")

            : "Plain text";


        // Syntax highlighting

        if (typeof window.hljs !== "undefined") {

            try {

                window.hljs.highlightElement(code);

            } catch (error) {

                console.warn(

                    "Syntax highlighting unavailable:",

                    error

                );

            }

        }


        // Create professional code wrapper

        const wrapper = document.createElement("div");

        wrapper.className = "code-block-wrapper";


        const header = document.createElement("div");

        header.className = "code-block-header";


        const languageLabel = document.createElement("span");

        languageLabel.className = "code-language";

        languageLabel.textContent = language;


        // Copy code button

        const copyButton = document.createElement("button");

        copyButton.type = "button";

        copyButton.className = "code-copy-btn";

        copyButton.textContent = "Copy code";


        copyButton.addEventListener("click", async () => {

            try {

                await navigator.clipboard.writeText(originalCode);

                copyButton.textContent = "Copied!";

                showToast("Code copied to clipboard.");


                setTimeout(() => {

                    copyButton.textContent = "Copy code";

                }, 1800);


            } catch (error) {

                showToast(

                    "Unable to copy code.",

                    "error"

                );

            }

        });


        header.append(languageLabel, copyButton);


        // Assemble code block

        pre.parentNode.insertBefore(wrapper, pre);

        wrapper.append(header, pre);

    });

}

function displayAssistantResponse(answer, sources) {

    const result = createMessage("assistant", "");


    // Render formatted AI response

    renderMarkdown(

        result.messageText,

        answer

    );


    // Display retrieved sources

    const sourceContainer = createSources(sources);

    if (sourceContainer) {

        result.content.appendChild(sourceContainer);

    }


    // Display message actions

    const actions = createMessageActions(answer);

    result.content.appendChild(actions);


    scrollToBottom();

}
/* =========================================
   CHAT — SQLITE MESSAGE PERSISTENCE
========================================= */

async function sendQuestion(question, retry = null) {

    question = question.trim();


    if (
        !question ||
        state.isGenerating ||
        state.isConversationBusy ||
        !state.conversationReady
    ) {

        return;

    }


    if (question.length > 4000) {

        showToast(
            "Question is too long.",
            "warning"
        );

        return;

    }


    state.isGenerating = true;

    updateChatControls();


    let thinkingIndicator = null;

    let conversationId = null;

    let chatRequestStarted = false;
    let preview = null;
    let cancellation = null;


    try {

        // Verify backend connection

        if (!state.serverOnline) {

            const connected =
                await checkServerHealth();

            if (!connected) {

                throw new Error(
                    "RAG server is unavailable."
                );

            }

        }


        // Get or create SQLite conversation

        const conversation =
            await ensureActiveConversation();


        conversationId = conversation.id;
        if (retry && retry.conversationId !== conversationId) return;


        // Refresh sidebar

        renderConversationHistory();


        // Display user question immediately

        if (!retry) createMessage("user", question);


        // Reset input

        elements.questionInput.value = "";

        resizeInput();

        updateChatControls();


        // Display thinking animation

        thinkingIndicator =
            showThinkingIndicator();


        activeAnswerController = new AbortController();
        const requestId = globalThis.crypto?.randomUUID?.();
        activeAnswerController.signal.addEventListener("abort", () => {
            if (requestId) {
                cancellation = ConversationAPI.cancelMessage(conversationId, requestId).catch(() => null);
            }
            updateChatControls();
        }, { once: true });
        updateChatControls();
        chatRequestStarted = true;
        const started = performance.now();
        const data = await ConversationAPI.streamMessage(conversationId, question, {
            signal: activeAnswerController.signal,
            requestId,
            retryMessageId: retry?.messageId,
            onEvent(event, payload) {
                if (event === "status") {
                    const status = thinkingIndicator?.querySelector(".thinking-text");
                    if (status) status.textContent = payload.message;
                }
                if (event === "delta") {
                    if (!preview) {
                        thinkingIndicator?.remove();
                        thinkingIndicator = null;
                        preview = createMessage("assistant");
                        requestAnimationFrame(() => {
                            console.debug("First streamed text (ms)", Math.round(performance.now() - started));
                        });
                    }
                    preview.messageText.append(document.createTextNode(payload.text));
                    scrollToBottom();
                }
            }
        });
        activeAnswerController = null;
        updateChatControls();
        preview?.message.remove();
        console.debug("Completed answer stream (ms)", Math.round(performance.now() - started));

        // Display formatted AI response

        displayAssistantResponse(

            data.answer,

            data.sources || []

        );


        // Reload saved messages from SQLite

        try {

            await ConversationStore.refreshActiveConversation();

            await ConversationStore.load();

            renderConversationHistory();

        } catch (syncError) {

            console.error(
                "Conversation refresh failed:",
                syncError
            );

            showToast(
                "Answer saved, but sidebar refresh failed.",
                "warning"
            );

        }


    } catch (error) {

        thinkingIndicator?.remove();


        preview?.message.remove();

        const cancellationResult = await cancellation;

        // Reload database history because the
        // user question may already be saved

        if (conversationId && chatRequestStarted) {

            try {

                const conversation =
                    await ConversationStore
                        .refreshActiveConversation();

                restoreConversation(conversation);

                await ConversationStore.load();

                renderConversationHistory();

            } catch (refreshError) {

                console.error(
                    "Conversation recovery failed:",
                    refreshError
                );

            }

        } else {

            elements.questionInput.value = question;

            resizeInput();

        }


        if (activeAnswerController?.signal.aborted) {
            const generationStatus = cancellationResult?.generation_status;
            if (generationStatus === "completed") {
                showToast("The answer was saved before Stop took effect.", "info");
            } else if (generationStatus === "cancelled") {
                showToast("Generation stopped.", "info");
            } else {
                showToast("Stopped receiving the answer. Server cancellation could not be confirmed.", "warning");
            }
        } else {
            showToast(error.message || "Unable to generate an answer.", "error");
            console.error("Chat request failed:", error);
        }

    } finally {

        thinkingIndicator?.remove();


        activeAnswerController = null;
        state.isGenerating = false;


        updateChatControls();


        elements.questionInput.focus();


        scrollToBottom();

    }

}


/* =========================================
   CHAT — NEW CONVERSATION
========================================= */

async function startNewConversation() {

    if (
        state.isGenerating ||
        state.isConversationBusy ||
        !state.conversationReady
    ) {

        return;

    }


    state.isConversationBusy = true;

    updateChatControls();


    try {

        const active =
            ConversationStore.getActiveConversation();


        // Avoid multiple empty conversations

        if (
            !active ||
            active.messages.length > 0
        ) {

            await ConversationStore.createConversation();

        }


        elements.messagesContainer.replaceChildren();


        elements.welcomeScreen.hidden = false;


        elements.questionInput.value = "";


        resizeInput();


        renderConversationHistory();


        elements.chatContainer.scrollTop = 0;


        if (mobileViewport.matches) {

            elements.appShell.classList.remove(
                "sidebar-open"
            );

            syncSidebarAccessibility();

        }


        showToast("New conversation started.");


    } catch (error) {

        console.error(
            "Conversation creation failed:",
            error
        );

        showToast(
            error.message,
            "error"
        );

    } finally {

        state.isConversationBusy = false;

        updateChatControls();

        elements.questionInput.focus();

    }

}


   
/* =========================================
   CONVERSATION — STORAGE HELPERS
========================================= */
async function ensureActiveConversation() {

    let conversation =
        ConversationStore.getActiveConversation();


    if (!conversation) {

        conversation =
            await ConversationStore.createConversation();

    }


    return conversation;

}

/* =========================================
   CONVERSATION — DATE FORMAT
========================================= */

function formatConversationDate(timestamp) {

    const date = new Date(timestamp);

    const today = new Date();

    if (date.toDateString() === today.toDateString()) {

        return "Today";

    }

    const yesterday = new Date();

    yesterday.setDate(today.getDate() - 1);

    if (
        date.toDateString() ===
        yesterday.toDateString()
    ) {

        return "Yesterday";

    }

    return date.toLocaleDateString([], {

        month: "short",

        day: "numeric"

    });

}


/* =========================================
   CONVERSATION — CREATE SIDEBAR CARD
========================================= */

function createConversationCard(conversation) {

    const active =
    ConversationStore.getActiveConversation();

    const card = document.createElement("div");

    card.className = "conversation-card";


    if (active?.id === conversation.id) {

        card.classList.add("active");

    }


    // Open conversation button

    const openButton =
        document.createElement("button");

    openButton.type = "button";

    openButton.className =
        "conversation-open-btn";

    openButton.disabled = state.isGenerating;

    openButton.title = conversation.title;


    if (active?.id === conversation.id) {

        openButton.setAttribute(
            "aria-current",
            "true"
        );

    }


    const icon = document.createElement("span");

    icon.className = "conversation-icon";

    icon.textContent = "◫";


    const info = document.createElement("div");

    info.className = "conversation-info";


    const title = document.createElement("div");

    title.className = "conversation-name";

    title.textContent = conversation.title;


    const date = document.createElement("div");

    date.className = "conversation-date";

    date.textContent = formatConversationDate(

        conversation.updatedAt

    );


    info.append(title, date);

    openButton.append(icon, info);


    openButton.addEventListener("click", () => {

        switchConversation(conversation.id);

    });


    // Rename conversation

    const renameButton =
        document.createElement("button");

    renameButton.type = "button";

    renameButton.className =
        "conversation-rename-btn";

    renameButton.textContent = "✎";

    renameButton.title = "Rename conversation";

    renameButton.disabled = state.isGenerating;

    renameButton.setAttribute(

        "aria-label",

        `Rename ${conversation.title}`

    );


    renameButton.addEventListener("click", () => {

        renameSavedConversation(conversation.id);

    });


    // Delete conversation

    const deleteButton =
        document.createElement("button");

    deleteButton.type = "button";

    deleteButton.className =
        "conversation-delete-btn";

    deleteButton.title = "Delete conversation";

    deleteButton.textContent = "×";

    deleteButton.disabled = state.isGenerating;

    deleteButton.setAttribute(

        "aria-label",

        `Delete ${conversation.title}`

    );


    deleteButton.addEventListener("click", () => {

        deleteSavedConversation(conversation.id);

    });


    card.append(

        openButton,

        renameButton,

        deleteButton

    );

    return card;

}


/* =========================================
   CONVERSATION — RENDER HISTORY
========================================= */

function renderConversationHistory() {

    const conversations = ConversationStore.getAllConversations();
    const search = elements.conversationSearch.value.trim().toLowerCase();
    const visible = conversations.filter(conversation =>
        (conversation.title || "").toLowerCase().includes(search)
    );


    elements.conversationList.replaceChildren();


    elements.conversationCount.textContent =
        conversations.length;


    if (visible.length === 0) {

        const empty = document.createElement("div");

        empty.className = "empty-conversations";

        empty.textContent = search ? "No matching conversations" : "No conversations yet";

        elements.conversationList.appendChild(empty);

        return;

    }


    visible.forEach(conversation => {

        const card =
            createConversationCard(conversation);

        elements.conversationList.appendChild(card);

    });

}


/* =========================================
   CONVERSATION — RESTORE MESSAGES
========================================= */

function restoreConversation(conversation) {

    elements.messagesContainer.replaceChildren();


    if (

        !conversation ||

        conversation.messages.length === 0

    ) {

        elements.welcomeScreen.hidden = false;

        elements.chatContainer.scrollTop = 0;

        return;

    }


    elements.welcomeScreen.hidden = true;


    conversation.messages.forEach(message => {

        if (!message || typeof message.text !== "string") {

            return;

        }


        if (message.role === "user") {

            createMessage(

                "user",

                message.text,

                message.timestamp

            );

        } else if (message.role === "assistant") {

            const result = createMessage(

                "assistant",

                "",

                message.timestamp

            );


            renderMarkdown(

                result.messageText,

                message.text

            );


            const sources = createSources(

                message.sources || []

            );


            if (sources) {

                result.content.appendChild(sources);

            }


            result.content.appendChild(

                createMessageActions(message.text)

            );

        }

    });


    scrollToBottom();

}


/* =========================================
   CONVERSATION — SWITCH
========================================= */
async function switchConversation(id) {

    if (
        state.isGenerating ||
        state.isConversationBusy ||
        !state.conversationReady
    ) {

        return;

    }


    state.isConversationBusy = true;

    updateChatControls();


    try {

        const conversation =
            await ConversationStore.setActiveConversation(id);


        restoreConversation(conversation);

        renderConversationHistory();


        elements.questionInput.value = "";

        resizeInput();


        // Close sidebar on mobile

        if (mobileViewport.matches) {

            elements.appShell.classList.remove(
                "sidebar-open"
            );

            syncSidebarAccessibility();

        }

    } catch (error) {

        console.error(
            "Conversation switching failed:",
            error
        );

        showToast(
            error.message,
            "error"
        );

    } finally {

        state.isConversationBusy = false;

        updateChatControls();

        elements.questionInput.focus();

    }

}

/* =========================================
   CONVERSATION — RENAME
========================================= */
function promptConversationChange(conversation, rename) {
    const dialog = document.getElementById("conversationDialog");
    const input = document.getElementById("conversationRenameInput");
    const submit = document.getElementById("conversationDialogSubmit");
    document.getElementById("conversationDialogTitle").textContent =
        rename ? "Rename conversation" : "Delete conversation?";
    document.getElementById("conversationDialogDescription").textContent =
        rename ? "" : `Delete “${conversation.title}” and its messages?`;
    document.getElementById("conversationRenameField").hidden = !rename;
    input.disabled = !rename;
    input.required = rename;
    input.value = rename ? conversation.title : "";
    submit.textContent = rename ? "Rename" : "Delete conversation";
    dialog.returnValue = "cancel";

    return new Promise(resolve => {
        dialog.addEventListener("close", () => {
            resolve(dialog.returnValue === "confirm" ? (rename ? input.value : true) : null);
        }, { once: true });
        dialog.showModal();
        if (rename) input.select();
    });
}

async function renameSavedConversation(id) {

    if (
        state.isGenerating ||
        state.isConversationBusy ||
        !state.conversationReady
    ) {

        return;

    }


    const conversation =
        ConversationStore.getAllConversations()
            .find(item => item.id === id);


    if (!conversation) {

        return;

    }


    const title = await promptConversationChange(conversation, true);


    if (title === null) {

        return;

    }


    if (!title.trim()) {

        showToast(
            "Conversation title cannot be empty.",
            "warning"
        );

        return;

    }


    state.isConversationBusy = true;

    updateChatControls();


    try {

        await ConversationStore.renameConversation(

            id,

            title.trim()

        );


        renderConversationHistory();


        showToast("Conversation renamed.");


    } catch (error) {

        console.error(
            "Conversation rename failed:",
            error
        );

        showToast(
            error.message,
            "error"
        );

    } finally {

        state.isConversationBusy = false;

        updateChatControls();

    }

}

/* =========================================
   CONVERSATION — DELETE
========================================= */
async function deleteSavedConversation(id) {

    if (
        state.isGenerating ||
        state.isConversationBusy ||
        !state.conversationReady
    ) {

        return;

    }


    const conversation =
        ConversationStore.getAllConversations()
            .find(item => item.id === id);


    if (!conversation) {

        return;

    }


    const confirmed = await promptConversationChange(conversation, false);


    if (!confirmed) {

        return;

    }


    const wasActive =

        ConversationStore.getActiveConversation()?.id === id;


    state.isConversationBusy = true;

    updateChatControls();


    try {

        await ConversationStore.deleteConversation(id);


        if (wasActive) {

            restoreConversation(

                ConversationStore.getActiveConversation()

            );

        }


        renderConversationHistory();


        showToast("Conversation deleted.");


    } catch (error) {

        console.error(
            "Conversation deletion failed:",
            error
        );

        showToast(
            error.message,
            "error"
        );

    } finally {

        state.isConversationBusy = false;

        updateChatControls();

    }

}

/* =========================================
   CONVERSATION — INITIALIZATION
========================================= */

async function initializeConversationHistory() {

    state.isConversationBusy = true;

    state.conversationReady = false;

    updateChatControls();


    try {

        // Load conversation list from SQLite

        await ConversationStore.load();


        // Restore the previously selected conversation

        const active =
            await ConversationStore
                .restoreActiveConversation();


        // Render conversation history

        renderConversationHistory();


        // Restore saved messages

        restoreConversation(active);


        state.conversationReady = true;


        console.log(

            "SQLite conversation history initialized:",

            ConversationStore.getAllConversations()

        );


    } catch (error) {

        console.error(

            "SQLite conversation initialization failed:",

            error

        );


        showToast(

            "Unable to load conversation history.",

            "error"

        );


    } finally {

        state.isConversationBusy = false;

        updateChatControls();

    }

}

/* =========================================
   CHAT — EVENT LISTENERS
========================================= */

function initializeChatEvents() {
    retryAnswerButton.addEventListener("click", () => {
        const retry = getRetryableAnswer();
        if (retry) sendQuestion(retry.question, retry);
    });
    elements.conversationSearch.addEventListener("input", renderConversationHistory);

    // Form submission

    elements.chatForm.addEventListener(

        "submit",

        event => {

            event.preventDefault();

            sendQuestion(elements.questionInput.value);

        }

    );


    // Input resizing

    elements.questionInput.addEventListener(

        "input",

        () => {

            resizeInput();

            updateChatControls();

        }

    );


    // Keyboard shortcuts

    elements.questionInput.addEventListener(

        "keydown",

        event => {

            if (

                event.key === "Enter" &&

                !event.shiftKey &&

                !event.isComposing

            ) {

                event.preventDefault();

                elements.chatForm.requestSubmit();

            }

        }

    );


    // Suggested questions

    elements.suggestionCards.forEach(card => {

        card.addEventListener("click", () => {

            const prompt = card.dataset.prompt;

            if (prompt) {

                sendQuestion(prompt);

            }

        });

    });


    // New conversation

    elements.newChatBtn.addEventListener(

        "click",

        startNewConversation

    );


    updateChatControls();

}

/* =========================================
   DOCUMENT MANAGEMENT CONFIGURATION
========================================= */

const MAX_UPLOAD_SIZE = 10 * 1024 * 1024;


/* =========================================
   DOCUMENT CONTROL STATES
========================================= */

function updateDocumentControls() {

    const busy = state.isUploading || state.isDeleting;

    elements.uploadBtn.disabled = busy;

    elements.fileInput.disabled = busy;

    elements.confirmDeleteBtn.disabled = busy;

    elements.cancelDeleteBtn.disabled = busy;


    document.querySelectorAll(".delete-btn")
        .forEach(button => {

            button.disabled = busy;

        });

}


/* =========================================
   REFRESH KNOWLEDGE BASE
========================================= */

async function refreshKnowledgeBase() {

    await Promise.all([

        checkServerHealth(),

        loadDocuments()

    ]);

    updateDocumentControls();

}


/* =========================================
   PDF VALIDATION
========================================= */

function validatePDF(file) {

    if (!file) {

        return "Please select a PDF document.";

    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {

        return "Only PDF documents are supported.";

    }

    if (file.size === 0) {

        return "The selected PDF is empty.";

    }

    if (file.size >= MAX_UPLOAD_SIZE) {

        return "Please select a PDF smaller than 10 MB.";

    }

    return null;

}


/* =========================================
   UPLOAD VISUAL STATE
========================================= */

function setUploadState(isUploading) {

    state.isUploading = isUploading;


    elements.uploadBtn.classList.toggle(

        "uploading",

        isUploading

    );


    const title = elements.uploadBtn.querySelector("strong");

    const subtitle = elements.uploadBtn.querySelector("small");

    const icon = elements.uploadBtn.querySelector(".upload-icon");


    if (isUploading) {

        title.textContent = "Indexing document...";

        subtitle.textContent =

            "Extracting text and generating embeddings";

        icon.classList.add("upload-spinner");

        icon.textContent = "";

    } else {

        title.textContent = "Upload document";

        subtitle.textContent = "PDF files only · Up to 10 MB";

        icon.classList.remove("upload-spinner");

        icon.textContent = "↑";

    }


    elements.uploadBtn.setAttribute(

        "aria-busy",

        String(isUploading)

    );


    updateDocumentControls();

}


/* =========================================
   UPLOAD PDF
========================================= */

async function uploadDocument(file) {

    if (state.isUploading || state.isDeleting) {

        return;

    }


    const validationError = validatePDF(file);


    if (validationError) {

        showToast(validationError, "error");

        return;

    }


    setUploadState(true);


    const formData = new FormData();

    formData.append("file", file);


    try {

        const data = await apiRequest(API.upload, {

            method: "POST",

            body: formData

        });


        showToast(

            `${data.filename} indexed successfully. ` +

            `${data.new_chunks} new chunks added.`,

            "success"

        );


        await refreshKnowledgeBase();


        console.log("Upload completed:", data);


    } catch (error) {

        showToast(error.message, "error");

        console.error("PDF upload failed:", error);


    } finally {

        setUploadState(false);

        elements.fileInput.value = "";

    }

}


/* =========================================
   OPEN DELETE CONFIRMATION
========================================= */

function openDeleteDialog(filename) {

    if (state.isUploading || state.isDeleting) {

        return;

    }


    state.pendingDelete = filename;


    elements.deleteDocumentName.textContent = filename;


    elements.deleteDialog.showModal();


    elements.cancelDeleteBtn.focus();

}


/* =========================================
   CLOSE DELETE CONFIRMATION
========================================= */

function closeDeleteDialog() {

    if (state.isDeleting) {

        return;

    }


    state.pendingDelete = null;

    elements.deleteDialog.close();

}


/* =========================================
   DELETE DOCUMENT
========================================= */

async function deleteDocument() {

    if (

        !state.pendingDelete ||

        state.isDeleting ||

        state.isUploading

    ) {

        return;

    }


    const filename = state.pendingDelete;


    state.isDeleting = true;

    updateDocumentControls();


    elements.confirmDeleteBtn.textContent = "Deleting...";


    try {

        const endpoint =

            `${API.documents}/${encodeURIComponent(filename)}`;


        const data = await apiRequest(endpoint, {

            method: "DELETE"

        });


        elements.deleteDialog.close();

        state.pendingDelete = null;


        if (data.warning) {

            showToast(data.warning, "warning");

        } else {

            showToast(

                `${filename} removed successfully. ` +

                `${data.removed_vectors} vectors removed.`,

                "success"

            );

        }


        await refreshKnowledgeBase();


        console.log("Document deleted:", data);


    } catch (error) {

        showToast(error.message, "error");

        console.error("Document deletion failed:", error);


    } finally {

        state.isDeleting = false;


        elements.confirmDeleteBtn.textContent =

            "Delete document";


        updateDocumentControls();

    }

}


/* =========================================
   DOCUMENT EVENT LISTENERS
========================================= */

function initializeDocumentEvents() {

    // Open the system file picker

    elements.uploadBtn.addEventListener("click", () => {

        if (!state.isUploading && !state.isDeleting) {

            elements.fileInput.click();

        }

    });


    // Handle selected PDF

    elements.fileInput.addEventListener("change", () => {

        const file = elements.fileInput.files[0];

        if (file) {

            uploadDocument(file);

        }

        elements.fileInput.value = "";

    });


    // Drag-and-drop visual feedback

    ["dragenter", "dragover"].forEach(eventName => {

        elements.uploadBtn.addEventListener(

            eventName,

            event => {

                event.preventDefault();

                if (!state.isUploading && !state.isDeleting) {

                    elements.uploadBtn.classList.add(

                        "drag-over"

                    );

                }

            }

        );

    });


    // Remove drag styling

    elements.uploadBtn.addEventListener(

        "dragleave",

        event => {

            if (!elements.uploadBtn.contains(event.relatedTarget)) {

                elements.uploadBtn.classList.remove("drag-over");

            }

        }

    );


    // Handle dropped files

    elements.uploadBtn.addEventListener("drop", event => {

        event.preventDefault();

        elements.uploadBtn.classList.remove("drag-over");


        if (state.isUploading || state.isDeleting) {

            return;

        }


        const files = event.dataTransfer.files;


        if (files.length > 1) {

            showToast(

                "Please upload one PDF at a time.",

                "warning"

            );

            return;

        }


        if (files.length === 1) {

            uploadDocument(files[0]);

        }

    });


    // Prevent accidental browser navigation on file drop

    ["dragover", "drop"].forEach(eventName => {

        window.addEventListener(eventName, event => {

            if (

                event.dataTransfer &&

                Array.from(event.dataTransfer.types)

                    .includes("Files")

            ) {

                event.preventDefault();

            }

        });

    });


    // Cancel deletion

    elements.cancelDeleteBtn.addEventListener(

        "click",

        closeDeleteDialog

    );


    // Confirm deletion

    elements.confirmDeleteBtn.addEventListener(

        "click",

        deleteDocument

    );


    // Escape key handling

    elements.deleteDialog.addEventListener(

        "cancel",

        event => {

            event.preventDefault();

            closeDeleteDialog();

        }

    );


    // Clear pending selection when dialog closes

    elements.deleteDialog.addEventListener(

        "close",

        () => {

            state.pendingDelete = null;

        }

    );


    updateDocumentControls();

}
/* =========================================
   EVENT LISTENERS
========================================= */

function initializeEvents() {

    elements.sidebarToggle.addEventListener(
        "click",
        toggleSidebar
    );

    mobileViewport.addEventListener(
        "change",
        syncSidebarAccessibility
    );

    // Prevent page refresh until chat is implemented

    initializeChatEvents();
     initializeDocumentEvents();
    // Close mobile sidebar when clicking outside

    document.addEventListener("click", (event) => {

        if (

            mobileViewport.matches &&

            elements.appShell.classList.contains("sidebar-open") &&

            !elements.sidebar.contains(event.target) &&

            !elements.sidebarToggle.contains(event.target)

        ) {

            elements.appShell.classList.remove("sidebar-open");

            syncSidebarAccessibility();

        }

    });

    // Close mobile sidebar using Escape

    document.addEventListener("keydown", (event) => {

        if (

            event.key === "Escape" &&

            mobileViewport.matches &&

            elements.appShell.classList.contains("sidebar-open")

        ) {

            elements.appShell.classList.remove("sidebar-open");

            syncSidebarAccessibility();

            elements.sidebarToggle.focus();

        }

    });

}


/* =========================================
   APPLICATION INITIALIZATION
========================================= */

async function initializeApp() {

    console.log("RAG Studio initializing...");


    initializeEvents();


    syncSidebarAccessibility();


    const connected =
        await checkServerHealth();


    if (connected) {

        await loadDocuments();


        await initializeConversationHistory();


        if (state.conversationReady) {

            showToast(

                "Knowledge base connected successfully.",

                "success"

            );

        }

    } else {

        elements.documentList.textContent =

            "Unable to connect to the server.";


        showToast(

            "Unable to connect to RAG server.",

            "error"

        );

    }


    updateChatControls();


    console.log(
        "RAG Studio initialization completed."
    );

}


/* =========================================
   START APPLICATION
========================================= */

initializeApp();
