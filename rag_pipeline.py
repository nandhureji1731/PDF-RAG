"""
RAG Studio - Conversational RAG Pipeline

Combines conversation memory, query rewriting,
semantic retrieval and LLM answer generation.
"""

from retriever import load_vector_store, retrieve_documents

from prompt_builder import build_prompt

from llm import generate_answer

from conversation_memory import prepare_memory

from query_rewriter import rewrite_query


# =========================================
# RAG CONFIGURATION
# =========================================

TOP_K = 3

MIN_SCORE = 0.30


# =========================================
# CONVERSATIONAL RAG PIPELINE
# =========================================

def answer_question(
    query,
    index,
    chunks,
    history=None
):

    # Validate the question

    if not isinstance(query, str):

        return "Please enter a valid question.", []

    query = query.strip()

    if not query:

        return "Please enter a question.", []


    print("\n" + "=" * 60)

    print("CONVERSATIONAL RAG PIPELINE")

    print("=" * 60)

    print("Original question:", query)


    # =====================================
    # STEP 1: PREPARE CONVERSATION MEMORY
    # =====================================

    memory = prepare_memory(history)

    print(
        "History messages:",
        memory["message_count"]
    )

    print(
        "History characters:",
        memory["total_characters"]
    )


    # =====================================
    # STEP 2: REWRITE THE QUERY
    # =====================================

    retrieval_query = rewrite_query(

        query,

        memory["messages"]

    )

    print("Retrieval query:", retrieval_query)


    # =====================================
    # STEP 3: RETRIEVE DOCUMENTS
    # =====================================

    results = retrieve_documents(

        retrieval_query,

        index,

        chunks,

        top_k=TOP_K,

        min_score=MIN_SCORE

    )


    print("Retrieved chunks:", len(results))


    # =====================================
    # STEP 4: HANDLE EMPTY RETRIEVAL
    # =====================================

    if not results:

        print("No relevant documents found.")

        return (

            "No relevant information found in the document.",

            []

        )


    # =====================================
    # STEP 5: BUILD RAG PROMPT
    # =====================================

    prompts = build_prompt(

        retrieval_query,

        results

    )

    if prompts is None:

        return (

            "Unable to prepare the answer context.",

            []

        )

    system_prompt, user_prompt = prompts


    # =====================================
    # STEP 6: GENERATE ANSWER
    # =====================================

    answer = generate_answer(

        system_prompt,

        user_prompt

    )


    print("Answer generation completed.")

    print("=" * 60)


    # =====================================
    # STEP 7: RETURN ANSWER AND SOURCES
    # =====================================

    return answer, results


# =========================================
# CLI CHATBOT
# =========================================

def main():

    print("=" * 60)

    print("RAG STUDIO - CONVERSATIONAL CHATBOT")

    print("=" * 60)


    index, chunks = load_vector_store()

    conversation_history = []


    print("\nKnowledge base loaded successfully.")

    print("Total vectors:", index.ntotal)

    print("\nType 'exit' to close the chatbot.")

    print("Type 'clear' to reset conversation memory.")


    while True:

        try:

            question = input("\nYou: ").strip()


            if question.lower() == "exit":

                print("Chatbot closed.")

                break


            if question.lower() == "clear":

                conversation_history.clear()

                print("Conversation memory cleared.")

                continue


            if not question:

                continue


            answer, sources = answer_question(

                question,

                index,

                chunks,

                history=conversation_history

            )


            print("\nAI:", answer)


            # Save the user message

            conversation_history.append({

                "role": "user",

                "text": question

            })


            # Save successful assistant responses

            if sources and answer not in {

                "Unable to generate an answer. Please try again.",

                "The model did not generate a text response.",

                "Answer generation cancelled by user."

            }:

                conversation_history.append({

                    "role": "assistant",

                    "text": answer

                })


            # Keep recent conversation history

            conversation_history = prepare_memory(

                conversation_history

            )["messages"]


            # Display retrieved sources

            if sources:

                print("\nRetrieved sources:")

                for source in sources:

                    print(

                        f"- {source['source']} | "

                        f"Page {source['page']} | "

                        f"Score: {source['score']:.4f}"

                    )


        except KeyboardInterrupt:

            print("\nChatbot closed.")

            break

        except Exception as error:

            print("\nPipeline error:", error)


if __name__ == "__main__":

    main()