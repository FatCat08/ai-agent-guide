# 规划模式

## 它解决什么问题

ReAct Agent 是"走一步看一步"——每步只考虑下一个动作。对于复杂任务（如"帮我写一篇调研报告"），这种逐步反应式方法容易：

- 遗忘整体目标，陷入某个子任务
- 做重复工作（搜了同一个东西两次）
- 缺乏全局优化（先做了依赖后面步骤的事）

规划模式让 Agent **先想清楚再动手**——生成一个明确的执行计划，然后按计划逐步执行。

## 核心思想

### Plan-and-Execute 架构

```mermaid
graph TD
    A[用户任务] --> B[Planner: 生成计划]
    B --> C[计划: Step 1, 2, 3...]
    C --> D[Executor: 执行 Step 1]
    D --> E{需要调整计划？}
    E -->|否| F[Executor: 执行 Step 2]
    E -->|是| B
    F --> G[...]
    G --> H[最终结果]
```

两个角色：
- **Planner（规划器）**：分析任务，生成步骤列表
- **Executor（执行器）**：逐步执行计划中的每个步骤

### 与 ReAct 的区别

| 维度 | ReAct | Plan-and-Execute |
|------|-------|-----------------|
| 决策方式 | 每步独立决定下一步 | 先全局规划，再逐步执行 |
| 适合任务 | 简单、步骤少 | 复杂、需要全局视野 |
| 灵活性 | 高（随时改方向） | 中（需要重新规划） |
| 效率 | 可能走弯路 | 路径更直接 |
| 实现复杂度 | 低 | 中 |

## 从零实现

### Step 1：Planner — 生成执行计划

```python
import json
from openai import OpenAI

client = OpenAI()

PLANNER_PROMPT = """你是一个任务规划器。给定用户的任务描述，生成一个清晰的执行计划。

输出 JSON 格式：
{
  "goal": "最终目标的简述",
  "steps": [
    {"id": 1, "action": "具体操作描述", "tool": "需要用的工具（可选）"},
    {"id": 2, "action": "...", "depends_on": [1]},
  ]
}

规则：
1. 步骤要具体、可执行
2. 标注步骤间的依赖关系
3. 通常 3-7 步，不要过度拆分
4. 每步应该能在一次工具调用中完成
"""

def create_plan(task: str) -> dict:
    """让 LLM 生成执行计划"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": PLANNER_PROMPT},
            {"role": "user", "content": task},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)
```

示例输出：

```json
{
  "goal": "比较北京和上海的人口密度",
  "steps": [
    {"id": 1, "action": "搜索北京的人口和面积数据", "tool": "search"},
    {"id": 2, "action": "搜索上海的人口和面积数据", "tool": "search"},
    {"id": 3, "action": "计算北京人口密度（人口/面积）", "tool": "calculator", "depends_on": [1]},
    {"id": 4, "action": "计算上海人口密度（人口/面积）", "tool": "calculator", "depends_on": [2]},
    {"id": 5, "action": "对比两个城市的人口密度，给出结论", "depends_on": [3, 4]}
  ]
}
```

### Step 2：Executor — 逐步执行

```python
EXECUTOR_PROMPT = """你是一个任务执行器。你需要执行给定的步骤。

当前整体计划：
{plan}

当前要执行的步骤：
{current_step}

之前步骤的结果：
{previous_results}

使用可用的工具完成这一步。完成后，总结本步的结果。
"""

def execute_step(plan: dict, step: dict, previous_results: dict) -> str:
    """执行计划中的单个步骤"""
    messages = [
        {
            "role": "system",
            "content": EXECUTOR_PROMPT.format(
                plan=json.dumps(plan, ensure_ascii=False),
                current_step=json.dumps(step, ensure_ascii=False),
                previous_results=json.dumps(previous_results, ensure_ascii=False),
            ),
        },
        {"role": "user", "content": f"执行步骤 {step['id']}: {step['action']}"},
    ]

    # 用 ReAct 循环执行这一步
    return run_react_loop(messages, tools=TOOLS, max_iterations=5)
```

### Step 3：编排器 — 协调 Planner 和 Executor

```python
def plan_and_execute(task: str) -> str:
    """Plan-and-Execute Agent 主流程"""
    # 1. 生成计划
    plan = create_plan(task)
    print(f"📋 计划: {plan['goal']}")
    for step in plan["steps"]:
        print(f"  {step['id']}. {step['action']}")

    # 2. 逐步执行
    results = {}
    for step in plan["steps"]:
        # 检查依赖是否完成
        deps = step.get("depends_on", [])
        if not all(d in results for d in deps):
            print(f"  ⚠️ 步骤 {step['id']} 依赖未满足，跳过")
            continue

        print(f"\n  ▶ 执行步骤 {step['id']}: {step['action']}")
        result = execute_step(plan, step, results)
        results[step["id"]] = result
        print(f"  ✓ 结果: {result[:100]}...")

    # 3. 汇总最终结果
    return synthesize_results(plan, results)


def synthesize_results(plan: dict, results: dict) -> str:
    """基于所有步骤结果生成最终回答"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "基于以下计划执行结果，生成简洁的最终回答。",
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"goal": plan["goal"], "results": results},
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0,
    )
    return response.choices[0].message.content
```

## 进阶：自适应重规划

执行过程中可能发现计划有问题（比如某个搜索没有结果）。加入重规划能力：

```python
REPLAN_PROMPT = """你是任务规划器。原计划在执行过程中遇到了问题，需要调整。

原计划：{original_plan}
已完成步骤及结果：{completed_results}
失败步骤：{failed_step}
失败原因：{failure_reason}

请生成调整后的新计划（只包含剩余需要做的步骤）。
"""

def replan_if_needed(
    plan: dict,
    step: dict,
    error: str,
    completed_results: dict,
) -> dict | None:
    """步骤失败时尝试重新规划"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": REPLAN_PROMPT.format(
                    original_plan=json.dumps(plan, ensure_ascii=False),
                    completed_results=json.dumps(completed_results, ensure_ascii=False),
                    failed_step=json.dumps(step, ensure_ascii=False),
                    failure_reason=error,
                ),
            },
            {"role": "user", "content": "生成调整后的计划"},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)
```

## 框架实现：LangGraph Plan-and-Execute

```python
from langgraph.prebuilt import create_react_agent
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI

# LangGraph 中用状态图实现 Plan-and-Execute
# 核心状态包含: plan, current_step, results, is_complete

# 简化示意（完整实现见 LangGraph 官方文档）
builder = StateGraph(PlanExecuteState)
builder.add_node("planner", plan_step)
builder.add_node("executor", execute_step)
builder.add_node("replanner", replan_step)

builder.add_edge(START, "planner")
builder.add_edge("planner", "executor")
builder.add_conditional_edges(
    "executor",
    should_replan,
    {"replan": "replanner", "continue": "executor", "end": END},
)
builder.add_edge("replanner", "executor")

graph = builder.compile()
```

## 何时用 Plan-and-Execute

### 适合的场景

- ✅ 多步骤信息收集（调研报告、竞品分析）
- ✅ 有依赖关系的任务链（先查数据才能计算）
- ✅ 需要并行执行的独立子任务
- ✅ 用户需要看到执行进度

### 不适合的场景

- ❌ 简单的一问一答
- ❌ 步骤不可预知的探索性任务（用 ReAct）
- ❌ 实时交互（规划本身有延迟）

## 与其他模式的组合

| 组合 | 效果 |
|------|------|
| Planning + ReAct | 每个子步骤用 ReAct 循环执行 |
| Planning + Memory | 记住执行历史，避免重复规划 |
| Planning + Reflection | 执行完回顾计划质量，下次改进 |
| Planning + Multi-Agent | 不同子步骤分配给专门的 Agent |

## 面试视角

### 面试官可能怎么问

- "Plan-and-Execute 和 ReAct 有什么区别？各自适合什么场景？"
- "计划执行到一半发现走不通怎么办？"
- "怎么处理步骤之间的依赖关系？"

### 30 秒版回答

> Plan-and-Execute 分两个阶段：先让 LLM 生成完整的执行计划（步骤列表 + 依赖关系），再逐步执行。和 ReAct 的区别是有全局视野，不会走弯路。执行中遇到问题时触发重规划（Replan），调整剩余步骤。适合复杂多步任务，不适合简单问答。

### 2 分钟版

在 30 秒版基础上加：
- Planner 和 Executor 的分工（Planner 只做规划不执行）
- 依赖关系处理（DAG 拓扑排序，可并行的步骤同时执行）
- 重规划的触发条件和策略
- 实际应用（Devin 的任务分解、Claude Code 的 Plan Mode）
- 和 Multi-Agent 的结合（不同 Agent 执行不同子步骤）

## 下一步

→ [多 Agent 编排](/patterns/multi-agent) — 多个 Agent 协作完成复杂任务
