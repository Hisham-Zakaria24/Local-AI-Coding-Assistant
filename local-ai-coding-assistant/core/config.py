"""Central settings. Override with environment variables."""
import os

OLLAMA_HOST = os.getenv("OLLAMA_HOST_URL", "http://localhost:11434").rstrip("/")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "codellama:7b")
CONTEXT_TOKENS = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
MAX_CODE_CHARS = 8000          # keeps prompt + answer within the context window
MAX_CHAT_CHARS = 12000         # conversation size sent for follow-up questions
MAX_PROJECT_FILES = 200
MAX_PROJECT_BYTES = 2_000_000  # total unpacked Python source
REQUEST_TIMEOUT = 300          # seconds; CPU inference can be slow

LANGUAGES = {
    "Python": ["py"], "JavaScript": ["js", "jsx"], "TypeScript": ["ts", "tsx"],
    "Java": ["java"], "C": ["c", "h"], "C++": ["cpp", "hpp", "cc"], "C#": ["cs"],
    "Go": ["go"], "Rust": ["rs"], "PHP": ["php"], "SQL": ["sql"],
    "HTML": ["html"], "CSS": ["css"], "Other": ["txt"],
}
