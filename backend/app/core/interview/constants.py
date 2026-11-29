"""
Interview Constants — Curated registry of target roles, 100 famous companies (with domains & styles), locations, and interview modes.
"""
import re

# ─── Target Roles & Categories ─────────────────────────────────────────────

TARGET_ROLES = [
    # Software Engineering
    "Software Engineer",
    "Frontend Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Mobile App Developer (Android)",
    "Mobile App Developer (iOS)",

    # Data & AI
    "Data Scientist",
    "Data Analyst",
    "Machine Learning Engineer",
    "Deep Learning Engineer",
    "Generative AI / LLM Engineer",
    "Computer Vision Engineer",
    "NLP Engineer",
    "MLOps Engineer",
    "Data Engineer",

    # Infrastructure & Cloud
    "DevOps Engineer",
    "Site Reliability Engineer (SRE)",
    "Cloud Engineer",
    "Cloud Architect",

    # Security
    "Cybersecurity Analyst",
    "Security Engineer",
    "Penetration Tester",

    # Product & Design
    "Product Manager",
    "Technical Product Manager",
    "UI/UX Designer",

    # Specialized Engineering
    "Blockchain Developer",
    "Game Developer",
    "AR/VR Developer",
    "Embedded Systems / IoT Engineer",
    "Robotics & Automation Engineer",
    "QA / Test Engineer",
    "Solutions Architect",
    "Research Engineer",
]

ROLE_CATEGORIES = {
    "swe": [
        "Software Engineer", "Frontend Developer", "Backend Developer",
        "Full Stack Developer", "Mobile App Developer (Android)", "Mobile App Developer (iOS)"
    ],
    "data_ai": [
        "Data Scientist", "Data Analyst", "Machine Learning Engineer", "Deep Learning Engineer",
        "Generative AI / LLM Engineer", "Computer Vision Engineer", "NLP Engineer",
        "MLOps Engineer", "Data Engineer"
    ],
    "infra_cloud": [
        "DevOps Engineer", "Site Reliability Engineer (SRE)", "Cloud Engineer", "Cloud Architect"
    ],
    "security": [
        "Cybersecurity Analyst", "Security Engineer", "Penetration Tester"
    ],
    "product_design": [
        "Product Manager", "Technical Product Manager", "UI/UX Designer"
    ],
    "gaming": [
        "Game Developer", "AR/VR Developer"
    ],
    "specialized": [
        "Blockchain Developer", "Embedded Systems / IoT Engineer",
        "Robotics & Automation Engineer", "QA / Test Engineer",
        "Solutions Architect", "Research Engineer"
    ]
}

ROLE_CATEGORY_CONFIG = {
    "swe": {
        "phase_2_display": "CS & Language Fundamentals",
        "phase_3_display": "Applied Coding & Algorithms",
        "phase_8_display": "System Design & Architecture",
    },
    "data_ai": {
        "phase_2_display": "ML, SQL & Statistics Fundamentals",
        "phase_3_display": "Data / ML Modeling Challenge",
        "phase_8_display": "ML Pipeline & Serving Architecture",
    },
    "gaming": {
        "phase_2_display": "Graphics, Physics & Game Math",
        "phase_3_display": "Real-Time Engine Challenge",
        "phase_8_display": "Multiplayer & Game Architecture",
    },
    "infra_cloud": {
        "phase_2_display": "OS, Linux & Cloud Networking",
        "phase_3_display": "Infrastructure & CI/CD Scenario",
        "phase_8_display": "High-Availability Cloud Architecture",
    },
    "security": {
        "phase_2_display": "AppSec, Auth & Threat Fundamentals",
        "phase_3_display": "Vulnerability & Exploitation Analysis",
        "phase_8_display": "Zero-Trust Security Architecture",
    },
    "product_design": {
        "phase_2_display": "Product Sense & User Metrics",
        "phase_3_display": "Feature Strategy & Execution Case",
        "phase_8_display": "Growth Loops & Ecosystem Architecture",
    },
    "specialized": {
        "phase_2_display": "Systems, Protocols & Core Mechanics",
        "phase_3_display": "Domain Engineering Challenge",
        "phase_8_display": "Reliability & Systems Architecture",
    },
}


def get_role_category(role: str) -> str:
    if not role:
        return "swe"
    role_clean = role.strip().lower()

    for category, roles in ROLE_CATEGORIES.items():
        if any(r.lower() == role_clean for r in roles):
            return category

    for category, roles in ROLE_CATEGORIES.items():
        if any(r.lower() in role_clean for r in roles):
            return category

    KEYWORD_MAPPINGS = [
        ([r"game", r"ar/vr", r"vr", r"unreal", r"unity", r"graphics"], "gaming"),
        ([r"machine learning", r"deep learning", r"nlp", r"computer vision", r"\bai\b", r"\bllm\b", r"\bmlops\b", r"data scientist", r"data analyst", r"data engineer"], "data_ai"),
        ([r"devops", r"\bsre\b", r"cloud", r"platform", r"infrastructure", r"kubernetes", r"docker"], "infra_cloud"),
        ([r"security", r"cyber", r"penetration", r"\bsoc\b", r"appsec"], "security"),
        ([r"product", r"ui/ux", r"\bui\b", r"\bux\b"], "product_design"),
        ([r"blockchain", r"solidity", r"smart contract", r"auditor", r"embedded", r"robotics", r"\bqa\b", r"test engineer", r"hardware"], "specialized"),
    ]

    for patterns, category in KEYWORD_MAPPINGS:
        for p in patterns:
            if p.startswith(r"\b") or p.endswith(r"\b"):
                if re.search(p, role_clean):
                    return category
            else:
                if p in role_clean:
                    return category

    return "swe"


# ─── Target Locations ───────────────────────────────────────────────────────

TARGET_LOCATIONS = [
    "San Francisco, USA",
    "New York, USA",
    "Seattle, USA",
    "Austin, USA",
    "Boston, USA",
    "London, UK",
    "Berlin, Germany",
    "Amsterdam, Netherlands",
    "Toronto, Canada",
    "Singapore",
    "Sydney, Australia",
    "Tokyo, Japan",
    "Bengaluru, India",
    "Hyderabad, India",
    "Pune, India",
    "Gurgaon / Delhi NCR, India",
    "Mumbai, India",
    "Chennai, India",
    "Remote (Global)",
    "Remote (US Only)",
    "Remote (India Only)",
]


# ─── Curated 100 Famous Company Profiles (with Domain & Interview Style) ────

COMPANY_PROFILES = [
    # ── 1. Big Tech & Global Consumer Platforms (20) ─────────────────────────
    {
        "name": "Google", "domain": "Search, Cloud, Android & AI", "tier": "FAANG", "active": True,
        "interviewStyle": "High algorithmic rigor, planetary-scale distributed design, clean modular code, and Googleyness."
    },
    {
        "name": "Microsoft", "domain": "Cloud (Azure), OS & Enterprise SaaS", "tier": "FAANG", "active": True,
        "interviewStyle": "Core DSA, object-oriented & modular LLD trade-offs, Azure microservices, and growth mindset."
    },
    {
        "name": "Amazon", "domain": "E-Commerce, AWS Cloud & Logistics", "tier": "FAANG", "active": True,
        "interviewStyle": "16 Leadership Principles (STAR), high-availability systems, DynamoDB partitioning, and Bar Raiser rigor."
    },
    {
        "name": "Meta", "domain": "Social Platforms, Feeds & AI Infra", "tier": "FAANG", "active": True,
        "interviewStyle": "Fast bug-free coding accuracy, large-scale social graph & feed ranking architecture, and pragmatic speed."
    },
    {
        "name": "Apple", "domain": "Consumer Hardware, OS & Devices", "tier": "FAANG", "active": True,
        "interviewStyle": "Deep systems mastery, memory & latency efficiency, clean API craft, and privacy-first engineering."
    },
    {
        "name": "Netflix", "domain": "Global Video Streaming & CDN", "tier": "FAANG", "active": True,
        "interviewStyle": "Senior microservice resiliency, Open Connect CDN caching, chaos engineering, and high ownership."
    },
    {
        "name": "Uber", "domain": "Real-Time Mobility & Marketplace Dispatch", "tier": "FAANG", "active": True,
        "interviewStyle": "Geospatial indexing, real-time matching algorithms, concurrency control, and event-driven scale."
    },
    {
        "name": "Airbnb", "domain": "Global Travel Marketplace & Hosting", "tier": "FAANG", "active": True,
        "interviewStyle": "Product craft, double-booking concurrency prevention, relational data modeling, and core values."
    },
    {
        "name": "Adobe", "domain": "Creative Cloud, Document SaaS & AI", "tier": "FAANG", "active": True,
        "interviewStyle": "CS fundamentals, C++/Web graphics pipelines, cloud document sync, and scalable web APIs."
    },
    {
        "name": "Spotify", "domain": "Audio Streaming & Personalization", "tier": "FAANG", "active": True,
        "interviewStyle": "Audio streaming pipelines, event-driven microservices, music recommendations, and squad autonomy."
    },
    {
        "name": "LinkedIn", "domain": "Professional Network & Economic Graph", "tier": "FAANG", "active": True,
        "interviewStyle": "Economic graph modeling, Kafka real-time streams, search indexing, and distributed caching."
    },
    {
        "name": "X (Twitter)", "domain": "Real-Time Public Feed & Messaging", "tier": "FAANG", "active": True,
        "interviewStyle": "Global event fan-out, high write-throughput pub/sub systems, feed ranking, and caching layers."
    },
    {
        "name": "Snap", "domain": "Camera, AR & Ephemeral Messaging", "tier": "FAANG", "active": True,
        "interviewStyle": "Mobile optimization, AR/video processing pipelines, high-throughput messaging, and client craft."
    },
    {
        "name": "Pinterest", "domain": "Visual Discovery & Search Engine", "tier": "FAANG", "active": True,
        "interviewStyle": "Visual search embeddings, graph storage systems, ranking pipelines, and recommendation feeds."
    },
    {
        "name": "DoorDash", "domain": "Food & Local Commerce Delivery", "tier": "FAANG", "active": True,
        "interviewStyle": "Logistics dispatch optimization, routing graphs, resilient order state machines, and high concurrency."
    },
    {
        "name": "Shopify", "domain": "Global E-Commerce Platform", "tier": "FAANG", "active": True,
        "interviewStyle": "Flash-sale checkout scaling, modular backend architectures, database sharding, and clean commerce APIs."
    },
    {
        "name": "eBay", "domain": "Global Marketplace & Auctions", "tier": "FAANG", "active": True,
        "interviewStyle": "Distributed marketplace auctions, search indexing, multi-region checkout resiliency, and performance."
    },
    {
        "name": "Booking.com", "domain": "Travel Reservations & Search", "tier": "FAANG", "active": True,
        "interviewStyle": "High-concurrency travel inventory state, A/B testing infrastructure, and low-latency search engines."
    },
    {
        "name": "Reddit", "domain": "Community Forums & Real-Time Discussions", "tier": "FAANG", "active": True,
        "interviewStyle": "Nested comment trees, hot-post caching, spam/moderation pipelines, and read-heavy fan-out."
    },
    {
        "name": "Walmart Global Tech", "domain": "Omnichannel Retail & Supply Chain", "tier": "FAANG", "active": True,
        "interviewStyle": "High-volume retail inventory systems, flash-sale resilience, Java microservices, and supply chain scale."
    },

    # ── 2. AI, LLMs & Frontier Tech (10) ─────────────────────────────────────
    {
        "name": "OpenAI", "domain": "Frontier LLMs & ChatGPT Infra", "tier": "ai", "active": True,
        "interviewStyle": "Low-latency LLM inference serving, GPU cluster orchestration, evals, safety, and pragmatic engineering."
    },
    {
        "name": "Anthropic", "domain": "AI Safety & Claude Foundation Models", "tier": "ai", "active": True,
        "interviewStyle": "Reliable ML/LLM systems engineering, evaluation harnesses, alignment & safety rigor, and clean code."
    },
    {
        "name": "Google DeepMind", "domain": "Frontier AI Research & Multimodal Models", "tier": "ai", "active": True,
        "interviewStyle": "Reinforcement learning & deep learning architectures, algorithmic depth, and reproducible research systems."
    },
    {
        "name": "Perplexity AI", "domain": "AI Search & Real-Time Citations", "tier": "ai", "active": True,
        "interviewStyle": "Real-time search index ranking, RAG citation pipelines, and sub-second streaming synthesis."
    },
    {
        "name": "Hugging Face", "domain": "Open-Source AI Hub & Transformers", "tier": "ai", "active": True,
        "interviewStyle": "PyTorch & Transformers internals, model hubs/registries, inference toolkits, and community engineering."
    },
    {
        "name": "xAI", "domain": "Frontier LLMs & Large-Scale GPU Clusters", "tier": "ai", "active": True,
        "interviewStyle": "Distributed tensor parallelism, prompt caching, high-throughput serving, and bare-metal performance."
    },
    {
        "name": "Mistral AI", "domain": "Open-Weights LLMs & Fast Inference", "tier": "ai", "active": True,
        "interviewStyle": "Sparse Mixture-of-Experts (MoE) architectures, inference kernel optimization, and lean systems craft."
    },
    {
        "name": "Scale AI", "domain": "AI Data Infrastructure, RLHF & Evals", "tier": "ai", "active": True,
        "interviewStyle": "Multimodal training data pipelines, RLHF quality workflows, and automated LLM evaluation benchmarks."
    },
    {
        "name": "Midjourney", "domain": "Generative Image & Diffusion Models", "tier": "ai", "active": True,
        "interviewStyle": "Diffusion sampling pipelines, GPU cluster scheduling, and high-throughput visual inference serving."
    },
    {
        "name": "Cursor", "domain": "AI-Native IDE & Code Intelligence", "tier": "ai", "active": True,
        "interviewStyle": "AST code indexing, repository RAG retrieval, speculative edits, and sub-50ms autocomplete streaming."
    },

    # ── 3. Enterprise Cloud, SaaS & Developer Tools (17) ─────────────────────
    {
        "name": "Salesforce", "domain": "Enterprise CRM & Multi-Tenant Cloud", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Multi-tenant database isolation, governor limits, distributed caching, and enterprise API integration."
    },
    {
        "name": "SAP", "domain": "Enterprise ERP & Business Cloud", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Core Java/Spring & OOP, enterprise relational database modeling, cloud integration, and clean architecture."
    },
    {
        "name": "IBM", "domain": "Hybrid Cloud, Red Hat & Enterprise AI", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Hybrid cloud architecture, Kubernetes/OpenShift orchestration, and resilient enterprise integrations."
    },
    {
        "name": "Cisco", "domain": "Enterprise Networking & Cloud Security", "tier": "saas-cloud", "active": True,
        "interviewStyle": "TCP/IP & routing protocol internals, socket systems programming (C/Python/Go), and fault tolerance."
    },
    {
        "name": "Dell Technologies", "domain": "Enterprise Servers, Storage & Infra", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Storage subsystems, server virtualization, Linux systems internals, telemetry, and hardware resilience."
    },
    {
        "name": "ServiceNow", "domain": "Enterprise IT Workflows & SaaS", "tier": "saas-cloud", "active": True,
        "interviewStyle": "High-scale enterprise workflow state engines, relational metadata models, and multi-tenant SaaS."
    },
    {
        "name": "Workday", "domain": "Enterprise HR, Payroll & Finance Cloud", "tier": "saas-cloud", "active": True,
        "interviewStyle": "In-memory object engines, multi-tenant business validation rules, and distributed financial consistency."
    },
    {
        "name": "Atlassian", "domain": "Developer Collaboration (Jira, Bitbucket)", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Clean practical machine coding (LLD), microservice design trade-offs, and open company values."
    },
    {
        "name": "Intuit", "domain": "Financial & Tax SaaS (TurboTax, QuickBooks)", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Tax/financial calculation engines, fraud detection pipelines, and customer-obsessed microservices."
    },
    {
        "name": "GitHub", "domain": "Code Hosting & CI/CD Workflows (Actions)", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Git storage internals, code search indexing, Actions runner orchestration, and platform uptime."
    },
    {
        "name": "GitLab", "domain": "End-to-End DevSecOps Platform", "tier": "saas-cloud", "active": True,
        "interviewStyle": "CI/CD pipeline orchestration, Git distributed storage, and Ruby/Go high-reliability backends."
    },
    {
        "name": "Cloudflare", "domain": "Edge Network, CDN, DNS & Security", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Edge serverless Workers, Anycast DNS routing, DDoS filtering, and Rust/Go network proxies."
    },
    {
        "name": "Docker", "domain": "Containers & Developer Packaging Tools", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Linux cgroups & namespaces, layered OCI image builds, BuildKit engines, and systems Go craft."
    },
    {
        "name": "Figma", "domain": "Collaborative UI/UX Design Tool", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Real-time multiplayer CRDT synchronization, WebGL/Wasm canvas rendering, and browser performance."
    },
    {
        "name": "Canva", "domain": "Online Visual Design & Publishing", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Rich web document editors, template rendering pipelines, asset CDN scaling, and collaborative state."
    },
    {
        "name": "Zoom", "domain": "Real-Time Video & Audio Communications", "tier": "saas-cloud", "active": True,
        "interviewStyle": "WebRTC media routing, adaptive bitrate streaming, packet loss recovery, and global call scaling."
    },
    {
        "name": "Slack", "domain": "Enterprise Team Messaging & Channels", "tier": "saas-cloud", "active": True,
        "interviewStyle": "Real-time WebSocket edge gateways, message indexing, notification fan-out, and caching layers."
    },

    # ── 4. Data Platforms, Databases & Analytics (6) ─────────────────────────
    {
        "name": "Oracle", "domain": "Enterprise Databases & Cloud (OCI)", "tier": "analytics-data", "active": True,
        "interviewStyle": "Database storage engine internals, B-Tree indexing, ACID consensus, and SQL query optimization."
    },
    {
        "name": "Databricks", "domain": "Cloud Data Lakehouse & Apache Spark", "tier": "analytics-data", "active": True,
        "interviewStyle": "Distributed Spark execution internals, Delta Lake storage transactions, and query optimization."
    },
    {
        "name": "Snowflake", "domain": "Cloud Data Warehousing & Analytics", "tier": "analytics-data", "active": True,
        "interviewStyle": "Separation of storage & compute, micro-partition pruning, vectorized execution, and C++/Java systems."
    },
    {
        "name": "MongoDB", "domain": "Document NoSQL & Developer Data Platform", "tier": "analytics-data", "active": True,
        "interviewStyle": "Document modeling, WiredTiger storage internals, replica sets, and horizontal shard key strategies."
    },
    {
        "name": "Datadog", "domain": "Cloud Monitoring & APM Observability", "tier": "analytics-data", "active": True,
        "interviewStyle": "High-cardinality time-series metrics ingestion, distributed tracing, and Go/Rust stream pipelines."
    },
    {
        "name": "Palantir", "domain": "Enterprise Data Platforms & Ontology", "tier": "analytics-data", "active": True,
        "interviewStyle": "Ontology data modeling, high-security ETL pipelines, decomposition interviews, and debugging."
    },

    # ── 5. Fintech, Banking & Digital Payments (14) ──────────────────────────
    {
        "name": "Stripe", "domain": "Global Online Payments & Financial APIs", "tier": "fintech", "active": True,
        "interviewStyle": "API ergonomics, live debugging rounds, webhook idempotency, financial ledgers, and clean code."
    },
    {
        "name": "PayPal", "domain": "Digital Wallets & Merchant Payments", "tier": "fintech", "active": True,
        "interviewStyle": "High-availability checkout routing, ACID transaction safety, fraud scoring, and microservice isolation."
    },
    {
        "name": "Visa", "domain": "Global Payment Card Processing Rail", "tier": "fintech", "active": True,
        "interviewStyle": "Ultra-low-latency authorization switches, cryptographic security, fraud detection, and zero downtime."
    },
    {
        "name": "Mastercard", "domain": "Global Payments & Fraud Security", "tier": "fintech", "active": True,
        "interviewStyle": "High-throughput settlement engines, anomaly detection pipelines, and distributed fault tolerance."
    },
    {
        "name": "JPMorgan Chase", "domain": "Global Investment Banking & FinTech", "tier": "fintech", "active": True,
        "interviewStyle": "Java/Spring & Python microservices, financial ledger accuracy, SQL tuning, and behavioral accountability."
    },
    {
        "name": "Goldman Sachs", "domain": "Investment Banking & Trading Tech", "tier": "fintech", "active": True,
        "interviewStyle": "Strong DSA puzzles/graphs, Java/C++/Python performance, risk aggregation systems, and math rigor."
    },
    {
        "name": "Morgan Stanley", "domain": "Wealth Management & Institutional Tech", "tier": "fintech", "active": True,
        "interviewStyle": "Core OOP & DSA, distributed financial backends, concurrency, and structured system design."
    },
    {
        "name": "Coinbase", "domain": "Crypto Exchange & Wallet Custody", "tier": "fintech", "active": True,
        "interviewStyle": "Order-matching engine latency, cold/hot wallet security, blockchain indexing, and ledger audits."
    },
    {
        "name": "Robinhood", "domain": "Retail Stock & Options Trading", "tier": "fintech", "active": True,
        "interviewStyle": "Order routing reliability, real-time market tick streaming, ledger consistency, and risk limits."
    },
    {
        "name": "Razorpay", "domain": "Payment Gateways & Business Banking", "tier": "fintech", "active": True,
        "interviewStyle": "Payment switch reliability, two-phase commits, webhook retries, and zero-downtime architecture."
    },
    {
        "name": "PhonePe", "domain": "UPI Digital Payments & Consumer FinTech", "tier": "fintech", "active": True,
        "interviewStyle": "Extreme UPI concurrency, idempotency keys, distributed caching, and fault-tolerant state machines."
    },
    {
        "name": "Zerodha", "domain": "Stock Broking & Capital Markets Tech", "tier": "fintech", "active": True,
        "interviewStyle": "Minimalist Go/Python engineering, PostgreSQL query tuning, real-time websockets, and zero-bloat systems."
    },
    {
        "name": "Paytm", "domain": "Digital Payments, UPI & Merchant Apps", "tier": "fintech", "active": True,
        "interviewStyle": "High-volume wallet ledgers, QR payment routing, settlement pipelines, and concurrency control."
    },
    {
        "name": "CRED", "domain": "Credit Card Payments & Member FinTech", "tier": "fintech", "active": True,
        "interviewStyle": "High-throughput financial ledgers, clean system craft, reactive microservices, and reliability."
    },

    # ── 6. Indian Product Leaders & E-Commerce (12) ──────────────────────────
    {
        "name": "Flipkart", "domain": "E-Commerce Marketplace & Supply Chain", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Object-oriented machine coding (LLD), clean design patterns, and Big Billion Day scale HLD."
    },
    {
        "name": "Swiggy", "domain": "Food Delivery & Hyperlocal Logistics", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Real-time rider dispatch, geospatial routing algorithms, surge scaling, and order state machines."
    },
    {
        "name": "Zomato", "domain": "Food Discovery, Delivery & Commerce", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Peak event traffic surges (NYE/IPL), discovery search ranking, and fast pragmatic microservices."
    },
    {
        "name": "Zoho", "domain": "Enterprise SaaS & Productivity Suite", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Strong C/Java/DSA fundamentals from first principles, clean OOP design, and full-stack depth."
    },
    {
        "name": "Meesho", "domain": "Value & Social E-Commerce Platform", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Feed personalization, Tier-2/3 mobile network optimization, catalog search, and lean scale."
    },
    {
        "name": "Zepto", "domain": "10-Minute Quick Commerce Fulfillment", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Dark-store real-time inventory allocation, picker dispatch routing, and sub-second state tracking."
    },
    {
        "name": "Blinkit", "domain": "Instant Grocery & Hyperlocal Delivery", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Hyperlocal warehouse management, inventory locking, delivery fleet optimization, and high concurrency."
    },
    {
        "name": "Ola", "domain": "Ride-Hailing Mobility & EV Software", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Geospatial cab matching algorithms, surge pricing engines, and real-time fleet/EV telemetry."
    },
    {
        "name": "Nykaa", "domain": "Omnichannel Beauty & Lifestyle Retail", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Flash-sale inventory locking, personalized catalog search, and resilient checkout orchestration."
    },
    {
        "name": "Dream11", "domain": "Fantasy Sports & Live Concurrency Tech", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Extreme match-day concurrency (millions of simultaneous users), leaderboard caching, and wallet locks."
    },
    {
        "name": "Freshworks", "domain": "SaaS Customer Support & CRM Suite", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Multi-tenant SaaS architecture, messaging workflows, CRM data pipelines, and AWS scalability."
    },
    {
        "name": "Postman", "domain": "Global API Development Platform", "tier": "top-indian-product", "active": True,
        "interviewStyle": "Real-time workspace sync, API schema parsing, high-scale cloud runner infrastructure, and JS/Node craft."
    },

    # ── 7. Hardware, Silicon & Automotive Systems (7) ────────────────────────
    {
        "name": "NVIDIA", "domain": "GPUs, CUDA & AI Accelerated Computing", "tier": "hardware", "active": True,
        "interviewStyle": "CUDA parallel programming, GPU memory hierarchy, C++ optimization, and inference compilers."
    },
    {
        "name": "AMD", "domain": "High-Performance CPUs, GPUs & Chiplets", "tier": "hardware", "active": True,
        "interviewStyle": "CPU/GPU architecture, C/C++ low-level performance, ROCm compute drivers, and systems verification."
    },
    {
        "name": "Intel", "domain": "Processors, Compilers & Silicon", "tier": "hardware", "active": True,
        "interviewStyle": "OS internals, computer architecture, C/C++ concurrency, compiler optimization, and firmware."
    },
    {
        "name": "Qualcomm", "domain": "Mobile Snapdragon SoCs & 5G Systems", "tier": "hardware", "active": True,
        "interviewStyle": "Embedded C/C++, RTOS/Linux kernel drivers, 5G modem DSP logic, and power/latency constraints."
    },
    {
        "name": "ARM", "domain": "Processor Instruction Architectures (ISA)", "tier": "hardware", "active": True,
        "interviewStyle": "RISC processor design, cache coherence, low-level systems C, and compiler/architecture verification."
    },
    {
        "name": "Samsung", "domain": "Mobile Devices, Memory & Consumer Tech", "tier": "hardware", "active": True,
        "interviewStyle": "Android/embedded systems performance, DSA coding clarity, memory efficiency, and on-device AI."
    },
    {
        "name": "Tesla", "domain": "EV Software, Autopilot AI & Fleet Infra", "tier": "hardware", "active": True,
        "interviewStyle": "Embedded C++/Python telemetry, computer vision ML pipelines, real-time fleet sync, and high urgency."
    },

    # ── 8. Gaming & Interactive Engines (4) ──────────────────────────────────
    {
        "name": "Epic Games", "domain": "Unreal Engine & Multiplayer Games", "tier": "gaming", "active": True,
        "interviewStyle": "Unreal Engine C++ systems, 3D rendering optimization, Fortnite server netcode, and physics."
    },
    {
        "name": "Electronic Arts (EA)", "domain": "AAA Gaming & Live Online Services", "tier": "gaming", "active": True,
        "interviewStyle": "Game engine C++ performance, simulation physics, multiplayer matchmaking, and live service telemetry."
    },
    {
        "name": "Riot Games", "domain": "Competitive Multiplayer Gaming", "tier": "gaming", "active": True,
        "interviewStyle": "Deterministic tick simulation, low-latency game server routing, and kernel-level anti-cheat security."
    },
    {
        "name": "Roblox", "domain": "User-Generated Multiplayer Worlds", "tier": "gaming", "active": True,
        "interviewStyle": "Distributed physics engines, Luau sandbox scripting, asset streaming, and planetary multiplayer scale."
    },

    # ── 9. Cybersecurity Leaders (3) ─────────────────────────────────────────
    {
        "name": "CrowdStrike", "domain": "Endpoint Security & Cloud Threat Graph", "tier": "security", "active": True,
        "interviewStyle": "Kernel telemetry sensors, threat graph event ingestion, Go/C++ high-scale detection, and IR."
    },
    {
        "name": "Palo Alto Networks", "domain": "Network Firewalls & Zero Trust Security", "tier": "security", "active": True,
        "interviewStyle": "Packet inspection pipelines, cloud security posture graphs, Zero Trust networking, and security craft."
    },
    {
        "name": "Okta", "domain": "Enterprise Identity, SSO & OAuth/MFA", "tier": "security", "active": True,
        "interviewStyle": "OAuth2/OIDC protocols, multi-tenant IAM authorization, MFA reliability, and identity security."
    },

    # ── 10. Major IT Consulting & Enterprise Services (7) ────────────────────
    {
        "name": "TCS", "domain": "Global IT Consulting & Software Delivery", "tier": "indian-service", "active": True,
        "interviewStyle": "Core programming fundamentals (OOP, Java/Python), SQL queries, SDLC clarity, and communication."
    },
    {
        "name": "Infosys", "domain": "Digital Transformation & Enterprise Apps", "tier": "indian-service", "active": True,
        "interviewStyle": "Core coding logic, DBMS normalization, OOP design, Spring/web basics, and adaptability."
    },
    {
        "name": "Accenture", "domain": "Cloud Modernization & Tech Consulting", "tier": "indian-service", "active": True,
        "interviewStyle": "Application development fundamentals, cloud basics (AWS/Azure), agile delivery, and client clarity."
    },
    {
        "name": "Wipro", "domain": "Enterprise IT Services & Cloud Infra", "tier": "indian-service", "active": True,
        "interviewStyle": "Core language basics, SQL, testing/debugging workflows, and clear project walkthroughs."
    },
    {
        "name": "HCLTech", "domain": "Engineering R&D & Enterprise Infra", "tier": "indian-service", "active": True,
        "interviewStyle": "Systems/R&D software fundamentals, infrastructure operations, and structured troubleshooting."
    },
    {
        "name": "Cognizant", "domain": "Digital Engineering & Enterprise Systems", "tier": "indian-service", "active": True,
        "interviewStyle": "Enterprise full-stack/QA fundamentals, relational databases, and domain delivery scenarios."
    },
    {
        "name": "Capgemini", "domain": "Global Consulting & Cloud Transformation", "tier": "indian-service", "active": True,
        "interviewStyle": "Java/microservices modernization, DevOps fundamentals, SQL basics, and collaborative delivery."
    },
]

COMPANY_PROFILE_BY_NAME = {c["name"].lower(): c for c in COMPANY_PROFILES}


# ─── Company Cultural Principles & Values ───────────────────────────────────

COMPANY_CULTURAL_PRINCIPLES = {
    "Amazon": [
        "Customer Obsession", "Ownership", "Bias for Action",
        "Frugality", "Earn Trust", "Deliver Results", "Deep Dive"
    ],
    "Google": [
        "Scalability & Innovation", "Respect the User", "Googlyness",
        "Collaborative Problem Solving", "Technical Rigor"
    ],
    "Meta": [
        "Move Fast", "Focus on Long-Term Impact", "Build Awesome Things",
        "Live in the Future", "Be Direct and Respectful"
    ],
    "Netflix": [
        "Judgment & Selflessness", "Freedom & Responsibility",
        "Context Not Control", "High Performance", "Informed Risk Taking"
    ],
    "Stripe": [
        "Macro-Ambition", "Extreme Technical Rigor", "Users First",
        "Operate with Efficiency", "Curious & Self-Improving"
    ],
    "Apple": [
        "Deep Craft & Simplicity", "Privacy by Design", "Collaboration",
        "Attention to Detail", "End-to-End Ownership"
    ],
    "Microsoft": [
        "Growth Mindset", "Customer Empathy", "Inclusivity",
        "Platform Thinking", "AI Responsibility"
    ],
    "OpenAI": [
        "Mission Alignment", "Empirical Rigor", "Thoughtful Speed",
        "Safety & Responsibility", "Technical Audacity"
    ],
    "Anthropic": [
        "Honesty & Humility", "Constitutional AI", "Long-Horizon Safety",
        "Scientific Inquiry", "Collaborative Discovery"
    ],
    "Databricks": [
        "Data-Driven Decisions", "Customer Obsession", "Open Source Spirit",
        "First-Principles Problem Solving", "One Team"
    ],
    "Snowflake": [
        "Put Customers First", "Get It Done", "Integrity Always",
        "Think Big", "Be an Owner"
    ],
    "Atlassian": [
        "Open Company No Bullshit", "Build with Heart and Balance",
        "Don't #@!% the Customer", "Play as a Team", "Be the Change You Seek"
    ],
    "NVIDIA": [
        "Intellectual Honesty", "Innovation & Craft", "Speed & Agility",
        "One Team", "Extreme Excellence"
    ],
    "Uber": [
        "Go Get It", "Trip Obsessed", "Build with Heart",
        "Stand for Safety", "Do the Right Thing"
    ],
    "Airbnb": [
        "Champion the Mission", "Be a Host", "Embrace the Adventure",
        "Simplify"
    ],
    "Coinbase": [
        "Clear Communication", "Positive Energy", "Continuous Learning",
        "Customer Focus", "High Execution Bar"
    ],
    "JPMorgan Chase": [
        "Exceptional Client Service", "Operational Rigor", "Integrity & Controls",
        "Teamwork", "Long-Term Stewardship"
    ],
    "Goldman Sachs": [
        "Client Service", "Excellence", "Integrity", "Teamwork", "Commercial Judgment"
    ],
    "Swiggy": [
        "Consumer Comes First", "Always Be Curious", "Stand on Shoulders of Giants",
        "Bias for Action", "Think Win-Win"
    ],
    "Zomato": [
        "Founder's Mindset", "High Velocity", "Customer Love",
        "Continuous Betterment", "Integrity & Resilience"
    ],
    "Flipkart": [
        "Audacity", "Bias for Action", "Customer First",
        "Ownership", "Respect & Openness"
    ],
    "Razorpay": [
        "Integrity Above All", "Transparency", "Customer Obsession",
        "Bias for Action", "High Agency"
    ],
    "PhonePe": [
        "Reliability First", "Scale with Simplicity", "Customer Empathy", "Ownership"
    ],
    "CRED": [
        "Excellence as Default", "High Taste & Design Craft", "Trust First",
        "Zero Entitlement", "Deep Ownership"
    ],
    "Zerodha": [
        "Extreme Minimalism", "First-Principles Thinking",
        "Simplicity Over Complexity", "Financial Prudence"
    ],
    "TCS": [
        "Leading Change", "Integrity", "Respect for the Individual",
        "Excellence", "Learning & Sharing"
    ],
    "Infosys": [
        "Client Value", "Leadership by Example", "Integrity & Transparency",
        "Fairness", "Excellence"
    ],
    "Default": [
        "Clear Problem Decomposition", "STAR Behavioral Structure",
        "Edge-Case Ownership", "Collaborative Communication"
    ]
}


# ─── Interview Modes & Configurations ────────────────────────────────────────

INTERVIEW_MODES = {
    "full_mock": {
        "id": "full_mock",
        "label": "Full Realistic Mock",
        "tag": "🎯 6 Guided Rounds (~25 mins)",
        "description": "End-to-end hiring loop calibrated to your target company, role, seniority, and resume.",
        "default_questions": 6,
    },
    "topic_drill": {
        "id": "topic_drill",
        "label": "Topic Focus Drill",
        "tag": "🧠 5-Step Deep Dive",
        "description": "Focused progression in one selected domain from foundations to company-scale defense.",
        "default_questions": 5,
    },
}

TOPIC_FOCUS_OPTIONS = [
    {"id": "dsa", "label": "Problem Solving & Coding", "desc": "Role-tailored algorithms, SQL/data coding, complexity & optimization"},
    {"id": "system_design", "label": "System Design (HLD & LLD)", "desc": "Scalability, APIs, databases, caching & trade-offs"},
    {"id": "behavioral", "label": "Behavioral & Leadership", "desc": "STAR methodology, conflict resolution & culture fit"},
    {"id": "resume_deep_dive", "label": "Resume Project Grilling", "desc": "Deep technical defense of your past projects and stack"},
]


# ─── Backward-Compatibility Aliases ─────────────────────────────────────────
TECHNICAL_CHALLENGE_BANKS = {}
TECH_FUNDAMENTALS_BY_CATEGORY = {}
SYSTEM_DESIGNS_BY_CATEGORY = {}
COMPANY_DESIGN_SCENARIOS = {}
PHASE_2_TOPICS = {}
PHASE_3_NAMES = {}
PHASE_5_NAMES = {}
PHASE_5_FOCUS = {}
