# Claude Agent SDK

## 它解决什么问题

Anthropic 的 Agent SDK 走的是**极简路线**——不发明新抽象，只是把 Claude 的原生能力（tool_use、多轮对话）包装成好用的 Python API。如果你觉得 LangGraph 太重，这是更轻的选择。

## 核心概念

```mermaid
graph LR
    A[Agent] --> B[Tools]
    A --> C[Handoffs]
    A --> D[Guardrails]
    B --> E[执行工具]
    C --> F[转交给其他 Agent]
    D --> G[输入/输出验证]
```

| 概念 | 含义 |
|------|------|
| **Agent** | 一个带有指令和工具的 Claude 实例 |
| **Tool** | Agent 可调用的函数（用装饰器定义） |
| **Handoff** | 把对话控制权转交给另一个 Agent |
| **Guardrail** | 输入/输出的安全验证 |
| **Runner** | 执行 Agent 的运行时（管理循环和通信） |

## 安装

```bash
pip install claude-agent-sdk
# 需要 ANTHROPIC_API_KEY 环境变量
```

## 从零构建

### 基础 Agent

```python
from claude_agent_sdk import Agent, Runner, tool

@tool
def get_weather(city: str) -> str:
    """获取指定城市的天气信息"""
    return f"{city}: 22°C, 晴天"

@tool
def search(query: str) -> str:
    """搜索互联网获取信息"""
    return f"搜索结果：{query} 的相关信息..."

agent = Agent(
    name="Assistant",
    instructions="你是一个有帮助的助手。用中文回答。",
    tools=[get_weather, search],
)

# 运行
result = Runner.run(agent, input="北京今天天气怎么样？")
print(result.final_output)
```

### 多 Agent + Handoff

```python
from claude_agent_sdk import Agent, Runner, tool

# 专业 Agent
researcher = Agent(
    name="Researcher",
    instructions="你是一个研究员。搜索信息并整理成结构化笔记。完成后交给 Writer。",
    tools=[search],
)

writer = Agent(
    name="Writer",
    instructions="基于研究笔记写文章。需要更多信息时交回给 Researcher。",
    handoffs=[researcher],
)

# 入口 Agent（Triage）
triage = Agent(
    name="Triage",
    instructions="""根据用户需求分配任务：
    - 需要搜索信息 → Researcher
    - 需要写作 → Writer
    """,
    handoffs=[researcher, writer],
)

result = Runner.run(triage, input="写一篇关于 MCP 协议的简介")
print(result.final_output)
```

### Guardrails：安全护栏

```python
from claude_agent_sdk import Agent, Runner, InputGuardrail, GuardrailResult

async def check_harmful_input(input_text: str) -> GuardrailResult:
    """检查输入是否包含有害内容"""
    harmful_keywords = ["hack", "exploit", "attack"]
    is_harmful = any(kw in input_text.lower() for kw in harmful_keywords)
    return GuardrailResult(
        should_block=is_harmful,
        message="抱歉，我无法处理这类请求。" if is_harmful else None,
    )

agent = Agent(
    name="Safe Assistant",
    instructions="你是一个安全的助手。",
    input_guardrails=[InputGuardrail(check_harmful_input)],
)
```

### 结构化输出

```python
from pydantic import BaseModel
from claude_agent_sdk import Agent, Runner

class WeatherReport(BaseModel):
    city: str
    temperature: float
    condition: str
    suggestion: str

agent = Agent(
    name="Weather Agent",
    instructions="提供天气报告。",
    tools=[get_weather],
    output_type=WeatherReport,  # 强制输出结构
)

result = Runner.run(agent, input="北京天气")
report: WeatherReport = result.final_output
print(f"{report.city}: {report.temperature}°C, {report.condition}")
```

## 与手写实现的对比

手写 ReAct Agent 的核心循环：

```python
# 手写
while True:
    response = client.messages.create(model="claude-sonnet-4-6", ...)
    if no_tool_calls(response):
        return response.content
    execute_tools(response)
```

Claude Agent SDK 做的事：

```python
# SDK 封装了：
# 1. 循环管理（自动处理 tool_calls）
# 2. 多 Agent 路由（handoffs）
# 3. 输入/输出验证（guardrails）
# 4. 结构化输出（output_type）
# 5. Tracing（可观测性）
```

本质上它就是**把手写的 while 循环 + 工具调度**做成了声明式 API。

## 设计哲学

| 决策 | 说明 |
|------|------|
| 无状态图 | 不用 DAG，直接用 handoff 实现多 Agent |
| 原生 tool_use | 直接用 Claude 的 tool_use API，不加中间层 |
| Pydantic 集成 | 工具参数和输出都用 Pydantic 模型 |
| 最小抽象 | 只有 Agent/Tool/Handoff/Guardrail 四个概念 |
| Claude 专属 | 只支持 Claude 模型（不像 LangGraph 多模型） |

## Tracing：可观测性

```python
from claude_agent_sdk import Runner, TracingConfig

# 开启追踪
result = Runner.run(
    agent,
    input="分析这段代码",
    tracing=TracingConfig(enabled=True, project="my-agent"),
)

# 追踪自动记录：
# - 每次 LLM 调用的输入/输出
# - 工具调用的参数和结果
# - Handoff 事件
# - 总耗时和 token 使用量
```

## 适用场景

### 适合

- ✅ 快速原型（10 分钟搭一个能用的 Agent）
- ✅ 多 Agent 协作（Handoff 模式自然简洁）
- ✅ Claude 生态项目
- ✅ 需要 Guardrails 的场景

### 不适合

- ❌ 需要复杂控制流（循环、并行分支）→ 用 LangGraph
- ❌ 需要状态持久化和恢复 → 用 LangGraph
- ❌ 需要多模型支持（同时用 GPT + Claude）→ 用 LangGraph
- ❌ 需要 Human-in-the-Loop 暂停/恢复 → 用 LangGraph

## 面试视角

### 30 秒版

> Claude Agent SDK 是 Anthropic 的轻量 Agent 框架，核心只有 4 个概念：Agent（带指令和工具的 Claude 实例）、Tool（函数装饰器）、Handoff（Agent 间转交控制权）、Guardrail（安全验证）。和 LangGraph 的区别是不用状态图，更轻更快上手，但控制流能力弱。适合快速原型和 Claude 生态项目。

## 下一步

→ [OpenAI Agents SDK](/frameworks/openai-agents) — OpenAI 的 Agent 框架
