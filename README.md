# 🧠 DataWise AI — Free Demo (No API Key Required)

> LLM-style E-Commerce Analytics Platform
> Text-to-SQL · RAG over Data Docs · AI Data Quality Agent
> 100% Free · Runs Offline · No API Key · No Paid Services

---

## 🚀 Why This Project Matters

Most AI analytics tools depend on paid APIs and cloud services.

This project shows how to:

* Build AI-powered analytics with zero external cost
* Run everything locally with full control
* Design scalable patterns without relying on black-box LLMs

This reflects real-world engineering where cost, control, and reliability matter.

---

## 🚀 30-Second Quickstart

```bash
# 1. Clone & install
git clone https://github.com/YOUR_USERNAME/datawise-ai.git
cd datawise-ai
pip install -r requirements.txt

# 2. Generate demo database
python -m backend.db.seed_data

# 3. Start API
uvicorn backend.main:app --reload --port 8000

# 4. Open dashboard
# http://localhost:8000
# http://localhost:8000/docs
```

No API keys. No setup overhead. Works out of the box.

---

## 🎯 What This Project Does

A full-stack analytics system powered by deterministic AI logic.

### Core Features

| Feature     | Description                                                        | Cost |
| ----------- | ------------------------------------------------------------------ | ---- |
| Text-to-SQL | Converts natural language into SQL queries and executes on live DB | Free |
| RAG Docs    | Answers questions from internal data catalog                       | Free |
| DQ Agent    | Detects data issues using statistical profiling                    | Free |

---

## 📸 Screenshots

### Dashboard
![Dashboard](Datawise_AI\datawise-ai-free\frontend\assets\Dashboard.png)

### Text-to-SQL in Action
![Text to SQL](Datawise_AI\datawise-ai-free\frontend\assets\Text-to-SQL result.png)
            (Datawise_AI\datawise-ai-free\frontend\assets\Result.png)

### Data Quality Insights
![DQ](Datawise_AI\datawise-ai-free\frontend\assets\DQ_Insights.png)

## 🧩 Use Cases

* Data analysts exploring business data without SQL
* Engineers testing analytics pipelines locally
* Startups building cost-efficient AI tools
* Students learning real-world data systems

---

## 📊 Demo Database

Generated using Faker with realistic structure:

* 5,000 customers
* 20,000 orders
* 80,000 events
* ~155,000 total rows
* 11 MB SQLite database

Covers full e-commerce lifecycle from browsing to purchase.

---

## 💡 Example Queries

Text-to-SQL:

* Top 5 product categories by revenue
* Monthly revenue trend
* Highest spending customers
* Average order value
* Revenue by country

RAG Docs:

* How is churn_score calculated
* Explain customer segments
* What is GMV
* What events are tracked

---

## 🏗️ Architecture Overview

Flow:

User Input
→ FastAPI Backend
→ AI Engine (NLP / RAG / DQ)
→ SQLite Database
→ Response to UI

Design focuses on simplicity, modularity, and real execution.

---

## 🗂️ Project Structure

```
datawise-ai/
├── backend/
│   ├── api/routes/
│   ├── services/
│   ├── db/
│   ├── models/
│   └── utils/
├── frontend/
├── data/
├── tests/
├── .github/workflows/
├── Makefile
└── requirements.txt
```

---

## 🛠️ Tech Stack

* FastAPI for backend APIs
* SQLite for zero-setup database
* Pandas and NumPy for analytics
* Custom NLP engine for query parsing
* Optional sentence-transformers for embeddings
* ChromaDB for local vector storage

---

## 🔧 Optional: Enable Vector RAG

```bash
pip install sentence-transformers chromadb

python -c "
from backend.services.rag.engine import get_rag_engine
n = get_rag_engine().ingest_docs()
print(f'Indexed {n} chunks')
"
```

Runs locally on CPU.

---

## 🧪 Testing

```bash
pytest tests/ -v
```

Includes unit and integration tests.

---

## 📡 API Endpoints

* POST /api/query
* GET /api/query/schema
* POST /api/docs/ask
* GET /api/docs/list
* POST /api/dq/run
* GET /api/dq/tables
* GET /health
* GET /docs

---

## 🎓 What This Demonstrates

* Built modular AI services handling real data queries
* Designed deterministic NLP pipeline without paid LLM APIs
* Implemented RAG using local embeddings and vector DB
* Applied data engineering concepts like schema design and profiling
* Wrote clean, testable, production-style Python code
* Set up CI pipeline for reliability

---

## ⚠️ Limitations and Future Work

* NLP is rule-based, limited flexibility
* Complex queries may not always map correctly
* No deep semantic understanding like large LLMs

Planned improvements:

* Add optional LLM integration
* Improve query parsing accuracy
* Enhance UI and visualization

---

## 👨‍💻 About Me

Rohit Gupta
B.Tech Electronics and Computer Science Engineering

Skills:

* Java, Python, SQL
* Data Structures and Algorithms
* Backend Development
* Data Engineering and Analytics

Goal:
Build scalable AI-driven systems and secure a strong engineering role.

---

## 📄 License

MIT License
