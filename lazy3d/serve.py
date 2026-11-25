#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
懒石网 3D 阅读器
启动:  python serve.py [端口]        默认 8897
打开:  http://127.0.0.1:8897/  （绑定 0.0.0.0，组网/局域网同端口可达）

接口:
  /api/list?cat=&search=&page=   懒石图纸列表(分类/搜索/翻页)
  /api/detail?id=                项目详情: 金币/软件/文件列表/平面图/3D视图地址
  /view3d/<path>                 代理 html.lazystones.com 的 eDrawings 查看器,
                                 HTML 注入「右键拖拽缩放」脚本, 其余资源透传
纯标准库, 无第三方依赖。
"""
import gzip
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8897
WWW = "https://www.lazystones.com"
STATIC_HOST = "https://html.lazystones.com"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    # CDN 缓存的 gzip 变体可能无视此声明照样回 gzip，下面按 Content-Encoding/魔数兜底解压
    "Accept-Encoding": "identity",
}
ROOT = Path(__file__).resolve().parent
_cache = {}          # url -> (ts, (ctype, body))
CACHE_TTL = 300


def http_get(url, timeout=30):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        ctype = r.headers.get("Content-Type", "application/octet-stream").split(";")[0]
        enc = (r.headers.get("Content-Encoding") or "").lower()
    # html.lazystones.com 的 eDrawings 查看器（几十 MB html）CDN 常回 gzip 字节：
    # 不解压当文本透传会在 iframe 里打出一屏乱码
    if "gzip" in enc or body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    _cache[url] = (time.time(), (ctype, body))
    if len(_cache) > 200:
        _cache.pop(next(iter(_cache)))
    return ctype, body


# ---------- 列表解析 ----------

def parse_list(html):
    items = []
    pat = re.compile(
        r'href="https://www\.lazystones\.com/project/(\d+)"[^>]*>\s*'
        r'<img class="img" src="([^"]+)"[^>]*alt="([^"]*)"', re.S)
    for m in pat.finditer(html):
        pid, thumb, title = m.group(1), m.group(2), m.group(3)
        blk = html[m.end():m.end() + 3000]
        gold = re.search(r'gold_coin">\s*(\d+)', blk)
        soft = re.search(r'con-t">\s*([^<]+)', blk)
        date = re.search(r'date">\s*([^<]+)', blk)
        t2 = re.search(r'title ellipsis1">\s*([^<]+)', blk)
        items.append({
            "id": pid,
            "title": (t2.group(1) if t2 else title).strip(),
            "thumb": thumb,
            "gold": int(gold.group(1)) if gold else 0,
            "soft": soft.group(1).strip() if soft else "",
            "date": date.group(1).strip() if date else "",
        })
    return items


def parse_detail(html):
    title = re.search(r'<h1 class="title">([^<]+)', html)
    gold = (re.search(r'data-download-cost="(\d+)"', html)
            or re.search(r'所需金币：\s*</span>\s*(\d+)', html))
    soft = re.search(r'软件版本：\s*</span>\s*([^<]+)', html)
    upload = re.search(r'上传时间：\s*</span>\s*([^<]+)', html)
    author = re.search(r'发布者.*?engineer/\d+"[^>]*>\s*([^<]+?)\s*<', html, re.S)

    view3d = ""
    m = re.search(r'<iframe[^>]*id="modeleview"[^>]*>', html)
    if m:
        d = re.search(r'data-src="([^"]+)"', m.group(0))
        view3d = d.group(1) if d else ""

    images = []
    for u in re.findall(
            r'https://html\.lazystones\.com/lazy/\d+/image/[A-Za-z0-9%_().\-]+',
            html):
        if u not in images:
            images.append(u)

    files = []
    fl = re.search(r'id="view3".*?</table>', html, re.S)
    if fl:
        for r in re.finditer(
                r'<tr><td>\d+</td><td[^>]*>([^<]+)</td><td[^>]*>([^<]+)</td></tr>',
                fl.group(0)):
            files.append({"name": r.group(1).strip(), "size": r.group(2).strip()})

    return {
        "title": title.group(1).strip() if title else "",
        "gold": int(gold.group(1)) if gold else 0,
        "soft": soft.group(1).strip() if soft else "",
        "upload": upload.group(1).strip() if upload else "",
        "author": author.group(1).strip() if author else "",
        "view3d": view3d,
        "images": images,
        "files": files,
    }


# ---------- 注入 eDrawings 的右键缩放脚本 ----------

INJECT = r"""
<script>
/* lazy3d inject: 右键拖拽 = 缩放。
   eDrawings 右键本身绑了平移，且 Chrome 对同一次拖拽会同时发
   pointer* 和兼容性 mouse* 两套事件流——必须全部拦掉，原生动作才不会跑。 */
(function () {
  if (window.__lazy3dZoom) return; window.__lazy3dZoom = 1;
  var STEP = 8;                    // 每拖动 8px 触发一格滚轮缩放
  var usePointer = !!window.PointerEvent;
  var down = false, lastY = 0, acc = 0;
  function cv() {
    return document.querySelector('canvas.webviewer-canvas')
        || document.querySelector('canvas');
  }
  function zoom(dir, x, y) {
    var t = cv(); if (!t) return;
    var ev = new WheelEvent('mousewheel', {
      deltaY: dir > 0 ? -120 : 120, deltaX: 0,
      clientX: x, clientY: y, bubbles: true, cancelable: true
    });
    try { Object.defineProperty(ev, 'wheelDelta',  { value: dir * 120 }); } catch (_) {}
    try { Object.defineProperty(ev, 'wheelDeltaY', { value: dir * 120 }); } catch (_) {}
    t.dispatchEvent(ev);
  }
  function kill(e) { e.preventDefault(); e.stopPropagation(); }

  // 原生右键菜单 + 右键平移，统统在捕获阶段掐死
  addEventListener('contextmenu', function (e) { kill(e); }, true);

  ['pointerdown', 'mousedown'].forEach(function (type) {
    addEventListener(type, function (e) {
      if (e.button !== 2) return;
      down = true; lastY = e.clientY; acc = 0;
      kill(e);
    }, true);
  });

  ['pointermove', 'mousemove'].forEach(function (type) {
    addEventListener(type, function (e) {
      if (!down) return;
      if ((e.buttons & 2) === 0) { down = false; return; }  // 键已在窗外松开
      kill(e);
      // pointer+mouse 会各发一次，只在当前使用的事件族上累积位移
      if ((type === 'pointermove') !== usePointer) return;
      acc += e.clientY - lastY; lastY = e.clientY;
      while (acc >= STEP)  { zoom(-1, e.clientX, e.clientY); acc -= STEP; }
      while (acc <= -STEP) { zoom( 1, e.clientX, e.clientY); acc += STEP; }
    }, true);
  });

  ['pointerup', 'mouseup'].forEach(function (type) {
    addEventListener(type, function (e) {
      if (e.button === 2) { down = false; kill(e); }
    }, true);
  });

  ['auxclick', 'click', 'dblclick', 'dragstart'].forEach(function (type) {
    addEventListener(type, function (e) {
      if (e.button === 2 || type === 'dragstart') kill(e);
    }, true);
  });

  addEventListener('blur', function () { down = false; });

  var tip = document.createElement('div');
  tip.textContent = '右键拖拽 = 缩放';
  tip.style.cssText = 'position:fixed;top:8px;left:8px;z-index:99999;'
    + 'background:rgba(0,0,0,.65);color:#fff;font:12px/1.6 sans-serif;'
    + 'padding:2px 10px;border-radius:10px;pointer-events:none;'
    + 'transition:opacity 1s;opacity:1';
  document.documentElement.appendChild(tip);
  setTimeout(function () { tip.style.opacity = '0'; }, 3500);
  setTimeout(function () { tip.remove(); }, 5000);
})();
</script>
"""


# ---------- HTTP 服务 ----------

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _send(self, body, ctype="text/html; charset=utf-8", code=200):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(json.dumps(obj, ensure_ascii=False),
                   "application/json; charset=utf-8", code)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/" or u.path == "/index.html":
                self._send((ROOT / "index.html").read_bytes())
            elif u.path == "/api/list":
                self.api_list(q)
            elif u.path == "/api/detail":
                self.api_detail(q)
            elif u.path.startswith("/view3d/"):
                self.proxy3d(u.path[len("/view3d"):])
            else:
                self._send("404", "text/plain", 404)
        except Exception as e:
            self._json({"error": str(e)}, 502)

    def api_list(self, q):
        cat = q.get("cat", [""])[0]
        search = q.get("search", [""])[0]
        page = q.get("page", ["1"])[0]
        url = WWW + "/project?x=1"
        if cat:
            url += "&category_type=" + urllib.parse.quote(cat)
        if search:
            url += "&search=" + urllib.parse.quote(search)
        if page and page != "1":
            url += "&page=" + urllib.parse.quote(page)
        _, body = http_get(url)
        self._json({"items": parse_list(body.decode("utf-8", "replace")),
                    "page": int(page)})

    def api_detail(self, q):
        pid = q.get("id", [""])[0]
        if not pid.isdigit():
            return self._json({"error": "bad id"}, 400)
        _, body = http_get(WWW + "/project/" + pid)
        d = parse_detail(body.decode("utf-8", "replace"))
        d["id"] = pid
        self._json(d)

    def proxy3d(self, upath):
        url = STATIC_HOST + upath
        ctype, body = http_get(url, timeout=60)
        if "html" in ctype or upath.lower().endswith((".html", ".htm")):
            text = body.decode("utf-8", "replace")
            if "</body>" in text:
                text = text.replace("</body>", INJECT + "</body>", 1)
            else:
                text += INJECT
            self._send(text, "text/html; charset=utf-8")
        else:
            self._send(body, ctype)


if __name__ == "__main__":
    print("懒石3D阅读器  http://127.0.0.1:%d/  (组网/局域网同端口可达)" % PORT)
    ThreadingHTTPServer(("", PORT), H).serve_forever()
