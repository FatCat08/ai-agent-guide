# ReAct 模式

## 它解决什么问题

单次 Function Calling 只能做一步操作。但现实任务通常需要多步：先搜索、再计算、再验证。ReAct（Reasoning + Acting）让 Agent 进入一个循环——思考该做什么、执行动作、观察结果、再决定下一步——直到任务完成。

## 核心思想

ReAct 来自 2022 年的论文《ReAct: Synergizing Reasoning and Acting in Language Models》。核心思想极其简单：

```
循环 {
    Thought: 我现在应该做什么？（推理）
    Action: 调用某个工具（行动）
    Observation: 工具返回了什么？（观察）
}
直到: 我有足够信息回答用户了 → 输出最终答案
```

### 与单次 Function Calling 的区别

```mermaid
graph LR
    subgraph "单次 Function Calling"
        A1[用户提问] --> B1[LLM 选工具]
        B1 --> C1[执行工具]
        C1 --> D1[LLM 生成回答]
    end

    subgraph "ReAct 循环"
        A2[用户提问] --> B2[LLM 思考+选工具]
        B2 --> C2[执行工具]
        C2 --> D2[LLM 观察结果]
        D2 -->|需要更多信息| B2
        D2 -->|信息足够| E2[生成最终回答]
    end
```

关键区别：**ReAct 可以多次调用工具**，每次基于前一步的结果决定下一步。

### 为什么"思考"步骤重要

不让模型先"想一想"，它容易直接跳到行动，做出错误的工具选择。显式的 Thought 步骤让模型：
- 评估当前已有的信息
- 规划下一步该做什么
- 决定是继续收集信息还是直接回答

## 从零实现

这是一个完整的 ReAct Agent，不依赖任何框架：

<<< @/../examples/01-react-agent/agent.py

::: tip 运行方式
```bash
cd examples/01-react-agent
uv sync
uv run agent.py
```
:::

### 代码解析

核心循环只有几行：

```python
while True:
    # 1. 调用 LLM（带工具定义）
    response = call_llm(messages, tools)

    # 2. 没有 tool_calls → 任务完成，返回回答
    if not response.tool_calls:
        return response.content

    # 3. 有 tool_calls → 执行工具，把结果加入 messages
    for tool_call in response.tool_calls:
        result = execute_tool(tool_call)
        messages.append(tool_result_message(tool_call, result))

    # 4. 回到步骤 1（带上工具结果继续对话）
```

这就是一个 Agent 的全部。其他一切都是在这个基础上加东西。

### 安全措施

生产中必须加的两个保护：

```python
MAX_ITERATIONS = 10  # 防止无限循环

for i in range(MAX_ITERATIONS):
    response = call_llm(messages, tools)
    if not response.tool_calls:
        return response.content
    # ... 执行工具

# 超过最大轮次
return "抱歉，我无法在限定步数内完成这个任务。"
```

## 框架实现

用 LangGraph 实现同样的 ReAct Agent：

```python
from langgraph.prebuilt import create_react_agent
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

@tool
def search(query: str) -> str:
    """搜索互联网获取信息"""
    return f"搜索结果：{query} 相关信息..."

@tool
def calculator(expression: str) -> str:
    """计算数学表达式"""
    return str(eval(expression))

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
agent = create_react_agent(llm, [search, calculator])

# 使用
result = agent.invoke({
    "messages": [{"role": "user", "content": "搜索北京人口，然后除以上海人口"}]
})
```

### 手写 vs 框架对比

| 维度 | 手写 | LangGraph |
|------|------|-----------|
| 代码量 | ~50 行 | ~10 行 |
| 灵活性 | 完全控制每一步 | 受框架约束 |
| 调试 | print 就行 | 需要了解框架内部状态 |
| 扩展性 | 自己写所有功能 | 内置 checkpointing、streaming 等 |
| 学习成本 | 无额外学习 | 需要学 LangGraph 概念 |

**结论**：先手写理解原理，生产中用框架提升效率。

## 权衡与陷阱

### 什么时候该用 ReAct

- ✅ 任务需要多步骤信息收集
- ✅ 需要根据中间结果决定下一步
- ✅ 工具调用之间有依赖关系

### 什么时候不该用

- ❌ 单步就能完成的任务（用单次 Function Calling）
- ❌ 步骤固定、不需要动态决策（用普通管道/workflow）
- ❌ 实时性要求极高（每步都有 LLM 延迟）

### 常见错误

1. **不设最大轮次** — Agent 可能陷入循环。永远设上限。
2. **工具描述太模糊** — 模型不知道什么时候该用哪个工具。描述要具体。
3. **Observation 太长** — 把整个网页塞给模型。应该截断或摘要。
4. **没有"直接回答"的出口** — 模型一直在调用工具，不知道什么时候该停止。System prompt 中要说清楚。

### 性能与成本

- 每个循环都是一次 LLM 调用，平均 3-5 轮完成一个任务
- 开发调试用 gpt-4o-mini（每轮约 ¥0.001）
- 生产环境根据任务复杂度选模型

## 面试视角

### 面试官可能怎么问

- "什么是 ReAct？和普通的 Function Calling 有什么区别？"
- "ReAct Agent 的循环终止条件是什么？"
- "怎么防止 Agent 陷入无限循环？"
- "手写一个最简单的 ReAct Agent 需要哪些组件？"

### 30 秒版回答

> ReAct 是 Reasoning + Acting 的缩写，让 Agent 在一个循环中交替进行推理和行动。和单次 Function Calling 的区别是：ReAct 可以多步执行，每步基于上一步结果决定下一步。核心循环是：调用 LLM → 有 tool_calls 则执行 → 把结果加入上下文 → 再调用 LLM → 直到模型不再调用工具，输出最终答案。

### 深入版

在 30 秒版基础上加：
- 引用原论文和 Thought/Action/Observation 的显式格式
- 最大轮次限制和退出策略
- 工具描述对模型决策的影响（可以举例）
- 手写 vs 框架的 tradeoff
- 实际构建过程中的踩坑（比如 Observation 截断）

## 进一步阅读

- [ReAct 论文](https://arxiv.org/abs/2210.03629) — Yao et al., 2022
- [OpenAI Function Calling Guide](https://platform.openai.com/docs/guides/function-calling)
- [LangGraph ReAct Agent](https://langchain-ai.github.io/langgraph/how-tos/create-react-agent/)

## 下一步

基础知识完成！接下来进入核心模式：

→ [记忆模式](/patterns/memory) — 让 Agent 记住上下文
