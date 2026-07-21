"""验证 LangGraph v1 Agent 能正确构建、工具 schema 正确绑定 (不调用 LLM)。"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 提供假 key 让 anthropic 客户端可实例化 (不会真正发起请求)
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-dummy-for-build-test")

from app.agent.tools import AGENT_TOOLS
from app.agent.brain import get_agent


def test_tools_registered():
    names = {t.name for t in AGENT_TOOLS}
    expected = {
        "find_alternative_exercises",
        "recall_injury_history",
        "compute_next_set",
        "get_readiness_status",
    }
    assert names == expected, names
    # 每个工具都有 description (供 LLM function calling)
    for t in AGENT_TOOLS:
        assert t.description, f"{t.name} 缺少 description"
    print(f"[OK] 4 个工具注册且含描述: {sorted(names)}")


def test_agent_compiles():
    agent = get_agent()
    # LangGraph 编译后的图应可获取节点
    graph = agent.get_graph()
    node_names = list(graph.nodes.keys())
    assert any("agent" in n or "model" in n or "tools" in n for n in node_names), node_names
    print(f"[OK] Agent 编译成功, 图节点: {node_names}")


if __name__ == "__main__":
    test_tools_registered()
    test_agent_compiles()
    print("\nAgent 构建验证通过 ✅")
