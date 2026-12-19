/* =========================================
   RAG STUDIO
   SQLITE CONVERSATION STATE MANAGER
========================================= */

"use strict";

const ConversationStore = (() => {

    const ACTIVE_KEY = "rag_studio_sqlite_active_id";

    let conversations = [];

    let activeConversation = null;


    /* =====================================
       ACTIVE CONVERSATION PREFERENCE
    ===================================== */

    function saveActiveId(id) {

        try {

            if (id) {

                localStorage.setItem(ACTIVE_KEY, id);

            } else {

                localStorage.removeItem(ACTIVE_KEY);

            }

        } catch (error) {

            console.warn(
                "Unable to save active conversation:",
                error
            );

        }

    }


    function getSavedActiveId() {

        try {

            return localStorage.getItem(ACTIVE_KEY);

        } catch {

            return null;

        }

    }


    /* =====================================
       LOAD CONVERSATION LIST
    ===================================== */

    async function load() {

        const result =
            await ConversationAPI.getAllConversations();

        if (!Array.isArray(result)) {

            throw new Error(
                "Invalid conversation list."
            );

        }

        conversations = result;

        return getAllConversations();

    }


    /* =====================================
       GET ALL CONVERSATIONS
    ===================================== */

    function getAllConversations() {

        return [...conversations].sort(

            (a, b) =>

                new Date(b.updatedAt) -
                new Date(a.updatedAt)

        );

    }


    /* =====================================
       GET ACTIVE CONVERSATION
    ===================================== */

    function getActiveConversation() {

        return activeConversation;

    }


    /* =====================================
       SELECT CONVERSATION
    ===================================== */

    async function setActiveConversation(id) {

        const conversation =
            await ConversationAPI.getConversation(id);

        activeConversation = conversation;

        saveActiveId(conversation.id);

        return conversation;

    }


    /* =====================================
       RESTORE LAST ACTIVE CONVERSATION
    ===================================== */

    async function restoreActiveConversation() {

        const savedId = getSavedActiveId();

        const savedExists = conversations.some(

            conversation => conversation.id === savedId

        );

        if (savedExists) {

            return await setActiveConversation(savedId);

        }

        const latest = getAllConversations()[0];

        if (latest) {

            return await setActiveConversation(latest.id);

        }

        clearActiveConversation();

        return null;

    }


    /* =====================================
       CLEAR ACTIVE CONVERSATION
    ===================================== */

    function clearActiveConversation() {

        activeConversation = null;

        saveActiveId(null);

    }


    /* =====================================
       CREATE CONVERSATION
    ===================================== */

    async function createConversation(
        title = "New conversation"
    ) {

        const conversation =
            await ConversationAPI.createConversation(
                title
            );

        activeConversation = conversation;

        saveActiveId(conversation.id);

        await load();

        return conversation;

    }


    /* =====================================
       REFRESH ACTIVE CONVERSATION
    ===================================== */

    async function refreshActiveConversation() {

        if (!activeConversation) {

            return null;

        }

        return await setActiveConversation(
            activeConversation.id
        );

    }


    /* =====================================
       RENAME CONVERSATION
    ===================================== */

    async function renameConversation(id, title) {

        const updated =
            await ConversationAPI.renameConversation(
                id,
                title
            );

        if (activeConversation?.id === id) {

            activeConversation = updated;

        }

        await load();

        return updated;

    }


    /* =====================================
       DELETE CONVERSATION
    ===================================== */

    async function deleteConversation(id) {

        const wasActive =
            activeConversation?.id === id;

        await ConversationAPI.deleteConversation(id);

        if (wasActive) {

            clearActiveConversation();

        }

        await load();

        if (wasActive) {

            await restoreActiveConversation();

        }

        return true;

    }


    /* =====================================
       SEND MESSAGE
    ===================================== */

    async function sendMessage(id, question) {

        const response =
            await ConversationAPI.sendMessage(
                id,
                question
            );

        return response;

    }


    /* =====================================
       PUBLIC INTERFACE
    ===================================== */

    return Object.freeze({

        load,

        getAllConversations,

        getActiveConversation,

        setActiveConversation,

        restoreActiveConversation,

        clearActiveConversation,

        createConversation,

        refreshActiveConversation,

        renameConversation,

        deleteConversation,

        sendMessage

    });

})();