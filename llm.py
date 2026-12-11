
import os

from dotenv import load_dotenv
from google import genai


load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


if not api_key:
    raise ValueError("Gemini API key not found")


client = genai.Client(api_key=api_key)


if __name__ == "__main__":
    print("Gemini API key loaded successfully.")
    print("Gemini client initialized successfully.")
