"""Phase 4 验证: 会话记忆逻辑 + STT 工厂兜底 (无需 LLM/音频)。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.session_memory import SessionMemoryStore
from app.voice.stt import NullSTT, get_stt


def test_session_accumulation():
    store = SessionMemoryStore()
    store.record_set("u1", "卧推", 100, 5, 8.0)
    store.record_set("u1", "卧推", 100, 5, 8.5)
    store.record_set("u1", "深蹲", 140, 3, 9.0)
    s = store.summary("u1")
    assert s["set_count"] == 3, s
    # 100*5 + 100*5 + 140*3 = 1420
    assert s["total_volume"] == 1420.0, s
    assert s["per_exercise"]["卧推"] == 1000.0, s
    assert s["per_exercise"]["深蹲"] == 420.0, s
    print(f"[OK] 会话累计: {s['set_count']} 组 / {s['total_volume']}kg")


def test_user_isolation():
    store = SessionMemoryStore()
    store.record_set("a", "卧推", 60, 10, 7.0)
    store.record_set("b", "硬拉", 100, 5, 8.0)
    assert store.summary("a")["total_volume"] == 600.0
    assert store.summary("b")["total_volume"] == 500.0
    print("[OK] 用户会话隔离")


def test_end_clears():
    store = SessionMemoryStore()
    store.record_set("u", "卧推", 80, 5, 8.0)
    ended = store.end_session("u")
    assert ended["total_volume"] == 400.0
    assert store.summary("u") is None, "结束后应清空"
    print("[OK] 结束会话清空")


def test_stt_fallback():
    # 未安装 faster-whisper 时应回退 NullSTT
    stt = get_stt()
    # 环境未装则为 Null;装了则为 FasterWhisper — 两者都合法
    print(f"[OK] STT 工厂返回: {type(stt).__name__}")
    assert hasattr(stt, "transcribe")


if __name__ == "__main__":
    test_session_accumulation()
    test_user_isolation()
    test_end_clears()
    test_stt_fallback()
    print("\n全部通过 ✅")
