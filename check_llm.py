"""
Tests the Gemini connection on its own and prints the real result.
Run:  python check_llm.py
"""

import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

from response_generator import DEFAULT_MODEL, GEMINI_URL

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)

print("Key found:", bool(api_key), "| key length:", len(api_key or ""))
print("Model:", model)

if not api_key:
    print("\nNo key was read. Check that .env contains the line GEMINI_API_KEY=...")
    print("with no spaces and no quotes, and that .env is in this same folder.")
    raise SystemExit

headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

started = time.time()
try:
    response = requests.post(
        GEMINI_URL.format(model=model),
        headers=headers,
        json={"contents": [{"parts": [{"text": "Say hello in one short sentence."}]}]},
        timeout=90,
    )
except requests.exceptions.RequestException as error:
    print(f"\nFailed after {time.time() - started:.1f} seconds:")
    print(type(error).__name__, "-", error)
    raise SystemExit

print(f"\nStatus: {response.status_code}  (took {time.time() - started:.1f} seconds)")
print(response.text[:1500])

if response.status_code in (400, 404):
    print("\nModels your key can use for writing text:")
    listing = requests.get(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers=headers,
        timeout=30,
    )
    for item in listing.json().get("models", []):
        if "generateContent" in item.get("supportedGenerationMethods", []):
            print(" -", item["name"].replace("models/", ""))