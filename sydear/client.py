"""Main Sydear client."""

from __future__ import annotations

import os
import json
import asyncio
from pathlib import Path
from typing import Any, AsyncIterator, BinaryIO, Iterator, Optional, Union

import httpx

from .exceptions import (
    AuthenticationError,
    APIError,
    InsufficientSPUError,
    InvalidRequestError,
    RateLimitError,
    SydearError,
)

DEFAULT_BASE_URL = "https://api.sydear.space/v1"


class Sydear:
    """Sync + async client for the Sydear API.

    Usage:
        client = Sydear(api_key="...")

        # Chat
        resp = client.chat.create(
            model="sydear-auto",
            messages=[{"role": "user", "content": "Hello!"}],
        )

        # Streaming chat
        for chunk in client.chat.stream(model="sydear-auto", messages=...):
            print(chunk.choices[0].delta.content, end="")

        # Async
        client = Sydear(api_key="...", async_=True)
        resp = await client.chat.create(...)
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        async_: bool = False,
        max_retries: int = 0,
    ):
        """Create Sydear client.

        api_key: defaults to SYDEAR_API_KEY env var.
        base_url: API base URL (override for testing).
        timeout: per-request timeout in seconds.
        async_: if True, methods return coroutines; if False, sync.
        max_retries: number of automatic retries on 429/503/504.
        """
        self.api_key = api_key or os.environ.get("SYDEAR_API_KEY")
        if not self.api_key:
            raise AuthenticationError(
                "No API key. Pass api_key=... or set SYDEAR_API_KEY env var."
            )

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.is_async = async_
        self.max_retries = max_retries

        # Lazy resource objects (chat, audio, images, etc.)
        self.chat = self._Chat(self)
        self.audio = self._Audio(self)
        self.images = self._Images(self)
        self.music = self._Music(self)
        self.videos = self._Videos(self)
        self.models = self._Models(self)
        self.usage = self._Usage(self)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[dict] = None,
        data: Optional[dict] = None,
        files: Optional[dict] = None,
        params: Optional[dict] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Sync request with retry logic. Returns httpx.Response."""
        return self._request_with_retry(method, path, json_body=json_body,
                                         data=data, files=files, params=params,
                                         stream=stream, _async=False)

    async def _arequest(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[dict] = None,
        data: Optional[dict] = None,
        files: Optional[dict] = None,
        params: Optional[dict] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Async request with retry logic. Returns httpx.Response."""
        return await self._request_with_retry(method, path, json_body=json_body,
                                                data=data, files=files, params=params,
                                                stream=stream, _async=True)

    async def _request_with_retry(self, *args, _async: bool, **kwargs):
        if _async:
            return await self._arequest_impl(*args, **kwargs)
        else:
            return self._request_impl(*args, **kwargs)

    def _request_impl(self, method, path, *, json_body, data, files, params, stream):
        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        for attempt in range(self.max_retries + 1):
            with httpx.Client(timeout=self.timeout) as c:
                if files:
                    r = c.request(method, url, headers=headers, files=files, data=data, params=params)
                else:
                    r = c.request(method, url, headers=headers, json=json_body, data=data, params=params)
            if not self._should_retry(r, attempt):
                self._raise_for_status(r)
                return r

    async def _arequest_impl(self, method, path, *, json_body, data, files, params, stream):
        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        for attempt in range(self.max_retries + 1):
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                if files:
                    r = await c.request(method, url, headers=headers, files=files, data=data, params=params)
                else:
                    r = await c.request(method, url, headers=headers, json=json_body, data=data, params=params)
            if not self._should_retry(r, attempt):
                self._raise_for_status(r)
                return r

    def _should_retry(self, r: httpx.Response, attempt: int) -> bool:
        if attempt >= self.max_retries:
            return False
        if r.status_code in (429, 503, 504):
            return True
        return False

    def _raise_for_status(self, r: httpx.Response) -> None:
        if r.status_code < 400:
            return
        try:
            body = r.json()
            msg = body.get("error", {}).get("message", r.text)
        except Exception:
            msg = r.text or f"HTTP {r.status_code}"

        if r.status_code in (401, 403):
            raise AuthenticationError(msg)
        if r.status_code == 400:
            raise InvalidRequestError(msg)
        if r.status_code == 402:
            raise InsufficientSPUError(msg)
        if r.status_code == 429:
            retry_after = r.headers.get("retry-after")
            try:
                retry_after = float(retry_after) if retry_after else None
            except ValueError:
                retry_after = None
            raise RateLimitError(msg, retry_after=retry_after)
        raise APIError(msg, status=r.status_code, body=r.text)

    # ------------------------------------------------------------------
    # Resource: Chat
    # ------------------------------------------------------------------

    class _Chat:
        def __init__(self, client: "Sydear"):
            self._c = client

        def create(
            self,
            *,
            model: str,
            messages: list[dict],
            temperature: Optional[float] = None,
            max_tokens: Optional[int] = None,
            top_p: Optional[float] = None,
            stop: Optional[list[str]] = None,
            **kwargs,
        ):
            """Create a chat completion. Sync.

            Returns a dict with the API response (choices, usage, etc.).
            """
            body = {
                "model": model,
                "messages": messages,
                **({"temperature": temperature} if temperature is not None else {}),
                **({"max_tokens": max_tokens} if max_tokens is not None else {}),
                **({"top_p": top_p} if top_p is not None else {}),
                **({"stop": stop} if stop else {}),
                **kwargs,
            }
            return self._c._request("POST", "/chat/completions", json_body=body).json()

        async def acreate(self, *, model: str, messages: list[dict], **kwargs):
            """Async version of create()."""
            body = {"model": model, "messages": messages, **kwargs}
            r = await self._c._arequest("POST", "/chat/completions", json_body=body)
            return r.json()

        def stream(self, *, model: str, messages: list[dict], **kwargs):
            """Stream chat completion. Yields parsed SSE chunks."""
            body = {"model": model, "messages": messages, "stream": True, **kwargs}
            url = f"{self._c.base_url}/chat/completions"
            headers = {"Authorization": f"Bearer {self._c.api_key}",
                       "Accept": "text/event-stream"}
            with httpx.Client(timeout=self._c.timeout) as c:
                with c.stream("POST", url, json=body, headers=headers) as r:
                    self._c._raise_for_status(r)
                    for line in r.iter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data == "[DONE]":
                                break
                            try:
                                yield json.loads(data)
                            except json.JSONDecodeError:
                                continue

    # ------------------------------------------------------------------
    # Resource: Audio (TTS + STT)
    # ------------------------------------------------------------------

    class _Audio:
        def __init__(self, client: "Sydear"):
            self._c = client

        def speech(
            self,
            *,
            input: str,
            model: str = "sydear-echo",
            voice: str = "default",
            response_format: str = "mp3",
        ) -> bytes:
            """Text-to-Speech. Returns audio bytes."""
            body = {
                "model": model,
                "input": input,
                "voice": voice,
                "response_format": response_format,
            }
            r = self._c._request("POST", "/audio/speech", json_body=body)
            return r.content

        def transcriptions(
            self,
            *,
            file: Union[str, Path, BinaryIO],
            model: str = "sydear-stt-1",
            language: Optional[str] = None,
            response_format: str = "json",
        ) -> Any:
            """Speech-to-Text. Returns parsed response (text or json)."""
            if isinstance(file, (str, Path)):
                file = open(file, "rb")
                close_after = True
            else:
                close_after = False
            try:
                files = {"file": (getattr(file, "name", "audio.mp3"), file, "application/octet-stream")}
                data = {"model": model, "response_format": response_format}
                if language:
                    data["language"] = language
                r = self._c._request("POST", "/audio/transcriptions", files=files, data=data)
                if response_format == "text":
                    return r.text
                return r.json()
            finally:
                if close_after:
                    file.close()

    # ------------------------------------------------------------------
    # Resource: Images
    # ------------------------------------------------------------------

    class _Images:
        def __init__(self, client: "Sydear"):
            self._c = client

        def generate(
            self,
            *,
            prompt: str,
            model: str = "sydear-galaxy",
            n: int = 1,
            size: str = "1024x1024",
            **kwargs,
        ):
            body = {"model": model, "prompt": prompt, "n": n, "size": size, **kwargs}
            return self._c._request("POST", "/images/generations", json_body=body).json()

        def edit(
            self,
            *,
            image: Union[str, Path, BinaryIO],
            prompt: str,
            model: str = "sydear-galaxy",
            **kwargs,
        ):
            if isinstance(image, (str, Path)):
                image = open(image, "rb")
                close_after = True
            else:
                close_after = False
            try:
                files = {"image": (getattr(image, "name", "image.png"), image, "application/octet-stream")}
                data = {"model": model, "prompt": prompt, **kwargs}
                r = self._c._request("POST", "/images/edits", files=files, data=data)
                return r.json()
            finally:
                if close_after:
                    image.close()

    # ------------------------------------------------------------------
    # Resource: Music
    # ------------------------------------------------------------------

    class _Music:
        def __init__(self, client: "Sydear"):
            self._c = client

        def generate(
            self,
            *,
            prompt: str,
            lyrics: Optional[str] = None,
            model: str = "sydear-supernova",
            **kwargs,
        ):
            body = {"model": model, "prompt": prompt, **kwargs}
            if lyrics:
                body["lyrics"] = lyrics
            return self._c._request("POST", "/music/generations", json_body=body).json()

    # ------------------------------------------------------------------
    # Resource: Videos
    # ------------------------------------------------------------------

    class _Videos:
        def __init__(self, client: "Sydear"):
            self._c = client

        def generate(
            self,
            *,
            prompt: str,
            model: str = "sydear-video-v1",
            **kwargs,
        ):
            body = {"model": model, "prompt": prompt, **kwargs}
            return self._c._request("POST", "/videos/generations", json_body=body).json()

    # ------------------------------------------------------------------
    # Resource: Models
    # ------------------------------------------------------------------

    class _Models:
        def __init__(self, client: "Sydear"):
            self._c = client

        def list(self):
            """List all available aliases."""
            return self._c._request("GET", "/models").json()

    # ------------------------------------------------------------------
    # Resource: Usage / Credits
    # ------------------------------------------------------------------

    class _Usage:
        def __init__(self, client: "Sydear"):
            self._c = client

        def credits(self):
            """Get current SPU balance."""
            return self._c._request("GET", "/credits").json()

        def today(self):
            """Get today's usage summary."""
            return self._c._request("GET", "/usage/today").json()