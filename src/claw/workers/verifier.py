from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from .workspace import inside


class Verifier:
    def __init__(self, workspace, timeout=60):
        self.workspace = Path(workspace)
        self.timeout = timeout

    async def verify(self, intent, result, created_at=0):
        evidence, errors = [], []
        if not intent.acceptance_criteria:
            return {'passed': False, 'evidence': [], 'errors': ['no objective acceptance criteria']}
        for criterion in intent.acceptance_criteria:
            try:
                criterion.validate()
                if criterion.kind == 'test':
                    command = list(criterion.command)
                    # Commands are argument arrays. No shell, no string interpolation.
                    if command[:3] not in [['python', '-m', 'pytest'], ['python', '-m', 'unittest']]:
                        raise ValueError('test commands must use python -m pytest or unittest')
                    if any(x.startswith(('-p', '--override-ini', '--rootdir', '--basetemp')) for x in command[3:]):
                        raise ValueError('unsafe verifier test option')
                    command[0] = sys.executable
                    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in ('TOKEN', 'SECRET', 'API_KEY', 'PASSWORD'))}
                    options = {'creationflags': __import__('subprocess').CREATE_NO_WINDOW} if os.name == 'nt' else {}
                    process = await asyncio.create_subprocess_exec(*command, cwd=self.workspace, env=env,
                                     stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, **options)
                    try:
                        output, _ = await asyncio.wait_for(process.communicate(), self.timeout)
                    except BaseException:
                        process.kill()
                        await process.wait()
                        raise
                    if process.returncode != 0:
                        raise ValueError('acceptance tests failed')
                    evidence.append({'kind': 'test', 'exit_code': 0, 'output_sha256': hashlib.sha256(output).hexdigest()})
                    continue
                target = inside(self.workspace, criterion.path)
                if not target.is_file() or target.stat().st_size == 0:
                    raise ValueError('missing or empty artifact')
                if target.stat().st_mtime + 2 < created_at:
                    raise ValueError('artifact predates this task')
                if criterion.kind == 'file' and criterion.expected:
                    if criterion.expected not in target.read_text(encoding='utf-8'):
                        raise ValueError('expected content missing')
                if criterion.kind == 'screenshot':
                    from PIL import Image
                    with Image.open(target) as image:
                        image.verify()
                    with Image.open(target) as image:
                        if min(image.size) < 32:
                            raise ValueError('screenshot too small')
                if criterion.kind == 'dom':
                    record = json.loads(target.read_text(encoding='utf-8'))
                    if record.get('captured_at', 0) + 2 < created_at or not record.get('url', '').startswith(('https://','http://')):
                        raise ValueError('DOM evidence is stale or lacks source')
                    if record.get('selectors', {}).get(criterion.expected, 0) < 1:
                        raise ValueError('DOM acceptance selector absent')
                evidence.append({'kind': criterion.kind, 'path': criterion.path,
                                 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
            except Exception as exc:
                errors.append(str(exc)[:300])
        return {'passed': bool(evidence) and not errors, 'evidence': evidence,
                'errors': errors, 'verified_at': time.time()}
