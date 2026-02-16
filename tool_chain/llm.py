from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import os
import json
from .utils import console

# Attempt to import Google Gemini SDK
_HAS_GENAI = False
try:
    from google import genai
    _HAS_GENAI = True
except Exception:
    _HAS_GENAI = False

@dataclass
class LLMConfig:
    backend: str = 'mock'  # 'gemini' | 'openai' | 'mock'
    gemini_api_key: Optional[str] = None
    model: str = 'gemini-2.5-flash'
    max_tokens: int = 512
    temperature: float = 0.0

class LLMClient:
    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg
        if cfg.backend == 'gemini' and not _HAS_GENAI:
            raise RuntimeError(
                'Gemini backend requested but google-generativeai SDK is not installed. Install with: pip install google-generativeai'
            )
        if cfg.backend == 'gemini':
            key = cfg.gemini_api_key or os.getenv('GEMINI_API_KEY')
            if not key:
                raise RuntimeError('Gemini API key missing (cfg.gemini_api_key or GEMINI_API_KEY env var required)')
            try:
                genai.configure(api_key=key)
            except Exception:
                os.environ['GEMINI_API_KEY'] = key

    def rank_endpoints(self, urls: List[str]) -> Dict[str, Any]:
        """
        Rank and tag URLs for potential security relevance.
        """
        if not urls:
            return {'summary': 'no URLs provided', 'items': []}

        if self.cfg.backend == 'mock':
            return self._mock_rank(urls)
        if self.cfg.backend == 'gemini':
            return self._gemini_rank(urls)
        raise RuntimeError(f"Unsupported LLM backend: {self.cfg.backend}")

    def _mock_rank(self, urls: List[str]) -> Dict[str, Any]:
        """
        Heuristic mock ranking based on common URL patterns.
        """
        items = []
        for u in urls:
            tags, score = [], 0.1
            l = u.lower()
            if any(x in l for x in ['/login', '/signin', '/auth']):
                tags.append('auth'); score += 0.4
            if any(x in l for x in ['/admin', '/administrator']):
                tags.append('admin'); score += 0.35
            if any(x in l for x in ['/upload', '/files', '/media']):
                tags.append('upload'); score += 0.3
            if '/api/' in l or l.endswith('/api'):
                tags.append('api'); score += 0.25
            if '?' in u or '=' in u:
                tags.append('params'); score += 0.15
            items.append({
                'url': u,
                'tags': tags,
                'score': round(min(score, 1.0), 2),
                'reason': 'heuristic (mock)'
            })
        return {'summary': f'mock ranked {len(items)} endpoints', 'items': items}

    def _gemini_rank(self, urls: List[str]) -> Dict[str, Any]:
        """
        Use Gemini API to provide advanced ranking/advisory of endpoints.
        """
        prompt = (
            "You are a security assistant. Analyze the following URLs for sensitive endpoints. "
            "For each URL, return JSON elements with fields: "
            "'url', 'tags' (array: 'auth','admin','upload','api','params','sensitive'), "
            "'score' (float 0-1), and 'reason' (short explanation). "
            "Do NOT include commentary, markdown, or extra text. Return valid JSON only.\n\n"
            + "\n".join(urls)
        )
        console.log('[blue]Sending request to Gemini API (advisory only)...[/]')
        try:
            client = genai.Client()
            res = client.models.generate_content(
                model=self.cfg.model,
                contents=prompt
            )

            # Attempt to extract text from multiple possible response structures
            text = ''
            try:
                text = res.result[0].output[0].content[0].text
            except Exception:
                text = getattr(res, 'text', '') or (res[0] if isinstance(res, list) and res else '')

            try:
                parsed = json.loads(text)
                return {'summary': 'gemini result', 'items': parsed}
            except json.JSONDecodeError:
                # Attempt to recover JSON from messy text
                import re
                json_match = re.search(r'(\[.*\])', text, re.DOTALL)
                if json_match:
                    try:
                        return {'summary': 'gemini partial result', 'items': json.loads(json_match.group(1))}
                    except Exception:
                        pass
                return {'summary': 'gemini returned non-json', 'raw': text}

        except Exception as e:
            return {'summary': 'gemini request failed', 'error': str(e)}

