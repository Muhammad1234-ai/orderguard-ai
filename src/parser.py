from http import client

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.schemas import CustomerRequest

load_dotenv()
client = genai.Client()

def parse_customer_message(message: str) -> CustomerRequest:
    response = client.models.generate_content(
        model='gemini-3.5-flash-lite',
        contents=message,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are an AI assistant for an e-commerce support system. "
                "Extract structured data from the customer's message."
            ),
            response_mime_type="application/json",
            response_schema=CustomerRequest,
            temperature=0.0
        ),
    )
    return response.parsed


if __name__ == "__main__":
    test_messages = [
        "Hi, my order #ORD-4821 hasn't arrived in 5 days, I want a refund!",
        "Excuse me, how many days do I have to return a product?",
    ]

    for msg in test_messages:
        result = parse_customer_message(msg)
        print("Message:", msg)
        print("Parsed:", result)
        print("-" * 50)