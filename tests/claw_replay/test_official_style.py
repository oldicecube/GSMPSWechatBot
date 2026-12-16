"""Pin restored upstream behavior files without importing the legacy runtime."""
import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_COMMIT = 'baf2bc02e723078d108fafbb3353f69c8929f2bc'
FILES = [
  [
    "src/chat/replyer/maisaka_expression_selector.py",
    "d8d78f21795ac62c1a86a43a22b011c0c5c23fc4b1226224cf434f7f69d712c8"
  ],
  [
    "src/chat/replyer/expression_vector_index.py",
    "50d0562bd564b4b2410e3e21c617def07da0208bae3198cda85a9b16da8c8aca"
  ],
  [
    "src/chat/replyer/maisaka_generator_base.py",
    "29afe057df0bc115b4f5a7f1f9f16ab823db74a13d67f285f512dd429000e159"
  ],
  [
    "prompts/zh-CN/expression_evaluation.prompt",
    "1c82474c8fc5cf3678bbcb570bd032d3b049590751b9653020ad1543da8f78d3"
  ],
  [
    "prompts/zh-CN/jargon_compare_inference.prompt",
    "d5902a5478dc564b4353213bcf51161ee112da57aad13c0a652d6f36618f3758"
  ],
  [
    "prompts/zh-CN/jargon_inference_content_only.prompt",
    "faced88ae0a0e60386cb8909be3e246fe17270c2e2ab52272590a611416ab232"
  ],
  [
    "prompts/zh-CN/jargon_inference_with_context.prompt",
    "fdc49d127b07a9d9c1426812afb050f7e572182530a1e002143b0a211a36f647"
  ],
  [
    "prompts/zh-CN/learn_jargon.prompt",
    "7ff47c16b08d10aafa6a449f21e5f29a22470eecce656bf776b1531d88566c65"
  ],
  [
    "prompts/zh-CN/learn_style.prompt",
    "9f323d09bd38e8692242bfef99437e7c499708b557545bc22e13f9f2d28aa2d5"
  ]
]


@pytest.mark.parametrize('relative,expected', FILES)
def test_restored_official_style_bytes(relative, expected):
    # Git may check out CRLF on Windows. Official source content is LF.
    source = (ROOT / relative).read_bytes().replace(b'\r\n', b'\n')
    assert hashlib.sha256(source).hexdigest() == expected
