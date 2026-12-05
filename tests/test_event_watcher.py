"""事件监听：合并、聊天立即唤醒、冷却与合并窗口、缺料长时间不恢复再唤醒。"""

from __future__ import annotations

from typing import Any

from server.core.config import WatchSettings
from server.perception.watcher import EventWatcher


class FakeBridge:
    def __init__(self) -> None:
        self.queue: list[dict[str, Any]] = []
        self.jobs: dict[int, dict[str, Any]] = {}
        self.calls: list[str] = []

    def call(self, cmd: str, args: dict[str, Any] | None = None) -> Any:
        self.calls.append(cmd)
        if cmd == "events_summary":
            return {"pending": len(self.queue)}
        if cmd == "poll_events":
            n = (args or {}).get("max", 64)
            out, self.queue = self.queue[:n], self.queue[n:]
            return {"events": out, "remaining": len(self.queue)}
        if cmd == "job_status":
            return self.jobs[(args or {})["id"]]
        raise AssertionError(cmd)


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def make() -> tuple[FakeBridge, Clock, EventWatcher]:
    b, c = FakeBridge(), Clock()
    s = WatchSettings(coalesce_window_s=3.0, missing_materials_rewake_s=120.0)
    return b, c, EventWatcher(b, s, clock=c)


def test_idle_poll_is_one_cheap_call() -> None:
    b, _, w = make()
    assert w.poll_once() == 0
    assert b.calls == ["events_summary"]
    assert not w.wake.is_set()


def test_chat_wakes_immediately() -> None:
    b, _, w = make()
    b.queue.append({"type": "player_chat", "seq": 1, "tick": 10, "prio": 3, "data": {"player": "x", "message": "hi"}})
    w.poll_once()
    assert w.wake.is_set()
    got = w.take()
    assert got["events"][0]["message"] == "hi"
    assert not w.wake.is_set()


def test_attacks_merge_by_area_and_coalesce() -> None:
    b, c, w = make()
    for i in range(5):
        b.queue.append({"type": "under_attack", "tick": 100 + i, "prio": 2, "data": {"pos": {"x": 10 + i, "y": 5}}})
    b.queue.append({"type": "under_attack", "tick": 200, "prio": 2, "data": {"pos": {"x": 500, "y": 5}}})
    w.poll_once()
    assert not w.wake.is_set()          # 合并窗口内先不唤醒
    c.t += 3.5
    w.poll_once()
    assert w.wake.is_set()
    evs = w.take()["events"]
    assert len(evs) == 2
    near = next(e for e in evs if e["pos"]["x"] < 100)
    assert near["count"] == 5 and near["since"] == 100 and near["tick"] == 104
    # 冷却：30 秒内同类不再唤醒
    b.queue.append({"type": "under_attack", "tick": 300, "prio": 2, "data": {"pos": {"x": 10, "y": 5}}})
    c.t += 5
    w.poll_once()
    c.t += 5
    w.poll_once()
    assert not w.wake.is_set()
    c.t += 30
    w.poll_once()
    assert w.wake.is_set()


def test_blocked_job_rewakes() -> None:
    b, c, w = make()
    b.queue.append({"type": "job_blocked", "tick": 1, "prio": 2, "data": {"id": 7, "missing": {"pipe": 3}}})
    c.t += 4
    w.poll_once()
    w.take()
    b.jobs[7] = {"state": "blocked", "missing": {"pipe": 3}}
    c.t += 60
    w.poll_once()
    assert not w.wake.is_set()
    c.t += 70
    w.poll_once()
    c.t += 4
    w.poll_once()
    assert w.wake.is_set()
    evs = w.take()["events"]
    assert any(e["type"] == "job_still_blocked" and e["id"] == 7 for e in evs)
    # 恢复后不再提醒
    b.jobs[7] = {"state": "running"}
    c.t += 200
    w.poll_once()
    assert 7 not in w._blocked


def test_space_age_multi_surface_events_merge_and_cooldown_isolation() -> None:
    """Space Age 跨星球事件隔离：
    1) 同类事件（turret_low_ammo / defense_damaged / entity_destroyed / agent_threat / 行星灾害）在不同星球互不合并；
    2) 冷却按 (类型, 星球) 隔离：Nauvis 触发 turret_low_ammo 后，Gleba 的同事件立刻在合并窗口后唤醒；
    3) agent_threat / entities_frozen / lightning_unprotected / defense_damaged 均携带 surface 并正常唤醒。"""
    from server.perception.watcher import merge_key

    # 1) 全套 Mod 0.2.0 跨星球事件合并键严格隔离
    assert merge_key({"type": "entity_destroyed", "data": {"surface": "nauvis", "pos": {"x": 10, "y": 10}}}) != \
        merge_key({"type": "entity_destroyed", "data": {"surface": "gleba", "pos": {"x": 10, "y": 10}}})
    assert merge_key({"type": "agent_threat", "data": {"agent": "main", "surface": "vulcanus"}}) != \
        merge_key({"type": "agent_threat", "data": {"agent": "main", "surface": "gleba"}})
    for ev_t in ("lightning_unprotected", "lightning_uncovered", "entities_frozen", "thermal_frozen",
                 "demolisher_threat", "demolisher_territory", "turret_low_ammo", "defense_damaged"):
        k_a = merge_key({"type": ev_t, "data": {"surface": "vulcanus"}})
        k_b = merge_key({"type": ev_t, "data": {"surface": "aquilo"}})
        assert k_a != k_b and "vulcanus" in k_a and "aquilo" in k_b

    # 2) 跨星球冷却隔离：Nauvis turret_low_ammo 刚唤醒并消费后，Gleba 的 turret_low_ammo 不被 Nauvis 120s 冷却吞掉
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"surface": "nauvis", "low": 2}})
    w.poll_once()
    c.t += 4
    w.poll_once()
    assert w.wake.is_set()
    evs1 = w.take()["events"]
    assert evs1[0]["surface"] == "nauvis"

    # 10 秒后（远小于 120s 冷却）Gleba 炮塔缺弹，应照常唤醒
    b.queue.append({"type": "turret_low_ammo", "tick": 700, "prio": 2, "data": {"surface": "gleba", "low": 4}})
    c.t += 10
    w.poll_once()
    c.t += 4
    w.poll_once()
    assert w.wake.is_set()
    evs2 = w.take()["events"]
    assert evs2[0]["surface"] == "gleba" and evs2[0]["low"] == 4

    # 3) agent_threat（火山星毁灭者/格莱巴踩踏者自动规避）保留 surface 并唤醒
    b.queue.append({"type": "agent_threat", "tick": 900, "prio": 2,
                    "data": {"agent": "main", "enemy": "small-demolisher", "surface": "vulcanus"}})
    c.t += 4
    w.poll_once()
    c.t += 4
    w.poll_once()
    assert w.wake.is_set()
    evs3 = w.take()["events"]
    assert evs3[0]["type"] == "agent_threat" and evs3[0]["surface"] == "vulcanus" and evs3[0]["enemy"] == "small-demolisher"


def test_take_limited_preserves_remaining_and_wake() -> None:
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"surface": "nauvis", "low": 1}})
    b.queue.append({"type": "turret_low_ammo", "tick": 200, "prio": 2, "data": {"surface": "gleba", "low": 2}})
    b.queue.append({"type": "turret_low_ammo", "tick": 300, "prio": 2, "data": {"surface": "vulcanus", "low": 3}})
    w.poll_once()
    c.t += 4.0
    w.poll_once()
    assert w.wake.is_set()
    res = w.take(max_events=2)
    assert len(res["events"]) == 2
    assert res["more"] == 1
    assert len(w._events) == 1
    remaining = next(iter(w._events.values()))
    assert remaining.data["surface"] == "vulcanus"
    assert "turret_low_ammo" in w._last_wake
    assert "turret_low_ammo:gleba" in w._last_wake
    assert "turret_low_ammo:vulcanus" not in w._last_wake
    assert w.wake.is_set()


def test_take_multi_surface_cooldown_isolation() -> None:
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"surface": "nauvis", "low": 1}})
    b.queue.append({"type": "turret_low_ammo", "tick": 200, "prio": 2, "data": {"surface": "vulcanus", "low": 2}})
    w.poll_once()
    c.t += 4.0
    w.poll_once()
    assert w.wake.is_set()
    w.take(max_events=1)
    assert w._last_wake["turret_low_ammo"] == c.t
    assert "turret_low_ammo:vulcanus" not in w._last_wake
    assert w.wake.is_set()
    c.t += 1.0
    w.take(max_events=1)
    assert w._last_wake["turret_low_ammo:vulcanus"] == c.t
    assert not w.wake.is_set()
    assert w._first_pending is None


def test_take_excluded_types_deferred_keeps_wake() -> None:
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"pos": {"x": 10, "y": 5}}})
    b.queue.append({"type": "player_chat", "seq": 1, "tick": 101, "prio": 3, "data": {"player": "x", "message": "hi"}})
    w.poll_once()
    assert w.wake.is_set()
    res = w.take(exclude_types={"player_chat"})
    assert len(res["events"]) == 1
    assert res["more"] == 0
    assert res.get("deferred") == 1
    assert len(w._events) == 1
    remaining = next(iter(w._events.values()))
    assert remaining.type == "player_chat"
    assert w.wake.is_set()
    res2 = w.take()
    assert len(res2["events"]) == 1
    assert res2["events"][0]["type"] == "player_chat"
    assert not w.wake.is_set()


def test_clock_starting_at_zero_coalesce_and_cooldown() -> None:
    b = FakeBridge()
    c = Clock()
    c.t = 0.0
    s = WatchSettings(coalesce_window_s=3.0, missing_materials_rewake_s=120.0)
    w = EventWatcher(b, s, clock=c)
    b.queue.append({"type": "under_attack", "tick": 10, "prio": 2, "data": {"pos": {"x": 10, "y": 5}}})
    w.poll_once()
    assert w._first_pending == 0.0
    assert not w.wake.is_set()
    c.t = 3.5
    w.poll_once()
    assert w.wake.is_set()
    w.take()
    assert w._last_wake["under_attack"] == c.t
    assert w._first_pending is None


def test_take_limited_player_chat_preserves_wake() -> None:
    """多条 player_chat 在 take(max_events=1) 下：仅取一条，其余留在缓冲且 wake 保持。"""
    b, _, w = make()
    b.queue.append({"type": "player_chat", "seq": 1, "tick": 10, "prio": 3, "data": {"player": "x", "message": "first"}})
    b.queue.append({"type": "player_chat", "seq": 2, "tick": 20, "prio": 3, "data": {"player": "y", "message": "second"}})
    w.poll_once()
    assert w.wake.is_set()
    res = w.take(max_events=1)
    assert len(res["events"]) == 1
    assert res["more"] >= 1
    assert len(w._events) == 1
    assert len(w._order) == 1
    remaining = next(iter(w._events.values()))
    assert remaining.type == "player_chat"
    assert remaining.key in w._order
    assert remaining.last_tick != res["events"][0]["tick"]
    assert w.wake.is_set()


def test_take_consumed_surface_records_its_own_cooldown_key() -> None:
    """Taking one surface's alert must start that surface's cooldown key, not the type's."""
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"surface": "nauvis", "low": 1}})
    b.queue.append({"type": "turret_low_ammo", "tick": 200, "prio": 2, "data": {"surface": "gleba", "low": 2}})
    w.poll_once()
    c.t += 4.0
    w.poll_once()
    assert w.wake.is_set()
    w.take(max_events=1)
    assert w._last_wake["turret_low_ammo"] == c.t
    assert "turret_low_ammo:gleba" not in w._last_wake
    # Only the unread surface keeps a cooldown key.
    assert w._wake_cd_keys == {"turret_low_ammo:gleba": "turret_low_ammo"}
    assert w._wake_types == {"turret_low_ammo"}
    assert w.wake.is_set()


def test_take_keeps_wake_clear_while_remaining_event_cools_down() -> None:
    """An unread event that is still cooling down must not wake the agent early."""
    b, c, w = make()
    b.queue.append({"type": "turret_low_ammo", "tick": 100, "prio": 2, "data": {"surface": "nauvis", "low": 1}})
    b.queue.append({"type": "turret_low_ammo", "tick": 200, "prio": 2, "data": {"surface": "gleba", "low": 2}})
    w.poll_once()
    c.t += 4.0
    w.poll_once()
    assert w.wake.is_set()
    # The gleba alert just woke the agent: its own cooldown is running.
    w._last_wake["turret_low_ammo:gleba"] = c.t
    w.take(max_events=1)
    assert not w.wake.is_set()
    assert w._first_pending is not None
    assert set(w._wake_cd_keys) == {"turret_low_ammo:gleba"}
    c.t += w.s.type_cooldown_s["turret_low_ammo"] + 1.0
    w.poll_once()
    assert w.wake.is_set()


def test_take_preserves_configured_job_still_blocked_wake() -> None:
    """A configured job_still_blocked wake type survives a take() that leaves it unread."""
    b, c = FakeBridge(), Clock()
    s = WatchSettings(coalesce_window_s=0.0, missing_materials_rewake_s=120.0,
                      wake_types=["job_still_blocked"])
    w = EventWatcher(b, s, clock=c)
    w._ingest({"type": "job_still_blocked", "tick": 0, "prio": 1,
               "data": {"id": 7, "missing": ["iron-plate"]}})
    with w._lock:
        # Mirrors the extra wake _check_blocked() adds after re-asking job_status.
        w._wake_types.add("job_blocked")
        w._wake_cd_keys["job_blocked"] = "job_blocked"
    w._decide_wake()
    assert w.wake.is_set()
    w.take(exclude_types={"job_still_blocked"})
    assert "job_still_blocked" in w._wake_types
    assert w._wake_cd_keys.get("job_still_blocked") == "job_still_blocked"
    assert w.wake.is_set()
