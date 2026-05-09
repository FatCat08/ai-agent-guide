# 工具生态

## 它解决什么问题

每个 Agent 开发者都在重复造轮子——为同一个服务（GitHub、Slack、数据库）各写一套 Function Calling 接入代码。MCP（Model Context Protocol）是 Anthropic 提出的标准化协议，让工具接入像"装插件"一样简单。

## 核心思想

### 传统方式 vs MCP

```mermaid
graph TB
    subgraph "传统：每个 Agent 各写一遍"
        A1[Agent A] -->|自己写| G1[GitHub API]
        A1 -->|自己写| S1[Slack API]
        B1[Agent B] -->|自己写| G1
        B1 -->|自己写| S1
    end

    subgraph "MCP：标准化接入"
        A2[Agent A] -->|MCP 协议| M[MCP Server]
        B2[Agent B] -->|MCP 协议| M
        M -->|标准接口| G2[GitHub]
        M -->|标准接口| S2[Slack]
    end
```

MCP 的核心价值：
- **工具复用** — 别人写好的 MCP Server 你直接用
- **标准协议** — 不管什么 Agent 框架，都能接入
- **动态发现** — Agent 运行时发现可用工具，不需要硬编码

### MCP 架构

```
Host (Agent 应用)
  └── MCP Client
        └── MCP Server (提供工具)
              ├── Tool: read_file
              ├── Tool: search_code
              └── Resource: project_docs
```

三个核心概念：

| 概念 | 含义 | 类比 |
|------|------|------|
| **Tools** | 可调用的函数 | Function Calling 中的 tools |
| **Resources** | 可读取的数据源 | 文件、数据库表 |
| **Prompts** | 预定义的 prompt 模板 | 角色预设 |

## 工具设计原则

不管用不用 MCP，好的工具设计遵循相同原则：

### 1. 原子性

每个工具做一件事，做到位：

```python
# ❌ 一个工具做太多事
{"name": "manage_file", "description": "创建、读取、更新、删除文件"}

# ✅ 每个操作独立
{"name": "read_file", "description": "读取指定路径的文件内容"}
{"name": "write_file", "description": "将内容写入指定路径的文件"}
{"name": "list_directory", "description": "列出目录中的文件"}
```

### 2. 描述要具体

模型靠描述决定是否调用工具：

```python
# ❌ 太模糊
{"name": "search", "description": "搜索"}

# ✅ 具体
{"name": "search_web", "description": "搜索互联网获取实时信息。当你需要查找最新新闻、实时数据、或你不确定的事实时使用。不要用于搜索本地文件。"}
```

### 3. 参数用 enum 约束

减少模型"编造"参数的可能：

```python
{
    "name": "set_priority",
    "parameters": {
        "type": "object",
        "properties": {
            "priority": {
                "type": "string",
                "enum": ["low", "medium", "high", "critical"],
                "description": "任务优先级",
            }
        },
    },
}
```

### 4. 返回值结构化

工具返回结构化数据，方便模型理解：

```python
# ❌ 返回大段文本
def search(query: str) -> str:
    return "很长的网页内容..."

# ✅ 返回结构化摘要
def search(query: str) -> str:
    results = do_search(query)
    return json.dumps({
        "total_results": len(results),
        "top_results": [
            {"title": r.title, "snippet": r.snippet, "url": r.url}
            for r in results[:3]
        ],
    }, ensure_ascii=False)
```

## 实现 MCP Server

### 最小 MCP Server（Python）

```python
from mcp.server import Server
from mcp.types import Tool, TextContent

app = Server("my-tools")

@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_weather",
            description="获取指定城市的天气",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名称"},
                },
                "required": ["city"],
            },
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "get_weather":
        city = arguments["city"]
        # 实际调用天气 API
        weather = f"{city}: 22°C, 晴"
        return [TextContent(type="text", text=weather)]

    raise ValueError(f"Unknown tool: {name}")

if __name__ == "__main__":
    import asyncio
    from mcp.server.stdio import stdio_server

    asyncio.run(stdio_server(app))
```

### 在 Claude Code 中使用

配置 `~/.claude.json`：

```json
{
  "mcpServers": {
    "my-tools": {
      "command": "python",
      "args": ["path/to/my_mcp_server.py"]
    }
  }
}
```

## 常用 MCP Server 生态

| Server | 功能 | 安装 |
|--------|------|------|
| `@modelcontextprotocol/server-filesystem` | 文件系统操作 | npm |
| `@modelcontextprotocol/server-github` | GitHub API | npm |
| `@modelcontextprotocol/server-postgres` | PostgreSQL 查询 | npm |
| `@modelcontextprotocol/server-brave-search` | Brave 搜索 | npm |
| `mcp-server-sqlite` | SQLite 操作 | pip |

## 动态工具注册

让 Agent 运行时动态加载工具：

```python
class ToolRegistry:
    """动态工具注册表"""

    def __init__(self):
        self._tools: dict[str, dict] = {}
        self._handlers: dict[str, callable] = {}

    def register(self, name: str, description: str, schema: dict, handler: callable):
        """注册一个新工具"""
        self._tools[name] = {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": schema,
            },
        }
        self._handlers[name] = handler

    def get_tools(self) -> list[dict]:
        """获取所有工具定义（用于 API 调用）"""
        return list(self._tools.values())

    def execute(self, name: str, arguments: dict) -> str:
        """执行工具"""
        handler = self._handlers.get(name)
        if handler is None:
            return f"错误：工具 '{name}' 不存在"
        return handler(**arguments)

# 使用
registry = ToolRegistry()
registry.register(
    name="get_weather",
    description="获取城市天气",
    schema={"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
    handler=get_weather,
)
```

## 权衡与陷阱

| 陷阱 | 描述 | 解决方案 |
|------|------|---------|
| 工具太多 | 给模型 50 个工具，它反而选不好 | 控制在 10-15 个以内，或动态加载 |
| 描述不清 | 模型不知道什么时候用什么工具 | 写清楚适用场景和限制 |
| 权限失控 | 工具能执行危险操作（删除文件） | 加确认步骤、权限控制 |
| 返回太大 | 工具返回整个网页/文件 | 截断 + 摘要 |

## 面试视角

### 面试官可能怎么问

- "MCP 是什么？解决什么问题？"
- "怎么设计好的 Agent 工具？"
- "工具太多时怎么处理？"

### 30 秒版回答

> MCP 是 Anthropic 提出的标准化工具协议，让 Agent 像装插件一样接入工具，解决重复造轮子问题。好的工具设计遵循：原子性（一个工具做一件事）、描述具体（让模型知道何时用）、参数约束（用 enum 减少幻觉）、结构化返回（方便模型理解）。工具过多时可以动态加载或分组。

### 2 分钟版

在 30 秒版基础上加：
- MCP 的三要素（Tools/Resources/Prompts）
- Server/Client 架构和通信方式（stdio/SSE）
- 实际 MCP Server 开发流程
- 与 OpenAI Function Calling 的关系（MCP 是更上层的标准）
- 安全考虑（沙箱、权限、确认机制）
