import os, sys, threading
sys.path.insert(0, 'api')
from http.server import ThreadingHTTPServer
import laya
threading.Thread(target=laya.session, daemon=True).start()
ThreadingHTTPServer((os.environ.get('HOST', '0.0.0.0'), int(os.environ.get('PORT', 8080))), laya.handler).serve_forever()
