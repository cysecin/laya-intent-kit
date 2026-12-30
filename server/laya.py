"""Laya for Compare: one sentence and its topic in, one share per need out. Nothing a visitor writes is stored or logged."""
import json, os, threading, time
from http.server import BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, 'model.onnx')          # swap this one file for a better Laya
LIMIT, WINDOW, MAX_CHARS = 30, 600, 400           # questions per visitor in ten minutes, on one instance
TICK = float(os.environ.get('LAYA_TICK', '0.16')) # a need is ticked from this share on (chosen on the check set)
TOPICS = json.load(open(os.path.join(HERE, 'topics.json'), encoding='utf-8'))
_lock, _seen, _s = threading.Lock(), {}, None


def session():
    global _s
    with _lock:
        if _s is None:
            import onnxruntime as ort
            from tokenizers import Tokenizer
            o = ort.SessionOptions()
            o.intra_op_num_threads = max(1, min(4, os.cpu_count() or 1))
            o.enable_cpu_mem_arena = False
            _s = (ort.InferenceSession(MODEL, o, providers=['CPUExecutionProvider']), Tokenizer.from_file(os.path.join(HERE, 'tokenizer.json')))
    return _s


def ask(topic, text):
    import numpy as np
    s, tok = session()
    enc = lambda x: tok.encode(x.replace('[MASK]', ' '), add_special_tokens=False).ids
    cls, sep, mask = (tok.token_to_id(x) for x in ('[CLS]', '[SEP]', '[MASK]'))
    opts = [[mask] + enc(' ' + x)[:48] for x in topic['t']]
    ids = [cls] + enc('choice question: What matters most to this person in ' + topic['n'].lower() + '?') + [sep]
    marks = []
    for o in opts:
        marks.append(len(ids))
        ids += o
    ids += [sep]
    ids = ids + enc(text)[:640 - len(ids) - 1] + [sep]
    y = s.run(None, {'ids': np.array([ids]), 'mk': np.array(marks)})[0]
    p = np.exp(y - y.max())
    return (p / p.sum()).tolist()


def allowed(ip, now):
    with _lock:
        if len(_seen) > 5000:
            _seen.clear()
        a = [t for t in _seen.get(ip, []) if now - t < WINDOW]
        ok = len(a) < LIMIT
        _seen[ip] = a + [now] if ok else a
    return ok


class handler(BaseHTTPRequestHandler):
    def say(self, code, body):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Robots-Tag', 'noindex')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):  # wakes the model while the visitor is still typing
        session()
        self.say(200, {'ok': True})

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length') or 0)
            d = json.loads(self.rfile.read(n)) if 0 < n <= 4000 else {}
            topic, text = TOPICS.get(d.get('c')), d.get('q')
            text = ' '.join(text.split())[:MAX_CHARS] if isinstance(text, str) else ''
        except Exception:
            return self.say(400, {'error': 'bad request'})
        if not topic or len(text) < 3:
            return self.say(400, {'error': 'bad request'})
        ip = (self.headers.get('x-vercel-forwarded-for') or self.headers.get('x-forwarded-for') or self.client_address[0]).split(',')[0].strip()
        if not allowed(ip, time.time()):
            return self.say(429, {'error': 'too many'})
        try:
            p = ask(topic, text)
        except Exception:
            return self.say(500, {'error': 'not available'})
        order = sorted(range(len(p)), key=lambda i: -p[i])
        self.say(200, {'needs': [topic['k'][i] for i in order if p[i] >= TICK][:4], 'share': {k: round(v, 3) for k, v in zip(topic['k'], p)}})
