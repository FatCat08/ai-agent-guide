# LLM 基础

## 它解决什么问题

构建 Agent 之前，你需要理解 LLM 的工作方式——不是理论上的"Transformer 架构"，而是实际开发中会遇到的：Token 怎么计费、Temperature 怎么影响输出、Chat Completion API 长什么样。

## 核心概念

### Token：LLM 的计费单位

LLM 不是按字数计费，而是按 **Token** 计费。Token 是模型处理文本的最小单位。

```
"Hello, world!" → ["Hello", ",", " world", "!"] → 4 tokens
"你好世界" → ["你", "好", "世", "界"] → 4 tokens (中文通常一字一token)
```

实际开发中需要关心的：

| 概念 | 含义 | 为什么重要 |
|------|------|-----------|
| Input tokens | 你发给模型的文本长度 | 影响费用和延迟 |
| Output tokens | 模型生成的文本长度 | 通常比 input 贵 2-4 倍 |
| Context window | 模型能处理的最大 token 数 | 超过就会报错或截断 |
| TPM (Tokens per minute) | API 速率限制 | 高并发时会被限流 |

::: tip 实用参考
- GPT-4o：128K context，input $2.5/M tokens，output $10/M tokens
- GPT-4o-mini：128K context，input $0.15/M tokens，output $0.6/M tokens
- DeepSeek-V3：64K context，价格约 GPT-4o-mini 的 1/10

开发调试阶段用 gpt-4o-mini 或 DeepSeek，成本几乎可以忽略。
:::

### Temperature：控制输出的"随机性"

```python
# temperature=0：确定性输出，每次结果相同
# 适合：代码生成、JSON 输出、工具调用
response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[...],
    temperature=0
)

# temperature=0.7：适度随机
# 适合：对话、创意写作
response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[...],
    temperature=0.7
)
```

**Agent 开发中**：几乎总是用 `temperature=0`。你希望 Agent 的决策是确定性的——给同样的输入，应该做同样的事。

### Messages：对话的结构

Chat Completion API 的核心数据结构是 `messages` 数组：

```python
messages = [
    {"role": "system", "content": "你是一个有帮助的助手。"},
    {"role": "user", "content": "北京今天天气怎么样？"},
    {"role": "assistant", "content": "我没有实时天气数据..."},
    {"role": "user", "content": "那你能帮我查一下吗？"},
]
```

三种角色：

| 角色 | 含义 | Agent 中的作用 |
|------|------|---------------|
| `system` | 系统指令，设定行为规则 | 定义 Agent 的身份和工具使用规则 |
| `user` | 用户输入 | 任务指令 |
| `assistant` | 模型的回复 | Agent 的思考和行动历史 |

还有一个 Agent 开发中至关重要的角色：

| 角色 | 含义 | Agent 中的作用 |
|------|------|---------------|
| `tool` | 工具调用的返回结果 | 告诉模型工具执行后的结果 |

## 第一次 API 调用

### 安装

```bash
pip install openai
# 或用 uv
uv add openai
```

### 基础调用

```python
from openai import OpenAI

client = OpenAI()  # 自动读取 OPENAI_API_KEY 环境变量

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[
        {"role": "system", "content": "你是一个简洁的助手，用中文回答。"},
        {"role": "user", "content": "什么是 AI Agent？用一句话回答。"},
    ],
    temperature=0,
)

print(response.choices[0].message.content)
# → AI Agent 是能够自主感知环境、做出决策并执行动作来完成目标的智能系统。
```

### 使用兼容接口（DeepSeek / Ollama）

```python
# DeepSeek
client = OpenAI(
    api_key="your-deepseek-key",
    base_url="https://api.deepseek.com"
)

# 本地 Ollama
client = OpenAI(
    api_key="ollama",  # 任意值
    base_url="http://localhost:11434/v1"
)
```

代码完全不用改，只换 `base_url` 和 `api_key`。

### 流式输出

```python
stream = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "解释什么是 Token"}],
    stream=True,
)

for chunk in stream:
    content = chunk.choices[0].delta.content
    if content:
        print(content, end="", flush=True)
```

## 开发实践

### 环境变量管理

```bash
# .env 文件（不要提交到 git）
OPENAI_API_KEY=sk-xxx
OPENAI_BASE_URL=https://api.openai.com/v1  # 可选，换提供商时用
```

```python
# 用 python-dotenv 加载
from dotenv import load_dotenv
load_dotenv()

client = OpenAI()  # 自动读取环境变量
```

### 错误处理

```python
from openai import OpenAI, APIError, RateLimitError

client = OpenAI()

try:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "hello"}],
    )
except RateLimitError:
    # 被限流，等一会儿重试
    print("Rate limited, retrying...")
except APIError as e:
    # 其他 API 错误
    print(f"API error: {e}")
```

### 常见坑

1. **Context window 溢出** — 对话越来越长，最终超过限制。Agent 需要记忆管理策略。
2. **输出不是 JSON** — 即使你要求输出 JSON，模型有时会加上 markdown 代码块。用 `response_format={"type": "json_object"}` 强制。
3. **费用失控** — 循环调用时忘记设退出条件，一个 bug 烧掉几十块。开发时设 `max_tokens` 上限。

## 面试视角

### 面试官可能怎么问

- "Token 是什么？Context window 满了怎么办？"
- "Temperature 设成 0 和 1 有什么区别？Agent 该用哪个？"
- "怎么控制 LLM API 的调用成本？"

### 30 秒版回答

> Token 是 LLM 处理文本的最小单位，也是计费单位。中文大约一字一 token。Context window 是单次能处理的最大 token 数，满了需要做摘要或截断历史消息。Agent 开发中 temperature 通常设 0，确保决策确定性。

### 2 分钟版

在 30 秒版基础上加：
- Input/output token 的价格差异
- `response_format` 强制 JSON 输出
- 流式输出在 Agent 中的用途（实时反馈中间状态）
- 开发/生产模型选择策略（调试用 mini，生产用 4o）

## 下一步

→ [Function Calling](/fundamentals/function-calling) — 让 LLM 能调用函数
