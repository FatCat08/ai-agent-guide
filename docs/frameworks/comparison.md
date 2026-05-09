# 框架对比与选型指南

## 它解决什么问题

"该用哪个框架？" 是 Agent 开发的第一个决策。选错了不致命（代码量都不大），但会影响开发体验和后期维护。本页给出清晰的选型框架。

## 横向对比

### 核心维度

| 维度 | 手写 | LangGraph | Claude Agent SDK | OpenAI Agents SDK |
|------|------|-----------|-----------------|------------------|
| **学习曲线** | 无 | 中 | 低 | 低 |
| **代码量（ReAct）** | ~50 行 | ~30 行 | ~15 行 | ~15 行 |
| **模型支持** | 任意 | 任意 | Claude only | OpenAI only |
| **控制流能力** | 完全自定义 | 强（状态图） | 弱（线性+handoff） | 弱（线性+handoff） |
| **状态持久化** | 自己实现 | 内置 checkpointer | 无 | 无 |
| **Human-in-Loop** | 自己实现 | 内置 interrupt | 无原生支持 | 无原生支持 |
| **多 Agent** | 自己编排 | 子图+条件边 | Handoff | Handoff |
| **可观测性** | print | LangSmith | 内置 Tracing | 内置 Tracing |
| **流式输出** | 自己实现 | 内置 | 内置 | 内置 |
| **生产就绪度** | 看你的水平 | 高 | 中 | 中 |

### 设计哲学对比

```mermaid
graph LR
    subgraph "LangGraph"
        A[状态图思维] --> B[显式控制流]
        B --> C[企业级可靠性]
    end

    subgraph "Claude/OpenAI SDK"
        D[声明式思维] --> E[隐式循环]
        E --> F[快速原型]
    end

    subgraph "手写"
        G[零抽象] --> H[完全理解]
        H --> I[最大灵活性]
    end
```

| 框架 | 一句话哲学 |
|------|----------|
| 手写 | "我完全掌控每一行代码" |
| LangGraph | "复杂流程应该是可视化的图" |
| Claude SDK | "Agent 就是带工具的 Claude" |
| OpenAI SDK | "Agent 就是带工具的 GPT" |

## 选型决策树

```
你需要构建什么？
│
├─ 学习/理解原理
│   └─ → 手写（先理解再用框架）
│
├─ 快速原型 / Demo
│   ├─ 用 Claude → Claude Agent SDK
│   └─ 用 GPT → OpenAI Agents SDK
│
├─ 生产系统
│   ├─ 需要以下任一？
│   │   ├─ 状态持久化（任务中断恢复）
│   │   ├─ Human-in-the-Loop（人工审批）
│   │   ├─ 复杂条件分支（非线性流程）
│   │   ├─ 多模型混用
│   │   └─ 可视化执行流程
│   │   └─ → LangGraph
│   │
│   └─ 简单循环 + 工具调用就够？
│       ├─ Claude 生态 → Claude Agent SDK
│       └─ OpenAI 生态 → OpenAI Agents SDK
│
└─ 不确定
    └─ → 手写起步，遇到瓶颈再引入框架
```

## 场景推荐

### 场景 1：客服 Bot

**需求**：多轮对话、查询订单、转人工

| 方案 | 适合度 | 原因 |
|------|--------|------|
| LangGraph | ⭐⭐⭐ | 需要转人工（interrupt）、会话持久化 |
| Claude/OpenAI SDK | ⭐⭐ | 简单场景够用，复杂路由吃力 |
| 手写 | ⭐ | 要自己实现太多基础设施 |

### 场景 2：代码生成 Agent

**需求**：写代码、运行测试、修 bug 循环

| 方案 | 适合度 | 原因 |
|------|--------|------|
| 手写 | ⭐⭐⭐ | 循环逻辑简单，工具固定，完全控制 |
| LangGraph | ⭐⭐ | 略重，但 checkpointing 有用 |
| Claude/OpenAI SDK | ⭐⭐ | 够用，但循环控制不够精细 |

### 场景 3：多 Agent 研究系统

**需求**：多个 Agent 协作、并行搜索、汇总

| 方案 | 适合度 | 原因 |
|------|--------|------|
| LangGraph | ⭐⭐⭐ | 子图、并行节点、状态合并 |
| Claude/OpenAI SDK | ⭐⭐ | Handoff 适合简单委托，复杂编排吃力 |
| 手写 | ⭐⭐ | asyncio 能做但工程量大 |

### 场景 4：面试演示

**需求**：快速展示理解，代码清晰

| 方案 | 适合度 | 原因 |
|------|--------|------|
| 手写 | ⭐⭐⭐ | 展示你理解原理，不依赖框架 |
| LangGraph | ⭐⭐ | 展示你掌握主流框架 |
| Claude/OpenAI SDK | ⭐ | 代码太少，看不出水平 |

## 迁移成本

好消息：Agent 框架之间的迁移成本很低。因为核心逻辑（工具定义、Agent 循环）是通用的。

```
从手写 → LangGraph：重构循环为 Node + Edge（半天）
从手写 → Claude/OpenAI SDK：几乎只是换个包装（1小时）
从 Claude SDK → OpenAI SDK：API 几乎一样，换 import（1小时）
从 LangGraph → 手写：拆掉图结构，回归循环（半天）
```

真正的迁移成本在于**模型切换**（Claude → GPT），而不是框架切换。

## 组合使用

实际项目中，框架可以组合：

```python
# 用 LangGraph 做整体编排
# 子节点内部用 Claude/OpenAI SDK 做具体 Agent 逻辑

from langgraph.graph import StateGraph
from agents import Agent, Runner  # OpenAI SDK

def research_node(state):
    """LangGraph 节点，内部用 OpenAI Agent SDK"""
    agent = Agent(name="Researcher", instructions="...", tools=[...])
    result = Runner.run_sync(agent, input=state["task"])
    return {"research": result.final_output}
```

## 未来趋势

| 趋势 | 影响 |
|------|------|
| MCP 标准化 | 工具层统一，框架更容易互换 |
| 模型能力增强 | 简单任务不再需要框架，原生 API 就够 |
| Agent 平台化 | 框架向"平台"演进（部署、监控、计费） |
| 多模型混用 | 需要模型无关的抽象层 |

## 面试视角

### 面试官可能怎么问

- "你怎么选择 Agent 框架？考虑哪些因素？"
- "LangGraph 和 OpenAI SDK 的核心区别是什么？"
- "什么情况下你会选择不用框架？"

### 30 秒版

> 选型看三个维度：控制流复杂度、是否需要持久化、模型绑定。简单 Agent 用 Claude/OpenAI SDK（15 行搞定）；需要复杂路由和状态恢复用 LangGraph；学习阶段或面试用手写（展示理解原理）。框架间迁移成本很低，真正贵的是模型切换。

### 关键观点

> "先手写理解原理，再用框架提升效率"——这是最佳学习路径。框架不是魔法，它只是把你手写的 50 行代码做了更好的工程化。
