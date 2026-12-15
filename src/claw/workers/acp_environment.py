"""Whitelist the local Codex provider, without inheriting plugins, hooks or MCP."""
import json
import os
import tomllib
from pathlib import Path


def provider_settings():
    home = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
    source = home/'config.toml'
    data = tomllib.loads(source.read_text(encoding='utf-8')) if source.exists() else {}
    provider = data.get('model_provider', 'openai')
    settings = data.get('model_providers', {}).get(provider, {})
    selected = {k:v for k,v in data.items() if k in {'model','model_provider','model_reasoning_effort','model_catalog_json'}}
    if selected.get('model_catalog_json'):
        catalog = Path(selected['model_catalog_json'])
        selected['model_catalog_json'] = str(catalog if catalog.is_absolute() else home/catalog)
    if settings:
        selected['model_providers'] = {provider: settings}
    credential = (home/'auth.json').exists() or bool(os.getenv('CODEX_API_KEY') or os.getenv('OPENAI_API_KEY'))
    credential = credential or bool(settings.get('experimental_bearer_token')) or bool(os.getenv(settings.get('env_key', '__claw_unset__')))
    credential = credential or bool(settings and settings.get('requires_openai_auth') is False and not settings.get('env_key'))
    return selected, bool(credential)


def acp_environment(config):
    selected, _ = provider_settings()
    selected.update({'sandbox_mode':'workspace-write', 'approval_policy':'never', 'mcp_servers':{}, 'plugins':{}, 'sandbox_workspace_write':{'network_access':False}})
    home = config.workspace/'.claw/codex-home'
    home.mkdir(parents=True, exist_ok=True)
    # Secrets remain in process environment, never in tracked Claw configuration.
    return {'NO_BROWSER':'1', 'INITIAL_AGENT_MODE':'workspace-write', 'CODEX_HOME':str(home),
            'CODEX_CONFIG':json.dumps(selected)}
