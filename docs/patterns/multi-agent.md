# 多 Agent 编排

## 它解决什么问题

单个 Agent 有两个瓶颈：

1. **Context window 有限** — 一个 Agent 塞不下所有上下文
2. **专业化不足** — 一个 Agent 既要写代码又要做测试又要做安全审计，什么都做不精

多 Agent 编排的核心思路：**让不同的 Agent 各司其职**，通过某种协调机制协作完成复杂任务。

## 核心思想

### 四种编排模式

```mermaid
graph TB
    subgraph "1. 顺序管道"
        A1[Agent A] --> B1[Agent B] --> C1[Agent C]
    end

    subgraph "2. 并行扇出"
        D1[协调器] --> E1[Agent A]
        D1 --> F1[Agent B]
        D1 --> G1[Agent C]
        E1 --> H1[聚合器]
        F1 --> H1
        G1 --> H1
    end

    subgraph "3. 层级委托"
        I1[主管 Agent] --> J1[Worker A]
        I1 --> K1[Worker B]
        J1 --> I1
        K1 --> I1
    end

    subgraph "4. 对话协作"
        L1[Agent A] <--> M1[Agent B]
        M1 <--> N1[Agent C]
        N1 <--> L1
    end
```

| 模式 | 特点 | 适用场景 |
|------|------|---------|
| 顺序管道 | A 的输出是 B 的输入 | 内容创作流水线 |
| 并行扇出 | 多个 Agent 同时处理，最后合并 | 多角度分析、批量处理 |
| 层级委托 | 主管分配任务，Worker 汇报结果 | 复杂项目管理 |
| 对话协作 | Agent 之间互相讨论 | 代码审查、辩论式推理 |

## 从零实现

### 模式一：顺序管道

最简单的多 Agent 模式——一个 Agent 的输出流入下一个：

```python
def pipeline_agents(task: str) -> str:
    """顺序管道：Researcher → Writer → Editor"""

    # Agent 1: 研究员
    research = call_agent(
        system="你是一个研究员。搜索相关信息，输出结构化的研究发现。",
        task=task,
        tools=[search_tool],
    )

    # Agent 2: 写作者
    draft = call_agent(
        system="你是一个写作者。基于研究发现写一篇文章。",
        task=f"基于以下研究写文章：\n{research}",
        tools=[],
    )

    # Agent 3: 编辑
    final = call_agent(
        system="你是一个编辑。检查文章的准确性、流畅性，修正问题。",
        task=f"编辑以下文章：\n{draft}",
        tools=[],
    )

    return final
```

### 模式二：并行扇出 + 聚合

多个 Agent 同时工作，最后合并结果：

```python
import asyncio

async def parallel_analysis(code: str) -> dict:
    """并行分析：安全、性能、可维护性同时审查"""

    async def run_agent(system: str, task: str) -> str:
        """异步调用单个 Agent"""
        response = await async_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": task},
            ],
            temperature=0,
        )
        return response.choices[0].message.content

    # 并行启动三个 Agent
    security_task = run_agent(
        system="你是安全审计专家。检查代码中的安全漏洞。",
        task=f"审查以下代码的安全性：\n```\n{code}\n```",
    )
    perf_task = run_agent(
        system="你是性能优化专家。找出代码中的性能问题。",
        task=f"分析以下代码的性能：\n```\n{code}\n```",
    )
    maintain_task = run_agent(
        system="你是代码质量专家。评估代码的可维护性。",
        task=f"评估以下代码的可维护性：\n```\n{code}\n```",
    )

    # 等待所有结果
    security, performance, maintainability = await asyncio.gather(
        security_task, perf_task, maintain_task
    )

    return {
        "security": security,
        "performance": performance,
        "maintainability": maintainability,
    }
```

### 模式三：层级委托（Supervisor）

一个主管 Agent 动态分配任务给 Worker：

```python
SUPERVISOR_PROMPT = """你是一个项目主管。你有以下团队成员：

- researcher: 擅长搜索和收集信息
- coder: 擅长编写和修改代码
- reviewer: 擅长审查代码质量

根据用户任务，决定下一步应该把任务分配给谁。

输出 JSON:
{"next_agent": "researcher|coder|reviewer|DONE", "task": "分配给该 Agent 的具体任务"}
"""

def supervisor_loop(user_task: str, max_rounds: int = 10) -> str:
    """主管-Worker 循环"""
    context = f"用户任务：{user_task}\n\n"
    results = []

    for _ in range(max_rounds):
        # 主管决策
        decision = call_agent(
            system=SUPERVISOR_PROMPT,
            task=f"{context}\n已完成工作：\n" + "\n".join(results),
            response_format="json",
        )
        decision = json.loads(decision)

        if decision["next_agent"] == "DONE":
            break

        # 分配给 Worker
        worker_result = call_worker(
            agent_type=decision["next_agent"],
            task=decision["task"],
        )
        results.append(f"[{decision['next_agent']}] {worker_result}")

    # 最终汇总
    return call_agent(
        system="基于团队的工作成果，生成最终交付物。",
        task="\n".join(results),
    )


def call_worker(agent_type: str, task: str) -> str:
    """调用特定类型的 Worker Agent"""
    worker_configs = {
        "researcher": {
            "system": "你是研究员，搜索并整理信息。",
            "tools": [search_tool],
        },
        "coder": {
            "system": "你是程序员，编写高质量代码。",
            "tools": [file_write_tool, run_code_tool],
        },
        "reviewer": {
            "system": "你是代码审查员，找出问题并给出改进建议。",
            "tools": [],
        },
    }
    config = worker_configs[agent_type]
    return call_agent(system=config["system"], task=task, tools=config["tools"])
```

### 模式四：辩论式协作

多个 Agent 对同一个问题给出不同视角，最后综合：

```python
def debate(question: str, rounds: int = 3) -> str:
    """多 Agent 辩论，产生更高质量的回答"""
    agents = [
        {"role": "乐观派", "system": "你倾向于看到方案的优点和可行性。"},
        {"role": "悲观派", "system": "你倾向于发现风险和问题。"},
        {"role": "务实派", "system": "你关注实际可执行性和投入产出比。"},
    ]

    discussion_history = []

    for round_num in range(rounds):
        for agent in agents:
            context = f"问题：{question}\n\n讨论历史：\n"
            context += "\n".join(discussion_history[-6:])  # 最近 6 条

            response = call_agent(
                system=f"{agent['system']} 你是{agent['role']}。基于讨论历史发表简短观点。",
                task=context,
            )
            discussion_history.append(f"[{agent['role']}] {response}")

    # 综合所有观点
    return call_agent(
        system="综合以下多角度讨论，给出平衡的最终建议。",
        task="\n".join(discussion_history),
    )
```

## Agent 间通信

### 消息传递

最简单的方式——通过函数参数和返回值：

```python
# Agent A 的输出直接作为 Agent B 的输入
result_a = agent_a.run(task)
result_b = agent_b.run(result_a)
```

### 共享状态（Blackboard）

多个 Agent 读写同一个状态对象：

```python
from dataclasses import dataclass, field

@dataclass(frozen=True)
class SharedState:
    """不可变共享状态"""
    task: str = ""
    research: str = ""
    code: str = ""
    review: str = ""
    is_complete: bool = False

def update_state(state: SharedState, **kwargs) -> SharedState:
    """返回新的状态对象（不可变）"""
    from dataclasses import replace
    return replace(state, **kwargs)
```

### 事件驱动

Agent 通过发布/订阅事件通信（适合更复杂的系统）：

```python
class EventBus:
    def __init__(self):
        self._subscribers: dict[str, list] = {}

    def subscribe(self, event_type: str, handler):
        self._subscribers.setdefault(event_type, []).append(handler)

    def publish(self, event_type: str, data: dict):
        for handler in self._subscribers.get(event_type, []):
            handler(data)
```

## 框架实现

### LangGraph 多 Agent

```python
from langgraph.graph import StateGraph, START, END

# 定义状态
class TeamState(TypedDict):
    messages: list
    next_agent: str

# 构建图
builder = StateGraph(TeamState)
builder.add_node("supervisor", supervisor_node)
builder.add_node("researcher", researcher_node)
builder.add_node("coder", coder_node)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route_to_worker,
    {"researcher": "researcher", "coder": "coder", "DONE": END},
)
builder.add_edge("researcher", "supervisor")
builder.add_edge("coder", "supervisor")

graph = builder.compile()
```

### OpenAI Agents SDK (Handoffs)

```python
from agents import Agent, Runner

researcher = Agent(
    name="Researcher",
    instructions="搜索和收集信息。完成后转交给 Writer。",
    tools=[search_tool],
)

writer = Agent(
    name="Writer",
    instructions="基于研究写文章。",
    handoffs=[researcher],  # 可以把任务交回 researcher
)

triage = Agent(
    name="Triage",
    instructions="根据用户需求，把任务交给合适的 Agent。",
    handoffs=[researcher, writer],
)

result = Runner.run(triage, input="写一篇关于 AI Agent 的文章")
```

## 权衡与陷阱

| 陷阱 | 描述 | 解决方案 |
|------|------|---------|
| 过度拆分 | 任务太简单不需要多 Agent | 单 Agent 能做的别拆 |
| 通信开销 | Agent 间传递大量上下文 | 精简传递内容，用摘要 |
| 错误传播 | 一个 Agent 出错影响整条链 | 每步验证 + 重试/回退 |
| 协调死锁 | Agent 互相等待对方结果 | 明确依赖关系，避免循环依赖 |
| 成本爆炸 | 多个 Agent 各调多次 LLM | 用便宜模型做 Worker，贵模型做 Supervisor |

## 面试视角

### 面试官可能怎么问

- "多 Agent 有哪些编排模式？各自适合什么场景？"
- "Agent 之间怎么通信？"
- "怎么决定一个任务需要几个 Agent？"
- "多 Agent 系统怎么处理错误？"

### 30 秒版回答

> 多 Agent 编排有四种主要模式：顺序管道（A→B→C）、并行扇出（同时执行，最后合并）、层级委托（主管分配任务给 Worker）、对话协作（Agent 互相讨论）。选哪种取决于任务结构——有流水线特征用管道，可并行用扇出，需要动态决策用层级。Agent 间通信最简单用参数传递，复杂场景用共享状态或事件总线。

### 2 分钟版

在 30 秒版基础上加：
- Supervisor 模式的实现细节（主管怎么决策、Worker 怎么汇报）
- 与 Plan-and-Execute 的结合（规划器分配子任务给不同 Agent）
- 成本控制策略（Worker 用便宜模型）
- 实际产品案例（ChatDev、MetaGPT、Claude Code 的 subagent）
- 错误处理和回退机制

## 下一步

→ [工具生态](/patterns/tool-ecosystem) — MCP 协议与标准化工具接入
