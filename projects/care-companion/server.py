"""伴我童行 — loopback-only server, Python 3.10+."""
import argparse
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from urllib.request import build_opener, ProxyHandler
from threading import Timer
import webbrowser

from storage import Store, encode

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
STATIC = {
    'index.html','style.css','app.js','icons.js','player.js','trends.js','bunny.png',
    'nursery.png','logo.svg','motion.js','motion.css','detector.js','pose-worker.js',
    'trajectories.js','pose/vision_bundle.mjs','pose/pose_landmarker_lite.task',
    'pose/wasm/vision_wasm_internal.js','pose/wasm/vision_wasm_internal.wasm',
    'pose/wasm/vision_wasm_nosimd_internal.js','pose/wasm/vision_wasm_nosimd_internal.wasm',
}
MIME = {'.js':'text/javascript','.mjs':'text/javascript','.wasm':'application/wasm',
        '.css':'text/css','.svg':'image/svg+xml','.task':'application/octet-stream'}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if args and str(args[1] if len(args)>1 else '').startswith('5'):
            super().log_message(fmt,*args)

    def send(self, data, code=200, mime='application/json; charset=utf-8', attachment=''):
        raw = data if isinstance(data, bytes) else encode(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store' if not mime.startswith('image/') else 'private, max-age=3600')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; worker-src 'self'; script-src 'self' 'wasm-unsafe-eval'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'")
        if attachment:
            self.send_header('Content-Disposition',f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self, post):
        self.connection.settimeout(25)
        host = self.headers.get('Host','')
        if host not in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}') or (
                self.headers.get('Origin') not in (None, 'http://'+host)) or self.headers.get('Sec-Fetch-Site') == 'cross-site' and self.headers.get('Sec-Fetch-Mode') != 'navigate':
            return self.send({'error':'仅限本机同源访问'},403)
        url = urlsplit(self.path)
        if not post:
            if url.path == '/api/health':
                return self.send(dict(app='banwo-kids',ok=True))
            name = url.path.strip('/') or 'index.html'
            if name in STATIC:
                mime = MIME.get(Path(name).suffix)
                return self.send((WEB/name).read_bytes(),mime=mime or mimetypes.guess_type(name)[0])
        parts = url.path.split('/')
        if len(parts) == 4 and parts[1]=='api' and parts[2] in self.server.stores:
            store, action = self.server.stores[parts[2]], parts[3]
            if post:
                size = int(self.headers.get('Content-Length','0'))
                if self.headers.get_content_type() != 'application/json' or not 0 < size <= 65536:
                    return self.send({'error':'请传入 64 KB 以内的 JSON'},400)
                data = json.loads(self.rfile.read(size))
                response = store.write(action,data)
                return self.send(response if action == 'frames' else store.snapshot())
            if action == 'state':
                version = parse_qs(url.query).get('after',[''])[0]
                if version and not store.watch(version):
                    return self.send(b'',204)
                return self.send(store.snapshot())
            if action == 'export':
                return self.send(store.snapshot(True),attachment='banwo-'+parts[2]+'.json')
        self.send({'error':'没有找到该资源'},404)

    def run_route(self, post):
        try:
            self.handle_request(post)
        except (ValueError, OverflowError, RecursionError) as exc:
            self.send({'error':str(exc)},400)
        except (ConnectionError, TimeoutError):
            pass
        except Exception:
            self.send({'error':'本地服务异常，请检查终端日志'},500)
            raise

    def do_GET(self):
        self.run_route(False)

    def do_POST(self):
        self.run_route(True)


class LocalServer(ThreadingHTTPServer):
    # Windows otherwise allows two processes to bind to the same address.
    allow_reuse_address = os.name != 'nt'


def make_server(directory, port):
    directory.mkdir(parents=True,exist_ok=True)
    server = LocalServer(('127.0.0.1', port), Handler)
    server.stores = {name: Store(directory/(name+'.sqlite3'),name=='demo') for name in ('demo','local')}
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--stop', action='store_true')
    parser.add_argument('--data',type=Path,default=ROOT/'data')
    args=parser.parse_args()
    url=f'http://127.0.0.1:{args.port}/'
    signal = args.data / f'stop-{args.port}'
    if args.stop:
        if args.data.is_dir():
            signal.touch()
        return
    try:
        server=make_server(args.data,args.port)
    except OSError:
        if args.open:
            with build_opener(ProxyHandler({})).open(url+'api/health',timeout=2) as check:
                if json.load(check).get('app')=='banwo-kids':
                    webbrowser.open(url)
                    return
        raise
    print('伴我童行  '+url+'   按 Ctrl+C 停止服务', flush=True)
    initial = signal.stat().st_mtime_ns if signal.exists() else None
    server.timeout = .5
    if args.open:
        Timer(.4,webbrowser.open,args=(url,)).start()
    with server:
        try:
            while not signal.exists() or signal.stat().st_mtime_ns == initial:
                server.handle_request()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    main()
