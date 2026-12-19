/* =========================================
   RAG STUDIO
   CONVERSATION STORAGE MANAGER
========================================= */

"use strict";

const ConversationManager = (() => {

    const STORAGE_KEY = "rag_studio_conversations_v1";

    const ACTIVE_KEY = "rag_studio_active_conversation_v1";

    let conversations = [];

    let activeConversationId = null;


    /* =====================================
       LOAD SAVED CONVERSATIONS
    ===================================== */

    function load() {

        try {

            const saved = localStorage.getItem(STORAGE_KEY);

            const parsed = saved ? JSON.parse(saved) : [];

            conversations = Array.isArray(parsed)
                ? parsed.filter(item =>
                    item &&
                    typeof item.id === "string" &&
                    typeof item.title === "string" &&
                    Array.isArray(item.messages)
                )
                : [];

            activeConversationId =
                localStorage.getItem(ACTIVE_KEY);

            const activeExists = conversations.some(
                conversation =>
                    conversation.id === activeConversationId
            );

            if (!activeExists) {

                activeConversationId =
                    conversations[0]?.id || null;

            }

        } catch (error) {

            console.error(
                "Unable to load conversations:",
                error
            );

            conversations = [];

            activeConversationId = null;

        }

        return conversations;

    }


    /* =====================================
       SAVE CONVERSATIONS
    ===================================== */

    function save() {

        try {

            localStorage.setItem(
                STORAGE_KEY,
                JSON.stringify(conversations)
            );

            if (activeConversationId) {

                localStorage.setItem(
                    ACTIVE_KEY,
                    activeConversationId
                );

            } else {

                localStorage.removeItem(ACTIVE_KEY);

            }

            return true;

        } catch (error) {

            console.error(
                "Conversation storage failed:",
                error
            );

            return false;

        }

    }


    /* =====================================
       GENERATE CONVERSATION TITLE
    ===================================== */

    function generateTitle(question) {

        const title = question
            .replace(/\s+/g, " ")
            .trim();

        return title.length > 45

            ? `${title.substring(0, 45)}...`

            : title || "New conversation";

    }


    /* =====================================
       CREATE NEW CONVERSATION
    ===================================== */

    function createConversation() {

        const now = new Date().toISOString();

        const conversation = {

            id: crypto.randomUUID(),

            title: "New conversation",

            createdAt: now,

            updatedAt: now,

            messages: []

        };

        conversations.unshift(conversation);

        activeConversationId = conversation.id;

        save();

        return conversation;

    }


    /* =====================================
       GET ACTIVE CONVERSATION
    ===================================== */

    function getActiveConversation() {

        return conversations.find(
            conversation =>
                conversation.id === activeConversationId
        ) || null;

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
       SWITCH CONVERSATION
    ===================================== */

    function setActiveConversation(id) {

        const conversation = conversations.find(
            item => item.id === id
        );

        if (!conversation) {

            return null;

        }

        activeConversationId = id;

        save();

        return conversation;

    }


    /* =====================================
       ADD MESSAGE
    ===================================== */

    function addMessage(
        role,
        text,
        sources = [],
        conversationId = activeConversationId
    ) {

        let conversation = conversations.find(
            item => item.id === conversationId
        );

        if (!conversation) {

            conversation = createConversation();

        }

        const message = {

            id: crypto.randomUUID(),

            role: role,

            text: text,

            sources: Array.isArray(sources)
                ? sources
                : [],

            timestamp: new Date().toISOString()

        };

        conversation.messages.push(message);

        conversation.updatedAt =
            new Date().toISOString();

        if (

            role === "user" &&

            conversation.title === "New conversation"

        ) {

            conversation.title = generateTitle(text);

        }

        save();

        return message;

    }


    /* =====================================
       RENAME CONVERSATION
    ===================================== */

    function renameConversation(id, title) {

        const conversation = conversations.find(
            item => item.id === id
        );

        const cleanedTitle = title.trim();

        if (!conversation || !cleanedTitle) {

            return false;

        }

        conversation.title =
            cleanedTitle.substring(0, 80);

        save();

        return true;

    }


    /* =====================================
       DELETE CONVERSATION
    ===================================== */

    function deleteConversation(id) {

        const exists = conversations.some(
            item => item.id === id
        );

        if (!exists) {

            return false;

        }

        conversations = conversations.filter(
            item => item.id !== id
        );

        if (activeConversationId === id) {

            activeConversationId =
                getAllConversations()[0]?.id || null;

        }

        save();

        return true;

    }


    /* =====================================
       PUBLIC INTERFACE
    ===================================== */

    return Object.freeze({

        load,

        save,

        createConversation,

        getActiveConversation,

        getAllConversations,

        setActiveConversation,

        addMessage,

        renameConversation,

        deleteConversation

    });

})();