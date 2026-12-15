from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict
from pathlib import Path

from ..core.state import ComputerSnapshot
from .workspace import inside, prepare_workspace


class SelfPCWorker:
    def __init__(self, config, store):
        self.config, self.store = config, store
        self.playwright = self.context = self.bridge = None
        self._lock = asyncio.Lock()

    async def _public_route(self, route):
        from ..sources import validate_public_url
        try:
            await asyncio.to_thread(validate_public_url, route.request.url)
        except Exception:
            await route.abort('blockedbyclient')
            return
        await route.continue_()

    async def browser(self):
        if self.context is None:
            from playwright.async_api import async_playwright
            prepare_workspace(self.config.workspace)
            self.playwright = await async_playwright().start()
            executable = self.config.section('computer').get('chrome_executable') or None
            self.context = await self.playwright.chromium.launch_persistent_context(
                str(self.config.workspace / 'chrome-profile'), executable_path=executable,
                channel=None if executable else 'chrome',
                headless=self.config.section('computer').get('headless', True),
                args=['--remote-debugging-port=' + str(self.config.section('computer')['cdp_port'])],
                accept_downloads=False, service_workers='block', downloads_path=str(self.config.workspace / 'projects'))
            await self.context.route('**/*', self._public_route)
        return self.context

    async def snapshot(self):
        jobs = self.store.rows('SELECT task_id,executor,updated_at FROM jobs')
        pages = self.context.pages if self.context else []
        snapshot = ComputerSnapshot(time.time(), self.context is not None,
                                    pages[-1].url if pages else '', '', jobs)
        self.store.mutate(lambda state: setattr(state, 'computer', asdict(snapshot)))
        return asdict(snapshot)

    async def execute(self, task_id, intent):
        # One persistent desktop owns a single serialized input stream.
        async with self._lock:
            operation = intent.payload.get('operation', 'browser')
            if operation == 'desktop':
                if self.bridge is None:
                    from src.computer.bridge import SandboxBridge
                    from src.agent.config import AgentConfig
                    self.bridge = SandboxBridge(self.config.path('data/claw/computer'), self.config.workspace,
                                                AgentConfig(computer_tools=True, enabled=True))
                result = await self.bridge.perform(intent.payload['actions'], timeout=intent.timeout_seconds)
                while result.get('status') == 'running':
                    result = await self.bridge.poll(result['operation_id'], timeout=20)
                if result.get('status') in {'failed', 'cancelled'}:
                    raise RuntimeError('sandbox desktop operation failed')
                await self.snapshot()
                return result
            context = await self.browser()
            page = await context.new_page()
            artifacts = []
            try:
                url = intent.payload.get('url', '')
                if not url.startswith(('https://', 'http://')):
                    raise ValueError('browser task requires an HTTP URL')
                from ..sources import validate_public_url
                await asyncio.to_thread(validate_public_url, url)
                await page.goto(url, wait_until='domcontentloaded', timeout=45000)
                selectors = intent.payload.get('selectors', [])[:8]
                evidence = {'url': page.url, 'captured_at': time.time(), 'selectors': {}}
                for selector in selectors:
                    evidence['selectors'][selector] = await page.locator(selector).count()
                prefix = 'evidence/' + task_id
                dom = inside(self.config.workspace, prefix + '.json')
                dom.write_text(json.dumps(evidence, ensure_ascii=False), encoding='utf-8')
                screenshot = inside(self.config.workspace, prefix + '.png')
                await page.screenshot(path=str(screenshot), full_page=True)
                artifacts = [str(dom.relative_to(self.config.workspace)), str(screenshot.relative_to(self.config.workspace))]
                await self.snapshot()
                self.store.mutate(lambda state: state.computer.update(screenshot_path=str(screenshot)))
                return {'executor': 'self_pc', 'artifacts': artifacts, 'url': page.url}
            finally:
                await page.close()

    async def close(self):
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        if self.bridge:
            # Preserve the sandbox session and mapped workspace for restoration.
            await self.bridge.detach()
