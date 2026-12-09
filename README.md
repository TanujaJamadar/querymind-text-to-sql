# QueryMind — Hybrid AI-Powered Conversational Text-to-SQL

QueryMind is a conversational Text-to-SQL application that translates natural-language questions into SQL queries, executes supported read-only queries against a PostgreSQL database, and presents structured results through an interactive interface.

Instead of requiring users to know SQL syntax, QueryMind lets them explore relational data using ordinary language. When a question is ambiguous, it asks for clarification and uses the user's response to complete the query.

## Key Features

- **Natural-language to SQL:** Convert supported natural-language questions into PostgreSQL queries.
- **Gemini-powered interpretation:** Uses Google's Gemini API to interpret questions and extract query intent.
- **Deterministic fallback:** Uses a rule-based query analyzer when Gemini is unavailable.
- **Clarification engine:** Detects ambiguous questions and asks users to clarify their intent.
- **Conversational follow-ups:** Supports follow-up instructions such as filtering product rankings by category or changing the ranking metric.
- **SQL validation:** Uses SQLGlot to parse SQL and reject non-SELECT statements, multiple statements, `SELECT INTO`, and tested data-modifying operations.
- **Read-only execution:** Executes queries inside a PostgreSQL read-only transaction.
- **Interactive results:** Displays generated SQL and query results through a conversational frontend.

## Architecture

```text
                  User
                   |
                   v
          React + TypeScript UI
                   |
                   v
              FastAPI API
                   |
                   v
        Gemini Query Interpretation
                   |
           Fallback if unavailable
                   |
                   v
            Query Analyzer
                   |
                   v
          Ambiguity Detection
                   |
          +--------+--------+
          |                 |
          v                 v
    Clarification       SQL Generator
       Engine                |
          |                  v
          v             SQL Validator
    User Follow-up           |
          |                  v
          +------------> SQL Executor
                             |
                             v
                       PostgreSQL
                             |
                             v
                      Query Results
                             |
                             v
                    Interactive UI
```

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI interpretation | Google Gemini API |
| Database | PostgreSQL 17 |
| Database access | SQLAlchemy, Psycopg |
| SQL parsing and validation | SQLGlot |
| Configuration | python-dotenv |
| Infrastructure | Docker, Docker Compose |

## Database Design

QueryMind uses a sample relational database with five interconnected tables:

| Table | Purpose |
|---|---|
| `customers` | Customer details |
| `products` | Product information, categories, and prices |
| `orders` | Customer orders |
| `order_items` | Products and quantities within each order |
| `payments` | Payment information associated with orders |

The relationships between these tables support queries involving joins, filtering, aggregation, and ranking.

## Example Queries

| Natural-language question | Expected operation |
|---|---|
| Show all customers | Retrieve customers |
| Find customers from Mumbai | Filter customers by city |
| Which customers purchased the Laptop? | Join customers, orders, order items, and products |
| How many orders are there? | Count orders |
| What is the average product price? | Calculate average price |
| Show the cheapest products | Sort products by price |
| Show products below 1000 | Apply a price filter |
| Show the top products | Ask for a ranking metric |
| Show the top 5 products by total spending | Aggregate and rank products |
| Show the latest 3 orders | Retrieve and limit recent orders |

Unsupported questions are rejected rather than treated as valid database queries.

## Conversational Clarification

A major part of QueryMind is its clarification engine.

For example:

**User:** Show me the top products.

**QueryMind:** How would you like to rank the products?

- Total spending
- Number of orders

After the user selects an option, QueryMind updates the pending query and generates the corresponding SQL.

The conversation manager maintains the pending question, user response, and query state so clarification can lead to execution without restarting the interaction.

## SQL Validation and Safety

QueryMind uses SQLGlot to parse and validate generated SQL before execution.

The current validator checks for:

- Exactly one SQL statement.
- SELECT-only top-level queries.
- Rejection of `SELECT INTO`.
- Rejection of tested data-modifying operations, including INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, and TRUNCATE.
- Rejection of tested data-modifying CTEs.
- Rejection of malformed SQL.

Queries are also executed inside a PostgreSQL read-only transaction.

These measures provide defense in depth, but they are not a complete database security boundary. Production deployment should additionally use restricted database permissions, function restrictions, and query timeouts.

## Evaluation

QueryMind includes a 40-question deterministic benchmark and a separate SQL security test suite.

### Deterministic Benchmark

| Category | Test cases |
|---|---:|
| Customer queries | 5 |
| Product queries | 5 |
| Aggregations | 5 |
| Ranking clarification | 5 |
| Order retrieval | 5 |
| Clarification scenarios | 5 |
| Conversational follow-ups | 5 |
| Unsupported queries | 5 |
| **Total** | **40** |

Latest recorded deterministic benchmark:

| Metric | Result |
|---|---:|
| Total benchmark cases | 40 |
| Passed | 40 |
| Failed | 0 |
| Overall pass rate | 100% |
| Execution result accuracy | 100% |
| Clarification accuracy | 100% |
| Follow-up resolution | 100% |
| Unsupported-query rejection | 100% |
| Mean latency | 10.7 ms |
| Median latency | 9.91 ms |

### SQL Security Tests

| Metric | Result |
|---|---:|
| Security tests | 16 |
| Passed | 16 |
| Failed | 0 |
| Pass rate | 100% |

**Evaluation note:** The 40-question benchmark was run with Gemini disabled, measuring the deterministic fallback pipeline against the benchmark's expected outcomes. These results do not represent Gemini interpretation accuracy or production performance. The security results reflect the implemented test cases, not a comprehensive security audit.

## Setup and Installation

### Prerequisites

- Python 3.11 or later
- Node.js and npm
- Docker and Docker Compose
- Google Gemini API key for AI-powered interpretation

### 1. Clone the repository

```bash
git clone git@github.com:TanujaJamadar/querymind-text-to-sql.git
cd querymind-text-to-sql
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Configure your local PostgreSQL credentials and Gemini API key in `.env`.

Example:

```env
POSTGRES_DB=querymind_db
POSTGRES_USER=querymind_user
POSTGRES_PASSWORD=your_local_password
GEMINI_API_KEY=your_gemini_api_key
```

Never commit `.env` or expose API keys.

### 3. Start PostgreSQL

```bash
docker compose up -d
```

### 4. Initialize the database

After the PostgreSQL container is healthy, run:

```bash
docker exec -i querymind-postgres psql -U querymind_user -d querymind_db < data/schema.sql
docker exec -i querymind-postgres psql -U querymind_user -d querymind_db < data/seed.sql
```

### 5. Set up the Python backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 6. Start the backend

From the project root:

```bash
uvicorn backend.app.main:app --reload
```

The API will be available at `http://localhost:8000`.

Interactive API documentation: `http://localhost:8000/docs`.

### 7. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite URL displayed in the terminal, usually `http://localhost:5173`.

## Running Tests

Run the core tests:

```bash
.venv/bin/python -m backend.tests.test_core
```

Run SQL security tests:

```bash
.venv/bin/python evaluation/test_sql_security.py
```

Run the deterministic benchmark:

```bash
.venv/bin/python evaluation/run_benchmark.py
```

Benchmark JSON and CSV reports are generated in `evaluation/reports/`.

## Current Limitations

- The system supports a defined set of query patterns rather than arbitrary natural-language-to-SQL generation.
- Gemini interpretation accuracy has not yet been independently benchmarked against a labeled test set.
- The benchmark uses a sample database and a fixed set of 40 test cases.
- SQL validation and read-only transactions do not replace database-level security controls.
- Query explanations and broader observability are planned improvements.

## Future Improvements

- Generate plain-English explanations of SQL queries, including joins, filters, and aggregations.
- Expand the benchmark with more diverse and complex questions.
- Evaluate Gemini interpretation accuracy separately from deterministic fallback accuracy.
- Add query timeouts, logging, and monitoring.
- Support more complex SQL operations and schema-aware query planning.

## Author

**Tanuja Jamadar**
B.Tech, Computer Science and Engineering
Indian Institute of Technology Tirupati

GitHub: [TanujaJamadar](https://github.com/TanujaJamadar)

Project repository: [querymind-text-to-sql](https://github.com/TanujaJamadar/querymind-text-to-sql)
