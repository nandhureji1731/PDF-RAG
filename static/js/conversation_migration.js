/* =========================================
   RAG STUDIO
   LEGACY CONVERSATION MIGRATION
========================================= */

"use strict";

const ConversationMigration = (() => {

    /* =====================================
       GET LEGACY CONVERSATIONS
    ===================================== */

    function getLegacyConversations() {

        ConversationManager.load();

        return ConversationManager.getAllConversations();

    }


    /* =====================================
       MIGRATION PREVIEW
    ===================================== */

    function preview() {

        const conversations =
            getLegacyConversations();

        let totalMessages = 0;

        let totalSources = 0;

        conversations.forEach(conversation => {

            totalMessages += conversation.messages.length;

            conversation.messages.forEach(message => {

                if (Array.isArray(message.sources)) {

                    totalSources += message.sources.length;

                }

            });

        });

        return {

            total_conversations: conversations.length,

            total_messages: totalMessages,

            total_sources: totalSources

        };

    }


    /* =====================================
       MIGRATE CONVERSATIONS
    ===================================== */

    async function migrate() {

        const conversations =
            getLegacyConversations();

        if (conversations.length === 0) {

            console.log(
                "No legacy conversations found."
            );

            return null;

        }

        console.log(
            "Migration preview:",
            preview()
        );

        const result =
            await ConversationAPI.migrateConversations(
                conversations
            );

        console.log(
            "Migration result:",
            result.migration
        );

        if (result.migration.failed_conversations > 0) {

            console.warn(
                "Some conversations could not be migrated.",
                result.migration.errors
            );

        }

        // Refresh the in-memory conversation list.
        // The original browser history is retained.

        await ConversationStore.load();

        return result.migration;

    }


    /* =====================================
       PUBLIC INTERFACE
    ===================================== */

    return Object.freeze({

        getLegacyConversations,

        preview,

        migrate

    });

})();