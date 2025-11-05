# E-Commerce Graph Recommendations with Postgres, Neo4j, and Python

A realistic e-commerce recommendation engine built with:
- **PostgreSQL** for transactional data storage
- **Neo4j** for graph analytics & recommendations
- **Python (FastAPI)** for the API layer
- **Docker Compose** to run it all

## Architecture

The project follows an ETL pattern:
- Data is stored in PostgreSQL (relational database)
- An ETL script transforms relational data into a graph structure in Neo4j
- FastAPI exposes recommendation endpoints
- Graph algorithms (co-occurrence, similarity, PageRank) power recommendations

## Project Structure

```
.
├── docker-compose.yml          # Docker orchestration
├── Dockerfile                  # Python app container
├── postgres/
│   └── init/
│       ├── 01_schema.sql      # Database schema
│       └── 02_seed.sql        # Sample data
├── neo4j/
│   ├── data/                  # Neo4j data (created by Docker)
│   └── import/                 # CSV imports (if needed)
├── app/
│   ├── main.py                # FastAPI application
│   ├── etl.py                 # ETL script (Postgres → Neo4j)
│   ├── queries.cypher         # Neo4j schema (constraints, indexes)
│   ├── requirements.txt       # Python dependencies
│   └── start.sh               # Server startup script
└── scripts/
    └── check_containers.sh    # Testing script
```

## Prerequisites

- Docker Desktop installed and running
- 4 GB free RAM (for Neo4j + GDS plugin)
- Ports available: 5432 (Postgres), 7474 & 7687 (Neo4j), 8000 (FastAPI)

## Quick Start

1. **Start the stack:**
   ```bash
   docker compose up -d
   ```

2. **Run the ETL (Postgres → Neo4j):**
   ```bash
   docker compose exec -T app python /work/app/etl.py
   ```

3. **Access services:**
   - Neo4j Browser: http://localhost:7474 (login: `neo4j` / `password`)
   - FastAPI: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

## Graph Structure

The ETL creates the following graph structure:
- **Nodes:** Customer, Product, Order, Category
- **Relationships:**
  - `(:Customer)-[:PLACED]->(:Order)`
  - `(:Order)-[:CONTAINS]->(:Product)`
  - `(:Product)-[:IN_CATEGORY]->(:Category)`
  - `(:Customer)-[:VIEWED|CLICKED|ADDED_TO_CART]->(:Product)`

## Testing

Run automated tests:
```bash
docker compose --profile test run --rm checks
```

Or manually test:
```bash
# Check health
curl http://localhost:8000/health

# Verify data in Neo4j
docker compose exec -T neo4j cypher-shell -u neo4j -p password "MATCH (c:Customer) RETURN count(c);"
```

## Services

- **postgres**: PostgreSQL 16 database
- **neo4j**: Neo4j 5.20 with APOC and Graph Data Science plugins
- **app**: FastAPI application with auto-reload
- **checks**: Testing service (optional, runs with `--profile test`)

## Notes

- Data is automatically loaded into Postgres via `docker-entrypoint-initdb.d`
- The ETL script waits for both databases to be ready before running
- Neo4j constraints and indexes are created automatically

## License

Educational project for Graph Databases course.

