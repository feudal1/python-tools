#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
嘉立创机电工坊 3D 阅读器
启动:  python serve.py [端口]        默认 8898
打开:  http://127.0.0.1:8898/

接口:
  /api/list?cat=&search=&page=   图纸列表（POST 转发嘉立创 API）
  /api/detail?id=&thumb=         项目详情 + 3D 预览地址 /view3d?access=
  /view3d?access=                Forface 官方嵌入查看器（服务端换 token）
纯标准库。
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8898
JLC = "https://www.jlc-jdgf.com"
FORFACE = "https://viewerkit.forface3d.com"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
ROOT = Path(__file__).resolve().parent
_cache = {}

CAT_LABELS = {
    "2": "设备图纸",
    "3": "外壳图纸",
    "5": "CNC图纸",
    "6": "钣金图纸",
    "7": "型材DIY",
}


def http_json(method, url, payload=None, timeout=30):
    hit = _cache.get((method, url, json.dumps(payload, sort_keys=True) if payload else ""))
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    headers = dict(UA)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    headers["Referer"] = JLC + "/machine"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        obj = json.load(r)
    _cache[(method, url, json.dumps(payload, sort_keys=True) if payload else "")] = (time.time(), obj)
    if len(_cache) > 120:
        _cache.pop(next(iter(_cache)))
    return obj


def decode_next_chunks(html):
    out = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,"((?:\\.|[^"\\])*)"\]\)', html):
        try:
            out.append(json.loads('"' + m.group(1) + '"'))
        except Exception:
            pass
    return "\n".join(out)


def extract_json_object_after(text, key):
    key_at = text.find(f'"{key}"')
    if key_at < 0:
        return None
    start = text.find(":", key_at) + 1
    while start < len(text) and text[start].isspace():
        start += 1
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def fetch_drawing_detail(resource_id):
    req = urllib.request.Request(JLC + f"/machine-detail/{urllib.parse.quote(resource_id)}", headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    decoded = decode_next_chunks(html)
    raw = extract_json_object_after(decoded, "drawingDetailInfo")
    if not raw:
        raise RuntimeError("详情页里没有解析到图纸数据")
    return json.loads(raw)


def fetch_preview_token(file_access_id):
    u = JLC + "/api/cgi/fa-club/file/ns/3d-preview?fileAccessId=" + urllib.parse.quote(file_access_id)
    data = http_json("GET", u)
    if not data.get("success") or not data.get("data"):
        raise RuntimeError(data.get("message") or "嘉立创没有返回 3D 预览 token")
    return str(data["data"])


def collect_files(detail):
    files = []
    m3d = detail.get("model3DFile") or {}
    if m3d.get("fileName"):
        files.append({"name": m3d["fileName"], "size": "3D 模型"})
    for lst in (
        detail.get("assemblyFileList") or [],
        detail.get("attachmentFileList") or [],
    ):
        if isinstance(lst, dict):
            lst = [lst]
        for it in lst:
            if isinstance(it, dict) and it.get("fileName"):
                files.append({"name": it["fileName"], "size": "文件"})
    comp = detail.get("componentFileInfo")
    if isinstance(comp, dict) and comp.get("fileName"):
        files.append({"name": comp["fileName"], "size": "零件"})
    elif isinstance(comp, list):
        for it in comp:
            if isinstance(it, dict) and it.get("fileName"):
                files.append({"name": it["fileName"], "size": "零件"})
    bom = detail.get("bomFile")
    if isinstance(bom, dict) and bom.get("fileName"):
        files.append({"name": bom["fileName"], "size": "BOM"})
    return files


def collect_images(detail, thumb=""):
    imgs = []
    if thumb:
        imgs.append(thumb)
    d2 = detail.get("draw2DImage")
    if isinstance(d2, str) and d2.startswith("http") and d2 not in imgs:
        imgs.append(d2)
    elif isinstance(d2, dict):
        u = d2.get("url") or d2.get("fileUrl") or ""
        if u.startswith("http") and u not in imgs:
            imgs.append(u)
    return imgs


def viewer_html(token):
    tok = json.dumps(token)
    return f"""<!DOCTYPE html><html lang="zh-CN"><head>
<meta charset="utf-8"><title>3D 预览</title>
<style>html,body,{{margin:0;height:100%;overflow:hidden;background:#0d0f12}}</style>
</head><body>
<iframe id="v" src="{FORFACE}/embedded" style="width:100%;height:100%;border:0"></iframe>
<script>
var tokenKey = {tok};
function boot() {{
  var fr = document.getElementById('v');
  fr.contentWindow.postMessage({{
    options: {{ download: false, showShare: false, hideWebsite: true }},
    tokenKey: tokenKey
  }}, "{FORFACE}");
}}
document.getElementById('v').addEventListener('load', boot);
setTimeout(boot, 1200);
</script></body></html>"""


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
        self._send(json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8", code)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                self._send((ROOT / "index.html").read_bytes())
            elif u.path == "/api/list":
                self.api_list(q)
            elif u.path == "/api/detail":
                self.api_detail(q)
            elif u.path == "/view3d":
                self.api_view3d(q)
            else:
                self._send("404", "text/plain", 404)
        except Exception as e:
            self._json({"error": str(e)}, 502)

    def api_list(self, q):
        cat = q.get("cat", ["2"])[0] or "2"
        search = q.get("search", [""])[0]
        page = max(1, int(q.get("page", ["1"])[0] or "1"))
        data = http_json("POST", JLC + "/api/cgi/fa-club/ns/draw/list/search", {
            "pageNum": page,
            "pageSize": 20,
            "keyword": search,
            "categoryType": cat,
            "categoryBizKey": "",
            "orderColumnFlag": 0,
        })
        if not data.get("success") or not data.get("data"):
            raise RuntimeError(data.get("message") or "列表请求失败")
        block = data["data"]
        items = []
        for it in block.get("list") or []:
            items.append({
                "id": str(it.get("resourceBizKey") or ""),
                "title": str(it.get("drawTitle") or "未命名图纸"),
                "thumb": str(it.get("drawImageUrl") or ""),
                "soft": CAT_LABELS.get(str(it.get("categoryFirstLevelCode")), "开源图纸"),
                "date": f"下载{it.get('downloadCount', 0)} · 阅读{it.get('readCount', 0)}",
            })
        items = [x for x in items if x["id"]]
        self._json({"items": items, "page": page, "total": block.get("total", 0)})

    def api_detail(self, q):
        rid = q.get("id", [""])[0].strip()
        thumb = q.get("thumb", [""])[0].strip()
        if not rid:
            return self._json({"error": "bad id"}, 400)
        detail = fetch_drawing_detail(rid)
        m3d = detail.get("model3DFile") or {}
        access = m3d.get("fileSystemAccessId") or m3d.get("fileAccessId") or ""
        author = detail.get("author") or {}
        author_name = author.get("nickName") or author.get("userName") or ""
        out = {
            "id": rid,
            "title": detail.get("drawTitle") or "",
            "soft": detail.get("categoryName") or CAT_LABELS.get(str(detail.get("categoryFirstLevelCode")), ""),
            "summary": detail.get("drawSummary") or "",
            "upload": "",
            "author": author_name,
            "gold": 0,
            "view3d": f"/view3d?access={urllib.parse.quote(str(access))}" if access else "",
            "images": collect_images(detail, thumb),
            "files": collect_files(detail),
        }
        self._json(out)

    def api_view3d(self, q):
        access = q.get("access", [""])[0].strip()
        if not access:
            return self._send("missing access", "text/plain", 400)
        token = fetch_preview_token(access)
        self._send(viewer_html(token))


if __name__ == "__main__":
    print("机电工坊3D阅读器  http://127.0.0.1:%d/  (组网/局域网同端口可达)" % PORT)
    ThreadingHTTPServer(("", PORT), H).serve_forever()