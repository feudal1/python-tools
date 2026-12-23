"""QQ 群消息收发链路健康自检（2026-12-23）。

背景：2026-12-23 用户反馈「群里怎么不回我消息」，排查发现群消息默认安静攒批，
群主/@机器人这类点名消息也要等满安静窗口才回（已修成点名立即回，普通群友安静
默认 300 秒（5 分钟），见 ``config.py`` 的 ``qq_batch_direct_now`` / ``qq_batch_quiet``）。
为了避免以后再出现「进程在跑但群里没反应」却没人发现，这里给群链路加常设自检：

- 记录最近一次收到群消息、回复成功/失败、派后台任务等待 /push、攒批积压等状态；
- 状态落盘 ``<qqbot_group>/health.json``，进程内每 60 秒自检一次并写日志；
- 本地回传口暴露 ``GET http://127.0.0.1:8795/health``；
- CLI ``python -m qqbot_bridge selfcheck``、外部巡检脚本、服务监控页都读同一份状态。

本模块只做状态记录和判定，不发网络请求、不依赖 botpy，方便单测。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

HEALTH_FILE = "health.json"
# 点名消息（群主/@机器人/@群主）立即回，但模型生成 + 派发可能需要几十秒，留 3 分钟余量
DIRECT_GRACE_SEC = 180.0
# 普通群友消息要等安静窗口，再加 3 分钟模型/派发余量
QUIET_GRACE_SEC = 180.0
# 后台任务超过 45 分钟还没 /push 回传，视为异常（DSH 任务上限一般 30 分钟）
DEFERRED_WARN_SEC = 45 * 60.0
# 攒批超过安静窗口这么多秒还没触发，说明定时器/事件循环可能卡住
PENDING_OVERDUE_SEC = 120.0

RULES = {
    "trigger": "any_member",
    "direct_immediate": ["owner", "at_bot", "at_owner"],
    "quiet_sec": 300,
    "context": ["group_profiles", "recent_group_lines", "batched_messages"],
    "isolated_shared_history": True,
    "deferred_silent_until_push": True,
    "rules_doc": "E:/code/kira-plugins/QQBOT_BRIDGE.md",
}


def _iso(ts: float) -> str:
    if not ts:
        return ""
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(float(ts)))


def _epoch(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        pass
    text = str(value or "").strip()
    if not text:
        return 0.0
    try:
        from datetime import datetime
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def load_health(path: Path | str) -> dict:
    """读取 health.json；不存在/损坏返回空字典。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


class GroupHealth:
    """群消息收发链路状态 + 自检。所有方法线程安全。"""

    def __init__(
        self,
        path: Path | str,
        *,
        group_openid: str = "",
        owner_count: int = 0,
        quiet_sec: float = 300.0,
        direct_now: bool = True,
        profiles: bool = True,
        now=None,
    ) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self._now = now or time.time
        self._state: dict[str, Any] = {}
        previous = load_health(self.path)
        if previous:
            # 跨重启保留最近收发/回传时间，便于发现「重启前有消息没回」
            for key in (
                "createdAt", "restartCount", "lastInboundAt", "lastInboundReason",
                "lastInboundDirect", "unansweredSince", "unansweredReason",
                "lastReplyAt", "lastReplyOk", "lastReplyError", "lastReplyParts",
                "lastReplyLatencyMs", "consecutiveReplyFailures", "lastDeferredAt",
                "awaitingPush", "lastPushAt", "lastPushOk", "lastPushError",
                "consecutivePushFailures", "lastExceptionAt", "lastException",
            ):
                if key in previous:
                    self._state[key] = previous[key]
            for key in (
                "createdAt", "startedAt", "lastInboundAt", "unansweredSince",
                "lastReplyAt", "lastDeferredAt", "lastPushAt", "lastExceptionAt",
                "lastSelfCheckAt",
            ):
                if key in self._state:
                    self._state[key] = _epoch(self._state[key])
        now_ts = float(self._now())
        self._state["createdAt"] = self._state.get("createdAt") or now_ts
        self._state["startedAt"] = now_ts
        self._state["restartCount"] = int(self._state.get("restartCount") or 0) + (
            1 if previous else 0
        )
        self._state.setdefault("lastInboundAt", 0.0)
        self._state.setdefault("lastInboundReason", "")
        self._state.setdefault("lastInboundDirect", False)
        self._state.setdefault("unansweredSince", 0.0)
        self._state.setdefault("unansweredReason", "")
        self._state.setdefault("lastReplyAt", 0.0)
        self._state.setdefault("lastReplyOk", None)
        self._state.setdefault("lastReplyError", "")
        self._state.setdefault("lastReplyParts", 0)
        self._state.setdefault("lastReplyLatencyMs", 0)
        self._state.setdefault("consecutiveReplyFailures", 0)
        self._state.setdefault("lastDeferredAt", 0.0)
        self._state.setdefault("awaitingPush", False)
        self._state.setdefault("lastPushAt", 0.0)
        self._state.setdefault("lastPushOk", None)
        self._state.setdefault("lastPushError", "")
        self._state.setdefault("consecutivePushFailures", 0)
        self._state.setdefault("lastExceptionAt", 0.0)
        self._state.setdefault("lastException", "")
        self._state["pushServer"] = False
        self._state["pendingBatches"] = 0
        self._state["pendingMessages"] = 0
        self._state["oldestPendingSec"] = 0.0
        self._state["lastSelfCheckAt"] = 0.0
        self._state["lastSelfCheckStatus"] = "unknown"
        self._state["selfCheckCount"] = 0
        self._state["warnings"] = []
        self.configure(
            group_openid=group_openid,
            owner_count=owner_count,
            quiet_sec=quiet_sec,
            direct_now=direct_now,
            profiles=profiles,
        )

    # ---------------- 配置元数据 ----------------

    def configure(
        self,
        *,
        group_openid: str | None = None,
        owner_count: int | None = None,
        quiet_sec: float | None = None,
        direct_now: bool | None = None,
        profiles: bool | None = None,
    ) -> None:
        with self._lock:
            if group_openid is not None:
                self._state["groupOpenid"] = str(group_openid or "")
                self._state["groupLocked"] = bool(group_openid)
            if owner_count is not None:
                self._state["ownerCount"] = int(owner_count)
            if quiet_sec is not None:
                self._state["quietSec"] = float(quiet_sec)
            if direct_now is not None:
                self._state["directNow"] = bool(direct_now)
            if profiles is not None:
                self._state["profiles"] = bool(profiles)
            self._state["rules"] = dict(RULES, quiet_sec=float(self._state.get("quietSec", 300)))
            self._persist_locked()

    # ---------------- 事件记录 ----------------

    def mark_inbound(self, reason: str, *, direct: bool = False) -> None:
        with self._lock:
            now = float(self._now())
            self._state["lastInboundAt"] = now
            self._state["lastInboundReason"] = str(reason or "")
            self._state["lastInboundDirect"] = bool(direct)
            if not self._state.get("unansweredSince"):
                self._state["unansweredSince"] = now
                self._state["unansweredReason"] = str(reason or "")
            self._persist_locked()

    def mark_reply(self, ok: bool, *, parts: int = 0, error: str = "",
                   latency_ms: int = 0) -> None:
        with self._lock:
            now = float(self._now())
            self._state["lastReplyAt"] = now
            self._state["lastReplyOk"] = bool(ok)
            self._state["lastReplyError"] = str(error or "")[:300]
            self._state["lastReplyParts"] = int(parts or 0)
            self._state["lastReplyLatencyMs"] = int(latency_ms or 0)
            if ok:
                self._state["unansweredSince"] = 0.0
                self._state["unansweredReason"] = ""
                self._state["consecutiveReplyFailures"] = 0
            else:
                self._state["consecutiveReplyFailures"] = int(
                    self._state.get("consecutiveReplyFailures") or 0
                ) + 1
            self._persist_locked()

    def mark_deferred(self) -> None:
        with self._lock:
            now = float(self._now())
            self._state["lastDeferredAt"] = now
            self._state["awaitingPush"] = True
            self._state["unansweredSince"] = 0.0
            self._state["unansweredReason"] = ""
            self._persist_locked()

    def mark_push(self, ok: bool, *, error: str = "", kind: str = "text") -> None:
        with self._lock:
            now = float(self._now())
            self._state["lastPushAt"] = now
            self._state["lastPushOk"] = bool(ok)
            self._state["lastPushError"] = str(error or "")[:300]
            self._state["lastPushKind"] = str(kind or "text")
            if ok:
                self._state["awaitingPush"] = False
                self._state["consecutivePushFailures"] = 0
            else:
                self._state["consecutivePushFailures"] = int(
                    self._state.get("consecutivePushFailures") or 0
                ) + 1
            self._persist_locked()

    def mark_exception(self, where: str, exc: object) -> None:
        with self._lock:
            self._state["lastExceptionAt"] = float(self._now())
            self._state["lastException"] = f"{where}: {exc}"[:300]
            self._persist_locked()

    def set_push_server(self, ok: bool) -> None:
        with self._lock:
            self._state["pushServer"] = bool(ok)
            self._persist_locked()

    def set_pending(self, *, batches: int, messages: int, oldest_sec: float) -> None:
        with self._lock:
            self._state["pendingBatches"] = int(batches)
            self._state["pendingMessages"] = int(messages)
            self._state["oldestPendingSec"] = round(max(0.0, float(oldest_sec or 0)), 1)
            self._persist_locked()

    # ---------------- 自检 ----------------

    def self_check(self) -> dict:
        with self._lock:
            now = float(self._now())
            warnings: list[str] = []
            errors: list[str] = []
            if not self._state.get("pushServer"):
                errors.append("本地回传口 8795 未就绪（/push 与 /health 不可用）")
            failures = int(self._state.get("consecutiveReplyFailures") or 0)
            if failures > 0:
                detail = self._state.get("lastReplyError") or "未知错误"
                warnings.append(f"群回复连续失败 {failures} 次：{detail}")
            unanswered = _epoch(self._state.get("unansweredSince"))
            if unanswered:
                direct = bool(self._state.get("lastInboundDirect"))
                quiet = float(self._state.get("quietSec") or 0)
                expected = 0.0 if (direct and self._state.get("directNow")) else quiet
                limit = expected + (DIRECT_GRACE_SEC if expected <= 0 else QUIET_GRACE_SEC)
                waited = now - unanswered
                if waited > limit:
                    kind = "点名消息" if expected <= 0 else f"普通群消息(安静{int(quiet)}秒)"
                    warnings.append(
                        f"{kind}已等待 {int(waited)} 秒仍未回复/派发（阈值 {int(limit)} 秒）"
                    )
            deferred = _epoch(self._state.get("lastDeferredAt"))
            if self._state.get("awaitingPush") and deferred:
                waited = now - deferred
                if waited > DEFERRED_WARN_SEC:
                    warnings.append(
                        f"后台任务已等待 {int(waited / 60)} 分钟仍未 /push 回传"
                    )
            pending_batches = int(self._state.get("pendingBatches") or 0)
            oldest = float(self._state.get("oldestPendingSec") or 0)
            quiet = float(self._state.get("quietSec") or 0)
            if pending_batches > 0 and oldest > quiet + PENDING_OVERDUE_SEC:
                warnings.append(
                    f"攒批已等待 {int(oldest)} 秒仍未触发回复（安静窗口 {int(quiet)} 秒）"
                )
            status = "error" if errors else ("warn" if warnings else "ok")
            self._state["lastSelfCheckAt"] = now
            self._state["lastSelfCheckStatus"] = status
            self._state["selfCheckCount"] = int(self._state.get("selfCheckCount") or 0) + 1
            self._state["warnings"] = errors + warnings
            self._persist_locked()
            return self._snapshot_locked(now)

    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot_locked(float(self._now()))

    # ---------------- 内部 ----------------

    def _snapshot_locked(self, now: float) -> dict:
        state = self._state
        last_in = _epoch(state.get("lastInboundAt"))
        last_reply = _epoch(state.get("lastReplyAt"))
        last_deferred = _epoch(state.get("lastDeferredAt"))
        last_push = _epoch(state.get("lastPushAt"))
        unanswered = _epoch(state.get("unansweredSince"))
        status = str(state.get("lastSelfCheckStatus") or "unknown")
        if status == "unknown":
            status = "ok" if state.get("pushServer") else "warn"
        warnings = list(state.get("warnings") or [])
        return {
            "ok": status == "ok",
            "status": status,
            "warnings": warnings,
            "updatedAt": _iso(now),
            "startedAt": _iso(_epoch(state.get("startedAt"))),
            "restartCount": int(state.get("restartCount") or 0),
            "groupOpenid": str(state.get("groupOpenid") or ""),
            "groupLocked": bool(state.get("groupLocked")),
            "ownerCount": int(state.get("ownerCount") or 0),
            "quietSec": float(state.get("quietSec") or 0),
            "directNow": bool(state.get("directNow")),
            "profiles": bool(state.get("profiles")),
            "pushServer": bool(state.get("pushServer")),
            "lastInboundAt": _iso(last_in),
            "lastInboundAgoSec": round(now - last_in, 1) if last_in else None,
            "lastInboundReason": str(state.get("lastInboundReason") or ""),
            "lastInboundDirect": bool(state.get("lastInboundDirect")),
            "unansweredSince": _iso(unanswered),
            "unansweredSec": round(now - unanswered, 1) if unanswered else 0.0,
            "lastReplyAt": _iso(last_reply),
            "lastReplyAgoSec": round(now - last_reply, 1) if last_reply else None,
            "lastReplyOk": state.get("lastReplyOk"),
            "lastReplyError": str(state.get("lastReplyError") or ""),
            "lastReplyParts": int(state.get("lastReplyParts") or 0),
            "lastReplyLatencyMs": int(state.get("lastReplyLatencyMs") or 0),
            "consecutiveReplyFailures": int(state.get("consecutiveReplyFailures") or 0),
            "awaitingPush": bool(state.get("awaitingPush")),
            "lastDeferredAt": _iso(last_deferred),
            "lastDeferredAgoSec": round(now - last_deferred, 1) if last_deferred else None,
            "lastPushAt": _iso(last_push),
            "lastPushOk": state.get("lastPushOk"),
            "lastPushError": str(state.get("lastPushError") or ""),
            "lastPushKind": str(state.get("lastPushKind") or ""),
            "consecutivePushFailures": int(state.get("consecutivePushFailures") or 0),
            "pendingBatches": int(state.get("pendingBatches") or 0),
            "pendingMessages": int(state.get("pendingMessages") or 0),
            "oldestPendingSec": float(state.get("oldestPendingSec") or 0),
            "lastExceptionAt": _iso(_epoch(state.get("lastExceptionAt"))),
            "lastException": str(state.get("lastException") or ""),
            "lastSelfCheckAt": _iso(_epoch(state.get("lastSelfCheckAt"))),
            "lastSelfCheckStatus": str(state.get("lastSelfCheckStatus") or "unknown"),
            "selfCheckCount": int(state.get("selfCheckCount") or 0),
            "rules": state.get("rules") or dict(RULES),
            "healthFile": str(self.path),
        }

    def _persist_locked(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = self._snapshot_locked(float(self._now()))
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            # 状态落盘失败不能影响群聊收发
            pass


def format_selfcheck(snapshot: dict) -> str:
    """把 health 快照格式化成 CLI/日志可读的中文几行。"""
    status = str(snapshot.get("status") or "unknown")
    lines = [f"QQ 群链路自检：{status}"]
    if snapshot.get("groupOpenid"):
        lines.append(
            f"  群：已锁定 {snapshot.get('groupOpenid')}；群主 {snapshot.get('ownerCount', 0)} 人"
        )
    else:
        lines.append("  群：尚未锁定（等待第一条群消息）")
    lines.append(
        f"  规则：任何人说话都收；点名立即回={bool(snapshot.get('directNow'))}；"
        f"普通群友安静 {int(float(snapshot.get('quietSec') or 0))} 秒攒批；"
        f"群画像={bool(snapshot.get('profiles'))}；共享历史隔离=True"
    )
    lines.append(
        f"  最近收到群消息：{snapshot.get('lastInboundAt') or '无'}"
        f"（{snapshot.get('lastInboundReason') or '-'}，"
        f"direct={bool(snapshot.get('lastInboundDirect'))}）"
    )
    lines.append(
        f"  最近群回复：{snapshot.get('lastReplyAt') or '无'}"
        f"（ok={snapshot.get('lastReplyOk')}，parts={snapshot.get('lastReplyParts')}，"
        f"耗时 {snapshot.get('lastReplyLatencyMs')}ms，连续失败 {snapshot.get('consecutiveReplyFailures')}）"
    )
    if snapshot.get("lastReplyError"):
        lines.append(f"  最近回复错误：{snapshot.get('lastReplyError')}")
    lines.append(
        f"  回传口：{'已启动' if snapshot.get('pushServer') else '未就绪'}；"
        f"等待 /push={bool(snapshot.get('awaitingPush'))}；"
        f"最近 /push：{snapshot.get('lastPushAt') or '无'}（ok={snapshot.get('lastPushOk')}）"
    )
    if snapshot.get("lastPushError"):
        lines.append(f"  最近回传错误：{snapshot.get('lastPushError')}")
    lines.append(
        f"  攒批：{snapshot.get('pendingBatches', 0)} 批 / {snapshot.get('pendingMessages', 0)} 条，"
        f"最老 {snapshot.get('oldestPendingSec', 0)} 秒"
    )
    lines.append(
        f"  上次自检：{snapshot.get('lastSelfCheckAt') or '无'}"
        f"（{snapshot.get('lastSelfCheckStatus') or 'unknown'}，第 {snapshot.get('selfCheckCount', 0)} 次）"
    )
    if snapshot.get("lastException"):
        lines.append(f"  最近异常：{snapshot.get('lastExceptionAt')} {snapshot.get('lastException')}")
    for warning in snapshot.get("warnings") or []:
        lines.append(f"  ! {warning}")
    return "\n".join(lines)
