"""Authenticated one-shot HTTP trigger. No publication or paid AI calls."""
import hmac, json, os, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()

def execute_job():
    try:
        p = subprocess.run([sys.executable, str(ROOT / 'runner.py')], cwd=ROOT,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=330, check=False)
        print(json.dumps({'event':'renderer_exit','code':p.returncode}), flush=True)
    except (OSError, subprocess.TimeoutExpired):
        print('{"event":"renderer_failed"}', flush=True)
    finally:
        LOCK.release()

def configured():
    a = os.environ.get('SOCIAL_RENDER_TRIGGER_TOKEN','')
    b = os.environ.get('SOCIAL_RENDERER_TOKEN','')
    return len(a)>=32 and len(b)>=32 and not hmac.compare_digest(a,b)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Connection','close')
        self.end_headers()
        self.wfile.write(body)
        self.close_connection=True
    def do_GET(self):
        if self.path == '/health':
            self.reply(200, {'service':'bor-social-renderer','status':'online'})
        else: self.reply(404, {'error':'not_found'})
    def do_POST(self):
        if self.path != '/run': return self.reply(404, {'error':'not_found'})
        if not configured(): return self.reply(503, {'error':'disabled'})
        a = self.headers.get('Authorization','')
        if len(a)>1024 or not hmac.compare_digest(a.encode(),('Bearer '+os.environ['SOCIAL_RENDER_TRIGGER_TOKEN']).encode()):
            return self.reply(401, {'error':'unauthorized'})
        if self.headers.get('Content-Length','0')!='0' or self.headers.get('Transfer-Encoding'):
            return self.reply(400, {'error':'no_body_allowed'})
        if not LOCK.acquire(blocking=False): return self.reply(409, {'error':'job_in_progress'})
        try: threading.Thread(target=execute_job,daemon=True).start()
        except RuntimeError:
            LOCK.release();return self.reply(503, {'error':'start_failed'})
        self.reply(202, {'status':'accepted','publish':False})

if __name__=='__main__':
    ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),Handler).serve_forever()
