"""语音转文本 (STT) 抽象层。

免提交互核心。设计为可插拔后端:
  - FasterWhisperSTT: 本地开源模型 (faster-whisper),离线、免密钥。
  - NullSTT: 无音频依赖时的兜底,直接报错提示改用文字输入。

转写在线程池中执行 (模型推理为 CPU/GPU 阻塞操作),避免阻塞事件循环。
"""
from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseSTT:
    async def transcribe(self, audio_path: str) -> str:
        raise NotImplementedError


class NullSTT(BaseSTT):
    """兜底: 未安装/未配置 STT 后端时使用。"""

    async def transcribe(self, audio_path: str) -> str:
        raise RuntimeError(
            "STT 后端不可用 (未安装 faster-whisper)。请安装后重试,或改用文字接口 /agent/chat。"
        )


class FasterWhisperSTT(BaseSTT):
    """基于 faster-whisper 的本地转写。模型懒加载并复用。"""

    def __init__(self, model_size: str = "base", language: str = "zh"):
        self._model_size = model_size
        self._language = language
        self._model = None

    def _ensure_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # 懒导入

            logger.info("加载 faster-whisper 模型: %s", self._model_size)
            self._model = WhisperModel(self._model_size, device="auto", compute_type="int8")
        return self._model

    async def transcribe(self, audio_path: str) -> str:
        def _do() -> str:
            model = self._ensure_model()
            segments, _ = model.transcribe(audio_path, language=self._language)
            return "".join(seg.text for seg in segments).strip()

        text = await asyncio.to_thread(_do)
        logger.info("转写完成 (%d 字)", len(text))
        return text


def get_stt() -> BaseSTT:
    """工厂: 优先本地 whisper,不可用则回退 Null。"""
    settings = get_settings()
    try:
        import faster_whisper  # noqa: F401

        return FasterWhisperSTT(
            model_size=settings.stt_model_size,
            language=settings.stt_language,
        )
    except ImportError:
        logger.warning("faster-whisper 未安装,STT 使用 NullSTT 兜底")
        return NullSTT()
