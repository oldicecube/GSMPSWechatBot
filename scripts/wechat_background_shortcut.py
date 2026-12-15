"""Switch WeChat by background shortcuts without reading the result."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.wechat_sender.wechat_sender_v3 import WeChatSenderV3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    args = parser.parse_args()
    if not args.group.strip() or len(args.group) > 256 or any(ord(c) < 32 for c in args.group):
        parser.error('Group must be nonempty, without control characters, at most 256 characters')
    sender = WeChatSenderV3()
    ok = sender.search_group(args.group)
    print(json.dumps({'ok': ok, 'target_verified': False, 'error': sender.last_error}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
