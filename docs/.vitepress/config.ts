import { defineConfig } from 'vitepress'

export default defineConfig({
  title: 'AI Agent 开发指南',
  description: '系统学习 Agent 设计模式 — 从零实现到框架实践',
  lang: 'zh-CN',
  base: '/ai-agent-guide/',

  markdown: {
    mermaid: true,
  },

  themeConfig: {
    nav: [
      { text: '首页', link: '/' },
      { text: '快速开始', link: '/getting-started/overview' },
      { text: '模式食谱', link: '/patterns/memory' },
    ],

    sidebar: [
      {
        text: '开始',
        items: [
          { text: '全景图', link: '/getting-started/overview' },
        ],
      },
      {
        text: '基础知识',
        items: [
          { text: 'LLM 基础', link: '/fundamentals/llm-basics' },
          { text: 'Function Calling', link: '/fundamentals/function-calling' },
          { text: 'ReAct 模式', link: '/fundamentals/react-pattern' },
        ],
      },
      {
        text: '模式食谱',
        items: [
          { text: '记忆模式', link: '/patterns/memory' },
          { text: 'RAG 模式', link: '/patterns/rag' },
          { text: '规划模式', link: '/patterns/planning' },
          { text: '多 Agent 编排', link: '/patterns/multi-agent' },
          { text: '工具生态', link: '/patterns/tool-ecosystem' },
        ],
      },
      {
        text: '框架实践',
        items: [
          { text: 'LangGraph', link: '/frameworks/langgraph' },
          { text: 'Claude Agent SDK', link: '/frameworks/claude-agent-sdk' },
          { text: 'OpenAI Agents SDK', link: '/frameworks/openai-agents' },
          { text: '框架对比', link: '/frameworks/comparison' },
        ],
      },
    ],

    socialLinks: [
      { icon: 'github', link: 'https://github.com/' },
    ],

    outline: {
      label: '目录',
    },

    docFooter: {
      prev: '上一篇',
      next: '下一篇',
    },
  },
})
