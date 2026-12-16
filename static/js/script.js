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

    questionInput: document.getElementById("questionInput")

};


/* =========================================
   APPLICATION STATE
========================================= */

const state = {

    serverOnline: false,

    documents: [],

    totalVectors: 0,

    isGenerating: false,

    isUploading: false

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


    // Filename

    const name = document.createElement("div");

    name.className = "document-name";

    name.textContent = doc.filename;

    name.title = doc.filename;


    // Document metadata

    const meta = document.createElement("div");

    meta.className = "document-meta";

    meta.textContent =
        `${doc.total_chunks} chunks · ${doc.total_pages} pages`;


    // Assemble document card

    info.append(name, meta);

    card.append(icon, info);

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

    elements.chatForm.addEventListener(
        "submit",
        (event) => {

            event.preventDefault();

            showToast(
                "Chat integration is coming in the next step.",
                "warning"
            );

        }
    );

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

    const connected = await checkServerHealth();

    if (connected) {

        await loadDocuments();

        showToast(
            "Knowledge base connected successfully.",
            "success"
        );

    } else {

        elements.documentList.textContent =
            "Unable to connect to the server.";

        showToast(
            "Unable to connect to RAG server.",
            "error"
        );

    }

    console.log("RAG Studio initialization completed.");

}


/* =========================================
   START APPLICATION
========================================= */

initializeApp();