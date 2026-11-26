"""
Aadarsh Joshi 2026
"""

from dotenv import load_dotenv
import os
import json
import requests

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


def response(prompt: str, reasoning: bool = True, model: str = MODEL_NAME) -> str:
    """Send a prompt to OpenRouter and return the assistant response as a string."""
    if not OR_TOKEN:
        raise ValueError('OPENROUTER environment variable is not set.')
    if model not in AVAILABLE_MODELS:
        raise ValueError(f'Unsupported OpenRouter model: {model}')

    payload = {
        'model': model,
        'messages': [
            {'role': 'user', 'content': f"Respond to this prompt very briefly in under 100 words with no special characters: {prompt}"}
        ],
    }

    if reasoning:
        payload['reasoning'] = {'enabled': True}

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
    except requests.exceptions.HTTPError as e:
        detail = e.response.text if e.response is not None else str(e)
        raise RuntimeError(f'OpenRouter API request failed: {detail}') from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f'OpenRouter API request failed: {str(e)}') from e
    
    try:
        response_data = http_response.json()
    except json.JSONDecodeError as e:
        raise RuntimeError(f'Failed to parse OpenRouter response: {str(e)}')
    
    try:
        assistant_message = response_data['choices'][0]['message']
        return assistant_message.get('content', '')
    except (KeyError, IndexError) as e:
        raise RuntimeError(f'Unexpected OpenRouter response structure: {str(e)}')