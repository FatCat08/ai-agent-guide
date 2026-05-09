# RAG 模式

## 它解决什么问题

LLM 的知识有两个致命问题：

1. **过时** — 训练数据有截止日期，不知道最近发生的事
2. **幻觉** — 对不确定的事实，会自信地编造答案

RAG（Retrieval-Augmented Generation）让 Agent 先检索相关文档，再基于检索结果生成回答。这不是"让 LLM 更聪明"，而是"给它正确的参考资料"。

## 核心思想

```mermaid
graph LR
    Q[用户问题] --> E[Embedding 向量化]
    E --> S[向量搜索]
    S --> R[Top-K 相关文档]
    R --> P[拼接到 Prompt]
    P --> L[LLM 生成回答]
    L --> A[带引用的回答]

    K[(知识库<br/>向量数据库)] --> S
```

三个阶段：
1. **索引（Indexing）** — 把文档切片、向量化、存入数据库（离线）
2. **检索（Retrieval）** — 用户提问时，搜索最相关的文档片段
3. **生成（Generation）** — 把检索到的内容拼入 prompt，让 LLM 生成回答

## 从零实现

### Step 1：文档切片（Chunking）

```python
def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """将长文本切成重叠的片段"""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - overlap  # 重叠，避免切断语义
    return chunks
```

::: warning 切片策略很重要
切片太大 → 检索不精确，噪音多。切片太小 → 丢失上下文。实践中 300-800 字符 + 50-100 重叠是合理起点。
:::

### Step 2：向量化 + 存储

```python
from openai import OpenAI
import chromadb

client = OpenAI()
chroma = chromadb.PersistentClient(path="./rag_db")
collection = chroma.get_or_create_collection("documents")

def index_document(doc_id: str, text: str, metadata: dict = None):
    """将文档切片并存入向量数据库"""
    chunks = chunk_text(text)

    for i, chunk in enumerate(chunks):
        embedding = client.embeddings.create(
            model="text-embedding-3-small",
            input=chunk,
        ).data[0].embedding

        collection.add(
            ids=[f"{doc_id}_chunk_{i}"],
            embeddings=[embedding],
            documents=[chunk],
            metadatas=[{**(metadata or {}), "chunk_index": i, "doc_id": doc_id}],
        )
```

### Step 3：检索

```python
def retrieve(query: str, top_k: int = 5) -> list[dict]:
    """根据问题检索最相关的文档片段"""
    query_embedding = client.embeddings.create(
        model="text-embedding-3-small",
        input=query,
    ).data[0].embedding

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
    )

    return [
        {"content": doc, "metadata": meta, "distance": dist}
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        )
    ]
```

### Step 4：生成回答

```python
RAG_PROMPT = """基于以下参考资料回答用户问题。

规则：
1. 只基于参考资料回答，不要编造
2. 如果参考资料中没有相关信息，明确说"根据现有资料无法回答"
3. 在回答中标注信息来源

参考资料：
{context}
"""

def rag_answer(question: str) -> str:
    """RAG 完整流程：检索 + 生成"""
    # 检索
    docs = retrieve(question, top_k=5)
    context = "\n\n---\n\n".join(
        f"[来源: {d['metadata'].get('doc_id', '未知')}]\n{d['content']}"
        for d in docs
    )

    # 生成
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": RAG_PROMPT.format(context=context)},
            {"role": "user", "content": question},
        ],
        temperature=0,
    )
    return response.choices[0].message.content
```

## 优化策略

### 检索优化

| 策略 | 描述 | 适用场景 |
|------|------|---------|
| **Hybrid Search** | 向量搜索 + 关键词搜索结合 | 专业术语多的领域 |
| **Query Rewriting** | 用 LLM 重写查询，提高检索命中率 | 用户问题表述模糊 |
| **Re-ranking** | 检索后用 Cross-encoder 重排序 | 对准确性要求高 |
| **多路召回** | 不同策略各召回 N 条，合并去重 | 综合性问答 |

### Query Rewriting 示例

```python
def rewrite_query(original_query: str) -> list[str]:
    """将用户问题改写为多个搜索查询"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "将用户问题改写为 3 个不同角度的搜索查询，用 JSON 数组返回。",
            },
            {"role": "user", "content": original_query},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)["queries"]
```

### 切片优化

| 策略 | 描述 |
|------|------|
| **按语义切片** | 用 LLM 判断段落边界，而不是固定字数 |
| **层次索引** | 粗粒度（整段摘要）+ 细粒度（原文片段） |
| **父子引用** | 检索到细粒度片段时，同时返回其所属的完整段落 |

## RAG as Agent Tool

把 RAG 当作 Agent 的一个工具：

```python
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "在内部知识库中搜索相关信息。当你需要查找公司政策、产品文档、技术规范时使用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询",
                    }
                },
                "required": ["query"],
            },
        },
    },
]

def search_knowledge_base(query: str) -> str:
    """Agent 工具：检索知识库"""
    docs = retrieve(query, top_k=3)
    return "\n\n".join(d["content"] for d in docs)
```

这样 Agent 可以自主决定何时需要查知识库，而不是每次都强制检索。

## 权衡与陷阱

| 陷阱 | 描述 | 解决方案 |
|------|------|---------|
| 检索到但不相关 | 向量相似≠语义相关 | 设距离阈值 + Re-ranking |
| 切片切断上下文 | 重要信息被切成两半 | 重叠切片 + 父子引用 |
| 回答不引用来源 | 用户无法验证 | Prompt 中要求标注引用 |
| 索引过期 | 文档更新了但索引没更新 | 增量更新 + 版本管理 |
| Token 超限 | 检索太多塞不进 context | 限制 top_k + 摘要长文档 |

## 面试视角

### 面试官可能怎么问

- "RAG 的完整流程是什么？"
- "怎么评估 RAG 系统的效果？"
- "切片策略怎么选择？"
- "RAG 和 fine-tuning 的区别和适用场景？"

### 30 秒版回答

> RAG 分三步：索引（文档切片→向量化→存数据库）、检索（用户问题向量化→相似度搜索→Top-K 文档）、生成（检索结果拼入 prompt→LLM 生成回答）。核心优势是解决知识过时和幻觉问题，且不需要重新训练模型。

### 2 分钟版

在 30 秒版基础上加：
- 切片策略选择（固定大小 vs 语义切分）
- 检索优化（hybrid search, query rewriting, re-ranking）
- 评估指标（召回率、准确率、Answer Relevancy）
- RAG vs Fine-tuning（RAG 适合知识更新频繁；Fine-tuning 适合改变模型行为风格）
- 在 Agent 中作为工具使用 vs 作为固定管道

## 下一步

→ [规划模式](/patterns/planning) — 让 Agent 先想清楚再动手
