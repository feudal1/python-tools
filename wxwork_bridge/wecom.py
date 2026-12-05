from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request

LOG = logging.getLogger("wxwork_bridge")

API_BASE = "https://qyapi.weixin.qq.com"


class WeComError(RuntimeError):
    pass


class WeCom:
    """企业微信 API 最小封装：gettoken 缓存 + 微信客服拉取/回复。"""

    def __init__(self, corpid: str, secret: str, timeout: float = 20.0):
        self.corpid = corpid
        self.secret = secret
        self.timeout = timeout
        self._token = ""
        self._token_expire_at = 0.0

    def _http(self, url: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def access_token(self) -> str:
        if self._token and time.time() < self._token_expire_at - 120:
            return self._token
        query = urllib.parse.urlencode({"corpid": self.corpid, "corpsecret": self.secret})
        result = self._http(f"{API_BASE}/cgi-bin/gettoken?{query}")
        if result.get("errcode"):
            raise WeComError(f"gettoken 失败：{result}")
        self._token = result["access_token"]
        self._token_expire_at = time.time() + float(result.get("expires_in", 7200))
        LOG.info("企业微信 access_token 已刷新")
        return self._token

    def _api(self, path: str, payload: dict, *, retry: bool = True) -> dict:
        token = self.access_token()
        url = f"{API_BASE}{path}{'&' if '?' in path else '?'}access_token={urllib.parse.quote(token)}"
        result = self._http(url, payload)
        errcode = result.get("errcode", 0)
        if errcode in (40014, 42001) and retry:
            self._token = ""
            return self._api(path, payload, retry=False)
        if errcode:
            raise WeComError(f"{path} 失败 errcode={errcode}：{result.get('errmsg')}")
        return result

    def kf_accounts(self) -> list[dict]:
        result = self._api("/cgi-bin/kf/account/list", {})
        return list(result.get("account_list") or [])

    def sync_msg(self, cursor: str, open_kfid: str, *, limit: int = 200) -> dict:
        payload: dict = {"open_kfid": open_kfid, "limit": limit}
        if cursor:
            payload["cursor"] = cursor
        return self._api("/cgi-bin/kf/sync_msg", payload)

    def send_text(self, external_userid: str, open_kfid: str, content: str) -> None:
        self._api(
            "/cgi-bin/kf/send_msg",
            {
                "touser": external_userid,
                "open_kfid": open_kfid,
                "msgtype": "text",
                "text": {"content": content},
            },
        )
