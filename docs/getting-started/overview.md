# Agent 领域全景图

## 什么是 AI Agent

AI Agent 不是"更聪明的聊天机器人"。它是一个能够**自主完成多步骤任务**的系统。

一次 LLM 调用是这样的：

```
输入 → LLM → 输出（完成）
```

一个 Agent 是这样的：

```
目标 → [思考 → 行动 → 观察] × N → 任务完成
```

关键区别：

| | 单次 LLM 调用 | AI Agent |
|---|---|---|
| 控制流 | 调用一次就结束 | 循环执行直到目标达成 |
| 工具使用 | 不能 | 能调用搜索、数据库、API 等 |
| 记忆 | 无状态 | 有短期/长期记忆 |
| 规划 | 无 | 能分解任务、制定计划 |
| 自主性 | 完全被动 | 能自主决定下一步 |

## Agent 的四大核心能力

```mermaid
graph TD
    A[AI Agent] --> B[感知 Perception]
    A --> C[决策 Reasoning]
    A --> D[行动 Action]
    A --> E[记忆 Memory]

    B --> B1[理解用户指令]
    B --> B2[解析工具返回结果]

    C --> C1[推理下一步做什么]
    C --> C2[规划多步骤方案]

    D --> D1[调用外部工具]
    D --> D2[生成最终回答]

    E --> E1[短期：当前对话上下文]
    E --> E2[长期：跨会话知识]
```

### 1. 感知（Perception）

Agent 能理解输入——不仅是用户的自然语言指令，还包括工具返回的结构化数据、错误信息、环境状态等。

### 2. 决策（Reasoning）

Agent 能基于当前状态决定下一步做什么。这是 LLM 的核心价值所在——它能"思考"该调用哪个工具、传什么参数、还是直接回答用户。

### 3. 行动（Action）

Agent 能执行动作——调用 API、查询数据库、搜索网页、读写文件。这通过 Function Calling / Tool Use 实现。

### 4. 记忆（Memory）

Agent 能记住上下文。短期记忆是当前对话历史，长期记忆是跨会话的知识存储（通常用向量数据库实现）。

## 设计模式全景

本指南覆盖的模式及其关系：

```mermaid
graph LR
    subgraph 基础
        FC[Function Calling]
        RE[ReAct]
    end

    subgraph 核心模式
        MEM[记忆模式]
        RAG[RAG 模式]
        PLAN[规划模式]
        MA[多 Agent]
    end

    FC --> RE
    RE --> MEM
    RE --> RAG
    RE --> PLAN
    MEM --> MA
    PLAN --> MA
```

| 模式 | 一句话描述 | 前置知识 |
|------|-----------|---------|
| **Function Calling** | 让 LLM 能调用函数 | 无 |
| **ReAct** | 思考-行动-观察循环 | Function Calling |
| **记忆** | 让 Agent 记住上下文和历史 | ReAct |
| **RAG** | 检索外部知识再生成回答 | ReAct |
| **规划** | 分解任务、制定执行计划 | ReAct |
| **多 Agent** | 多个 Agent 分工协作 | 记忆 + 规划 |

## 技术栈选择

本指南的示例代码使用：

| 组件 | 选择 | 原因 |
|------|------|------|
| 语言 | Python 3.11+ | Agent 领域的主流语言 |
| LLM SDK | openai | 兼容多家提供商（OpenAI、DeepSeek、本地模型） |
| 框架 | LangGraph | 最灵活的图式 Agent 框架 |
| 依赖管理 | uv | 快速、现代的 Python 包管理器 |

::: tip 为什么用 openai SDK 而不是直接用各家的 SDK？
openai SDK 的 Chat Completion API 已经成为事实标准。DeepSeek、Moonshot、本地 Ollama 等都兼容这个接口。用 openai SDK 写的代码，换一行 `base_url` 就能对接不同提供商。
:::

## 推荐学习路径

### 路径 A：循序渐进（推荐）

如果你有后端经验但没接触过 LLM 开发：

```
1. LLM 基础（1-2 小时）
   ↓ 理解 Token、Prompt、API 调用
2. Function Calling（2-3 小时）
   ↓ 让 LLM 能调用函数
3. ReAct 模式（3-4 小时）
   ↓ 构建你的第一个 Agent
4. 任选一个核心模式深入（4-6 小时）
   ↓ Memory / RAG / Planning
5. 多 Agent（4-6 小时）
   ↓ 组合多个 Agent
```

### 路径 B：直接上手

如果你已经用过 LLM API、了解 Function Calling：

```
直接跳到 ReAct 模式 → 然后任选核心模式
```

### 路径 C：面试突击

如果你在准备面试，时间有限：

```
每个模式只看：
- "它解决什么问题"
- "核心思想"
- "面试视角"
```

## 如何使用本指南

每个模式页面都是独立的"食谱"，你可以：

- **按顺序学** — 跟着推荐路径走
- **按需查阅** — 遇到具体问题时翻对应的模式
- **跑代码** — 每个 `examples/` 目录都能独立运行
- **准备面试** — 直接看每页的"面试视角"部分

::: warning 前置要求
- Python 基础（会写函数、类、异步）
- 了解 HTTP API 调用
- 有一个 LLM API key（OpenAI、DeepSeek 等均可）
:::

## 下一步

→ [LLM 基础](/fundamentals/llm-basics) — 从这里开始

或者如果你已经了解 LLM 基础：

→ [Function Calling](/fundamentals/function-calling) — 直接学工具调用
