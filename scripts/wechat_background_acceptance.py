"""Explicit opt-in real sends for background sender acceptance.
Run with --send after notifying the operator. No screenshot or target check.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.wechat_sender.wechat_sender_v3 import WeChatSenderV3
from core.wechat_sender import wechat_hook_server as hook
from core.wechat_sender.send_queue import PrioritySendQueue
import requests


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--send',action='store_true')
    args=parser.parse_args()
    if not args.send:
        parser.error('--send is required for real sends')
    config=json.loads(Path('config.json').read_text(encoding='utf-8-sig'))
    target='GDUT SIE Minecraft Public Server'
    idle=config.get('current_wechat') or config.get('current_wx_account')
    sender=WeChatSenderV3({'voice_sender':config.get('voice_sender',{})})
    folder=Path(os.environ['TEMP'])/'wechat-background-acceptance'
    results=[]
    queue=PrioritySendQueue(idle_grace_seconds=2)
    restored=threading.Event()
    def on_idle():
        start=time.perf_counter()
        ok=sender.switch_chat(idle)
        results.append({'kind':'idle_restore','target':idle,'ok':ok,
                        'seconds':round(time.perf_counter()-start,3),
                        'foreground':sender.native.u.GetForegroundWindow()})
        restored.set()
    queue.set_idle_callback(on_idle)
    hook._send_queue=queue
    hook.WeChatHookHandler._sender=sender
    server=hook.PersistentHTTPServer(('127.0.0.1',0),hook.WeChatHookHandler)
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    try:
        start=time.perf_counter()
        response=requests.post(f'http://127.0.0.1:{server.server_port}/wxSend/batch',json={
            'target':target,'recipient_id':'47447788043@chatroom',
            'request_id':'acceptance-'+str(time.time_ns()),
            'operations':[
                {'content':'[后台队列验收] 第一条独立消息','preserve_text':True},
                {'content':'[后台队列验收] 第二条独立消息','preserve_text':True},
                {'file':str(folder/'test.mp4')},
            ]},timeout=60)
        results.append({'kind':'http_batch','seconds':round(time.perf_counter()-start,3),
                        'http_status':response.status_code,'result':response.json(),
                        'foreground':sender.native.u.GetForegroundWindow()})
        restored.wait(10)
    finally:
        queue.stop();server.shutdown();server.server_close();worker.join(3)
    (folder/'queue-idle-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
