"""Bounded file logs, plus structured startup evidence in the private state directory."""
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(config, *, filename="runtime.log"):
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s')
    if not root.handlers:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        root.addHandler(console)
    destination = config.path('logs/claw') / filename
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not any(isinstance(h, RotatingFileHandler) and Path(h.baseFilename) == destination for h in root.handlers):
        options = config.section('audit')
        handler = RotatingFileHandler(destination, maxBytes=int(options.get('log_max_bytes', 2*1024*1024)),
                                      backupCount=int(options.get('log_backups', 3)), encoding='utf-8')
        handler.setFormatter(formatter)
        root.addHandler(handler)
    # HTTP request URLs may include provider-specific credentials. Status and duration
    # are recorded by ModelGateway without request headers or URL query strings.
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)


def save_preflight(config, result):
    destination = config.path('data/claw/preflight-latest.json')
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(destination)
    return destination
