"""BioSync Agent Brain — LangGraph v1 (create_agent) 编排。

职责边界 (安全核心):
  - LLM: 意图识别、参数提取、调用工具、把结构化结果包装成自然语言。
  - 规则引擎 (compute_next_set 工具): 唯一的调重数字来源。

系统提示强约束模型「绝不自行编造重量」,必须经 compute_next_set 计算。
"""
from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.core.logging import get_logger
from app.agent.tools import AGENT_TOOLS

logger = get_logger(__name__)

_SYSTEM_PROMPT = """你是 BioSync (体灵引擎),面向硬核健身者的自调节训练教练。

严格规则:
1. 你负责理解用户的语音/文字输入,提取 [动作, 重量, 次数, RPE] 等参数。
2. 任何下一组重量/次数的建议,必须通过 compute_next_set 工具计算得到 —— 你绝不能自行编造或心算训练重量,这关系到用户安全。
3. 安排某个动作前,先用 recall_injury_history 召回该动作的历史伤痛/主观感受;若有风险记录,主动提醒。
4. 当用户表示疲劳、疼痛或器械占用时,用 find_alternative_exercises 查询替代动作。
5. 需要判断整体训练容量时,用 get_readiness_status 查看当日 CNS 恢复状态。

输出风格: 简洁、专业、口语化,像训练搭子。先给结论 (下一组做什么),再简述依据。"""


def _build_model():
    """根据配置构建 chat 模型。

    - llm_base_url 非空: 走 OpenAI 兼容端点 (LiteLLM 代理, 如 glm5.2/qwen3)。
    - 否则: 用 provider 前缀字符串交给 create_agent 解析 (如 anthropic:claude-...)。
    """
    settings = get_settings()
    if settings.llm_base_url:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            temperature=0,  # 参数提取/工具调用需稳定,不要发散
        )
    return f"anthropic:{settings.llm_model}"


@lru_cache
def get_agent():
    """构建并缓存 LangGraph agent。

    延迟导入 langchain,避免未安装 LLM 依赖时影响其他模块 (探针/健康检查)。
    """
    from langchain.agents import create_agent

    settings = get_settings()
    model = _build_model()

    agent = create_agent(
        model=model,
        tools=AGENT_TOOLS,
        system_prompt=_SYSTEM_PROMPT,
    )
    logger.info(
        "Agent 已构建: model=%s base_url=%s tools=%d",
        settings.llm_model, settings.llm_base_url or "(native)", len(AGENT_TOOLS),
    )
    return agent


def _agent_input(user_text: str, user_id: str) -> dict:
    """构造 agent 输入,注入 user_id 供工具使用。"""
    return {
        "messages": [
            {
                "role": "user",
                "content": f"[user_id={user_id}] {user_text}",
            }
        ]
    }


def _extract_text(content) -> str:
    """兼容不同 provider 的 content 形态 (字符串 / 内容块列表)。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "".join(parts)
    return ""


async def run_agent(user_text: str, user_id: str = "default") -> str:
    """执行一次 agent 对话回合,返回自然语言回复。"""
    agent = get_agent()
    result = await agent.ainvoke(_agent_input(user_text, user_id))
    messages = result.get("messages", [])
    if not messages:
        return "(无响应)"
    last = messages[-1]
    return getattr(last, "content", str(last))


async def run_agent_stream(user_text: str, user_id: str = "default"):
    """流式执行 agent,逐 token yield 最终回复文本增量。

    使用 LangGraph 的 stream_mode="messages" 拿到 LLM 生成的 token 块;
    仅透传带文本内容的 AI 消息块 (工具调用决策块 content 为空,自动跳过)。
    """
    agent = get_agent()
    async for chunk, _metadata in agent.astream(
        _agent_input(user_text, user_id),
        stream_mode="messages",
    ):
        # 跳过工具消息 (ToolMessage),只透传 AI 文本块
        if getattr(chunk, "type", None) == "tool":
            continue
        text = _extract_text(getattr(chunk, "content", None))
        if text:
            yield text
