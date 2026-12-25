export const TRANSLATIONS = {
  'zh-CN': {
    meta: {
      title: 'SlateBI — 为 AI 原生 BI 准备的一块干净底板',
      description: 'SlateBI 是面向 AI 时代的轻量级 BI 呈现层：声明式数据契约与独立前端页面两层解耦，原生支持 MCP 与 Fail-Closed SQL 治理，告别沉重拖拉拽画布。',
      themeToDark: '切换深色模式',
      themeToLight: '切换明亮模式',
      menuOpen: '打开导航菜单',
      menuClose: '关闭导航菜单',
    },
    brand: { tag: 'AI-Native BI' },
    nav: {
      why: '为何而生',
      philosophy: '产品理念',
      architecture: '双层架构',
      security: '安全底线',
      boundaries: '定位边界',
    },
    hero: {
      badge: '架构设计 & 开源演进中 · 轻量 AI 原生 BI',
      titleLine1: '为 AI 原生 BI 准备的',
      titleLine2: '一块干净底板',
      subtitle: '告别沉重的拖拉拽画布与脆弱宏脚本。SlateBI 将“声明式数据契约”与“标准前端呈现层”彻底解耦，让 AI 自由编排轻盈看板，让平台网关牢牢守住安全底线。',
      ctaPrimary: '探索产品理念',
      ctaSecondary: '了解双层解耦架构',
      metric1: '看板前端零 SQL 泄漏',
      metric2: 'Fail-Closed AST 治理链路',
      metric3: '无状态流式 HTTP 智能体协议',
    },
    stage: {
      tabRevenue: '经营总览',
      tabChannel: '渠道归因',
      tabInventory: '运营预警',
      conceptBadge: '架构概念示意 · 纯静态渲染',
      pause: '暂停动效',
      play: '恢复动效',
      mcpTag: 'via /mcp · Agent 编排',
      guardrail: 'SQL 守卫',
      verified: 'AST & RLS 已校验',
    },
    why: {
      kicker: 'PARADIGM SHIFT · 范式转移',
      title: '为什么是 SlateBI？',
      lead: '传统拖拉拽 BI 诞生于手写前端昂贵的年代。AI 时代已经到来：大模型天然精通结构化文本、SQL 与标准 Web 代码，却不擅长在封闭的私有画布里点选属性面板。',
      legacyBadge: '旧抽象层',
      legacyTitle: '沉重的拖拉拽画布',
      legacyDesc: '为了“免代码”，团队在嵌套属性面板、私有 JSON Schema 与脆弱的宏脚本中不断妥协。',
      legacyItem1: '闭源私有画布，AI 编程助手难以直接读写与重构',
      legacyItem2: '受限于厂商预设组件壳子，复杂交互与视觉表现力封顶',
      legacyItem3: '看板配置与指标口径散落各处，难以代码评审与版本回滚',
      legacyItem4: '重型平台捆绑 ETL 与复杂组织树，部署与维护成本高昂',
      modernBadge: 'AI 原生底板',
      modernTitle: 'SlateBI：回归干净、可控的底板',
      modernDesc: '去掉多余的画布负担，用“声明式数据契约 + 标准 Web 页面”释放 AI 的全部表达力。',
      modernItem1: '原生适配 AI Agent：通过 /mcp 协议直接创建、校验与迭代资产',
      modernItem2: '标准 HTML / CSS / JS 交付，布局、动效与联动体验无上限',
      modernItem3: '一切皆文本与声明式契约，天然支持 Diff 评审与一键回滚',
      modernItem4: '统一 Data Gateway 兜底 AST 与行级权限，创作者零凭证接触',
    },
    philosophy: {
      kicker: 'PRODUCT PHILOSOPHY · 产品理念',
      title: '五大原则，定义轻盈而可信的 BI 体验',
      lead: '克制边界，把复杂留在应该待的地方，把自由还给表达与洞察。',
      p1Title: '只做轻薄的呈现层，不做重型数据工厂',
      p1Desc: 'SlateBI 刻意不介入 ETL、数据加工与重型数据治理。数据的清洗与建模属于上游数仓与数据团队；SlateBI 专注于“最后一公里”——把准备好的数据轻盈、直观、可靠地转化为业务体验。',
      p2Title: 'AI 原生看板，打破组件与布局上限',
      p2Desc: '看板以“声明式数据契约 + 独立前端页面”交付。标准可读的代码让 AI 能高效生成、调整与重构，排版、联动与细节交互不再受制于组件壳子。',
      p3Title: '上层自由创造，底层守住底线',
      p3Desc: '表达自由与安全边界清晰解耦。数据访问、权限与审计始终由平台统一兜底，创作者无需接触底层凭证即可自由迭代，看板之间彼此隔离、可评审、可回滚。',
      p4Title: '一次定义，多端复用',
      p4Desc: '固定看板与对话式问数不再割裂。业务主题（Subject）、指标口径与已验证查询（VQR）只需沉淀一次，即可同时驱动看板与 AI 问数，口径统一、答案可信。',
      p5Title: '默认克制，逐步覆盖更多人群',
      p5Desc: '不重复造沉重的组织架构与复杂权限树：独立使用极简开箱，企业落地自然融入既有身份体系。研发者顺滑接入日常 AI 编程助手，非技术人员逐步享受平台内置的对话式创作体验。',
    },
    arch: {
      kicker: 'DECOUPLED ARCHITECTURE · 双层资产模型',
      title: 'Subject → Dataset / Board 清晰解耦',
      lead: 'SQL 严格收敛在声明式数据契约中，看板页面保持零 SQL 纯净；所有数据请求统一通过轻量 SDK 经由 Data Gateway 安全执行。',
      layer1Name: 'Subject · 分析主题',
      layer1Sub: '业务域边界与安全作用域',
      layer2Name: 'Dataset · 声明式数据契约',
      layer2Sub: '参数化 SQL 与可复用 VQR 资产',
      layer3Name: 'Board · 纯净前端呈现层',
      layer3Sub: '零 SQL 独立页面 + slate-sdk.js',
      layer4Name: '/mcp · 智能体编排协议',
      layer4Sub: '无状态 Streamable HTTP 创作闭环',
    },
    security: {
      kicker: 'FAIL-CLOSED GOVERNANCE · 铁壁安全底线',
      title: '每一条查询，都必须穿越 6 道硬核防线',
      lead: '不靠 Prompt 祈祷，不靠脆弱正则。无论是看板查询还是 AI 通过 /mcp 发起的试跑，都必须经过基于 sqlglot AST 的 Fail-Closed 校验与重写。',
      s1: '模板渲染',
      s2: '注释剥离',
      s3: 'AST 语法校验',
      s4: '表白名单拦截',
      s5: '内层 RLS 包裹',
      s6: 'LIMIT 封顶',
      ruleLabel: '底线策略',
      gateTitle: '前端静态安全闸门（Board Static Gate）',
      gateDesc: '所有看板页面在发布前均通过静态扫描：禁止原始 fetch / axios / XHR、禁止跨帧访问 window.parent / top.location、禁止失控的 setInterval，确保数据访问 100% 走受控 SDK。',
    },
    bounds: {
      kicker: 'SCOPE DISCIPLINE · 克制的边界',
      title: 'SlateBI 聚焦什么，刻意不做什么',
      lead: '优秀的基础设施不是大而全的巨无霸，而是边界清晰、可组合、长期可维护的干净模块。',
      yesTitle: 'SlateBI 聚焦于',
      yes1: '轻量、灵活、AI 原生的 BI 看板呈现体验',
      yes2: '有口径约束、基于 VQR 与语义模型的可信 AI 问数',
      yes3: '清晰、薄而稳的 Fail-Closed 安全与权限边界',
      yes4: '极简开箱体验与可插拔的企业身份接入',
      noTitle: 'SlateBI 刻意不做',
      no1: '沉重的拖拉拽可视化画布设计器',
      no2: '脱离业务定义的黑盒自由问答',
      no3: 'ETL、数仓加工与重型数据治理流水线',
      no4: '臃肿的组织架构树与复杂 RBAC 权限管理',
    },
    roadmap: {
      p1Tag: 'Phase 1 · 进行中',
      p1Title: '轻量看板内核 & /mcp 协议',
      p1Desc: 'Subject / Dataset / Board 两层模型、sqlglot AST 守卫、静态闸门与 AI Agent 创作闭环。',
      p2Tag: 'Phase 2 · 演进',
      p2Title: '门户管理与语义模型',
      p2Desc: '独立轻量门户、指标口径与 VQR 版本化管理、多数据源方言适配器扩展。',
      p3Tag: 'Phase 3 · 愿景',
      p3Title: '内置对话式问数与共创',
      p3Desc: '共享同一套业务口径，让非技术团队也能在平台内以自然语言获得可信洞察。',
    },
    closing: {
      tag: 'Clean Slate · Open Architecture',
      title: '干净的底板，清晰的口径，可信的洞察。',
      desc: 'SlateBI 正在持续沉淀架构设计与开源核心。欢迎关注项目演进，共同探索 AI 时代的轻量 BI 新形态。',
      backTop: '回到顶部',
      viewArch: '重温核心架构',
    },
    footer: {
      slogan: '干净的底板，清晰的口径，可信的洞察。',
      status: '纯静态官方概念站 · 域名待定',
    },
  },

  en: {
    meta: {
      title: 'SlateBI — A Clean Slate for AI-Native BI',
      description: 'SlateBI is an AI-native lightweight BI presentation layer: decoupled declarative datasets and clean web boards, native /mcp authoring, and Fail-Closed SQL governance.',
      themeToDark: 'Switch to dark theme',
      themeToLight: 'Switch to light theme',
      menuOpen: 'Open navigation menu',
      menuClose: 'Close navigation menu',
    },
    brand: { tag: 'AI-Native BI' },
    nav: {
      why: 'Why SlateBI',
      philosophy: 'Philosophy',
      architecture: 'Architecture',
      security: 'Security',
      boundaries: 'Boundaries',
    },
    hero: {
      badge: 'Architecture & Open Evolution · Lightweight AI-Native BI',
      titleLine1: 'A Clean Slate for',
      titleLine2: 'AI-Native BI',
      subtitle: 'Leave heavy drag-and-drop canvases and fragile macro scripts behind. SlateBI decouples declarative data contracts from standard web boards—giving AI full creative freedom above and Fail-Closed guardrails below.',
      ctaPrimary: 'Explore Philosophy',
      ctaSecondary: 'See Decoupled Architecture',
      metric1: 'Zero SQL inside board HTML',
      metric2: 'Fail-Closed AST SQL pipeline',
      metric3: 'Stateless Streamable HTTP MCP',
    },
    stage: {
      tabRevenue: 'Executive Overview',
      tabChannel: 'Channel Attribution',
      tabInventory: 'Ops Alerts',
      conceptBadge: 'Architecture Concept · Pure Static Render',
      pause: 'Pause motion',
      play: 'Resume motion',
      mcpTag: 'via /mcp · Agent Authoring',
      guardrail: 'SQL Guardrail',
      verified: 'AST & RLS Verified',
    },
    why: {
      kicker: 'PARADIGM SHIFT',
      title: 'Why SlateBI, and Why Now?',
      lead: 'Traditional drag-and-drop BI was built when writing frontend code was slow and costly. Modern AI agents are fluent in structured text, SQL, and standard web code—not proprietary visual designers.',
      legacyBadge: 'Legacy Abstraction',
      legacyTitle: 'Heavy Drag-and-Drop Canvases',
      legacyDesc: 'Teams traded performance, flexibility, and maintainability for nested property panels and brittle macro scripts.',
      legacyItem1: 'Closed visual builders that AI coding agents cannot cleanly read or refactor',
      legacyItem2: 'Preset widget shells that cap layout freedom and interactive polish',
      legacyItem3: 'Scattered dashboard state that resists code review and reliable rollbacks',
      legacyItem4: 'Monolithic suites bundling ETL pipelines and bloated org hierarchies',
      modernBadge: 'AI-Native Foundation',
      modernTitle: 'SlateBI: Back to a Clean, Controllable Slate',
      modernDesc: 'Strip away the heavy canvas. Pair declarative data contracts with standard web code so AI works in its native medium.',
      modernItem1: 'Built for AI Agents: author, validate, and iterate directly over /mcp',
      modernItem2: 'Standard HTML / CSS / JS boards with zero ceiling on layout or UX',
      modernItem3: 'Everything as clean text contracts—diffable, reviewable, and reversible',
      modernItem4: 'Unified Data Gateway enforces AST & row-level security with zero credential exposure',
    },
    philosophy: {
      kicker: 'PRODUCT PHILOSOPHY',
      title: 'Five Principles for Lightweight, Trusted BI',
      lead: 'Keep the scope sharp: leave heavy data engineering to your warehouse, and return creative speed to the last mile.',
      p1Title: 'Thin Presentation Layer, Not a Data Factory',
      p1Desc: 'SlateBI intentionally stays out of ETL, data transformation, and heavy governance. Your warehouse team owns those layers; SlateBI focuses strictly on turning curated data into fast, trustworthy experiences.',
      p2Title: 'AI-Native Dashboards Without Layout Ceilings',
      p2Desc: 'Dashboards ship as declarative data contracts plus self-contained web pages. Because the artifact is clean standard code, AI can build, refine, and adapt layouts and interactions rapidly.',
      p3Title: 'Freedom Above, Guardrails Below',
      p3Desc: 'Creative expression is decoupled from security boundaries. Data access, permissions, and auditing stay inside the platform while creators iterate freely without touching credentials.',
      p4Title: 'One Set of Definitions, Multiple Surfaces',
      p4Desc: 'Static dashboards and conversational Q&A should not live in silos. Model subjects, metrics, and Verified Queries (VQR) once and share them across dashboards and AI analytics.',
      p5Title: 'Lightweight by Default, Open to Everyone',
      p5Desc: 'No bloated org charts or heavy RBAC trees. Minimal out of the box, pluggable into enterprise identity, supporting coding agents today and built-in conversational creation tomorrow.',
    },
    arch: {
      kicker: 'DECOUPLED ARCHITECTURE',
      title: 'Clean Separation: Subject → Dataset / Board',
      lead: 'SQL lives strictly inside declarative dataset contracts while boards stay 100% SQL-free, fetching governed data exclusively through the lightweight SDK.',
      layer1Name: 'Subject · Business Domain',
      layer1Sub: 'Domain boundary & security scope',
      layer2Name: 'Dataset · Declarative Contract',
      layer2Sub: 'Parameterized SQL & reusable VQR',
      layer3Name: 'Board · Pure Presentation',
      layer3Sub: 'Zero-SQL page + slate-sdk.js',
      layer4Name: '/mcp · Agent Protocol',
      layer4Sub: 'Stateless Streamable HTTP authoring loop',
    },
    security: {
      kicker: 'FAIL-CLOSED GOVERNANCE',
      title: 'Every Query Passes Through 6 Hard Guardrails',
      lead: 'No prompt-based wishes. No fragile regex filters. Every board query and /mcp trial run is parsed and rewritten via sqlglot AST with Fail-Closed defaults.',
      s1: 'Template Render',
      s2: 'Comment Strip',
      s3: 'AST Validation',
      s4: 'Table Allowlist',
      s5: 'Inner RLS Wrap',
      s6: 'LIMIT Capping',
      ruleLabel: 'Fail-Closed Policy',
      gateTitle: 'Board Static Security Gate',
      gateDesc: 'Every board HTML is statically linted before publish: raw fetch / axios / XHR, cross-frame window.parent / top.location access, and unbounded setInterval calls are blocked so all data flows through window.slate.',
    },
    bounds: {
      kicker: 'SCOPE DISCIPLINE',
      title: 'What SlateBI Focuses On — and Avoids',
      lead: 'Durable infrastructure is defined as much by what it refuses to become as by what it builds.',
      yesTitle: 'SlateBI Focuses On',
      yes1: 'Fast, lightweight, AI-generated BI dashboards',
      yes2: 'Governed, consistent conversational analytics backed by VQR',
      yes3: 'Clear, thin, Fail-Closed security and permission boundaries',
      yes4: 'Simple out-of-the-box setup with pluggable enterprise identity',
      noTitle: 'SlateBI Intentionally Avoids',
      no1: 'Heavy drag-and-drop visual canvas designers',
      no2: 'Black-box Q&A disconnected from business definitions',
      no3: 'ETL pipelines, warehousing, and heavy data governance',
      no4: 'Bloated org-chart hierarchies and complex RBAC trees',
    },
    roadmap: {
      p1Tag: 'Phase 1 · Active',
      p1Title: 'Lightweight Core & /mcp Loop',
      p1Desc: 'Subject / Dataset / Board two-layer model, sqlglot AST guardrail, static gate, and AI agent authoring.',
      p2Tag: 'Phase 2 · Next',
      p2Title: 'Portal & Semantic Management',
      p2Desc: 'Standalone lightweight portal, versioned semantic models & VQR, and pluggable warehouse dialect adapters.',
      p3Tag: 'Phase 3 · Vision',
      p3Title: 'Built-in Conversational Creation',
      p3Desc: 'Share the exact same metric definitions so non-technical teams can explore and co-create via natural language.',
    },
    closing: {
      tag: 'Clean Slate · Open Architecture',
      title: 'Clean slate. Clear metrics. Trusted insights.',
      desc: 'SlateBI is actively evolving its architecture and open core. Stay tuned as we shape a lighter, AI-native way to build business intelligence.',
      backTop: 'Back to Top',
      viewArch: 'Revisit Architecture',
    },
    footer: {
      slogan: 'Clean slate. Clear metrics. Trusted insights.',
      status: 'Pure Static Concept Site · Domain TBD',
    },
  },
};

export const STAGE_SCENARIOS = {
  revenue: {
    file: 'datasets/revenue_trend.yaml',
    board: 'boards/executive/index.html',
    code: {
      'zh-CN': `id: revenue_trend
subject: sales_ops
params:
  - name: quarter
    type: string
    default: "2026-Q4"
sql: |
  SELECT month_key, SUM(net_rev) AS rev
  FROM dm_sales_summary
  WHERE fiscal_qtr = :quarter
  GROUP BY month_key`,
      en: `id: revenue_trend
subject: sales_ops
params:
  - name: quarter
    type: string
    default: "2026-Q4"
sql: |
  SELECT month_key, SUM(net_rev) AS rev
  FROM dm_sales_summary
  WHERE fiscal_qtr = :quarter
  GROUP BY month_key`,
    },
    kpi1: {
      label: { 'zh-CN': '季度核心营收', en: 'Quarterly Revenue' },
      val: '¥ 42.8M',
      delta: '+18.4%',
      tone: 'is-up',
    },
    kpi2: {
      label: { 'zh-CN': '活跃转化率', en: 'Active Conversion' },
      val: '34.2%',
      delta: '+4.1pt',
      tone: 'is-up',
    },
    chartTitle: { 'zh-CN': '月度趋势 · 声明式契约驱动', en: 'Monthly Trend · Contract Driven' },
    chartLegend: { 'zh-CN': '实际达成', en: 'Actual' },
    line: 'M 0 88 L 40 76 L 90 66 L 145 70 L 200 44 L 255 32 L 320 18',
    area: 'M 0 88 L 40 76 L 90 66 L 145 70 L 200 44 L 255 32 L 320 18 L 320 112 L 0 112 Z',
    dotY: 18,
    bars: [48, 64, 56, 78, 92, 84],
  },
  channel: {
    file: 'datasets/channel_mix.yaml',
    board: 'boards/growth/index.html',
    code: {
      'zh-CN': `id: channel_mix
subject: growth_analytics
params:
  - name: region
    type: string
    default: "APAC"
sql: |
  SELECT channel,
         COUNT(DISTINCT uid) AS leads
  FROM dm_channel_funnel
  WHERE region_code = :region
  GROUP BY channel`,
      en: `id: channel_mix
subject: growth_analytics
params:
  - name: region
    type: string
    default: "APAC"
sql: |
  SELECT channel,
         COUNT(DISTINCT uid) AS leads
  FROM dm_channel_funnel
  WHERE region_code = :region
  GROUP BY channel`,
    },
    kpi1: {
      label: { 'zh-CN': '自然流量占比', en: 'Organic Share' },
      val: '61.5%',
      delta: '+6.8pt',
      tone: 'is-up',
    },
    kpi2: {
      label: { 'zh-CN': '单客获客成本', en: 'Blended CAC' },
      val: '¥ 128',
      delta: '-11.2%',
      tone: 'is-up',
    },
    chartTitle: { 'zh-CN': '渠道效率 · 多端共享口径', en: 'Channel Efficiency · Shared Metric' },
    chartLegend: { 'zh-CN': '有效线索', en: 'Qualified Leads' },
    line: 'M 0 74 L 55 82 L 115 58 L 175 46 L 235 50 L 280 28 L 320 22',
    area: 'M 0 74 L 55 82 L 115 58 L 175 46 L 235 50 L 280 28 L 320 22 L 320 112 L 0 112 Z',
    dotY: 22,
    bars: [62, 54, 72, 86, 80, 96],
  },
  inventory: {
    file: 'datasets/supply_health.yaml',
    board: 'boards/ops-watch/index.html',
    code: {
      'zh-CN': `id: supply_health
subject: supply_chain
params:
  - name: horizon_days
    type: integer
    default: 14
sql: |
  SELECT plant_id, turnover_days
  FROM dm_inventory_alert
  WHERE alert_window <= :horizon_days
  ORDER BY turnover_days DESC`,
      en: `id: supply_health
subject: supply_chain
params:
  - name: horizon_days
    type: integer
    default: 14
sql: |
  SELECT plant_id, turnover_days
  FROM dm_inventory_alert
  WHERE alert_window <= :horizon_days
  ORDER BY turnover_days DESC`,
    },
    kpi1: {
      label: { 'zh-CN': '履约准时率', en: 'On-Time Fulfillment' },
      val: '97.4%',
      delta: '+1.9pt',
      tone: 'is-up',
    },
    kpi2: {
      label: { 'zh-CN': '重点预警节点', en: 'Active Watch Nodes' },
      val: '3',
      delta: 'RLS Scoped',
      tone: 'is-warn',
    },
    chartTitle: { 'zh-CN': '周转健康度 · 行级权限隔离', en: 'Turnover Health · Row-Level Scoped' },
    chartLegend: { 'zh-CN': '健康指数', en: 'Health Index' },
    line: 'M 0 58 L 52 52 L 108 62 L 164 40 L 220 34 L 272 38 L 320 26',
    area: 'M 0 58 L 52 52 L 108 62 L 164 40 L 220 34 L 272 38 L 320 26 L 320 112 L 0 112 Z',
    dotY: 26,
    bars: [74, 70, 62, 88, 90, 82],
  },
};

export const ARCH_LAYERS = {
  subject: {
    file: 'subjects/sales_ops/subject.yaml',
    guarantee: 'Fail-Closed Scope',
    title: {
      'zh-CN': 'Subject：按业务域收敛数据源与权限边界',
      en: 'Subject: Domain Boundary & Security Scope',
    },
    desc: {
      'zh-CN': '分析主题是顶层治理单元，集中声明该业务域允许访问的物理表白名单、行级权限字段与关联的数据集、看板资产。',
      en: 'The top-level governance unit that scopes datasource bindings, physical table allowlists, row-level security columns, and associated datasets and boards.',
    },
    code: `code: sales_ops
datasource: warehouse_prod
governance:
  allowed_tables:
    - dm_sales_summary
    - dm_channel_funnel
  rls_column: region_code
  max_limit: 5000`,
    highlights: {
      'zh-CN': ['空白名单默认拒绝', '业务域清晰隔离', '看板与问数共享上下文'],
      en: ['Empty allowlist denies all', 'Clean domain isolation', 'Shared context for BI & Q&A'],
    },
  },
  dataset: {
    file: 'subjects/sales_ops/datasets/revenue.yaml',
    guarantee: 'Declarative SQL Contract',
    title: {
      'zh-CN': 'Dataset：SQL 严格收敛在契约层，一次沉淀多端复用',
      en: 'Dataset: Governed SQL Contracts, Reused Everywhere',
    },
    desc: {
      'zh-CN': '所有 SQL 逻辑只存在于数据集契约中，带强类型参数定义；既支撑固定看板查询与导出，也可沉淀为 AI 问数的已验证查询（VQR）。',
      en: 'All SQL lives strictly in declarative dataset contracts with typed parameters—powering board queries, exports, and Verified Queries (VQR) for AI Q&A.',
    },
    code: `id: revenue_by_month
title: Monthly Net Revenue
params:
  - name: fiscal_year
    type: integer
    required: true
sql: |
  SELECT month_key, region_code, SUM(net_rev) AS net_rev
  FROM dm_sales_summary
  WHERE fiscal_year = :fiscal_year
  GROUP BY month_key, region_code`,
    highlights: {
      'zh-CN': ['POST-Only 严格入参校验', '可一键沉淀为 VQR', '天然支持 Git Diff 评审'],
      en: ['Strict POST-only JSON contracts', 'Reusable as VQR', 'Git-friendly diff & review'],
    },
  },
  board: {
    file: 'subjects/sales_ops/boards/executive/index.html',
    guarantee: 'Zero-SQL Presentation',
    title: {
      'zh-CN': 'Board：纯净标准前端页面，零 SQL、零凭证、零布局上限',
      en: 'Board: Pure Web Pages with Zero SQL & Zero Layout Ceilings',
    },
    desc: {
      'zh-CN': '看板本身是独立、可读的标准 Web 页面，不含任何 SQL 或数据库凭证，仅通过 window.slate SDK 发起批量查询与导出。',
      en: 'Boards are self-contained standard web pages with zero SQL or credentials—fetching governed data solely through window.slate.',
    },
    code: `// boards/executive/index.html
const { rows } = await window.slate.query({
  datasetId: 'revenue_by_month',
  params: { fiscal_year: 2026 }
});

// Batch multiple datasets & export governed Excel
const bundle = await window.slate.batchQuery([...]);
await window.slate.exportExcel({ datasetId: 'revenue_by_month' });`,
    highlights: {
      'zh-CN': ['前端静态闸门强制扫描', '完整 HTML/CSS/JS 自由度', '独立沙箱隔离与回滚'],
      en: ['Enforced by Board Static Gate', 'Full HTML/CSS/JS freedom', 'Isolated & easy to roll back'],
    },
  },
  mcp: {
    file: 'POST /mcp (Streamable HTTP)',
    guarantee: 'Stateless Agent Loop',
    title: {
      'zh-CN': '/mcp：为 AI 编程助手与智能体打造的原生创作闭环',
      en: '/mcp: Native Authoring Loop for AI Coding Agents',
    },
    desc: {
      'zh-CN': '无需模拟鼠标点击。AI Agent 通过无状态 Streamable HTTP /mcp 探索表结构、经由同一套守卫试跑只读 SQL、生成契约与看板并自动过检。',
      en: 'No clicking through closed designers. AI agents inspect schemas, run guarded read-only trial queries, author datasets & boards, and lint output over stateless /mcp.',
    },
    code: `1. list_subjects / inspect_schema
2. execute_readonly_sql   # AST + RLS guarded
3. upsert_dataset         # Save YAML contract
4. lint_board_html        # Static security gate
5. publish_board          # Versioned release`,
    highlights: {
      'zh-CN': ['试跑与生产共用同一守卫', '适配主流 AI 编程助手', '无状态易扩展'],
      en: ['Trial runs share prod guardrails', 'Works with your coding agents', 'Stateless & scalable'],
    },
  },
};

export const PIPELINE_STEPS = [
  {
    badge: 'STAGE 01 / 06',
    title: { 'zh-CN': '强类型参数模板渲染', en: 'Typed Parameter Rendering' },
    desc: {
      'zh-CN': '所有查询仅接受 POST JSON 契约，参数经过严格类型与字段校验后安全绑定，拒绝未声明参数注入。',
      en: 'Every query arrives via POST JSON with strict schema validation (extra="forbid"), safely binding declared parameters before SQL parsing.',
    },
    rule: {
      'zh-CN': 'POST-Only + extra="forbid"：任何未知字段或非法类型在进入解析器前直接阻断。',
      en: 'POST-Only + extra="forbid": unknown fields or invalid types are rejected immediately.',
    },
  },
  {
    badge: 'STAGE 02 / 06',
    title: { 'zh-CN': 'SQL 注释彻底剥离', en: 'Comment Stripping' },
    desc: {
      'zh-CN': '在进入语法树分析前剥离行内与块级注释，消除利用注释混淆关键字、绕过静态检查的攻击面。',
      en: 'Inline and block comments are stripped prior to AST inspection, eliminating comment-smuggling bypass vectors.',
    },
    rule: {
      'zh-CN': '拒绝多语句拼接与注释藏匿，确保解析器看到的语法结构与数据库执行完全一致。',
      en: 'Prevents multi-statement smuggling and ensures AST semantics match warehouse execution.',
    },
  },
  {
    badge: 'STAGE 03 / 06',
    title: { 'zh-CN': 'sqlglot AST 只读校验', en: 'sqlglot AST Read-Only Check' },
    desc: {
      'zh-CN': '使用 sqlglot 将 SQL 解析为抽象语法树，强制仅允许单条只读 SELECT / WITH 查询，彻底拦截写操作与 DDL。',
      en: 'Parses SQL into an Abstract Syntax Tree via sqlglot—strictly allowing a single read-only SELECT / WITH statement while blocking DML/DDL.',
    },
    rule: {
      'zh-CN': '解析失败即拒绝（Fail-Closed）：任何方言歧义或非只读节点一律报错拦截。',
      en: 'Fail-Closed on parse errors: any ambiguous dialect syntax or non-read AST node is denied.',
    },
  },
  {
    badge: 'STAGE 04 / 06',
    title: { 'zh-CN': '物理表白名单校验', en: 'Physical Table Allowlist' },
    desc: {
      'zh-CN': '遍历 AST 中所有 CTE、子查询与 JOIN 引用的真实物理表，逐一核对是否在当前 Subject 授权白名单内。',
      en: 'Walks every table reference across CTEs, subqueries, and JOINs to verify membership in the Subject allowlist.',
    },
    rule: {
      'zh-CN': '默认拒绝策略：allowed_tables 为空时全面拦截，除非显式声明白名单或 ["*"]。',
      en: 'Default-deny: empty allowed_tables rejects all queries unless explicitly configured.',
    },
  },
  {
    badge: 'STAGE 05 / 06',
    title: { 'zh-CN': '内层子查询 RLS 包裹', en: 'Inner-Subquery RLS Wrapping' },
    desc: {
      'zh-CN': '在 AST 层将受控物理表自动改写为带行级过滤条件的内层子查询，即使外层存在复杂聚合也无法绕过权限边界。',
      en: 'Rewrites governed tables at the AST level into inner subqueries with row-level predicates—unbypassable even under complex aggregations.',
    },
    rule: {
      'zh-CN': '缺失 allowed_row_values 默认拒绝，杜绝“未配置即全量可见”的越权隐患。',
      en: 'Missing allowed_row_values fails closed—eliminating accidental full-table exposure.',
    },
  },
  {
    badge: 'STAGE 06 / 06',
    title: { 'zh-CN': '结果集 LIMIT 强制封顶', en: 'Mandatory LIMIT Capping' },
    desc: {
      'zh-CN': '自动注入或收紧结果集行数上限，配合方言适配器超时控制，保护上游数仓免受误查或大查询拖垮。',
      en: 'Automatically injects or tightens row limits alongside dialect timeout guards, protecting upstream warehouses from runaway queries.',
    },
    rule: {
      'zh-CN': '上层看板自由交互，底层网关始终守住性能与资源安全红线。',
      en: 'Creators iterate freely above while the gateway protects warehouse stability below.',
    },
  },
];
