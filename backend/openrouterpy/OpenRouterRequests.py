"""
Aadarsh Joshi 2026
"""

import datetime
import json
import os
import time
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

load_dotenv()
OR_TOKEN = os.getenv('OR_KEY')
OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'
MODEL_NAME = 'baidu/ernie-5.5-flash-preview:free'
AVAILABLE_MODELS = (
    MODEL_NAME,
    'liquid/lfm-3-1.7b:free',
    'recursive/flint-v1.0:free',
    'baidu/ernie-5.5-flash-preview:free',
)


@dataclass(frozen=True)
class APIResponse:
    content: str
    created_at: datetime.datetime
    latency_ms: int
    token_use: int | None


class OpenRouterAPIError(RuntimeError):
    def __init__(
        self,
        message: str,
        created_at: datetime.datetime,
        latency_ms: int,
        token_use: int | None = None,
    ):
        super().__init__(message)
        self.created_at = created_at
        self.latency_ms = latency_ms
        self.token_use = token_use


def _token_use(response_data: dict) -> int | None:
    usage = response_data.get("usage")
    if not isinstance(usage, dict):
        return None
    total_tokens = usage.get("total_tokens")
    if type(total_tokens) is not int or not 0 <= total_tokens <= 2**63 - 1:
        return None
    return total_tokens


def response_with_metrics(
    prompt: str,
    reasoning: bool = True,
    model: str = MODEL_NAME,
    *,
    system_prompt: str | None = None,
) -> APIResponse:
    """Send a non-streaming request and return its response and measured usage."""
    if not OR_TOKEN:
        raise ValueError('OPENROUTER environment variable is not set.')
    if model not in AVAILABLE_MODELS:
        raise ValueError(f'Unsupported OpenRouter model: {model}')

    messages = []
    if system_prompt is not None:
        messages.append({'role': 'system', 'content': system_prompt})
        messages.append({'role': 'user', 'content': prompt})
    else:
        messages.append({
            'role': 'user',
            'content': (
                "Respond to this prompt very briefly in under 100 words "
                f"with no special characters: {prompt}"
            ),
        })

    payload = {
        'model': model,
        'messages': messages,
    }

    if reasoning:
        payload['reasoning'] = {'enabled': True}

    created_at = datetime.datetime.now(datetime.timezone.utc)
    started_ns = time.perf_counter_ns()
    token_use = None
    try:
        http_response = requests.post(
            url=OPENROUTER_URL,
            headers={
                'Authorization': f'Bearer {OR_TOKEN}',
                'Content-Type': 'application/json',
            },
            data=json.dumps(payload),
        )
        http_response.raise_for_status()
        response_data = http_response.json()
        token_use = _token_use(response_data) if isinstance(response_data, dict) else None
        assistant_message = response_data['choices'][0]['message']
        content = assistant_message.get('content') or ''
    except requests.exceptions.HTTPError as e:
        detail = e.response.text if e.response is not None else str(e)
        raise OpenRouterAPIError(
            f'OpenRouter API request failed: {detail}',
            created_at,
            (time.perf_counter_ns() - started_ns) // 1_000_000,
            token_use,
        ) from e
    except json.JSONDecodeError as e:
        raise OpenRouterAPIError(
            f'Failed to parse OpenRouter response: {str(e)}',
            created_at,
            (time.perf_counter_ns() - started_ns) // 1_000_000,
            token_use,
        ) from e
    except requests.exceptions.RequestException as e:
        raise OpenRouterAPIError(
            f'OpenRouter API request failed: {str(e)}',
            created_at,
            (time.perf_counter_ns() - started_ns) // 1_000_000,
            token_use,
        ) from e
    except (KeyError, IndexError, TypeError) as e:
        raise OpenRouterAPIError(
            f'Unexpected OpenRouter response structure: {str(e)}',
            created_at,
            (time.perf_counter_ns() - started_ns) // 1_000_000,
            token_use,
        ) from e

    latency_ms = (time.perf_counter_ns() - started_ns) // 1_000_000
    return APIResponse(content, created_at, latency_ms, token_use)


def response(prompt: str, reasoning: bool = True, model: str = MODEL_NAME) -> str:
    """Send a prompt to OpenRouter and return the assistant response as a string."""
    return response_with_metrics(prompt, reasoning, model).content
