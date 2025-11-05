"""
ETL script to migrate data from PostgreSQL to Neo4j.
Transforms relational e-commerce data into a graph structure.
"""

import os
import time
import psycopg2
from psycopg2.extras import RealDictCursor
import pandas as pd
from neo4j import GraphDatabase
from pathlib import Path


def wait_for_postgres(max_retries=30, delay=2):
    """
    Wait for PostgreSQL to be ready to accept connections.
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay in seconds between retries
    """
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    user = os.getenv("POSTGRES_USER", "app")
    password = os.getenv("POSTGRES_PASSWORD", "password")
    database = os.getenv("POSTGRES_DB", "shop")
    
    for attempt in range(max_retries):
        try:
            conn = psycopg2.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                dbname=database
            )
            conn.close()
            print("✓ PostgreSQL is ready")
            return
        except psycopg2.OperationalError:
            if attempt < max_retries - 1:
                print(f"Waiting for PostgreSQL... (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
            else:
                raise Exception("PostgreSQL failed to become ready")


def wait_for_neo4j(max_retries=30, delay=2):
    """
    Wait for Neo4j to be ready to accept connections.
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay in seconds between retries
    """
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password")
    
    for attempt in range(max_retries):
        try:
            driver = GraphDatabase.driver(uri, auth=(user, password))
            driver.verify_connectivity()
            driver.close()
            print("✓ Neo4j is ready")
            return
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Waiting for Neo4j... (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
            else:
                raise Exception(f"Neo4j failed to become ready: {e}")


def chunk(df, chunk_size=1000):
    """
    Split a DataFrame into smaller chunks for batch processing.
    
    Args:
        df: DataFrame to chunk
        chunk_size: Size of each chunk
        
    Yields:
        DataFrame chunks
    """
    for i in range(0, len(df), chunk_size):
        yield df.iloc[i:i + chunk_size]


def run_cypher(driver, query, parameters=None):
    """
    Execute a single Cypher query.
    
    Args:
        driver: Neo4j driver instance
        query: Cypher query string
        parameters: Optional parameters dictionary
    """
    with driver.session() as session:
        session.run(query, parameters or {})


def run_cypher_file(driver, file_path):
    """
    Execute multiple Cypher statements from a file.
    Each statement should be separated by semicolons.
    
    Args:
        driver: Neo4j driver instance
        file_path: Path to the Cypher file
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Split by semicolons and filter out empty statements
    statements = [s.strip() for s in content.split(';') if s.strip()]
    
    with driver.session() as session:
        for statement in statements:
            # Skip comment lines
            if statement.startswith('//') or not statement:
                continue
            try:
                session.run(statement)
            except Exception as e:
                # Some statements might fail if they already exist (like constraints)
                # We'll log but continue
                if "already exists" not in str(e).lower() and "already exist" not in str(e).lower():
                    print(f"Warning executing Cypher: {e}")


def etl():
    """
    Main ETL function that migrates data from PostgreSQL to Neo4j.
    
    This function performs the complete Extract, Transform, Load process:
    1. Waits for both databases to be ready
    2. Sets up Neo4j schema using queries.cypher file
    3. Extracts data from PostgreSQL tables
    4. Transforms relational data into graph format
    5. Loads data into Neo4j with appropriate relationships
    
    The process creates the following graph structure:
    - Category nodes with name properties
    - Product nodes linked to categories via IN_CATEGORY relationships
    - Customer nodes with name and join_date properties
    - Order nodes linked to customers via PLACED relationships
    - Order-Product relationships via CONTAINS with quantity properties
    - Dynamic event relationships between customers and products
    """
    # Ensure dependencies are ready (useful when running in docker-compose)
    wait_for_postgres()
    wait_for_neo4j()
    
    # Get path to your Cypher schema file
    queries_path = Path(__file__).with_name("queries.cypher")
    
    # PostgreSQL connection
    pg_host = os.getenv("POSTGRES_HOST", "localhost")
    pg_port = os.getenv("POSTGRES_PORT", "5432")
    pg_user = os.getenv("POSTGRES_USER", "app")
    pg_password = os.getenv("POSTGRES_PASSWORD", "password")
    pg_db = os.getenv("POSTGRES_DB", "shop")
    
    # Neo4j connection
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD", "password")
    
    # Connect to databases
    print("Connecting to PostgreSQL...")
    pg_conn = psycopg2.connect(
        host=pg_host,
        port=pg_port,
        user=pg_user,
        password=pg_password,
        dbname=pg_db
    )
    
    print("Connecting to Neo4j...")
    neo4j_driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
    
    try:
        # Step 1: Setup Neo4j schema (constraints and indexes)
        print("Setting up Neo4j schema...")
        run_cypher_file(neo4j_driver, queries_path)
        print("✓ Schema setup complete")
        
        # Step 2: Extract data from PostgreSQL
        print("Extracting data from PostgreSQL...")
        
        # Read all tables
        categories_df = pd.read_sql("SELECT * FROM categories", pg_conn)
        products_df = pd.read_sql("SELECT * FROM products", pg_conn)
        customers_df = pd.read_sql("SELECT * FROM customers", pg_conn)
        orders_df = pd.read_sql("SELECT * FROM orders", pg_conn)
        order_items_df = pd.read_sql("SELECT * FROM order_items", pg_conn)
        events_df = pd.read_sql("SELECT * FROM events", pg_conn)
        
        print(f"✓ Extracted {len(categories_df)} categories, {len(products_df)} products, "
              f"{len(customers_df)} customers, {len(orders_df)} orders, "
              f"{len(order_items_df)} order items, {len(events_df)} events")
        
        # Step 3: Transform and Load into Neo4j
        
        # Create Category nodes
        print("Loading Categories...")
        with neo4j_driver.session() as session:
            for _, row in categories_df.iterrows():
                session.run(
                    "MERGE (c:Category {id: $id}) SET c.name = $name",
                    id=row['id'], name=row['name']
                )
        print(f"✓ Loaded {len(categories_df)} categories")
        
        # Create Product nodes with IN_CATEGORY relationships
        print("Loading Products...")
        with neo4j_driver.session() as session:
            for _, row in products_df.iterrows():
                session.run(
                    """
                    MERGE (p:Product {id: $id})
                    SET p.name = $name, p.price = $price
                    WITH p
                    MATCH (cat:Category {id: $category_id})
                    MERGE (p)-[:IN_CATEGORY]->(cat)
                    """,
                    id=row['id'], name=row['name'], price=float(row['price']),
                    category_id=row['category_id']
                )
        print(f"✓ Loaded {len(products_df)} products")
        
        # Create Customer nodes
        print("Loading Customers...")
        with neo4j_driver.session() as session:
            for _, row in customers_df.iterrows():
                session.run(
                    "MERGE (c:Customer {id: $id}) SET c.name = $name, c.join_date = $join_date",
                    id=row['id'], name=row['name'], join_date=str(row['join_date'])
                )
        print(f"✓ Loaded {len(customers_df)} customers")
        
        # Create Order nodes with PLACED relationships
        print("Loading Orders...")
        with neo4j_driver.session() as session:
            for _, row in orders_df.iterrows():
                session.run(
                    """
                    MERGE (o:Order {id: $id})
                    SET o.ts = $ts
                    WITH o
                    MATCH (c:Customer {id: $customer_id})
                    MERGE (c)-[:PLACED]->(o)
                    """,
                    id=row['id'], ts=str(row['ts']), customer_id=row['customer_id']
                )
        print(f"✓ Loaded {len(orders_df)} orders")
        
        # Create CONTAINS relationships (Order -> Product)
        print("Loading Order Items...")
        with neo4j_driver.session() as session:
            for _, row in order_items_df.iterrows():
                session.run(
                    """
                    MATCH (o:Order {id: $order_id})
                    MATCH (p:Product {id: $product_id})
                    MERGE (o)-[r:CONTAINS]->(p)
                    SET r.quantity = $quantity
                    """,
                    order_id=row['order_id'], product_id=row['product_id'],
                    quantity=int(row['quantity'])
                )
        print(f"✓ Loaded {len(order_items_df)} order items")
        
        # Create event relationships (Customer -> Product)
        print("Loading Events...")
        event_types = {'view': 'VIEWED', 'click': 'CLICKED', 'add_to_cart': 'ADDED_TO_CART'}
        
        with neo4j_driver.session() as session:
            for _, row in events_df.iterrows():
                rel_type = event_types.get(row['event_type'], 'VIEWED')
                session.run(
                    f"""
                    MATCH (c:Customer {{id: $customer_id}})
                    MATCH (p:Product {{id: $product_id}})
                    MERGE (c)-[r:{rel_type}]->(p)
                    SET r.ts = $ts, r.event_id = $event_id
                    """,
                    customer_id=row['customer_id'], product_id=row['product_id'],
                    ts=str(row['ts']), event_id=row['id']
                )
        print(f"✓ Loaded {len(events_df)} events")
        
        print("\n✓ ETL complete! All data migrated to Neo4j.")
        
    finally:
        pg_conn.close()
        neo4j_driver.close()


if __name__ == "__main__":
    etl()
    print("ETL done.")

