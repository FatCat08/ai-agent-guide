# OpenAI Agents SDK

## 它解决什么问题

OpenAI Agents SDK（前身是 Swarm 实验项目）是 OpenAI 的官方 Agent 框架。设计哲学和 Claude Agent SDK 非常相似——轻量、少抽象、用 handoff 实现多 Agent。如果你用 OpenAI 模型，这是最自然的选择。

## 核心概念

| 概念 | 含义 | 对应 Claude SDK |
|------|------|---------------|
| **Agent** | 带指令和工具的模型实例 | Agent |
| **Runner** | 执行 Agent 循环的运行时 | Runner |
| **Handoff** | Agent 间转交控制 | Handoff |
| **Guardrail** | 输入/输出验证 | Guardrail |
| **Tracing** | 内置可观测性 | Tracing |

两个 SDK 的 API 设计高度相似（都从 Swarm 演化而来）。

## 安装

```bash
pip install openai-agents
# 需要 OPENAI_API_KEY 环境变量
```

## 从零构建

### 基础 Agent

```python
from agents import Agent, Runner, function_tool

@function_tool
def get_weather(city: str) -> str:
    """获取指定城市的天气"""
    return f"{city}: 22°C, 晴"

@function_tool
def calculator(expression: str) -> str:
    """计算数学表达式"""
    return str(eval(expression))

agent = Agent(
    name="Assistant",
    instructions="你是一个有帮助的助手，用中文回答。",
    tools=[get_weather, calculator],
)

result = Runner.run_sync(agent, input="北京天气如何？")
print(result.final_output)
```

### 多 Agent + Handoff

```python
from agents import Agent, Runner

# 定义专业 Agent
research_agent = Agent(
    name="Researcher",
    instructions="搜索并整理信息。",
    tools=[search_tool],
)

writing_agent = Agent(
    name="Writer",
    instructions="基于资料撰写内容。",
    handoffs=[research_agent],  # 需要更多信息时交回
)

# Triage Agent 做路由
triage_agent = Agent(
    name="Triage",
    instructions="""分析用户需求，交给合适的 Agent：
    - 需要信息收集 → Researcher
    - 需要写作 → Writer""",
    handoffs=[research_agent, writing_agent],
)

result = Runner.run_sync(triage_agent, input="帮我调研一下 MCP 协议")
```

### Guardrails

```python
from agents import Agent, Runner, InputGuardrail, GuardrailFunctionOutput

def content_filter(input_text: str) -> GuardrailFunctionOutput:
    """内容安全过滤"""
    blocked_topics = ["暴力", "违法"]
    is_blocked = any(topic in input_text for topic in blocked_topics)
    return GuardrailFunctionOutput(
        should_block=is_blocked,
        message="该请求违反使用政策。" if is_blocked else None,
    )

agent = Agent(
    name="Safe Agent",
    instructions="你是一个安全的助手。",
    input_guardrails=[InputGuardrail(guardrail_function=content_filter)],
)
```

### 结构化输出

```python
from pydantic import BaseModel
from agents import Agent, Runner

class AnalysisResult(BaseModel):
    summary: str
    key_points: list[str]
    confidence: float

agent = Agent(
    name="Analyzer",
    instructions="分析用户提供的文本。",
    output_type=AnalysisResult,
)

result = Runner.run_sync(agent, input="分析：AI Agent 是 2024 年最热门的技术方向...")
analysis: AnalysisResult = result.final_output_as(AnalysisResult)
```

### Context（上下文传递）

OpenAI Agents SDK 的特色功能——在 Agent 间传递类型化上下文：

```python
from dataclasses import dataclass
from agents import Agent, Runner, RunContextWrapper

@dataclass
class UserContext:
    user_id: str
    language: str
    is_premium: bool

@function_tool
def get_account_info(wrapper: RunContextWrapper[UserContext]) -> str:
    """获取用户账户信息"""
    ctx = wrapper.context
    return f"用户 {ctx.user_id}, {'Premium' if ctx.is_premium else 'Free'} 账户"

agent = Agent(
    name="Account Agent",
    instructions="帮助用户查看账户信息。",
    tools=[get_account_info],
)

context = UserContext(user_id="u123", language="zh", is_premium=True)
result = Runner.run_sync(agent, input="查看我的账户", context=context)
```

## Tracing

内置追踪，无需额外配置：

```python
from agents import Runner, trace

# 自动追踪（默认开启）
result = Runner.run_sync(agent, input="hello")

# 自定义追踪范围
with trace("my-workflow"):
    result1 = Runner.run_sync(agent_a, input="step 1")
    result2 = Runner.run_sync(agent_b, input=result1.final_output)

# 追踪数据发送到 OpenAI Dashboard 或自定义后端
```

## 异步执行

```python
import asyncio
from agents import Agent, Runner

async def main():
    # 异步运行
    result = await Runner.run(agent, input="搜索信息")

    # 流式输出
    async for event in Runner.run_streamed(agent, input="写一首诗"):
        if event.type == "raw_response_event":
            print(event.data, end="")

asyncio.run(main())
```

## 与 Claude Agent SDK 对比

| 维度 | OpenAI Agents SDK | Claude Agent SDK |
|------|------------------|-----------------|
| 模型支持 | OpenAI 系列 | Claude 系列 |
| API 设计 | 几乎相同 | 几乎相同 |
| Context 传递 | 类型化 Context 对象 | 通过 instructions 注入 |
| Tracing | 内置，连 OpenAI Dashboard | 内置 |
| 模型路由 | 支持 Agent 级别指定不同模型 | 支持 |
| 开源 | 是 | 是 |
| 生态集成 | OpenAI 生态（Assistants API 等） | Anthropic 生态（MCP 等） |

**核心区别**：模型锁定。选 SDK 本质是选模型生态。

## 面试视角

### 30 秒版

> OpenAI Agents SDK 是 OpenAI 的轻量 Agent 框架，从 Swarm 实验项目演化而来。核心概念和 Claude Agent SDK 几乎一样：Agent、Tool、Handoff、Guardrail。特色是类型化 Context 传递和内置 Tracing。选它还是 Claude SDK 主要取决于你用哪个模型。两者 API 相似度极高，迁移成本低。

## 下一步

→ [框架对比](/frameworks/comparison) — 三大框架横向比较与选型指南
