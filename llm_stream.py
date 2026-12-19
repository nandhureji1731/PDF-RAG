"""
RAG Studio - Gemini Response Streaming

Generates incremental AI response fragments
using the Gemini streaming API.
"""

from google.genai import types

from llm import client, MODEL_NAME


# =========================================
# STREAMING CONFIGURATION
# =========================================

TEMPERATURE = 0.2

MAX_OUTPUT_TOKENS = 2048


# =========================================
# GENERATE STREAMING RESPONSE
# =========================================

def stream_answer(system_prompt, user_prompt):

    if not isinstance(system_prompt, str):

        raise ValueError(
            "System prompt must be a string."
        )

    if not isinstance(user_prompt, str):

        raise ValueError(
            "User prompt must be a string."
        )

    if not user_prompt.strip():

        raise ValueError(
            "User prompt cannot be empty."
        )


    response_stream = client.models.generate_content_stream(
        model=MODEL_NAME,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=TEMPERATURE,
            max_output_tokens=MAX_OUTPUT_TOKENS,
        ),
    )
    has_text = False
    finish_reason = None
    try:
        for chunk in response_stream:
            if chunk.candidates and chunk.candidates[0].finish_reason:
                finish_reason = chunk.candidates[0].finish_reason
            if chunk.text:
                has_text = has_text or bool(chunk.text.strip())
                yield chunk.text
        if not has_text:
            raise RuntimeError("Gemini returned no text response.")
        if finish_reason != types.FinishReason.STOP:
            raise RuntimeError("Gemini did not finish generating the answer.")
    finally:
        close = getattr(response_stream, "close", None)
        if close is not None:
            close()


# =========================================
# INDEPENDENT STREAMING TEST
# =========================================

if __name__ == "__main__":

    system_prompt = (

        "You are a helpful AI assistant. "

        "Explain technical concepts clearly."

    )

    user_prompt = (

        "Explain Retrieval-Augmented Generation "

        "in approximately 150 words, including "

        "its main components and advantages."

    )


    complete_answer = []


    print("\nStreaming response:\n")


    try:

        for text in stream_answer(

            system_prompt,

            user_prompt

        ):

            print(

                text,

                end="",

                flush=True

            )

            complete_answer.append(text)


        final_answer = "".join(
            complete_answer
        )


        print("\n\nFinal answer assembled successfully.")

        print(

            "Final answer length:",

            len(final_answer)

        )


    except Exception as error:

        print("\nStreaming test failed:")

        print(type(error).__name__)
        raise SystemExit(1) from None