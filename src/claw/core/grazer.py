from __future__ import annotations

import asyncio
import importlib.util
import random
import time

from ..sources import rss_items, bilibili_material
from ..contracts import stable_id


class Grazer:
    def __init__(self, config, store, rng=None):
        self.config, self.store = config, store
        self.rng = rng or random.SystemRandom()
        source = config.root / 'plugins/hot-topics/hot_core.py'
        spec = importlib.util.spec_from_file_location('claw_hot_core', source)
        self.hot = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.hot)

    def choose(self, items, interests=(), limit=10):
        blocked = self.config.section('grazer').get('block_keywords', [])
        unique = {}
        for item in items:
            if not item.get('title') or any(w in item['title'] for w in blocked):
                continue
            key = stable_id(item['title'], item.get('url', ''))
            unique[key] = {**item, 'source_id': key}
        ranked, other = [], []
        for item in unique.values():
            (ranked if item.get('domain') in interests or any(w in item['title'] for w in interests) else other).append(item)
        random_count = max(1, round(limit * self.config.section('grazer')['random_quota']))
        cross = self.rng.sample(other, min(random_count, len(other)))
        preferred = ranked[:limit-len(cross)]
        rest = [x for x in other if x not in cross]
        selected = preferred + cross + rest[:max(0, limit-len(cross)-len(preferred))]
        self.store.audit('grazing_selection', {'count': len(selected), 'cross_domain': len(cross),
                                              'domains': [x.get('domain', 'general') for x in selected]})
        return selected

    async def collect(self, interests=()):
        settings = self.config.section('grazer')
        items = []
        for platform in settings.get('hot_platforms', []):
            try:
                raw = await asyncio.to_thread(self.hot.fetch_platform, platform,
                                              settings.get('hot_api_urls'), 5)
                items.extend({**x, 'domain': platform, 'source': 'hot-topics'} for x in raw)
            except Exception as exc:
                self.store.audit('source_failure', {'source': platform, 'error_type': type(exc).__name__})
        for url in settings.get('rss_urls', []):
            try:
                items.extend({**x, 'domain': 'rss', 'source': 'rss'} for x in await rss_items(url))
            except Exception as exc:
                self.store.audit('source_failure', {'source': 'rss', 'error_type': type(exc).__name__})
        for url in settings.get('video_urls', []):
            try:
                items.append({**await bilibili_material(url), 'domain': 'video', 'source': 'video'})
            except Exception as exc:
                self.store.audit('source_failure', {'source': 'video', 'error_type': type(exc).__name__})
        return self.choose(items, interests, settings.get('batch_size', 10))
