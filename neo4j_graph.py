"""
Xây dựng Knowledge Base Graph (KB_Graph) trong Neo4j
Nodes  : User, Product, Category
Edges  : PERFORMED, BELONGS_TO, SIMILAR_TO, PURCHASED
Chạy   : python neo4j_graph.py
Yêu cầu: Neo4j đang chạy tại bolt://localhost:7687
"""
import pandas as pd
from neo4j import GraphDatabase
from collections import defaultdict
from itertools import combinations
from config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, DATA_PATH, PRODUCTS_PATH


class KBGraphBuilder:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        print(f"[✓] Kết nối Neo4j: {NEO4J_URI}")

    def close(self):
        self.driver.close()

    # ── Tiện ích ────────────────────────────────────────
    def _run(self, query, params=None):
        with self.driver.session() as session:
            return session.run(query, params or {})

    def _run_batch(self, query, batch, batch_size=500):
        for i in range(0, len(batch), batch_size):
            chunk = batch[i:i + batch_size]
            with self.driver.session() as session:
                session.run(query, {'rows': chunk})

    # ── 1. Schema ────────────────────────────────────────
    def create_schema(self):
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (u:User)     REQUIRE u.user_id    IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Product)  REQUIRE p.product_id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Category) REQUIRE c.name       IS UNIQUE",
        ]
        for q in constraints:
            self._run(q)
        print("[✓] Schema & constraints tạo xong")

    # ── 2. Nodes ─────────────────────────────────────────
    def create_category_nodes(self, products_df):
        cats = products_df['category'].unique().tolist()
        self._run_batch(
            "UNWIND $rows AS row MERGE (c:Category {name: row.name})",
            [{'name': c} for c in cats]
        )
        print(f"[✓] {len(cats)} Category nodes")

    def create_product_nodes(self, products_df):
        rows = products_df.rename(columns={'product_id': 'product_id'}).to_dict('records')
        self._run_batch(
            """UNWIND $rows AS row
               MERGE (p:Product {product_id: row.product_id})
               SET p.name = row.name, p.category = row.category,
                   p.price = toFloat(row.price), p.rating = toFloat(row.rating),
                   p.stock = toInteger(row.stock), p.description = row.description,
                   p.image_url = row.image_url""",
            rows
        )
        # Quan hệ Product → Category
        self._run_batch(
            """UNWIND $rows AS row
               MATCH (p:Product {product_id: row.product_id})
               MATCH (c:Category {name: row.category})
               MERGE (p)-[:BELONGS_TO]->(c)""",
            rows
        )
        print(f"[✓] {len(rows)} Product nodes + BELONGS_TO")

    def create_user_nodes(self, behavior_df):
        users = behavior_df['user_id'].unique().tolist()
        self._run_batch(
            "UNWIND $rows AS row MERGE (u:User {user_id: row.user_id})",
            [{'user_id': u} for u in users]
        )
        print(f"[✓] {len(users)} User nodes")

    # ── 3. Quan hệ hành vi ──────────────────────────────
    def create_behavior_edges(self, behavior_df):
        rows = behavior_df[['user_id', 'product_id', 'action', 'timestamp']].to_dict('records')
        self._run_batch(
            """UNWIND $rows AS row
               MATCH (u:User    {user_id:    row.user_id})
               MATCH (p:Product {product_id: row.product_id})
               CREATE (u)-[:PERFORMED {action: row.action, timestamp: row.timestamp}]->(p)""",
            rows, batch_size=300
        )
        print(f"[✓] {len(rows)} PERFORMED edges")

        # PURCHASED (subset)
        purchased = behavior_df[behavior_df['action'] == 'purchase']
        rows_p = purchased[['user_id', 'product_id']].drop_duplicates().to_dict('records')
        if rows_p:
            self._run_batch(
                """UNWIND $rows AS row
                   MATCH (u:User    {user_id:    row.user_id})
                   MATCH (p:Product {product_id: row.product_id})
                   MERGE (u)-[:PURCHASED]->(p)""",
                rows_p
            )
        print(f"[✓] {len(rows_p)} PURCHASED edges")

    # ── 4. SIMILAR_TO (đồng xuất hiện) ──────────────────
    def create_similarity_edges(self, behavior_df, min_cooccur=2):
        user_products = behavior_df.groupby('user_id')['product_id'].apply(list).to_dict()
        cooccur = defaultdict(int)
        for products in user_products.values():
            for p1, p2 in combinations(set(products), 2):
                key = tuple(sorted([p1, p2]))
                cooccur[key] += 1

        similar_pairs = [
            {'p1': k[0], 'p2': k[1], 'score': v}
            for k, v in cooccur.items() if v >= min_cooccur
        ]
        if similar_pairs:
            self._run_batch(
                """UNWIND $rows AS row
                   MATCH (p1:Product {product_id: row.p1})
                   MATCH (p2:Product {product_id: row.p2})
                   MERGE (p1)-[:SIMILAR_TO {score: row.score}]->(p2)
                   MERGE (p2)-[:SIMILAR_TO {score: row.score}]->(p1)""",
                similar_pairs
            )
        print(f"[✓] {len(similar_pairs)} SIMILAR_TO edges (min_cooccur={min_cooccur})")

    # ── 5. Thống kê ──────────────────────────────────────
    def print_stats(self):
        queries = {
            'Users':      "MATCH (u:User) RETURN count(u) AS n",
            'Products':   "MATCH (p:Product) RETURN count(p) AS n",
            'Categories': "MATCH (c:Category) RETURN count(c) AS n",
            'PERFORMED':  "MATCH ()-[r:PERFORMED]->() RETURN count(r) AS n",
            'PURCHASED':  "MATCH ()-[r:PURCHASED]->() RETURN count(r) AS n",
            'SIMILAR_TO': "MATCH ()-[r:SIMILAR_TO]->() RETURN count(r) AS n",
        }
        print("\n── KB_Graph thống kê ──────────────────")
        for label, q in queries.items():
            res = self._run(q).single()
            print(f"  {label:12s}: {res['n']:,}")

    # ── Build all ────────────────────────────────────────
    def build(self, products_df, behavior_df):
        print("\n[1] Tạo schema...")
        self.create_schema()
        print("[2] Tạo nodes...")
        self.create_category_nodes(products_df)
        self.create_product_nodes(products_df)
        self.create_user_nodes(behavior_df)
        print("[3] Tạo quan hệ...")
        self.create_behavior_edges(behavior_df)
        self.create_similarity_edges(behavior_df)
        self.print_stats()
        print("\n[✓] Xây dựng KB_Graph hoàn tất!")


if __name__ == '__main__':
    print("=" * 55)
    print("  XÂY DỰNG KB_GRAPH TRONG NEO4J")
    print("=" * 55)
    products_df = pd.read_csv(PRODUCTS_PATH)
    behavior_df = pd.read_csv(DATA_PATH)
    builder = KBGraphBuilder()
    try:
        builder.build(products_df, behavior_df)
    finally:
        builder.close()
