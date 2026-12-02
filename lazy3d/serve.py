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




# ---------- lzcap: FeudalWorld 抓取模式（URL 带 #lzcap 才启动） ----------
# 钩 WebGL：模型数据内嵌在 eDrawings 查看器里，唯一出口是绘制缓冲。
# 抓全后把三角形重组成 GLB，连同画布截图 postMessage 给父窗口（FeudalWorld）。
LZCAP = r"""
<script>
(function () {
  if (location.hash.indexOf('lzcap') < 0) return;
  var cap = { nextId: 1, bufs: new Map(), draws: [] };
  window.__lzCap = cap;

  function patchProto(proto) {
    if (!proto || proto.__lzPatched) return;
    proto.__lzPatched = true;
    var o = {};
    ['bindBuffer','bufferData','bufferSubData','vertexAttribPointer','drawElements','drawArrays',
     'useProgram','enableVertexAttribArray','disableVertexAttribArray','bindVertexArray'].forEach(function (k) { o[k] = proto[k]; });
    proto.bindBuffer = function (t, b) { (this.__lzBind = this.__lzBind || {})[t] = b; return o.bindBuffer.call(this, t, b); };
    proto.bufferData = function (t, d) {
      try {
        var b = this.__lzBind && this.__lzBind[t];
        if (b) {
          if (!b.__lzId) b.__lzId = cap.nextId++;
          if (typeof d === 'number') cap.bufs.set(b.__lzId, { bytes: new Uint8Array(d) });
          else if (d) cap.bufs.set(b.__lzId, { bytes: new Uint8Array(d.buffer || d, d.byteOffset || 0, d.byteLength !== undefined ? d.byteLength : d) });
        }
      } catch (_) {}
      return o.bufferData.apply(this, arguments);
    };
    if (o.bufferSubData) proto.bufferSubData = function (t, off, d) {
      var b = this.__lzBind && this.__lzBind[t];
      if (b && b.__lzId) {
        var e = cap.bufs.get(b.__lzId);
        var src = null;
        try { src = d ? new Uint8Array(d.buffer || d, d.byteOffset || 0, d.byteLength !== undefined ? d.byteLength : d.byteLength) : null; } catch (_) {}
        if (e && e.bytes && src) {
          if (off + src.length > e.bytes.length) {
            // 分配池不够大（subData 超出 bufferData 声明）就扩容，别把异常抛回查看器
            var g = new Uint8Array(off + src.length);
            g.set(e.bytes);
            e.bytes = g;
          }
          try { e.bytes.set(src, off); } catch (_) {}
        }
      }
      return o.bufferSubData.apply(this, arguments);
    };
    var vaos = new WeakMap(), DEF = {};
    function vaoOf(ctx) { return ctx.__lzVao ? (vaos.get(ctx.__lzVao) || (vaos.set(ctx.__lzVao, {}), vaos.get(ctx.__lzVao))) : DEF; }
    proto.vertexAttribPointer = function (i, size, type, norm, stride, off) {
      vaoOf(this)['a' + i] = { buf: (this.__lzBind || {})[34962], size: size, type: type, stride: stride, off: off };
      return o.vertexAttribPointer.apply(this, arguments);
    };
    proto.enableVertexAttribArray = function (i) { vaoOf(this)['e' + i] = 1; return o.enableVertexAttribArray.call(this, i); };
    proto.disableVertexAttribArray = function (i) { vaoOf(this)['e' + i] = 0; return o.disableVertexAttribArray.call(this, i); };
    if (o.bindVertexArray) proto.bindVertexArray = function (v) { this.__lzVao = v; return o.bindVertexArray.call(this, v); };
    proto.drawElements = function (mode, count, type, off) {
      var st = vaoOf(this), attribs = {};
      for (var k in st) if (k[0] === 'a' && st['e' + k.slice(1)]) attribs[k.slice(1)] = st[k];
      cap.draws.push({ mode: mode, count: count, type: type, off: off, ib: this.__lzBind && this.__lzBind[34963], attribs: attribs });
      return o.drawElements.apply(this, arguments);
    };
    proto.drawArrays = function (mode, first, count) {
      var st = vaoOf(this), attribs = {};
      for (var k in st) if (k[0] === 'a' && st['e' + k.slice(1)]) attribs[k.slice(1)] = st[k];
      cap.draws.push({ mode: mode, count: count, type: 0, off: first, ib: null, attribs: attribs });
      return o.drawArrays.apply(this, arguments);
    };
  }
  patchProto(window.WebGLRenderingContext && window.WebGLRenderingContext.prototype);
  patchProto(window.WebGL2RenderingContext && window.WebGL2RenderingContext.prototype);

  // 截图：包 RAF，在一帧绘制完成后抓画布像素
  var lastShot = null, wantShot = false;
  var raf = window.requestAnimationFrame;
  window.requestAnimationFrame = function (cb) {
    return raf.call(window, function (t) {
      var r = cb(t);
      if (wantShot) {
        var cv = document.querySelector('canvas.webviewer-canvas') || document.querySelector('canvas');
        if (cv) { try { lastShot = cv.toDataURL('image/png'); } catch (_) {} }
      }
      return r;
    });
  };

  function buildGLB() {
    var tri = cap.draws.filter(function (d) { return d.mode === 4; });
    var uniq = new Map();
    tri.forEach(function (d) {
      var pa = d.attribs['0'];
      var key = (d.ib && d.ib.__lzId) + '|' + (pa && pa.buf && pa.buf.__lzId) + '|' + (pa && pa.off) + '|' + d.count;
      if (!uniq.has(key)) uniq.set(key, d);
    });
    var ds = Array.from(uniq.values());
    // 第一遍：包围盒（确定缩放/居中）
    var mn = [1e18, 1e18, 1e18], mx = [-1e18, -1e18, -1e18];
    function eachPos(d, cb) {
      var pa = d.attribs['0'];
      if (!pa || !pa.buf) return;
      var ib = cap.bufs.get(d.ib && d.ib.__lzId), vb = cap.bufs.get(pa.buf.__lzId);
      if (!ib || !ib.bytes || !vb || !vb.bytes) return;
      var idx;
      try { idx = d.type === 5125 ? new Uint32Array(ib.bytes.buffer, ib.bytes.byteOffset + d.off, d.count) : new Uint16Array(ib.bytes.buffer, ib.bytes.byteOffset + d.off, d.count); }
      catch (e) { return; }
      var dv = new DataView(vb.bytes.buffer);
      for (var i = 0; i < d.count; i++) {
        var o = vb.bytes.byteOffset + pa.off + idx[i] * pa.stride;
        if (o < 0 || o + 12 > vb.bytes.buffer.byteLength) continue;
        cb(dv, o, idx[i]);
      }
    }
    ds.forEach(function (d) {
      var i = 0;
      eachPos(d, function (dv, o) {
        if (i++ % 4) return; // 抽样求包围盒
        for (var j = 0; j < 3; j++) { var f = dv.getFloat32(o + j * 4, true); if (f < mn[j]) mn[j] = f; if (f > mx[j]) mx[j] = f; }
      });
    });
    var cx = (mn[0] + mx[0]) / 2, cz = (mn[2] + mx[2]) / 2, by = mn[1];
    var maxDim = Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]) || 1;
    var scale = 60 / maxDim; // 归一化到 60 单位，落地居中
    // 第二遍：逐 draw 顶点重映射合并
    var pos = [], indices = [], norm = [];
    var posArr = [], nrmArr = [], idxArr = [];
    var vTotal = 0, iTotal = 0;
    var chunks = [];
    ds.forEach(function (d) {
      var pa = d.attribs['0'], na = d.attribs['2'];
      if (!pa || !pa.buf) return;
      var ib = cap.bufs.get(d.ib && d.ib.__lzId), vb = cap.bufs.get(pa.buf.__lzId);
      if (!ib || !ib.bytes || !vb || !vb.bytes) return;
      var idx;
      try { idx = d.type === 5125 ? new Uint32Array(ib.bytes.buffer, ib.bytes.byteOffset + d.off, d.count) : new Uint16Array(ib.bytes.buffer, ib.bytes.byteOffset + d.off, d.count); }
      catch (e) { return; }
      var dv = new DataView(vb.bytes.buffer);
      var remap = new Map(), lv = [], li = [], ln = [];
      for (var i = 0; i < d.count; i++) {
        var vi = idx[i], ni = remap.get(vi);
        if (ni === undefined) {
          var o = vb.bytes.byteOffset + pa.off + vi * pa.stride;
          if (o < 0 || o + 12 > vb.bytes.buffer.byteLength) continue;
          ni = lv.length / 3;
          remap.set(vi, ni);
          lv.push((dv.getFloat32(o, true) - cx) * scale, (dv.getFloat32(o + 4, true) - by) * scale, (dv.getFloat32(o + 8, true) - cz) * scale);
          if (na && na.buf === pa.buf) {
            var no = vb.bytes.byteOffset + na.off + vi * na.stride;
            if (no >= 0 && no + 12 <= vb.bytes.buffer.byteLength) {
              ln.push(dv.getFloat32(no, true), dv.getFloat32(no + 4, true), dv.getFloat32(no + 8, true));
            } else ln.push(0, 1, 0);
          }
        }
        li.push(ni);
      }
      chunks.push({ v: lv, n: ln, i: li });
    });
    for (var ci = 0; ci < chunks.length; ci++) {
      var ch = chunks[ci];
      var base = vTotal;
      posArr.push(new Float32Array(ch.v));
      if (ch.n.length) nrmArr.push(new Float32Array(ch.n));
      var ii = new Uint32Array(ch.i.length);
      for (var k = 0; k < ch.i.length; k++) ii[k] = ch.i[k] + base;
      idxArr.push(ii);
      vTotal += ch.v.length / 3;
      iTotal += ii.length;
    }
    function cat(arrays) {
      var len = arrays.reduce(function (a, b) { return a + b.length; }, 0);
      var out = new arrays[0].constructor(len), o = 0;
      arrays.forEach(function (a) { out.set(a, o); o += a.length; });
      return out;
    }
    var P = cat(posArr), I = cat(idxArr);
    var N = nrmArr.length === posArr.length ? cat(nrmArr) : null;
    var binParts = [P.buffer, I.buffer];
    if (N) binParts.push(N.buffer);
    var binLen = P.byteLength + I.byteLength + (N ? N.byteLength : 0);
    var pad = (4 - (binLen % 4)) % 4;
    var accessors = [
      { bufferView: 0, componentType: 5126, count: vTotal, type: 'VEC3', min: [mn[0] - cx, mn[1] - by, mn[2] - cz].map(function (v) { return v * scale; }), max: [mx[0] - cx, mx[1] - by, mx[2] - cz].map(function (v) { return v * scale; }) },
      { bufferView: 1, componentType: 5125, count: iTotal, type: 'SCALAR' }
    ];
    var bufferViews = [
      { buffer: 0, byteOffset: 0, byteLength: P.byteLength },
      { buffer: 1, byteOffset: P.byteLength, byteLength: I.byteLength }
    ];
    var attrs = { POSITION: 0 };
    if (N) {
      attrs.NORMAL = 2;
      accessors.push({ bufferView: 2, componentType: 5126, count: vTotal, type: 'VEC3' });
      bufferViews.push({ buffer: 2, byteOffset: P.byteLength + I.byteLength, byteLength: N.byteLength });
    }
    var json = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }], meshes: [{ primitives: [{ attributes: attrs, indices: 1 }] }], accessors: accessors, bufferViews: bufferViews, buffers: [{ byteLength: binLen + pad }] };
    var jstr = JSON.stringify(json);
    while (jstr.length % 4) jstr += ' ';
    var jbuf = new TextEncoder().encode(jstr);
    var total = 12 + 8 + jbuf.length + 8 + binLen + pad;
    var glb = new DataView(new ArrayBuffer(total));
    var off = 0;
    glb.setUint32(off, 0x46546C67, true); off += 4;
    glb.setUint32(off, 2, true); off += 4;
    glb.setUint32(off, total, true); off += 4;
    glb.setUint32(off, jbuf.length, true); off += 4;
    glb.setUint32(off, 0x4E4F534A, true); off += 4;
    new Uint8Array(glb.buffer).set(jbuf, off); off += jbuf.length;
    glb.setUint32(off, binLen + pad, true); off += 4;
    glb.setUint32(off, 0x004E4942, true); off += 4;
    var u8 = new Uint8Array(glb.buffer);
    u8.set(new Uint8Array(P.buffer), off); off += P.byteLength;
    u8.set(new Uint8Array(I.buffer), off); off += I.byteLength;
    if (N) { u8.set(new Uint8Array(N.buffer), off); off += N.byteLength; }
    return { glb: glb.buffer, verts: vTotal, tris: iTotal / 3 };
  }

  // 等绘制量稳定（模型加载完成）再导出
  var lastN = -1, stable = 0, t0 = Date.now();
  var timer = setInterval(function () {
    var n = cap.draws.filter(function (d) { return d.mode === 4; }).length;
    if (n === lastN) stable++; else { stable = 0; lastN = n; }
    if ((stable >= 4 && n > 20) || Date.now() - t0 > 240000) {
      clearInterval(timer);
      try {
        wantShot = true;
        setTimeout(function () {
          try {
            var r = buildGLB();
            parent.postMessage({ type: 'lzcap', glb: r.glb, verts: r.verts, tris: r.tris, png: lastShot }, '*');
          } catch (e) { parent.postMessage({ type: 'lzcap', error: String(e) }, '*'); }
        }, 800);
      } catch (e) { parent.postMessage({ type: 'lzcap', error: String(e) }, '*'); }
    }
  }, 1500);
  // 心跳，父窗口可显示进度
  setInterval(function () {
    parent.postMessage({ type: 'lzcap-tick', draws: cap.draws.length }, '*');
  }, 2000);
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
            elif u.path.startswith("/lazy/") or u.path.startswith("/template2/"):
                # 查看器会相对拉 html.lazystones.com 的共享资源（engine.wasm、模型数据等），全路径透传
                self.proxy3d(u.path)
            else:
                self._send("404", "text/plain", 404)
        except Exception as e:
            self._json({"error": str(e)}, 502)

    def api_list(self, q):
        cat = q.get("cat", [""])[0]
        search = q.get("search", [""])[0]
        page = q.get("page", ["1"])[0]
        params = []
        if cat:
            params.append("category_type=" + urllib.parse.quote(cat))
        if search:
            params.append("search=" + urllib.parse.quote(search))
        if page and page != "1":
            params.append("page=" + urllib.parse.quote(page))
        url = WWW + "/project" + (("?" + "&".join(params)) if params else "")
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
            # LZCAP 注到 <head> 最前：心跳在百 MB 文档解析期间就开始跳，且先于查看器脚本装好 WebGL 钩子
            head_at = text.find("<head>")
            if head_at >= 0:
                text = text[:head_at + 6] + LZCAP + text[head_at + 6:]
            else:
                text = LZCAP + text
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
