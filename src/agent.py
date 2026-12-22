from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.tools import check_refund_eligibility, get_order_status

load_dotenv()
client = genai.Client()

SYSTEM_INSTRUCTION = """
You are OrderGuard AI, a strict and helpful e-commerce support agent.
Rules:
1. Always use the available tools to verify order details and refund eligibility before answering.
2. Never invent or guess order statuses, prices, or policies.
3. Keep your final response clear, concise, and polite.
"""


def run_agent(customer_message: str) -> str:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=customer_message,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            tools=[get_order_status, check_refund_eligibility],
            temperature=0.0,
        ),
    )
    return response.text


if __name__ == "__main__":
    test_cases = [
        "Hi, my order #ORD-4821 hasn't arrived in 5 days. Can I get a refund?",
        "I want to return order #ORD-1024 and get my money back.",
        "Where is my order #ORD-9999?",
        "Hello! What can you help me with?",
    ]

    for msg in test_cases:
        print(f"CUSTOMER: {msg}")
        answer = run_agent(msg)
        print(f"AGENT: {answer}")
        print("-" * 60)