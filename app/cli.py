"""BioSync 极简命令行闭环客户端。

支持两种输入模式,统一走 Agent 决策后输出文字:
  - 文字: 直接输入训练情况 (如 "卧推 100 5 RPE8")。
  - 语音: `:voice <音频文件路径>` 先转写再决策。

其他命令:
  :session   查看当前训练会话汇总
  :end       结束会话
  :quit      退出

用法:  python -m app.cli  [--user <user_id>]
"""
from __future__ import annotations

import argparse
import asyncio

from app.agent.brain import run_agent
from app.agent.session_memory import session_store
from app.voice.stt import get_stt


async def _handle(line: str, user_id: str, stt) -> bool:
    """处理一行输入,返回是否继续循环。"""
    line = line.strip()
    if not line:
        return True

    if line in (":quit", ":q", "exit"):
        return False

    if line == ":session":
        summary = session_store.summary(user_id)
        print(f"  会话汇总: {summary or '(无进行中的会话)'}")
        return True

    if line == ":end":
        summary = session_store.end_session(user_id)
        print(f"  会话已结束: {summary or '(无会话)'}")
        return True

    if line.startswith(":voice "):
        audio_path = line[len(":voice "):].strip()
        try:
            print("  转写中...")
            text = await stt.transcribe(audio_path)
            print(f"  [转写] {text}")
        except Exception as exc:  # noqa: BLE001
            print(f"  转写失败: {exc}")
            return True
        reply = await run_agent(text, user_id=user_id)
        print(f"\n🤖 {reply}\n")
        return True

    # 默认: 文字输入
    reply = await run_agent(line, user_id=user_id)
    print(f"\n🤖 {reply}\n")
    return True


async def main_loop(user_id: str) -> None:
    stt = get_stt()
    print("=" * 60)
    print("  BioSync 体灵引擎 — 训练搭子 (输入 :quit 退出)")
    print("  文字直接说训练情况;语音用 :voice <文件路径>")
    print("=" * 60)
    loop = asyncio.get_event_loop()
    while True:
        try:
            line = await loop.run_in_executor(None, input, "\n你 > ")
        except (EOFError, KeyboardInterrupt):
            break
        if not await _handle(line, user_id, stt):
            break
    print("\n再见,好好恢复 💪")


def main() -> None:
    parser = argparse.ArgumentParser(description="BioSync CLI")
    parser.add_argument("--user", default="default", help="用户 ID")
    args = parser.parse_args()
    asyncio.run(main_loop(args.user))


if __name__ == "__main__":
    main()
