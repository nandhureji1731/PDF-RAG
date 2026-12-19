"""
RAG Studio - Conversational RAG Pipeline

Combines conversation memory, query rewriting,
semantic retrieval and LLM answer generation.
"""

from contextlib import closing

from retriever import load_vector_store, retrieve_documents

from prompt_builder import build_prompt

from llm import generate_answer
from llm_stream import stream_answer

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

NO_RELEVANT_INFORMATION = "No relevant information found in the document."
CONTEXT_ERROR = "Unable to prepare the answer context."


def prepare_answer(query, index, chunks, history=None):
    """Return the prompt, retrieved evidence and any immediate reply."""
    if not isinstance(query, str):
        return None, [], "Please enter a valid question."
    query = query.strip()
    if not query:
        return None, [], "Please enter a question."

    memory = prepare_memory(history)
    retrieval_query = rewrite_query(query, memory["messages"])
    results = retrieve_documents(
        retrieval_query, index, chunks, top_k=TOP_K, min_score=MIN_SCORE
    )
    if not results:
        return None, [], NO_RELEVANT_INFORMATION

    prompts = build_prompt(retrieval_query, results, original_question=query)
    if prompts is None:
        return None, [], CONTEXT_ERROR
    return prompts, results, None


def answer_question(query, index, chunks, history=None):
    prompts, results, reply = prepare_answer(query, index, chunks, history)
    return (reply if prompts is None else generate_answer(*prompts)), results


def stream_question(query, index, chunks, history=None):
    yield "status", {"message": "Searching your knowledge base..."}
    prompts, results, reply = prepare_answer(query, index, chunks, history)
    if reply == CONTEXT_ERROR:
        raise RuntimeError(CONTEXT_ERROR)
    if prompts is None:
        yield "delta", {"text": reply}
    else:
        yield "status", {"message": "Generating an answer..."}
        with closing(stream_answer(*prompts)) as fragments:
            for text in fragments:
                yield "delta", {"text": text}
    yield "sources", results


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
