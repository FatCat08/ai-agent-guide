---
layout: home

hero:
  name: AI Agent 开发指南
  text: 系统学习 Agent 设计模式
  tagline: 按模式组织，从零实现到框架实践的中文指南。面向有后端经验的开发者。
  actions:
    - theme: brand
      text: 开始学习 →
      link: /getting-started/overview
    - theme: alt
      text: 查看模式食谱
      link: /patterns/memory

features:
  - icon: 🧩
    title: 按模式组织，不按框架
    details: 框架 API 几个月就变，设计模式的保鲜期长得多。学会模式，换框架只是换语法。
  - icon: 🔨
    title: 从零实现 + 框架对比
    details: 每个模式先用纯 Python + LLM API 手写核心逻辑，再看框架怎么做。理解"框架帮你做了什么"。
  - icon: 🎯
    title: 深度优于广度
    details: 5 个核心模式做深做透，不做百科全书。每个模式有完整的代码、架构图、权衡分析。
  - icon: 💼
    title: 面试视角内置
    details: 每页都有"面试视角"——面试官怎么问、怎么组织回答、你能讲的具体经验。
---

## 这是什么

一份按**设计模式**组织的 AI Agent 开发学习指南。不是框架文档的翻译，不是 API 调用教程的堆砌。

每个模式页面是一份独立的"食谱"：

1. **它解决什么问题** — 一句话说清楚
2. **核心思想** — 设计原理 + 架构图
3. **从零实现** — 纯 Python，无框架依赖
4. **框架实现** — LangGraph 实现同一模式
5. **权衡与陷阱** — 什么时候该用/不该用
6. **面试视角** — 30 秒/2 分钟/深入版回答

## 面向谁

- **有后端经验的开发者**，想系统学习 Agent 开发
- **准备技术面试**，需要展示 Agent/LLM 领域的深度
- **同行开发者**，想找一份结构化的中文参考资料

## 核心模式

| 模式 | 解决的问题 | 状态 |
|------|-----------|------|
| [ReAct](/fundamentals/react-pattern) | LLM 如何交替思考和行动 | 📋 计划中 |
| [记忆](/patterns/memory) | Agent 如何记住上下文 | 📋 计划中 |
| [RAG](/patterns/rag) | Agent 如何利用外部知识 | 📋 计划中 |
| [规划](/patterns/planning) | Agent 如何分解复杂任务 | 📋 计划中 |
| [多 Agent](/patterns/multi-agent) | 多个 Agent 如何协作 | 📋 计划中 |
