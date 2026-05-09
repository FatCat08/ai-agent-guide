"""
ReAct Agent — 从零实现

一个完整的 ReAct (Reasoning + Acting) Agent 实现。
不依赖任何 Agent 框架，仅使用 openai SDK。

运行方式：
    uv sync
    uv run agent.py

需要环境变量：
    OPENAI_API_KEY — OpenAI API key（或兼容接口的 key）
    OPENAI_BASE_URL — 可选，用于切换到 DeepSeek/Ollama 等
"""

import json
import math
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI()

# =============================================================================
# 工具定义
# =============================================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search",
            "description": "搜索互联网获取实时信息。当你需要查找你不确定的事实时使用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "计算数学表达式。支持加减乘除、幂运算、三角函数等。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，如 '2 + 3 * 4' 或 'math.sqrt(16)'",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前日期和时间。",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
]

# =============================================================================
# 工具实现
# =============================================================================


def search(query: str) -> str:
    """模拟搜索（实际项目中接入真实搜索 API）"""
    mock_results = {
        "北京人口": "北京市常住人口约 2170 万人（2023年数据）",
        "上海人口": "上海市常住人口约 2475 万人（2023年数据）",
        "python 创始人": "Python 由 Guido van Rossum 于 1991 年创建",
    }
    for key, value in mock_results.items():
        if key in query:
            return value
    return f"搜索 '{query}' 的结果：未找到相关信息。"


def calculator(expression: str) -> str:
    """安全地计算数学表达式"""
    allowed_names = {
        "math": math,
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "pi": math.pi,
        "abs": abs,
        "round": round,
    }
    try:
        result = eval(expression, {"__builtins__": {}}, allowed_names)
        return str(result)
    except Exception as e:
        return f"计算错误: {e}"


def get_current_time() -> str:
    """获取当前时间"""
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# 工具注册表
TOOL_REGISTRY = {
    "search": search,
    "calculator": calculator,
    "get_current_time": get_current_time,
}

# =============================================================================
# ReAct Agent 核心循环
# =============================================================================

SYSTEM_PROMPT = """你是一个有帮助的 AI 助手。你可以使用工具来帮助回答问题。

规则：
1. 如果你不确定某个事实，使用 search 工具查找
2. 如果需要数学计算，使用 calculator 工具
3. 当你有足够信息回答用户问题时，直接回答，不要再调用工具
4. 回答要简洁、准确
"""

MAX_ITERATIONS = 10  # 安全上限，防止无限循环


def run_agent(user_message: str) -> str:
    """
    运行 ReAct Agent。

    核心循环：
    1. 调用 LLM（带工具定义）
    2. 如果 LLM 返回 tool_calls → 执行工具 → 把结果加入对话 → 回到 1
    3. 如果 LLM 直接返回文本 → 任务完成，返回回答
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    for iteration in range(MAX_ITERATIONS):
        # 调用 LLM
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS,
            temperature=0,
        )

        message = response.choices[0].message

        # 没有 tool_calls → 任务完成
        if not message.tool_calls:
            return message.content

        # 有 tool_calls → 执行每个工具
        messages.append(message)

        for tool_call in message.tool_calls:
            func_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)

            print(f"  🔧 调用工具: {func_name}({arguments})")

            # 执行工具
            func = TOOL_REGISTRY.get(func_name)
            if func is None:
                result = f"错误：未知工具 '{func_name}'"
            else:
                result = func(**arguments)

            print(f"  📋 结果: {result}")

            # 把工具结果加入对话
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result,
            })

    return "抱歉，我无法在限定步数内完成这个任务。"


# =============================================================================
# 运行示例
# =============================================================================

if __name__ == "__main__":
    examples = [
        "现在几点了？",
        "搜索一下北京有多少人口",
        "北京人口除以上海人口等于多少？保留两位小数。",
    ]

    for question in examples:
        print(f"\n{'='*60}")
        print(f"用户: {question}")
        print(f"{'='*60}")
        answer = run_agent(question)
        print(f"\n🤖 回答: {answer}")
