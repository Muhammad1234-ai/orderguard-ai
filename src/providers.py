from abc import ABC, abstractmethod
import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from openai import OpenAI

from src.retry import call_with_retry
from src.tools import (
    check_refund_eligibility,
    get_order_status,
    process_refund,
    search_company_policy,
)

load_dotenv()

TOOL_FUNCTIONS = [
    get_order_status,
    check_refund_eligibility,
    process_refund,
    search_company_policy,
]

TOOL_REGISTRY = {fn.__name__: fn for fn in TOOL_FUNCTIONS}

# Standard JSON schemas used by OpenAI, DeepSeek, Groq, and Ollama
OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Look up order details and current status by order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order ID, e.g. 'ORD-4821'."}
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_refund_eligibility",
            "description": "Check if an order is eligible for a refund based on company policy.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order ID, e.g. 'ORD-4821'."}
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "process_refund",
            "description": "Process a refund for an eligible order and write an audit log entry.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order ID, e.g. 'ORD-4821'."},
                    "reason": {"type": "string", "description": "Brief explanation for the refund."},
                },
                "required": ["order_id", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_company_policy",
            "description": "Search official company policy for opened boxes, hygiene, damaged items, warranty, refund timelines, or non-returnable items.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query for the policy question."}
                },
                "required": ["query"],
            },
        },
    },
]


class BaseLLMProvider(ABC):
    """Common interface that every LLM provider must implement."""

    @abstractmethod
    def send_message(self, user_message: str) -> str:
        """Send a user message and return the assistant's final response."""


class GeminiProvider(BaseLLMProvider):
    """Native Google Gemini provider using google-genai automatic tool calling."""

    def __init__(self, system_instruction: str, model: str) -> None:
        self.client = genai.Client()
        self.chat = self.client.chats.create(
            model=model,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=TOOL_FUNCTIONS,
                temperature=0.0,
            ),
        )

    def send_message(self, user_message: str) -> str:
        response = call_with_retry(self.chat.send_message, user_message)
        return response.text or "I could not generate a response. Please try again."


class OpenAICompatibleProvider(BaseLLMProvider):
    """Works with OpenAI, DeepSeek, Groq, OpenRouter, and local Ollama via explicit tool loop."""

    def __init__(
        self,
        system_instruction: str,
        model: str,
        api_key: str,
        base_url: str | None = None,
        max_tool_steps: int = 5,
    ) -> None:
        self.client = OpenAI(api_key=api_key, base_url=base_url or None)
        self.model = model
        self.max_tool_steps = max_tool_steps
        self.messages: list[dict] = [{"role": "system", "content": system_instruction}]

    def send_message(self, user_message: str) -> str:
        self.messages.append({"role": "user", "content": user_message})

        # Guardrail: max_tool_steps prevents infinite tool-calling loops
        for _ in range(self.max_tool_steps):
            response = call_with_retry(
                self.client.chat.completions.create,
                model=self.model,
                messages=self.messages,
                tools=OPENAI_TOOLS,
                temperature=0.0,
            )
            assistant_msg = response.choices[0].message
            self.messages.append(assistant_msg.model_dump(exclude_none=True))

            if not assistant_msg.tool_calls:
                return assistant_msg.content or "I could not generate a response. Please try again."

            for tool_call in assistant_msg.tool_calls:
                fn_name = tool_call.function.name
                tool_fn = TOOL_REGISTRY.get(fn_name)
                try:
                    fn_args = json.loads(tool_call.function.arguments or "{}")
                    result = (
                        tool_fn(**fn_args)
                        if tool_fn is not None
                        else {"error": f"Unknown tool: {fn_name}"}
                    )
                except Exception as exc:
                    result = {"error": f"Tool execution failed: {exc}"}

                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result),
                    }
                )

        return "Reached maximum tool execution steps. Please rephrase your request."


def create_provider(system_instruction: str) -> BaseLLMProvider:
    """Factory that builds the configured LLM provider from .env settings."""
    provider_name = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if provider_name == "gemini":
        model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
        return GeminiProvider(system_instruction=system_instruction, model=model)

    if provider_name == "openai_compatible":
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        api_key = os.getenv("LLM_API_KEY", "ollama")
        base_url = os.getenv("LLM_BASE_URL") or None
        return OpenAICompatibleProvider(
            system_instruction=system_instruction,
            model=model,
            api_key=api_key,
            base_url=base_url,
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER='{provider_name}'. Use 'gemini' or 'openai_compatible'."
    )