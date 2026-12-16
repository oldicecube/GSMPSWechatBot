from __future__ import annotations

import json
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ClawConfig:
    root: Path
    values: dict
    local: dict

    @classmethod
    def load(cls, filename: str | Path = "config/claw_config.toml", root: Path | None = None):
        root = (root or Path(__file__).resolve().parents[2]).resolve()
        path = Path(filename)
        values = tomllib.loads((path if path.is_absolute() else root / path).read_text(encoding="utf-8"))
        local_path = root / values.get("local_config", "config.json")
        local = json.loads(local_path.read_text(encoding="utf-8")) if local_path.exists() else {}
        cfg = cls(root, values, local)
        cfg.validate()
        return cfg

    def path(self, value: str) -> Path:
        p = Path(os.path.expandvars(value)).expanduser()
        return p.resolve() if p.is_absolute() else (self.root / p).resolve()

    def section(self, name: str) -> dict:
        return self.values.get(name, {})

    def validate(self):
        if self.values.get("version") != 2:
            raise ValueError("unsupported Claw config version")
        plan = self.section("planning")
        if not 30 <= plan.get("horizon_minutes", 0) <= 90:
            raise ValueError("planning horizon must be 30-90 minutes")
        if not 1 <= plan.get("max_active_obsessions", 0) <= 3:
            raise ValueError("at most three active obsessions")
        if self.section("grazer").get("random_quota") != 0.2:
            raise ValueError("cross-domain exploration quota must be 20 percent")
        for key in ("decision_energy_cost", "task_energy_cost", "rest_energy_recovery"):
            value = plan.get(key, 0)
            if not isinstance(value, (int, float)) or not 0 <= value <= 1:
                raise ValueError(key + " must be between zero and one")
        for layer in ("decision", "renderer", "embedding"):
            if not self.section("models").get(layer):
                raise ValueError("missing model route " + layer)
        if self.section("memory").get("allow_metadata_only", False):
            raise ValueError("Claw forbids metadata-only embedding fallback")

    @property
    def workspace(self) -> Path:
        return self.path(self.section("computer")["workspace"])

    def trusted_identity(self) -> dict:
        """Only operator configuration supplies names. Ignore learned styles and chat text."""
        bot_file = self.root / 'config/bot_config.toml'
        bot = tomllib.loads(bot_file.read_text(encoding='utf-8')).get('bot', {}) if bot_file.exists() else {}
        identity = self.section('identity')
        name = str(identity.get('canonical_name') or bot.get('nickname') or 'Claw').strip()
        aliases = identity.get('aliases', bot.get('alias_names', []))
        if not isinstance(aliases, list) or not all(isinstance(x, str) for x in aliases):
            raise ValueError('identity aliases must be a list of strings')
        return {'canonical_name': name, 'aliases': list(dict.fromkeys(x.strip() for x in aliases if x.strip()))}

    def identities(self) -> set[str]:
        values = set(str(x) for x in self.section("l1").get("self_ids", ()))
        configured = self.local.get("llm", {}).get("bot_wxids", [])
        values.update([configured] if isinstance(configured, str) else map(str, configured))
        for field in ("myWxid",):
            if self.local.get("weflow", {}).get(field):
                values.add(str(self.local["weflow"][field]))
        for field in ("current_wx_account", "current_wechat"):
            candidate = str(self.local.get(field) or '')
            # UI idle destinations may be display names. They are not sender identities.
            if candidate.startswith('wxid_'):
                values.add(candidate)
        # Account IDs can be adapter-suffixed. Canonicalization lives in L1.
        bot_cfg = self.root / "config/bot_config.toml"
        if bot_cfg.exists():
            bot = tomllib.loads(bot_cfg.read_text(encoding="utf-8")).get("bot", {})
            for field in ("qq_account", "wxid", "account_id"):
                if bot.get(field):
                    values.add(str(bot[field]))
        return values
