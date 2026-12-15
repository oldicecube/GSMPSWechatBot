"""Run each retained plugin's offline regression suite in a separate process.

The installed mai-life directory was historically packaged as mailife. Windows
asyncio uses a loopback socketpair internally, which its network-denial fixture
otherwise blocks. Only the stdlib loopback socketpair is supplied here. All
business network connection methods remain under the original test fixture.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import socket
import sys
import types


def local_socketpair_factory():
    connect = socket.socket.connect
    def loopback_socketpair(family=socket.AF_INET, type=socket.SOCK_STREAM, proto=0):
        if family != socket.AF_INET or type != socket.SOCK_STREAM:
            raise ValueError('test harness only implements IPv4 loopback stream socketpairs')
        with socket.socket(family,type,proto) as listener:
            listener.bind(('127.0.0.1',0))
            listener.listen(1)
            client=socket.socket(family,type,proto)
            try:
                connect(client,listener.getsockname())
                server,_=listener.accept()
                return server,client
            except BaseException:
                client.close()
                raise
    return loopback_socketpair


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('suite',choices=['mailife','forward','idle'])
    parser.add_argument('--test-deps',default='C:/MaiWorkspace/tools/claw-test-deps')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    if Path(args.test_deps).is_dir():
        sys.path.insert(0,args.test_deps)
    directory={'mailife':'mai-life','forward':'forward_messages_auto','idle':'idle_proactive_chat'}[args.suite]
    source=root/'plugins'/directory
    sys.path.insert(0,str(source))
    if args.suite=='mailife':
        module=types.ModuleType('mailife')
        module.__path__=[str(source)]
        module.__file__=str(source/'__init__.py')
        sys.modules['mailife']=module
        if os.name=='nt':
            socket.socketpair=local_socketpair_factory()
    import pytest
    return pytest.main([str(source/'tests'),'-q','--tb=short','-o','addopts=','-o','asyncio_default_fixture_loop_scope=function'])


if __name__=='__main__':
    raise SystemExit(main())
