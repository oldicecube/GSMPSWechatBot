from __future__ import annotations

import asyncio
import json
import math
import os
import time
import tomllib

import httpx


class ModelError(RuntimeError):
    pass


class ModelGateway:
    """Direct provider HTTP client. No MaiSaka session or plugin hooks are imported."""
    def __init__(self, config, audit=None):
        self.config = config
        self.audit = audit or (lambda *args: None)
        source = config.path(config.section("models")["source"])
        data = tomllib.loads(source.read_text(encoding="utf-8"))
        self.models = {m['name']: m for m in data['models']}
        self.providers = {p['name']: p for p in data['api_providers']}
        self.routes = data.get('model_task_config', {})
        self.client = httpx.AsyncClient(timeout=config.section('models').get('timeout_seconds', 25),
                                        follow_redirects=False, trust_env=False)
        self.embedding_fingerprint = None
        self._provider_locks = {}
        self._last_request = {}

    def resolve(self, layer):
        selected = self.config.section('models')[layer]
        names = self.routes.get(selected, {}).get('model_list', [selected])
        result = []
        for name in names:
            if name not in self.models:
                raise ModelError('unknown configured model ' + name)
            model = self.models[name]
            provider = self.providers[model['api_provider']]
            if provider.get('enabled', True):
                result.append((model, provider))
        if not result:
            raise ModelError('no enabled models for ' + layer)
        return result

    def headers(self, provider):
        headers = {'Content-Type': 'application/json'}
        if provider.get('auth_type', 'bearer') != 'none':
            key = os.path.expandvars(provider.get('api_key', ''))
            if not key:
                raise ModelError('missing provider API credential')
            headers['Authorization'] = 'Bearer ' + key
        return headers

    async def _post(self, model, provider, route, payload):
        url = provider['base_url'].rstrip('/') + '/' + route
        key = provider['name']
        lock = self._provider_locks.setdefault(key, asyncio.Lock())
        attempts = min(2, max(0, int(provider.get('max_retry', 0)))) + 1
        for attempt in range(attempts):
            try:
                async with lock:
                    minimum = max(0.0, float(provider.get('request_min_interval', 0)))
                    delay = self._last_request.get(key, 0) + minimum - time.monotonic()
                    if delay > 0:
                        await asyncio.sleep(delay)
                    self._last_request[key] = time.monotonic()
                    response = await self.client.post(url, headers=self.headers(provider), json=payload)
                    response.raise_for_status()
                    return response.json()
            except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as exc:
                transient = not isinstance(exc, httpx.HTTPStatusError) or exc.response.status_code in {429,500,502,503,504}
                if not transient or attempt + 1 == attempts:
                    raise
                await asyncio.sleep(min(10, max(0.1, float(provider.get('retry_interval', 1))) * (attempt + 1)))

    async def complete(self, layer, messages, *, json_mode=False, max_tokens=1200):
        errors = []
        import hashlib
        from uuid import uuid4
        from .contracts import json_text
        request_id = 'llm-' + uuid4().hex
        prompt = json_text(messages)
        options = self.config.section('audit')
        evidence = {'request_id': request_id, 'layer': layer, 'sha256': hashlib.sha256(prompt.encode()).hexdigest(),
                    'characters': len(prompt), 'message_count': len(messages)}
        if options.get('capture_prompts', False):
            limit = max(1024, int(options.get('max_capture_chars', 40000)))
            evidence.update(prompt=prompt[:limit], truncated=len(prompt) > limit)
        self.audit('llm_input', evidence)
        for model, provider in self.resolve(layer):
            begin = time.time()
            try:
                # Preserve configured generation controls such as reasoning.enabled=false.
                permitted = {'reasoning', 'reasoning_effort', 'top_p', 'frequency_penalty',
                             'presence_penalty', 'stop', 'seed', 'min_p', 'top_k', 'chat_template_kwargs'}
                payload = {k: v for k, v in model.get('extra_params', {}).items() if k in permitted}
                payload.update({'model': model['model_identifier'], 'messages': messages,
                           'max_tokens': max_tokens, 'temperature': 0.4 if json_mode else 0.65})
                result = await self._post(model, provider, 'chat/completions', payload)
                content = result['choices'][0]['message']['content']
                if not isinstance(content, str) or not content.strip():
                    raise ModelError('empty completion')
                parsed = parse_json(content) if json_mode else content.strip()
                self.audit('llm_request', {'request_id': request_id, 'layer': layer, 'model': model['name'], 'ok': True,
                                           'seconds': round(time.time() - begin, 3)})
                return parsed
            except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError, ModelError) as exc:
                # Provider response bodies can contain private prompts. Never log them.
                errors.append(model['name'] + '/' + type(exc).__name__)
                self.audit('llm_request', {'request_id': request_id, 'layer': layer, 'model': model['name'], 'ok': False,
                                           'error_type': type(exc).__name__,
                                           'status_code': exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None})
        raise ModelError('all configured providers failed ' + ', '.join(errors))

    async def embed(self, text):
        dimension = self.config.section('memory')['embedding_dimension']
        errors = []
        for model, provider in self.resolve('embedding'):
            fingerprint = model['api_provider'] + '/' + model['model_identifier']
            if self.embedding_fingerprint and self.embedding_fingerprint != fingerprint:
                continue  # Equal dimensions do not mean equal embedding spaces.
            try:
                payload = {'model': model['model_identifier'], 'input': [text]}
                if self.config.section('memory').get('send_dimensions', True):
                    payload['dimensions'] = dimension
                result = await self._post(model, provider, 'embeddings', payload)
                vector = result['data'][0]['embedding']
                if not isinstance(vector, list) or len(vector) != dimension:
                    raise ModelError('embedding dimension mismatch')
                if any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in vector):
                    raise ModelError('embedding has nonfinite values')
                if sum(x*x for x in vector) <= 1e-12:
                    raise ModelError('zero embedding')
                self.embedding_fingerprint = fingerprint
                return vector
            except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError, ModelError) as exc:
                errors.append(type(exc).__name__)
        raise ModelError('embedding unavailable ' + ','.join(errors))

    async def close(self):
        await self.client.aclose()


def parse_json(text):
    value = text.strip()
    if value.startswith('```'):
        value = value.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    result = json.loads(value)
    if not isinstance(result, (dict, list)):
        raise ModelError('JSON object or array required')
    return result
