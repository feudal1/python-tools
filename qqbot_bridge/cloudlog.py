"""QQ 聊天记录云同步（电脑端 ↔ 手机 APK 共用一份 InfinityFree 记录）。

- HTTP：https://feudal.ifree.page/qqbot/api.php（站点有 iFastNet 的 aes.js 反爬，这里自己解 __test）
- 本机到该域名的国际路由经常不通，所以读取支持 FTP 兜底（ts-assistant 的老经验）
"""
from __future__ import annotations

import io
import json
import random
import re
import time
from typing import Any

import requests

_CHALLENGE_RE = re.compile(r'toNumbers\("([a-fA-F0-9]+)"\)')

DEFAULT_FTP_PATH = "/feudal.ifree.page/htdocs/qqbot/messages.json"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


def make_msg(role: str, text: str, device: str = "pc") -> dict[str, Any]:
    now = int(time.time() * 1000)
    return {
        "id": f"{device}-{now}-{random.randrange(1 << 30):x}",
        "ts": now,
        "role": "assistant" if role == "assistant" else "user",
        "text": text,
        "device": device,
    }


class CloudLog:
    def __init__(
        self,
        base_url: str,
        key: str,
        *,
        device: str = "pc",
        ftp_host: str = "",
        ftp_user: str = "",
        ftp_pass: str = "",
        ftp_path: str = DEFAULT_FTP_PATH,
        log=None,
    ) -> None:
        self.base_url = (base_url or "").strip().rstrip("/")
        self.key = (key or "").strip()
        self.device = device
        self.ftp_host = ftp_host
        self.ftp_user = ftp_user
        self.ftp_pass = ftp_pass
        self.ftp_path = ftp_path
        self.cookie = ""
        self.log = log or (lambda *_: None)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Accept": "application/json"})

    @property
    def enabled(self) -> bool:
        return self.base_url.startswith("http") and bool(self.key)

    # ---------- 反爬 ----------

    @staticmethod
    def solve_challenge(text: str) -> str:
        matches = _CHALLENGE_RE.findall(text)
        if len(matches) < 3:
            return ""
        try:
            from Crypto.Cipher import AES

            key = bytes.fromhex(matches[0])
            iv = bytes.fromhex(matches[1])
            data = bytes.fromhex(matches[2])
            cipher = AES.new(key, AES.MODE_CBC, iv=iv)
            out = cipher.decrypt(data)
            pad = out[-1] if out else 0
            if 0 < pad <= 16:
                out = out[:-pad]
            return out.hex()
        except Exception:
            return ""

    def _call(self, method: str, params: dict | None = None, payload: dict | None = None, timeout: int = 30):
        url = self.base_url + "/api.php"
        last_error: Exception | None = None
        for _ in range(2):
            headers = {"Cookie": f"__test={self.cookie}"} if self.cookie else {}
            try:
                if method == "GET":
                    r = self.session.get(url, params=params, headers=headers, timeout=timeout)
                else:
                    r = self.session.post(url, json=payload, headers=headers, timeout=timeout)
            except requests.RequestException as exc:
                last_error = exc
                continue
            if "toNumbers(" in r.text or "aes.js" in r.text:
                solved = self.solve_challenge(r.text)
                if not solved:
                    raise RuntimeError("InfinityFree 反爬挑战解析失败")
                self.cookie = solved
                continue
            return r
        raise RuntimeError(f"云端请求失败：{last_error}")

    # ---------- 读写 ----------

    def fetch(self, limit: int = 200) -> list[dict]:
        r = self._call("GET", params={"key": self.key, "limit": max(1, min(500, limit))})
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"云端错误：{data.get('error') or r.text[:120]}")
        return list(data.get("items") or [])

    def push(self, items: list[dict]) -> int:
        if not self.enabled or not items:
            return -1
        r = self._call("POST", payload={"key": self.key, "items": items})
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"云端错误：{data.get('error') or r.text[:120]}")
        return int(data.get("count", -1))

    def heartbeat(self, note: str = "pc") -> bool:
        if not self.enabled:
            return False
        r = self._call("POST", payload={"key": self.key, "beat": note})
        return r.ok

    def fetch_via_ftp(self, limit: int = 200) -> list[dict]:
        import ftplib

        if not (self.ftp_host and self.ftp_user and self.ftp_pass):
            raise RuntimeError("没有 FTP 凭据")
        ftp = ftplib.FTP(self.ftp_host, timeout=40)
        ftp.login(self.ftp_user, self.ftp_pass)
        buf = io.BytesIO()
        try:
            ftp.retrbinary("RETR " + self.ftp_path, buf.write)
        finally:
            try:
                ftp.quit()
            except Exception:
                pass
        data = json.loads(buf.getvalue().decode("utf-8") or "[]")
        items = data if isinstance(data, list) else list(data.get("items") or [])
        return items[-max(1, limit):]

    def read(self, limit: int = 200) -> tuple[list[dict], str]:
        """读最近记录，返回 (items, "http"|"ftp")。HTTP 不通时用 FTP。"""
        try:
            return self.fetch(limit), "http"
        except Exception as exc:
            self.log(f"HTTP 读取失败（{exc}），改用 FTP")
            if self.ftp_host:
                return self.fetch_via_ftp(limit), "ftp"
            raise


def render_html(items: list[dict], title: str = "QQ 聊天记录") -> str:
    def esc(s: str) -> str:
        return (
            str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        )

    def when(ts: int) -> str:
        if not ts:
            return ""
        t = time.localtime(ts / 1000)
        if time.strftime("%Y-%m-%d", t) == time.strftime("%Y-%m-%d"):
            return time.strftime("%H:%M", t)
        return time.strftime("%m-%d %H:%M", t)

    rows = []
    for m in items:
        role = "assistant" if m.get("role") == "assistant" else "user"
        device = {"pc": "电脑", "phone": "手机"}.get(str(m.get("device") or ""), "")
        who = ("我（机器人）" if role == "assistant" else "先生") + (f" · {device}" if device else "")
        rows.append(
            f'<div class="row {role}"><div><div class="who">{esc(who)} {esc(when(int(m.get("ts") or 0)))}</div>'
            f'<div class="bubble">{esc(m.get("text") or "")}</div></div></div>'
        )
    body = "\n".join(rows) or '<p class="empty">还没有记录</p>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<style>
:root{{color-scheme:dark}}body{{margin:0;background:#12141a;color:#e8eaf0;font:15px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}}
main{{max-width:820px;margin:0 auto;padding:18px 12px 60px}}
.row{{display:flex;margin:10px 0}} .row.user{{justify-content:flex-end}}
.who{{font-size:11px;color:#8a93a6;margin:0 6px 3px}} .row.user .who{{text-align:right}}
.bubble{{max-width:720px;padding:9px 13px;border-radius:14px;white-space:pre-wrap;word-break:break-word}}
.assistant .bubble{{background:#1d2330;border:1px solid #2a3242;border-bottom-left-radius:4px}}
.user .bubble{{background:#2d5bd6;border-bottom-right-radius:4px}}
h1{{font-size:16px;margin:0 0 14px}} .empty{{color:#7f8798}}
</style></head><body><main>
<h1>{esc(title)}</h1>
{body}
</main></body></html>
"""
