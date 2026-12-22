"""Local sensor adapter. Queue pre-extracted feature frames before delivery."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import time
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request
from uuid import uuid4

from fusion import analyze
from storage import encode

ROOT = Path(__file__).resolve().parent
# The relay is strictly loopback-only and should not send feature data to system proxies.
http = build_opener(ProxyHandler({}))


class Relay:
    def __init__(self, directory, mode, port):
        directory.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(directory / ('outbox-' + mode + '.sqlite3'))
        self.db.execute('CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY, packet TEXT, result TEXT)')
        self.url = f'http://127.0.0.1:{port}/api/{mode}/frames'

    def enqueue(self, sample):
        if not isinstance(sample, dict):
            raise ValueError('需要 JSON 对象')
        f = sample.get('input', sample)
        result = analyze(f)
        raw = encode(dict(request_id=uuid4().hex, input=f))
        if len(raw.encode()) > 65536:
            raise ValueError('特征包超过 64 KB')
        with self.db:
            self.db.execute('INSERT INTO queue(packet,result) VALUES(?,?)',(raw,encode(result)))
        return result

    def flush(self):
        while row := self.db.execute('SELECT id,packet FROM queue ORDER BY id LIMIT 1').fetchone():
            request = Request(self.url, row[1].encode(), {'Content-Type':'application/json'})
            try:
                with http.open(request,timeout=4) as response:
                    if response.status != 200 or 'revision' not in json.load(response):
                        return False
            except HTTPError as exc:
                print('接口拒绝该数据，保留在队列中', exc.code, file=sys.stderr)
                return False
            except (OSError, ValueError):
                return False
            with self.db:
                self.db.execute('DELETE FROM queue WHERE id=?',(row[0],))
        return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument('file',nargs='?',type=Path,help='JSON 特征文件，省略时只补传队列')
    p.add_argument('--mode',choices=['demo','local'],default='demo')
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--retry',action='store_true',help='连接失败后每 3 秒重试')
    args = p.parse_args()
    relay = Relay(ROOT/'data',args.mode,args.port)
    try:
        if args.file:
            result = relay.enqueue(json.loads(args.file.read_text(encoding='utf-8-sig')))
            print(encode(result),flush=True)
        while not relay.flush():
            print('服务不可用或数据未被接受，特征和判定已保存在本机。',flush=True)
            if not args.retry:
                return 1
            time.sleep(3)
        print('队列已同步')
        return 0
    finally:
        relay.db.close()


if __name__=='__main__':
    sys.exit(main())
