import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("Gemini API key not found")

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(
        timeout=60000
    )
)

MODEL_NAME = "gemini-3.5-flash-lite"


def generate_answer(system_prompt, user_prompt):

    try:

        print("\nGenerating answer using Gemini...")

        start_time = time.perf_counter()

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=2048
            )
        )

        elapsed_time = time.perf_counter() - start_time

        print(f"Response time: {elapsed_time:.2f} seconds")

        if not response.text:
            return "The model did not generate a text response."

        return response.text

    except KeyboardInterrupt:

        return "Answer generation cancelled by user."

    except Exception as error:

      print("Error type:", type(error).__name__)
      print("Error details:", str(error))
      print("Status code:", getattr(error, "code", "Unknown"))

    return "Unable to generate an answer. Please try again."


if __name__ == "__main__":

    system_prompt = "You are a helpful AI assistant."

    user_prompt = "Explain RAG in three sentences."

    answer = generate_answer(
        system_prompt,
        user_prompt
    )

    print("\nGemini Answer:")
    print(answer)