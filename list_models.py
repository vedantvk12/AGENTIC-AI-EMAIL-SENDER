import os
import google.generativeai as genai
from dotenv import load_dotenv

# Load the environment variables from .env file
load_dotenv()

# Get the API key from the environment
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("CRITICAL ERROR: GEMINI_API_KEY not found in .env file.")
else:
    try:
        print("Configuring with your API key...")
        genai.configure(api_key=api_key)

        print("\nFetching available models from Google AI...\n")

        # List all models that support the 'generateContent' method
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"Model Name: {m.name}")

        print("\n--- Script Finished ---")
        print("Please use one of the model names listed above in your main code.")

    except Exception as e:
        print(f"An error occurred: {e}")