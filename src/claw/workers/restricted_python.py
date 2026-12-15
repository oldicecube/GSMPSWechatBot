import importlib.util
import sys
import types
from pathlib import Path

from .workspace import inside


def load_appcontainer(repo):
    # Load the standalone sandbox implementation without importing plugin.py or its SDK.
    path = Path(repo) / 'plugins/restricted_python/appcontainer.py'
    package = types.ModuleType('_claw_sandbox')
    package.__path__ = [str(path.parent)]
    sys.modules.setdefault('_claw_sandbox', package)
    spec = importlib.util.spec_from_file_location('_claw_sandbox.appcontainer', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RestrictedPythonWorker:
    def __init__(self, config):
        self.config = config
        self.module = load_appcontainer(config.root)

    async def execute(self, task_id, intent):
        code = intent.payload.get('code', '')
        result = await self.module.run_program_async(code, self.config.path('data/claw/appcontainer'))
        if not result.get('success'):
            raise RuntimeError('AppContainer execution failed ' + str(result.get('error', 'unknown'))[:400])
        artifacts = []
        for item in result.get('artifacts', []):
            destination = inside(self.config.workspace, 'projects/' + task_id + '/' + item['name'])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(item['text'], encoding='utf-8')
            artifacts.append(str(destination.relative_to(self.config.workspace)))
        return {'executor': 'restricted_python', 'isolation': result.get('isolation'),
                'stdout': result.get('output', result.get('stdout', '')), 'artifacts': artifacts,
                'code_sha256': result.get('code_sha256')}
