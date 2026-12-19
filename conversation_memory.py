"""
RAG Studio - Conversation Memory

Responsible for validating, limiting and formatting
conversation history for conversational RAG.
"""


# =========================================
# MEMORY CONFIGURATION
# =========================================

MAX_HISTORY_MESSAGES = 10

MAX_MESSAGE_LENGTH = 2000

MAX_HISTORY_CHARACTERS = 8000

ALLOWED_ROLES = {"user", "assistant"}


# =========================================
# VALIDATE CONVERSATION HISTORY
# =========================================

def validate_history(history):

    if not isinstance(history, list):

        return []

    validated_history = []

    for message in history[-MAX_HISTORY_MESSAGES:]:

        if not isinstance(message, dict):

            continue

        role = message.get("role")

        text = message.get("text")

        if not isinstance(role, str):

            continue

        if role not in ALLOWED_ROLES:

            continue

        if not isinstance(text, str):

            continue

        text = text.strip()

        if not text:

            continue

        text = text[:MAX_MESSAGE_LENGTH]

        validated_history.append({

            "role": role,

            "text": text

        })

    return validated_history


# =========================================
# LIMIT CONVERSATION HISTORY
# =========================================

def limit_history(
    history,
    max_messages=MAX_HISTORY_MESSAGES,
    max_characters=MAX_HISTORY_CHARACTERS
):

    if max_messages <= 0 or max_characters <= 0:

        return []

    history = validate_history(history)

    recent_messages = history[-max_messages:]

    selected_messages = []

    total_characters = 0

    for message in reversed(recent_messages):

        message_length = len(message["text"])

        if total_characters + message_length > max_characters:

            break

        selected_messages.append(message)

        total_characters += message_length

    selected_messages.reverse()

    return selected_messages


# =========================================
# FORMAT CONVERSATION HISTORY
# =========================================

def format_history(history):

    history = limit_history(history)

    if not history:

        return ""

    formatted_messages = []

    for message in history:

        if message["role"] == "user":

            speaker = "User"

        else:

            speaker = "Assistant"

        formatted_messages.append(

            f"{speaker}: {message['text']}"

        )

    return "\n\n".join(formatted_messages)


# =========================================
# PREPARE CONVERSATION MEMORY
# =========================================

def prepare_memory(history):

    limited_history = limit_history(history)

    formatted_history = format_history(limited_history)

    total_characters = sum(

        len(message["text"])

        for message in limited_history

    )

    return {

        "messages": limited_history,

        "formatted_history": formatted_history,

        "message_count": len(limited_history),

        "total_characters": total_characters

    }


# =========================================
# INDEPENDENT MODULE TEST
# =========================================

if __name__ == "__main__":

    print("=" * 50)

    print("RAG STUDIO - CONVERSATION MEMORY TEST")

    print("=" * 50)

    sample_history = [

        {
            "role": "user",
            "text": "What is the HUMA01 robot?"
        },

        {
            "role": "assistant",
            "text": "HUMA01 is a humanoid robot."
        },

        {
            "role": "user",
            "text": "What technologies does it use?"
        },

        {
            "role": "assistant",
            "text": "It uses sensors, controllers and actuators."
        }

    ]

    memory = prepare_memory(sample_history)

    print("\nConversation history:\n")

    print(memory["formatted_history"])

    print("\n" + "=" * 50)

    print("Total messages:", memory["message_count"])

    print("Total characters:", memory["total_characters"])

    print("=" * 50)