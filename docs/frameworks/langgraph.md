# LangGraph

## 它解决什么问题

手写 ReAct 循环很简单（50 行），但当你的 Agent 变复杂——多分支、条件跳转、人工确认、持久化中间状态——手写代码变成意大利面。LangGraph 把 Agent 逻辑建模为**有向图**，让你可以：

- 可视化 Agent 的执行流程
- 用 checkpointing 恢复中断的任务
- 用条件边实现动态路由
- 支持人工介入（Human-in-the-Loop）

## 核心概念

### 三要素：State + Node + Edge

```mermaid
graph LR
    A((Start)) -->|Edge| B[Node A]
    B -->|Conditional Edge| C[Node B]
    B -->|Conditional Edge| D[Node C]
    C --> E((End))
    D --> E
```

| 概念 | 含义 | 类比 |
|------|------|------|
| **State** | 在节点间流动的数据 | 函数参数 |
| **Node** | 执行逻辑的函数 | 流水线中的一个步骤 |
| **Edge** | 连接节点的路径 | if/else 分支 |

### State：流动的数据

```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]  # 对话历史（自动追加）
    plan: str                                 # 执行计划
    iteration: int                            # 当前轮次
```

`Annotated[list, add_messages]` 是 LangGraph 的"reducer"——新消息自动追加到列表，而不是覆盖。

### Node：做事的函数

```python
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

def call_model(state: AgentState) -> dict:
    """节点函数：调用 LLM"""
    response = llm.invoke(state["messages"])
    return {"messages": [response]}  # 返回要更新的字段
```

每个 Node 函数接收 State，返回要更新的字段（部分更新，不需要返回完整 State）。

### Edge：决定走向

```python
from langgraph.graph import StateGraph, START, END

def should_continue(state: AgentState) -> str:
    """条件边：根据状态决定下一步"""
    last_message = state["messages"][-1]
    if last_message.tool_calls:
        return "tools"    # 去执行工具
    return "end"          # 直接结束

builder = StateGraph(AgentState)
builder.add_node("agent", call_model)
builder.add_node("tools", tool_executor)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", should_continue, {
    "tools": "tools",
    "end": END,
})
builder.add_edge("tools", "agent")  # 工具执行后回到 agent

graph = builder.compile()
```

## 从零构建：ReAct Agent

用 LangGraph 实现和我们手写等价的 ReAct Agent：

```python
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

# 1. 定义工具
@tool
def search(query: str) -> str:
    """搜索互联网获取实时信息"""
    return f"搜索结果：关于 '{query}' 的信息..."

@tool
def calculator(expression: str) -> str:
    """计算数学表达式"""
    return str(eval(expression))

tools = [search, calculator]

# 2. 定义状态
class State(TypedDict):
    messages: Annotated[list, add_messages]

# 3. 定义节点
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0).bind_tools(tools)

def agent_node(state: State) -> dict:
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

# 4. 定义路由
def should_continue(state: State) -> str:
    if state["messages"][-1].tool_calls:
        return "tools"
    return END

# 5. 构建图
builder = StateGraph(State)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", should_continue, ["tools", END])
builder.add_edge("tools", "agent")

graph = builder.compile()

# 6. 运行
result = graph.invoke({
    "messages": [{"role": "user", "content": "北京人口是多少？"}]
})
print(result["messages"][-1].content)
```

### 一行版

如果你不需要自定义逻辑，LangGraph 提供了开箱即用的 ReAct：

```python
from langgraph.prebuilt import create_react_agent

graph = create_react_agent(llm, tools)
result = graph.invoke({"messages": [("user", "北京人口是多少？")]})
```

## 进阶模式

### Checkpointing：持久化状态

```python
from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()
graph = builder.compile(checkpointer=memory)

# 运行时带 thread_id，状态自动保存
config = {"configurable": {"thread_id": "user-123"}}
result = graph.invoke({"messages": [("user", "你好")]}, config)

# 下次对话，自动恢复之前的状态
result = graph.invoke({"messages": [("user", "我刚才说了什么？")]}, config)
```

### Human-in-the-Loop：人工确认

```python
from langgraph.graph import StateGraph, START, END

builder = StateGraph(State)
builder.add_node("agent", agent_node)
builder.add_node("tools", tool_node)
builder.add_node("human_review", human_review_node)

# Agent 调用危险工具时，先经过人工确认
def route_after_agent(state: State) -> str:
    tool_calls = state["messages"][-1].tool_calls
    if any(tc.name in DANGEROUS_TOOLS for tc in tool_calls):
        return "human_review"
    return "tools"

builder.add_conditional_edges("agent", route_after_agent, {
    "tools": "tools",
    "human_review": "human_review",
})

# 使用 interrupt_before 暂停执行
graph = builder.compile(
    checkpointer=memory,
    interrupt_before=["human_review"],  # 执行到这里暂停
)
```

### 子图（Subgraph）：模块化

```python
# 定义子图
def build_research_subgraph():
    builder = StateGraph(ResearchState)
    builder.add_node("search", search_node)
    builder.add_node("summarize", summarize_node)
    builder.add_edge(START, "search")
    builder.add_edge("search", "summarize")
    builder.add_edge("summarize", END)
    return builder.compile()

# 主图中使用子图
main_builder = StateGraph(MainState)
main_builder.add_node("research", build_research_subgraph())
main_builder.add_node("write", write_node)
main_builder.add_edge(START, "research")
main_builder.add_edge("research", "write")
main_builder.add_edge("write", END)
```

### 流式输出

```python
# 逐 token 流式
async for event in graph.astream_events(
    {"messages": [("user", "写一首诗")]},
    version="v2",
):
    if event["event"] == "on_chat_model_stream":
        print(event["data"]["chunk"].content, end="")

# 逐节点流式
for chunk in graph.stream({"messages": [("user", "搜索天气")]}):
    for node_name, output in chunk.items():
        print(f"[{node_name}] {output}")
```

## 手写 vs LangGraph 对比

| 维度 | 手写 | LangGraph |
|------|------|-----------|
| 基础 ReAct | 50 行，清晰直接 | 30 行，用 `create_react_agent` |
| 条件分支 | if/else 嵌套 | `add_conditional_edges` 声明式 |
| 状态持久化 | 自己写序列化/反序列化 | 内置 checkpointer |
| 人工介入 | 自己实现暂停/恢复 | `interrupt_before` 一行搞定 |
| 并行执行 | 自己管理 asyncio | 图自动推导可并行节点 |
| 可视化 | 无 | `graph.get_graph().draw_mermaid()` |
| 调试 | print 大法 | LangSmith 集成 |
| 学习曲线 | 无 | 中等（State/Reducer/Graph 概念） |

**结论**：简单 Agent 手写更快；有持久化、人工介入、复杂路由需求时用 LangGraph。

## 常见坑

1. **State 更新语义** — Node 返回的是"要更新的字段"，不是完整 State。用 `Annotated` + reducer 控制合并策略。
2. **循环检测** — LangGraph 不会自动防止无限循环，需要自己加 `iteration` 计数器。
3. **序列化限制** — Checkpointer 要求 State 可序列化。不能放 lambda 或 connection 对象。
4. **ToolNode 异常** — 工具执行出错时 ToolNode 会把错误作为 ToolMessage 返回，不会抛异常。

## 面试视角

### 30 秒版

> LangGraph 是 LangChain 团队出的 Agent 框架，把 Agent 逻辑建模为状态图。核心三要素是 State（数据）、Node（执行逻辑）、Edge（路由）。优势是内置 checkpointing（状态持久化）和 Human-in-the-Loop，适合需要复杂控制流的 Agent。底层是 Pregel 模型，节点接收状态、返回更新。

## 下一步

→ [Claude Agent SDK](/frameworks/claude-agent-sdk) — Anthropic 的轻量 Agent 框架
