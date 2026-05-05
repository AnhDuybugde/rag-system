"""Stage 3: LLM client via Ollama + Query Transformation (Skill 3.1) + Citation prompt (Skill 4.1)."""

import json
import logging
from typing import Iterator, List, Optional

import requests

logger = logging.getLogger(__name__)

# Skill 4.1: Prompt buộc LLM trích dẫn [Source N] sau mỗi claim.
RAG_PROMPT_TEMPLATE = """\
Bạn là trợ lý học tập AI chuyên về Deep Learning. Dựa vào các tài liệu bên dưới, hãy trả lời câu hỏi bằng tiếng Việt.

**Quy tắc bắt buộc:**
- Sau mỗi câu hoặc ý quan trọng, hãy trích dẫn nguồn theo cú pháp **[Source N]** (N là số thứ tự tài liệu).
- Ví dụ: "Gradient Descent là thuật toán tối ưu hóa [Source 1]. Nó cập nhật tham số theo hướng ngược gradient [Source 2]."
- Nếu tài liệu không đủ thông tin, hãy nói rõ: "Tài liệu không đề cập đến vấn đề này."
- Trả lời rõ ràng, có cấu trúc, dùng bullet points nếu cần.

---
TÀI LIỆU THAM KHẢO:
{context}

---
CÂU HỎI: {query}

TRẢ LỜI (kèm trích dẫn [Source N]):"""

# Skill 3.1: Prompt để rewrite query mơ hồ dùng chat history
QUERY_REWRITE_TEMPLATE = """\
Dưới đây là lịch sử hội thoại và câu hỏi mới nhất của người dùng.
Nếu câu hỏi mới có tham chiếu đến nội dung trước đó (ví dụ: "phần này", "nó", "vậy còn..."), hãy viết lại thành câu hỏi đầy đủ, độc lập.
Nếu câu hỏi đã rõ ràng, trả về nguyên văn.
Chỉ trả về câu hỏi đã viết lại, không giải thích thêm.

Lịch sử hội thoại:
{history}

Câu hỏi mới: {query}

Câu hỏi đã viết lại:"""


class OllamaLLM:
    def __init__(
        self,
        model: str = "qwen2.5",
        base_url: str = "http://localhost:11434",
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": max_tokens if max_tokens is not None else self.max_tokens,
            },
        }
        try:
            resp = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=180)
            resp.raise_for_status()
            return resp.json()["response"]
        except requests.exceptions.ConnectionError:
            raise RuntimeError(f"Cannot connect to Ollama at {self.base_url}.")
        except Exception as e:
            raise RuntimeError(f"LLM generation error: {e}")

    def stream(self, prompt: str, temperature: Optional[float] = None) -> Iterator[str]:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": self.max_tokens,
            },
        }
        try:
            with requests.post(
                f"{self.base_url}/api/generate", json=payload, stream=True, timeout=180
            ) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if line:
                        data = json.loads(line)
                        if not data.get("done", False):
                            yield data.get("response", "")
        except requests.exceptions.ConnectionError:
            raise RuntimeError(f"Cannot connect to Ollama at {self.base_url}.")

    def transform_query(self, query: str, chat_history: List[dict]) -> str:
        """Skill 3.1: Rewrite vague query using recent chat history."""
        if not chat_history:
            return query

        # Only use the last 4 turns (2 exchanges) to stay concise
        recent = chat_history[-4:]
        history_text = "\n".join(
            f"{'Người dùng' if m['role'] == 'user' else 'AI'}: {m['content'][:200]}"
            for m in recent
        )

        prompt = QUERY_REWRITE_TEMPLATE.format(history=history_text, query=query)
        try:
            rewritten = self.generate(prompt, temperature=0.1, max_tokens=100).strip()
            # Sanity check: if LLM returns something too long or weird, keep original
            if rewritten and len(rewritten) < len(query) * 5:
                if rewritten != query:
                    logger.info(f"Query rewritten: '{query}' → '{rewritten}'")
                return rewritten
        except Exception as e:
            logger.warning(f"Query transformation failed: {e}")

        return query

    def build_rag_prompt(self, query: str, context: str) -> str:
        return RAG_PROMPT_TEMPLATE.format(context=context, query=query)

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except Exception:
            return False

    def list_models(self) -> list:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            return [m["name"] for m in resp.json().get("models", [])]
        except Exception:
            return []
