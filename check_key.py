import os
from dotenv import load_dotenv
import google.generativeai as genai

print("--- Starting Gemini Key Test ---")

print("\nStep 1: Loading .env file...")
try:
    load_successful = load_dotenv()
    if load_successful:
        print("SUCCESS: .env file found and loaded.")
    else:
        print("WARNING: .env file not found. The script will rely on system environment variables.")
except Exception as e:
    print(f"ERROR: An exception occurred while loading .env file: {e}")

print("\nStep 2: Reading the GEMINI_API_KEY variable...")
api_key = os.getenv("GEMINI_API_KEY")

if api_key:
    print("SUCCESS: GEMINI_API_KEY was found.")
    print(f"   Key snippet: {api_key[:5]}...{api_key[-5:]}")
else:
    print("CRITICAL ERROR: GEMINI_API_KEY was NOT FOUND in the environment.")
    print("   This is the reason for your failure. Check your .env file name and content.")
    print("\n--- Test Failed ---")
    exit() # Stop the script here

print("\nStep 3: Configuring the Google AI client...")
try:
    genai.configure(api_key=api_key)
    print("SUCCESS: Google AI client configured.")
except Exception as e:
    print(f"ERROR: Configuration failed. Exception: {e}")
    print("\n--- Test Failed ---")
    exit()

print("\nStep 4: Making a test API call...")
try:
    model = genai.GenerativeModel('gemini-1.0-pro')
    response = model.generate_content("Give a one-sentence response.")
    print("SUCCESS: Test API call was successful!")
    print(f"   Model Response: {response.text.strip()}")
except Exception as e:
    print(f"CRITICAL ERROR: Test API call failed. The API key is being rejected by Google.")
    print(f"   Error details: {e}")
    print("\n--- Test Failed ---")
    exit()

print("\n--- Test Completed Successfully! ---")