# Function Calling / Tool Use

## 它解决什么问题

LLM 只能生成文本。它不能查天气、不能搜数据库、不能发邮件。Function Calling 是让 LLM "长出手脚"的机制——模型决定要调用哪个函数、传什么参数，你的代码负责执行，然后把结果喂回给模型。

这是 Agent 能够"行动"的基础。没有 Function Calling，就没有 Agent。

## 核心思想

### 工作流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as 你的代码
    participant L as LLM
    participant T as 工具/函数

    U->>A: "北京今天天气怎么样？"
    A->>L: messages + tools 定义
    L->>A: tool_calls: get_weather(city="北京")
    A->>T: 执行 get_weather("北京")
    T->>A: {"temp": 22, "condition": "晴"}
    A->>L: messages + tool result
    L->>A: "北京今天 22°C，天气晴朗。"
    A->>U: "北京今天 22°C，天气晴朗。"
```

关键点：**LLM 不执行函数**。它只是"说"要调用什么函数、传什么参数。你的代码负责实际执行和把结果反馈回去。

### 三个核心概念

| 概念 | 含义 | 对应 API 字段 |
|------|------|-------------|
| Tools 定义 | 告诉模型有哪些函数可用 | `tools` 参数 |
| Tool calls | 模型决定调用哪个函数 | `response.choices[0].message.tool_calls` |
| Tool results | 函数执行结果反馈给模型 | `{"role": "tool", ...}` message |

## 从零实现

### Step 1：定义工具

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的当前天气",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如'北京'、'上海'",
                    }
                },
                "required": ["city"],
            },
        },
    }
]
```

::: warning 描述很重要
`description` 字段直接影响模型是否会选择调用这个工具。写清楚功能和适用场景，模型才能做出正确判断。
:::

### Step 2：发送请求

```python
from openai import OpenAI

client = OpenAI()

messages = [
    {"role": "user", "content": "北京今天天气怎么样？"},
]

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=messages,
    tools=tools,
    temperature=0,
)

message = response.choices[0].message
print(message.tool_calls)
# [ToolCall(id='call_abc123', function=Function(name='get_weather', arguments='{"city":"北京"}'))]
```

### Step 3：执行函数并反馈结果

```python
import json

def get_weather(city: str) -> dict:
    """模拟天气 API"""
    weather_data = {
        "北京": {"temp": 22, "condition": "晴"},
        "上海": {"temp": 25, "condition": "多云"},
    }
    return weather_data.get(city, {"temp": 0, "condition": "未知"})

# 执行模型请求的函数
tool_call = message.tool_calls[0]
function_name = tool_call.function.name
arguments = json.loads(tool_call.function.arguments)

# 调用实际函数
result = get_weather(**arguments)

# 把结果反馈给模型
messages.append(message)  # 先加上 assistant 的 tool_calls 消息
messages.append({
    "role": "tool",
    "tool_call_id": tool_call.id,
    "content": json.dumps(result, ensure_ascii=False),
})

# 再次调用模型，让它基于结果生成最终回答
final_response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=messages,
    tools=tools,
    temperature=0,
)

print(final_response.choices[0].message.content)
# → 北京今天 22°C，天气晴朗。
```

### 完整封装

把上面的流程封装成一个通用的调度函数：

```python
import json
from openai import OpenAI

client = OpenAI()

# 工具注册表：函数名 → 实际函数
TOOL_REGISTRY = {
    "get_weather": get_weather,
}

def call_with_tools(messages: list, tools: list) -> str:
    """发送请求，处理 tool calls，返回最终回答"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=tools,
        temperature=0,
    )

    message = response.choices[0].message

    # 如果模型没有调用工具，直接返回回答
    if not message.tool_calls:
        return message.content

    # 处理所有 tool calls
    messages.append(message)
    for tool_call in message.tool_calls:
        func = TOOL_REGISTRY[tool_call.function.name]
        args = json.loads(tool_call.function.arguments)
        result = func(**args)
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(result, ensure_ascii=False),
        })

    # 再次调用获取最终回答
    final = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=tools,
        temperature=0,
    )
    return final.choices[0].message.content
```

## 进阶模式

### 并行工具调用

模型可以一次返回多个 tool_calls：

```python
# 用户："北京和上海今天天气分别怎么样？"
# 模型返回：
# tool_calls: [
#   get_weather(city="北京"),
#   get_weather(city="上海"),
# ]
```

你需要执行所有调用，然后把所有结果一起反馈。

### 强制/禁止工具调用

```python
# 强制使用特定工具
response = client.chat.completions.create(
    ...,
    tool_choice={"type": "function", "function": {"name": "get_weather"}},
)

# 禁止使用工具（纯文本回答）
response = client.chat.completions.create(
    ...,
    tool_choice="none",
)

# 让模型自己决定（默认）
response = client.chat.completions.create(
    ...,
    tool_choice="auto",
)
```

### 结构化输出 as Tools

一个常用技巧：用 Function Calling 来强制模型输出结构化数据：

```python
tools = [{
    "type": "function",
    "function": {
        "name": "extract_entities",
        "description": "从文本中提取实体",
        "parameters": {
            "type": "object",
            "properties": {
                "people": {"type": "array", "items": {"type": "string"}},
                "locations": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["people", "locations"],
        },
    },
}]
```

模型会"调用"这个函数，你就得到了结构化的 JSON。

## 权衡与陷阱

| 陷阱 | 描述 | 解决方案 |
|------|------|---------|
| 参数幻觉 | 模型编造不存在的参数值 | 用 enum 限制可选值 |
| 不调用 | 模型该用工具时不用 | 改进 description，或用 `tool_choice` 强制 |
| 死循环 | 模型反复调用同一工具 | 设置最大调用次数 |
| JSON 解析错误 | arguments 不是合法 JSON | 用 try/except 处理，必要时重试 |

## 面试视角

### 面试官可能怎么问

- "Function Calling 的工作原理是什么？"
- "模型是怎么决定调用哪个函数的？"
- "如果模型调用了不存在的函数怎么办？"

### 30 秒版回答

> Function Calling 让 LLM 能"选择"调用预定义的函数。你把函数签名（名称、参数 schema）发给模型，模型决定是否调用、传什么参数。模型不执行函数，只生成调用意图。你的代码负责执行并把结果反馈回去。这是 Agent 能够与外部世界交互的基础。

### 2 分钟版

在 30 秒版基础上加：
- 并行调用（模型可以一次请求多个工具）
- `tool_choice` 控制（auto/none/强制指定）
- 工具描述对模型选择的影响
- 和 Agent 循环的关系（Function Calling 是单次，ReAct 是循环）

## 下一步

→ [ReAct 模式](/fundamentals/react-pattern) — 把 Function Calling 放进循环，构建你的第一个 Agent
