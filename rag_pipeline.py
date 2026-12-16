
from retriever import load_vector_store, retrieve_documents
from prompt_builder import build_prompt
from llm import generate_answer


def answer_question(query, index, chunks):

    results = retrieve_documents(
        query,
        index,
        chunks,
        top_k=3,
        min_score=0.30
    )

    if not results:
        return "No relevant information found in the document.", []

    system_prompt, user_prompt = build_prompt(
        query,
        results
    )

    answer = generate_answer(
        system_prompt,
        user_prompt
    )

    return answer, results


if __name__ == "__main__":

    index, chunks = load_vector_store()

    print("\nWelcome to RAG Chatbot")
    print("Ask questions about your PDF.")
    print("Type 'exit' to close the chatbot.")

    while True:

        query = input("\nYou: ").strip()

        if query.lower() == "exit":
            print("Goodbye!")
            break

        if not query:
            print("Please enter a question.")
            continue

        answer, results = answer_question(
            query,
            index,
            chunks
        )

        print("\nAI:", answer)

        if results:

            print("\nRetrieved sources:")

            for result in results:

                print(
                    f"- {result['source']} | "
                    f"Page {result['page']} | "
                    f"Score: {result['score']:.4f}"
                )
