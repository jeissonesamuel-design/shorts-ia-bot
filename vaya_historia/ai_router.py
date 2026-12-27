"""100% free multi-AI router with automatic failover and role specialization.

Supports any subset of these free-tier providers (only one is required):
- Gemini       : GEMINI_API_KEY
- Groq         : GROQ_API_KEY
- OpenRouter   : OPENROUTER_API_KEY  (uses :free models)
- Cloudflare   : CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID
- Hugging Face : HF_TOKEN            (Inference router)
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


def _extract_json(raw_text: str) -> dict[str, Any]:
    txt = (raw_text or "").strip()
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.I).strip()
    try:
        parsed = json.loads(txt)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(txt[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"La respuesta no contiene un objeto JSON válido: {txt[:240]}")


def _http_post_json(url: str, body: dict[str, Any], headers: dict[str, str], timeout: int = 90) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class FreeAIRouter:
    """Discovers configured free AI providers and routes JSON tasks across them."""

    def __init__(self) -> None:
        self.gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        self.openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        self.cf_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
        self.cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        self.hf_token = os.environ.get("HF_TOKEN", "").strip()
        self._gemini_models: list[str] | None = None

    def available_providers(self) -> list[str]:
        provs: list[str] = []
        if self.gemini_key:
            provs.append("gemini")
        if self.groq_key:
            provs.append("groq")
        if self.openrouter_key:
            provs.append("openrouter")
        if self.cf_token and self.cf_account:
            provs.append("cloudflare")
        if self.hf_token:
            provs.append("huggingface")
        return provs

    def _get_gemini_models(self) -> list[str]:
        if self._gemini_models is not None:
            return self._gemini_models
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self.gemini_key}"
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            self._gemini_models = ["models/gemini-2.5-flash", "models/gemini-2.0-flash"]
            return self._gemini_models
        blocked = ("image", "tts", "audio", "embedding", "imagen", "veo", "robotics", "computer-use")
        preferred: list[str] = []
        others: list[str] = []
        for m in data.get("models", []):
            name = m.get("name", "")
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" not in methods or any(b in name for b in blocked):
                continue
            if "flash" in name and any(k in name for k in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest")):
                preferred.append(name)
            else:
                others.append(name)
        self._gemini_models = preferred + others or ["models/gemini-2.5-flash", "models/gemini-2.0-flash"]
        return self._gemini_models

    def _call_gemini(self, system_prompt: str, user_prompt: str, temperature: float) -> tuple[dict[str, Any], str]:
        last_err = ""
        for model in self._get_gemini_models():
            url = f"https://generativelanguage.googleapis.com/v1beta/{model}:generateContent?key={self.gemini_key}"
            body = {
                "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
            }
            try:
                print(f"[AI:gemini] Probando {model}")
                data = _http_post_json(url, body, {}, timeout=90)
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return _extract_json(text), f"gemini:{model}"
            except urllib.error.HTTPError as exc:
                err_txt = exc.read().decode("utf-8", "ignore")[:260]
                last_err = f"{model} HTTP {exc.code}: {err_txt}"
                print(f"[AI:gemini] Saltando {model} (HTTP {exc.code})")
                if exc.code in (400, 404, 429, 500, 503):
                    continue
                raise RuntimeError(last_err) from exc
            except Exception as exc:
                last_err = f"{model}: {exc}"
                print(f"[AI:gemini] Saltando {model} ({exc})")
        raise RuntimeError(f"Gemini sin modelos disponibles: {last_err}")

    def _call_openai_compat(
        self,
        provider: str,
        url: str,
        api_key: str,
        models: list[str],
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[dict[str, Any], str]:
        last_err = ""
        headers = {"Authorization": f"Bearer {api_key}", **(extra_headers or {})}
        for model in models:
            body: dict[str, Any] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
            }
            # OpenRouter free models sometimes reject strict json_object; only enforce where safe.
            if provider == "groq":
                body["response_format"] = {"type": "json_object"}
            try:
                print(f"[AI:{provider}] Probando {model}")
                data = _http_post_json(url, body, headers, timeout=90)
                text = data["choices"][0]["message"]["content"]
                return _extract_json(text), f"{provider}:{model}"
            except urllib.error.HTTPError as exc:
                err_txt = exc.read().decode("utf-8", "ignore")[:260]
                last_err = f"{model} HTTP {exc.code}: {err_txt}"
                print(f"[AI:{provider}] Saltando {model} (HTTP {exc.code})")
                if exc.code in (400, 402, 404, 408, 429, 500, 502, 503):
                    continue
                raise RuntimeError(last_err) from exc
            except Exception as exc:
                last_err = f"{model}: {exc}"
                print(f"[AI:{provider}] Saltando {model} ({exc})")
        raise RuntimeError(f"{provider} sin modelos disponibles: {last_err}")

    def _call_cloudflare(self, system_prompt: str, user_prompt: str, temperature: float) -> tuple[dict[str, Any], str]:
        models = [
            "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
            "@cf/meta/llama-3.1-8b-instruct-fast",
        ]
        headers = {"Authorization": f"Bearer {self.cf_token}"}
        last_err = ""
        for model in models:
            url = f"https://api.cloudflare.com/client/v4/accounts/{self.cf_account}/ai/run/{model}"
            body = {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": 4096,
            }
            try:
                print(f"[AI:cloudflare] Probando {model}")
                data = _http_post_json(url, body, headers, timeout=90)
                text = data.get("result", {}).get("response", "")
                return _extract_json(text), f"cloudflare:{model}"
            except Exception as exc:
                last_err = f"{model}: {exc}"
                print(f"[AI:cloudflare] Saltando {model} ({exc})")
        raise RuntimeError(f"Cloudflare Workers AI sin respuesta válida: {last_err}")

    def _call_provider(self, provider: str, system_prompt: str, user_prompt: str, temperature: float) -> tuple[dict[str, Any], str]:
        if provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt, temperature)
        if provider == "groq":
            return self._call_openai_compat(
                "groq",
                "https://api.groq.com/openai/v1/chat/completions",
                self.groq_key,
                ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
                system_prompt,
                user_prompt,
                temperature,
            )
        if provider == "openrouter":
            return self._call_openai_compat(
                "openrouter",
                "https://openrouter.ai/api/v1/chat/completions",
                self.openrouter_key,
                [
                    "meta-llama/llama-3.3-70b-instruct:free",
                    "deepseek/deepseek-chat-v3-0324:free",
                    "qwen/qwen-2.5-72b-instruct:free",
                    "openrouter/free",
                ],
                system_prompt,
                user_prompt,
                temperature,
                extra_headers={"HTTP-Referer": "https://github.com/shorts-ia-bot", "X-Title": "shorts-ia-bot"},
            )
        if provider == "huggingface":
            return self._call_openai_compat(
                "huggingface",
                "https://router.huggingface.co/v1/chat/completions",
                self.hf_token,
                ["meta-llama/Llama-3.3-70B-Instruct", "Qwen/Qwen2.5-72B-Instruct"],
                system_prompt,
                user_prompt,
                temperature,
            )
        if provider == "cloudflare":
            return self._call_cloudflare(system_prompt, user_prompt, temperature)
        raise ValueError(f"Proveedor desconocido: {provider}")

    def call_json(
        self,
        system_prompt: str,
        user_prompt: str,
        role: str = "writer",
        temperature: float = 0.7,
        exclude_provider: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        avail = self.available_providers()
        if not avail:
            raise RuntimeError(
                "No hay ninguna API key gratuita configurada. Agrega al menos GEMINI_API_KEY "
                "(y opcionalmente GROQ_API_KEY, OPENROUTER_API_KEY, CLOUDFLARE_API_TOKEN+CLOUDFLARE_ACCOUNT_ID o HF_TOKEN)."
            )
        # Role-based ordering lets multiple free AIs collaborate cleanly when available.
        if role == "writer":
            order = ["gemini", "openrouter", "groq", "cloudflare", "huggingface"]
        elif role == "director":
            order = ["gemini", "groq", "openrouter", "huggingface", "cloudflare"]
        else:
            order = ["groq", "openrouter", "gemini", "huggingface", "cloudflare"]

        candidates = [p for p in order if p in avail]
        if exclude_provider and len(candidates) > 1:
            candidates = [p for p in candidates if p != exclude_provider] + [exclude_provider]

        errors: list[str] = []
        for prov in candidates:
            try:
                res, tag = self._call_provider(prov, system_prompt, user_prompt, temperature)
                print(f"[AI:{role}] Éxito con {tag}")
                return res, tag
            except Exception as exc:
                errors.append(f"{prov}: {exc}")
        raise RuntimeError(f"Ninguna IA gratuita respondió para '{role}'. Errores: " + " | ".join(errors))
