"""Create a Unicode long-text fixture without shell code-page conversion."""
import os
from pathlib import Path

folder = Path(os.environ['TEMP']) / 'wechat-background-acceptance'
folder.mkdir(exist_ok=True)
body = '[后台长文本验收]\n' + '\n'.join(
    f'{i:03d} 行：中文、English、数字123；队列应保持顺序，正文不要截断。'
    for i in range(1, 61)
) + '\n[长文本结束]'
(folder / 'long.txt').write_text(body, encoding='utf-8')
print(len(body))
