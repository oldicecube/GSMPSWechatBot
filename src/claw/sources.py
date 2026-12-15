from __future__ import annotations

import asyncio
import ipaddress
import socket
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import httpx


def validate_public_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('only public HTTP sources are supported')
    for record in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80)):
        ip = ipaddress.ip_address(record[4][0])
        if not ip.is_global:
            raise ValueError('private network source is blocked')


async def fetch_public(url, *, as_json=False):
    # Redirects are revalidated. Response size is bounded before parsing.
    async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False) as client:
        for _ in range(4):
            await asyncio.to_thread(validate_public_url, url)
            async with client.stream('GET', url, headers={'User-Agent': 'Claw/2.0'}) as response:
                if response.is_redirect:
                    from urllib.parse import urljoin
                    url = urljoin(url, response.headers['location'])
                    continue
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 2_000_000:
                        raise ValueError('source exceeds size limit')
                if as_json:
                    import json
                    return json.loads(body)
                return body.decode('utf-8', errors='replace')
        raise ValueError('source redirect limit exceeded')


async def rss_items(url):
    root = ET.fromstring(await fetch_public(url))
    items = []
    for element in list(root.findall('.//item')) + list(root.findall('.//{http://www.w3.org/2005/Atom}entry')):
        def text(name):
            return element.findtext(name) or element.findtext('{http://www.w3.org/2005/Atom}' + name) or ''
        link = text('link')
        if not link:
            node = element.find('{http://www.w3.org/2005/Atom}link')
            link = node.get('href', '') if node is not None else ''
        items.append({'title': text('title')[:300], 'url': link,
                      'excerpt': (text('description') or text('summary'))[:1200]})
    return items[:40]


async def bilibili_material(url):
    import re
    from urllib.parse import urlencode
    match = re.search(r'BV[0-9A-Za-z]{10}', url)
    if not match:
        raise ValueError('Bilibili video material requires a BV identifier')
    info = await fetch_public('https://api.bilibili.com/x/web-interface/view?' + urlencode({'bvid': match[0]}), as_json=True)
    if info.get('code') != 0:
        raise ValueError('video metadata unavailable')
    data = info['data']
    result = {'title': data['title'], 'url': url, 'description': data.get('desc', '')[:1200],
              'subtitles': [], 'hot_comments': [], 'unavailable': []}
    try:
        player = await fetch_public('https://api.bilibili.com/x/player/v2?' + urlencode({'aid': data['aid'], 'cid': data['cid']}), as_json=True)
        subtitles = player.get('data', {}).get('subtitle', {}).get('subtitles', [])
        if subtitles:
            subtitle_url = subtitles[0]['subtitle_url']
            if subtitle_url.startswith('//'):
                subtitle_url = 'https:' + subtitle_url
            caption = await fetch_public(subtitle_url, as_json=True)
            result['subtitles'] = [x.get('content', '')[:180] for x in caption.get('body', [])][:24]
        else:
            result['unavailable'].append('subtitles')
    except Exception:
        result['unavailable'].append('subtitles')
    try:
        comments = await fetch_public('https://api.bilibili.com/x/v2/reply?' + urlencode({'type': 1, 'oid': data['aid'], 'sort': 2, 'ps': 10}), as_json=True)
        result['hot_comments'] = [x['content']['message'][:500] for x in (comments.get('data') or {}).get('replies', []) or []][:10]
        if not result['hot_comments']:
            result['unavailable'].append('comments')
    except Exception:
        result['unavailable'].append('comments')
    return result
