"""Small client for the local Ollama REST API."""
import json
from typing import Dict, Iterator, List

import requests

from . import config


class OllamaError(Exception):
    """Raised with a message that is safe to show to the user."""


class OllamaClient:
    def __init__(self, host: str = config.OLLAMA_HOST):
        self.host = host.rstrip("/")
        self.session = requests.Session()
        # Ignore system proxy variables so localhost traffic stays local.
        self.session.trust_env = False

    def list_models(self) -> List[str]:
        try:
            r = self.session.get(f"{self.host}/api/tags", timeout=5)
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]
        except (requests.RequestException, ValueError, KeyError) as exc:
            raise OllamaError(
                f"Cannot reach Ollama at {self.host}. Start it with `ollama serve`."
            ) from exc

    def stream(self, model: str, system: str, prompt: str,
               temperature: float = 0.2) -> Iterator[str]:
        """Yield the answer to a single prompt piece by piece."""
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": prompt}]
        return self.chat(model, messages, temperature)

    def chat(self, model: str, messages: List[Dict[str, str]],
             temperature: float = 0.2) -> Iterator[str]:
        """Yield the next reply in a conversation piece by piece."""
        payload = {
            "model": model, "messages": messages, "stream": True,
            "options": {"temperature": temperature, "num_ctx": config.CONTEXT_TOKENS},
        }
        try:
            with self.session.post(f"{self.host}/api/chat", json=payload,
                                   stream=True, timeout=config.REQUEST_TIMEOUT) as r:
                if r.status_code == 404:
                    raise OllamaError(f"Model '{model}' not found. Run: ollama pull {model}")
                if r.status_code != 200:
                    raise OllamaError(f"Ollama error {r.status_code}: {r.text[:300]}")
                done = False
                for line in r.iter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    if "error" in data:
                        raise OllamaError(data["error"])
                    yield data.get("message", {}).get("content", "")
                    if data.get("done"):
                        done = True
                        break
                if not done:
                    raise OllamaError("The response ended early. Please try again.")
        except requests.Timeout as exc:
            raise OllamaError("The model took too long. Try less code or a smaller model.") from exc
        except requests.RequestException as exc:
            raise OllamaError(f"Connection to Ollama failed at {self.host}.") from exc
        except json.JSONDecodeError as exc:
            raise OllamaError("Ollama returned an unreadable response.") from exc
