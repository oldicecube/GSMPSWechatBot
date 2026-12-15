"""Validate transport payloads before the serialized UI transaction starts."""
from dataclasses import dataclass
import math
import uuid
from pathlib import Path

from .file_down import download_file, download_voice_file, is_in_voice_temp_dir
from .mention_markup import parse_and_resolve_mentions, resolve_native_segments


@dataclass
class PreparedSend:
    kind: str
    target: str
    content: object
    extra: object = None
    display: str = ''
    owned_path: str | None = None

    def execute(self, sender):
        if self.kind == 'text':
            ok = sender.send_text(self.content, self.target)
        elif self.kind == 'mentions':
            ok = sender.send_text_with_mentions(self.content, self.target)
        elif self.kind == 'file':
            ok = sender.send_file(self.content, self.target)
        else:
            duration, start = self.extra
            ok = sender.send_voice(self.content, self.target, duration, start)
        return {'ok': bool(ok), 'display_content': self.display,
                'delivery': dict(getattr(sender, 'last_receipt', {})),
                'error': None if ok else getattr(sender, 'last_error', None) or 'send failed'}

    def cleanup(self):
        if self.owned_path:
            Path(self.owned_path).unlink(missing_ok=True)


def prepare_send(data):
    if not isinstance(data, dict):
        raise ValueError('Each operation must be an object')
    target = data.get('target')
    if not isinstance(target, str) or not target.strip() or len(target) > 256:
        raise ValueError('target must be a nonempty conversation name, at most 256 characters')
    if any(ord(c) < 32 for c in target):
        raise ValueError('target contains control characters')
    kinds = [k for k in ('content', 'file', 'voice') if data.get(k) not in (None, '')]
    if len(kinds) != 1:
        raise ValueError('Exactly one of content, file or voice is required')
    kind = kinds[0]
    content = data[kind]
    if not isinstance(content, str):
        raise ValueError(f'{kind} must be a string')
    if kind == 'content':
        if len(content) > 100000 or '\0' in content:
            raise ValueError('Text too long or contains NUL')
        plan = resolve_native_segments(data['native_segments'], data.get('group_id') or target, content) if 'native_segments' in data else (
            None if data.get('preserve_text') is True and data.get('resolve_mentions') is not True
            else parse_and_resolve_mentions(content, data.get('group_id') or target))
        if plan:
            segments, display = plan
            return PreparedSend('mentions', target, segments, display=display)
        return PreparedSend('text', target, content, display=content)
    duration, start = None, None
    if kind == 'voice':
        if data.get('duration') is not None:
            duration = float(data['duration'])
            if not math.isfinite(duration) or not 0 < duration <= 60:
                raise ValueError('duration must be within (0, 60]')
        if data.get('start') is not None:
            start = float(data['start'])
            if not math.isfinite(start) or start < 0:
                raise ValueError('start must be nonnegative')
    remote = content.startswith(('https://', 'http://'))
    if remote:
        local = download_voice_file(content, prefix='send_' + uuid.uuid4().hex) if kind == 'voice' else download_file(content, unique=True)
    else:
        local = str(Path(content).resolve())
    if not Path(local).is_file():
        raise ValueError(f'{kind} file does not exist')
    # Only delete downloads owned by this request, never caller-owned files.
    owned = local if remote and (kind == 'file' or is_in_voice_temp_dir(local)) else None
    return PreparedSend(kind, target, local, (duration, start), owned_path=owned)
