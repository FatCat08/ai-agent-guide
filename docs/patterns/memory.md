# 记忆模式

## 它解决什么问题

LLM 是无状态的。每次 API 调用都是从零开始——它不记得上一轮对话说了什么，更不记得昨天的交互。记忆模式让 Agent 能够：

- 在单次对话中保持上下文连贯
- 跨会话记住用户偏好和历史
- 在长任务中不丢失关键信息

## 核心思想

Agent 的记忆分三层，对应人类认知的类比：

```mermaid
graph TB
    subgraph "Agent 记忆体系"
        WM["工作记忆<br/>(Scratchpad)<br/>当前任务的临时笔记"]
        STM["短期记忆<br/>(对话历史)<br/>本次会话的消息列表"]
        LTM["长期记忆<br/>(持久存储)<br/>跨会话的知识库"]
    end

    WM --> STM --> LTM

    style WM fill:#ffd,stroke:#aa0
    style STM fill:#ddf,stroke:#00a
    style LTM fill:#dfd,stroke:#0a0
```

| 类型 | 存储位置 | 生命周期 | 容量 | 典型实现 |
|------|---------|---------|------|---------|
| 工作记忆 | messages 中的特殊字段 | 单个任务 | 极小 | System prompt 中的 scratchpad |
| 短期记忆 | messages 数组 | 单次会话 | Context window | 对话历史管理 |
| 长期记忆 | 外部数据库 | 永久 | 无限 | 向量数据库 / KV 存储 |

## 短期记忆：对话历史管理

### 最简实现

```python
messages = [
    {"role": "system", "content": "你是一个有帮助的助手。"},
]

def chat(user_input: str) -> str:
    messages.append({"role": "user", "content": user_input})

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0,
    )

    assistant_msg = response.choices[0].message.content
    messages.append({"role": "assistant", "content": assistant_msg})
    return assistant_msg
```

问题：messages 越来越长，最终超出 context window。

### 策略一：滑动窗口

保留最近 N 轮对话，丢弃更早的消息：

```python
MAX_HISTORY = 20  # 保留最近 20 条消息

def trim_messages(messages: list) -> list:
    system_msg = messages[0]  # 始终保留 system prompt
    history = messages[1:]

    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]

    return [system_msg] + history
```

优点：简单、可预测。缺点：丢失早期重要信息。

### 策略二：摘要压缩

用 LLM 把旧对话压缩成摘要：

```python
def summarize_history(messages: list) -> list:
    system_msg = messages[0]
    old_messages = messages[1:-10]  # 保留最近 10 条原文
    recent_messages = messages[-10:]

    if len(old_messages) < 10:
        return messages  # 还不需要压缩

    # 让 LLM 压缩旧消息
    summary_response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "将以下对话历史压缩为简短摘要，保留关键事实和决策："},
            {"role": "user", "content": format_messages(old_messages)},
        ],
        temperature=0,
    )

    summary = summary_response.choices[0].message.content

    return [
        system_msg,
        {"role": "system", "content": f"[之前对话摘要]\n{summary}"},
        *recent_messages,
    ]
```

优点：保留关键信息。缺点：有信息损失，额外 API 调用。

### 策略三：Token 计数 + 截断

基于实际 token 数量决定何时截断：

```python
import tiktoken

def count_tokens(messages: list, model: str = "gpt-4o-mini") -> int:
    enc = tiktoken.encoding_for_model(model)
    total = 0
    for msg in messages:
        total += len(enc.encode(msg["content"])) + 4  # 4 tokens for role/formatting
    return total

MAX_TOKENS = 100_000  # 留 28K 给输出和安全边际

def trim_by_tokens(messages: list) -> list:
    while count_tokens(messages) > MAX_TOKENS and len(messages) > 2:
        messages.pop(1)  # 删除最早的非 system 消息
    return messages
```

## 工作记忆：Scratchpad

让 Agent 在推理过程中维护一个"笔记本"，记录关键中间状态：

```python
SYSTEM_PROMPT = """你是一个研究助手。

你有一个 scratchpad 用于记录关键发现。在每次回答时，更新你的 scratchpad。

<scratchpad>
{scratchpad_content}
</scratchpad>

规则：
1. 发现重要信息时，添加到 scratchpad
2. 信息被证伪时，从 scratchpad 删除
3. 最终回答时，基于 scratchpad 中的信息回答
"""

def update_scratchpad(current: str, new_findings: str) -> str:
    """用 LLM 更新 scratchpad 内容"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "更新以下笔记，加入新发现，删除已过时的信息。保持简洁。"},
            {"role": "user", "content": f"当前笔记：\n{current}\n\n新发现：\n{new_findings}"},
        ],
        temperature=0,
    )
    return response.choices[0].message.content
```

工作记忆特别适合需要多步推理的任务（如研究、代码调试），Agent 可以"写下"中间发现，避免在长对话中遗忘。

## 长期记忆：跨会话持久化

### 方案一：向量数据库

适合"记住大量文本，按语义检索"的场景：

```python
from openai import OpenAI
import chromadb

client = OpenAI()
chroma = chromadb.PersistentClient(path="./memory_db")
collection = chroma.get_or_create_collection("agent_memory")

def store_memory(text: str, metadata: dict = None):
    """存储一条记忆"""
    embedding = client.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    ).data[0].embedding

    collection.add(
        ids=[f"mem_{hash(text)}"],
        embeddings=[embedding],
        documents=[text],
        metadatas=[metadata or {}],
    )

def recall(query: str, top_k: int = 5) -> list[str]:
    """根据查询检索相关记忆"""
    embedding = client.embeddings.create(
        model="text-embedding-3-small",
        input=query,
    ).data[0].embedding

    results = collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
    )
    return results["documents"][0]
```

### 方案二：结构化 KV 存储

适合"记住用户偏好、配置等结构化信息"：

```python
import json
from pathlib import Path

MEMORY_FILE = Path("./user_preferences.json")

def load_preferences() -> dict:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text())
    return {}

def save_preference(key: str, value: str):
    prefs = load_preferences()
    return {**prefs, key: value}  # 不可变：返回新字典

def inject_preferences(messages: list) -> list:
    """把用户偏好注入 system prompt"""
    prefs = load_preferences()
    if not prefs:
        return messages

    prefs_text = "\n".join(f"- {k}: {v}" for k, v in prefs.items())
    system_msg = messages[0]
    enhanced_system = {
        **system_msg,
        "content": system_msg["content"] + f"\n\n[用户偏好]\n{prefs_text}",
    }
    return [enhanced_system] + messages[1:]
```

### 何时用向量 vs KV

| 场景 | 推荐方案 |
|------|---------|
| 用户偏好、配置项 | KV 存储 |
| 对话历史归档 | 向量数据库 |
| 知识库检索（RAG） | 向量数据库 |
| 任务执行记录 | 结构化数据库（SQLite） |

## 实战：带记忆的 Agent

把三层记忆整合到 ReAct Agent 中：

```python
def run_agent_with_memory(user_message: str, session_id: str) -> str:
    # 1. 加载长期记忆（用户偏好）
    preferences = load_preferences()

    # 2. 检索相关历史记忆
    relevant_memories = recall(user_message, top_k=3)
    memory_context = "\n".join(f"- {m}" for m in relevant_memories)

    # 3. 构建带记忆的 system prompt
    system_prompt = f"""你是用户的私人助手。

[用户偏好]
{json.dumps(preferences, ensure_ascii=False)}

[相关历史记忆]
{memory_context}

基于以上信息提供个性化回答。"""

    # 4. 加载短期记忆（本次会话历史）
    messages = load_session_history(session_id)
    messages[0] = {"role": "system", "content": system_prompt}
    messages.append({"role": "user", "content": user_message})

    # 5. 调用 Agent 循环
    response = run_react_loop(messages)

    # 6. 保存到短期记忆
    save_session_history(session_id, messages)

    # 7. 提取并保存长期记忆（如果有值得记住的信息）
    store_memory(f"用户问: {user_message}\n助手答: {response}")

    return response
```

## 权衡与陷阱

| 陷阱 | 描述 | 解决方案 |
|------|------|---------|
| 记忆过载 | 注入太多记忆导致 context window 拥挤 | 设检索数量上限，按相关性排序 |
| 记忆污染 | 错误信息被长期记住 | 加时间衰减，定期清理 |
| 隐私问题 | 存储了敏感用户数据 | 加密存储，设过期时间 |
| 检索噪音 | 向量搜索返回不相关内容 | 设相似度阈值，加元数据过滤 |

## 面试视角

### 面试官可能怎么问

- "Agent 的记忆系统怎么设计？有几种类型？"
- "对话太长超出 context window 怎么办？"
- "怎么实现跨会话的记忆？"

### 30 秒版回答

> Agent 记忆分三层：工作记忆（当前任务的 scratchpad）、短期记忆（本次对话的 messages 数组）、长期记忆（向量数据库或 KV 存储）。短期记忆超长时用滑动窗口或摘要压缩。长期记忆用 embedding 语义检索，在每次对话开始时注入相关上下文。

### 2 分钟版

在 30 秒版基础上加：
- Token 计数 + 截断策略
- 向量数据库 vs KV 存储的选型依据
- 记忆注入的时机（system prompt vs 动态检索）
- 记忆衰减和清理策略
- 与 RAG 的关系（RAG 是长期记忆的一种应用）

## 下一步

→ [RAG 模式](/patterns/rag) — 让 Agent 基于外部知识库回答问题
