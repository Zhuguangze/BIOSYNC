"""Agent 交互路由 — 文字输入 -> 决策 -> 文字输出闭环。

同时暴露伤痛记忆写入接口 (供训练后沉淀主观感受)。
"""
import json
import os
import tempfile

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent.brain import run_agent, run_agent_stream
from app.agent.session_memory import session_store
from app.core.logging import get_logger
from app.rag.injury_memory import InjuryMemoryRepository
from app.voice.stt import get_stt

logger = get_logger(__name__)
router = APIRouter(prefix="/agent", tags=["agent"])

_injury_repo = InjuryMemoryRepository()
_stt = get_stt()


class ChatRequest(BaseModel):
    text: str
    user_id: str = "default"


class NoteRequest(BaseModel):
    user_id: str = "default"
    exercise: str
    note: str


@router.post("/chat")
async def chat(req: ChatRequest) -> dict:
    """自然语言训练对话。"""
    try:
        reply = await run_agent(req.text, user_id=req.user_id)
    except Exception as exc:  # noqa: BLE001
        logger.error("Agent 执行失败: %s", exc)
        raise HTTPException(status_code=500, detail=f"Agent 错误: {exc}") from exc
    return {"user_id": req.user_id, "reply": reply}


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """流式文字对话 — 以 SSE 逐 token 推送回复增量。

    事件格式 (text/event-stream):
      data: {"delta": "文本片段"}\n\n   —— 增量 token
      data: {"done": true}\n\n          —— 结束
      data: {"error": "..."}\n\n         —— 出错
    """

    async def event_gen():
        try:
            async for delta in run_agent_stream(req.text, user_id=req.user_id):
                yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as exc:  # noqa: BLE001
            logger.error("流式 Agent 执行失败: %s", exc)
            yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 Nginx 缓冲,确保逐块下发
        },
    )


@router.post("/voice")
async def voice_chat(
    audio: UploadFile = File(...),
    user_id: str = Form("default"),
) -> dict:
    """免提交互: 上传音频 -> 转写 -> Agent 决策 -> 文字输出。"""
    suffix = os.path.splitext(audio.filename or "")[1] or ".wav"
    tmp_path = None
    try:
        # 落临时文件供 STT 读取
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await audio.read())
            tmp_path = tmp.name

        transcript = await _stt.transcribe(tmp_path)
        if not transcript:
            raise HTTPException(status_code=422, detail="转写结果为空")

        reply = await run_agent(transcript, user_id=user_id)
        return {"user_id": user_id, "transcript": transcript, "reply": reply}
    except HTTPException:
        raise
    except RuntimeError as exc:  # STT 后端不可用
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.error("语音交互失败: %s", exc)
        raise HTTPException(status_code=500, detail=f"语音处理错误: {exc}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/memory/note")
async def add_note(req: NoteRequest) -> dict:
    """写入一条主观感受/伤痛记忆到向量库。"""
    try:
        await _injury_repo.add_note(req.user_id, req.exercise, req.note)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"向量库不可用: {exc}") from exc
    return {"status": "stored", "exercise": req.exercise}


@router.get("/session/{user_id}")
async def session_summary(user_id: str) -> dict:
    """查询当前训练会话汇总 (组数/总容量/分动作容量)。"""
    summary = session_store.summary(user_id)
    if summary is None:
        return {"user_id": user_id, "active": False, "message": "当前无进行中的训练会话"}
    return {"active": True, **summary}


@router.post("/session/{user_id}/end")
async def session_end(user_id: str) -> dict:
    """结束训练会话并清空短期记忆,返回最终汇总。"""
    summary = session_store.end_session(user_id)
    if summary is None:
        return {"user_id": user_id, "message": "无会话可结束"}
    return {"status": "ended", **summary}
