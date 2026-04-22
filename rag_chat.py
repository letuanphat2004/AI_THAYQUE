"""
RAG (Retrieval-Augmented Generation) + Chat dựa trên KB_Graph (Neo4j)
Khi Neo4j không có sẵn, fallback sang pandas-based retrieval.
"""
import re, json
import pandas as pd
import numpy as np
from config import (NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD,
                    ANTHROPIC_API_KEY, DATA_PATH, PRODUCTS_PATH,
                    ACTIONS, CATEGORIES)


# ────────────────────────────────────────────────────────
# 1. NEO4J RETRIEVER
# ────────────────────────────────────────────────────────
class Neo4jRetriever:
    def __init__(self):
        from neo4j import GraphDatabase
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

    def close(self):
        self.driver.close()

    def _run(self, q, params=None):
        with self.driver.session() as s:
            return list(s.run(q, params or {}))

    def get_user_favorites(self, user_id: str, top_n=5):
        rows = self._run("""
            MATCH (u:User {user_id: $uid})-[r:PERFORMED]->(p:Product)
            WITH p, count(r) AS cnt ORDER BY cnt DESC LIMIT $n
            RETURN p.product_id AS product_id, p.name AS name,
                   p.category AS category, p.price AS price,
                   p.rating AS rating, cnt
        """, {'uid': user_id, 'n': top_n})
        return [dict(r) for r in rows]

    def get_similar_products(self, product_id: str, top_n=5):
        rows = self._run("""
            MATCH (p:Product {product_id: $pid})-[r:SIMILAR_TO]->(s:Product)
            RETURN s.product_id AS product_id, s.name AS name,
                   s.category AS category, s.price AS price,
                   s.rating AS rating, r.score AS score
            ORDER BY r.score DESC LIMIT $n
        """, {'pid': product_id, 'n': top_n})
        return [dict(r) for r in rows]

    def get_products_by_category(self, category: str, top_n=6):
        rows = self._run("""
            MATCH (p:Product)-[:BELONGS_TO]->(c:Category {name: $cat})
            RETURN p.product_id AS product_id, p.name AS name,
                   p.category AS category, p.price AS price,
                   p.rating AS rating
            ORDER BY p.rating DESC LIMIT $n
        """, {'cat': category, 'n': top_n})
        return [dict(r) for r in rows]

    def get_trending_products(self, top_n=6):
        rows = self._run("""
            MATCH ()-[r:PERFORMED {action: 'purchase'}]->(p:Product)
            WITH p, count(r) AS purchases ORDER BY purchases DESC LIMIT $n
            RETURN p.product_id AS product_id, p.name AS name,
                   p.category AS category, p.price AS price,
                   p.rating AS rating, purchases
        """, {'n': top_n})
        return [dict(r) for r in rows]

    def search_products(self, keyword: str, top_n=6):
        rows = self._run("""
            MATCH (p:Product)
            WHERE toLower(p.name) CONTAINS toLower($kw)
               OR toLower(p.category) CONTAINS toLower($kw)
            RETURN p.product_id AS product_id, p.name AS name,
                   p.category AS category, p.price AS price,
                   p.rating AS rating
            LIMIT $n
        """, {'kw': keyword, 'n': top_n})
        return [dict(r) for r in rows]


# ────────────────────────────────────────────────────────
# 2. PANDAS FALLBACK RETRIEVER
# ────────────────────────────────────────────────────────
class PandasRetriever:
    def __init__(self):
        self.products  = pd.read_csv(PRODUCTS_PATH)
        self.behaviors = pd.read_csv(DATA_PATH)
        print("[!] Neo4j không khả dụng — dùng pandas fallback")

    def get_user_favorites(self, user_id, top_n=5):
        u = self.behaviors[self.behaviors['user_id'] == user_id]
        top = u['product_id'].value_counts().head(top_n).index.tolist()
        return self.products[self.products['product_id'].isin(top)].to_dict('records')

    def get_similar_products(self, product_id, top_n=5):
        cat = self.products[self.products['product_id'] == product_id]['category'].values
        if len(cat) == 0:
            return self.get_trending_products(top_n)
        return (self.products[self.products['category'] == cat[0]]
                .sample(min(top_n, len(self.products)))
                .to_dict('records'))

    def get_products_by_category(self, category, top_n=6):
        return (self.products[self.products['category'].str.lower() == category.lower()]
                .sort_values('rating', ascending=False)
                .head(top_n).to_dict('records'))

    def get_trending_products(self, top_n=6):
        top_ids = (self.behaviors[self.behaviors['action'] == 'purchase']
                   ['product_id'].value_counts().head(top_n).index)
        return self.products[self.products['product_id'].isin(top_ids)].to_dict('records')

    def search_products(self, keyword, top_n=6):
        kw = keyword.lower()
        mask = (self.products['name'].str.lower().str.contains(kw) |
                self.products['category'].str.lower().str.contains(kw))
        return self.products[mask].head(top_n).to_dict('records')


# ────────────────────────────────────────────────────────
# 3. LLM RESPONSE GENERATOR
# ────────────────────────────────────────────────────────
class LLMGenerator:
    def __init__(self):
        self.client = None
        if ANTHROPIC_API_KEY:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
                print("[✓] Anthropic Claude API sẵn sàng")
            except Exception as e:
                print(f"[!] Lỗi khởi tạo Claude: {e}")

    def generate(self, context: str, user_query: str, products: list) -> str:
        if self.client:
            return self._claude_response(context, user_query, products)
        return self._template_response(user_query, products)

    def _claude_response(self, context, query, products):
        prod_str = "\n".join(
            f"- {p.get('name','?')} | {p.get('category','?')} | ${p.get('price',0):.2f} | ⭐{p.get('rating',0)}"
            for p in products[:5]
        )
        prompt = f"""Bạn là trợ lý mua sắm AI của một cửa hàng e-commerce.
Dữ liệu từ KB_Graph:
{context}

Sản phẩm liên quan:
{prod_str}

Câu hỏi khách hàng: {query}

Hãy trả lời ngắn gọn, thân thiện, bằng tiếng Việt. Gợi ý sản phẩm phù hợp."""

        msg = self.client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )
        return msg.content[0].text

    def _template_response(self, query, products):
        q = query.lower()
        if any(w in q for w in ['tìm', 'search', 'mua', 'muốn']):
            names = [p.get('name', '?') for p in products[:3]]
            return (f"Tôi tìm thấy {len(products)} sản phẩm phù hợp với yêu cầu của bạn! "
                    f"Nổi bật có: {', '.join(names)}. Bạn có muốn xem chi tiết không?")
        elif any(w in q for w in ['giới thiệu', 'recommend', 'gợi ý']):
            return f"Dựa trên lịch sử của bạn, tôi gợi ý {len(products)} sản phẩm hot nhất hôm nay!"
        elif any(w in q for w in ['giỏ hàng', 'cart']):
            return "Tôi đã thêm sản phẩm vào giỏ hàng! Đây là một số sản phẩm bạn có thể thích thêm:"
        else:
            return f"Xin chào! Tôi có thể giúp bạn tìm kiếm {len(products)} sản phẩm phù hợp. Hãy cho tôi biết bạn cần gì!"


# ────────────────────────────────────────────────────────
# 4. RAG CHAT ENGINE
# ────────────────────────────────────────────────────────
class RAGChatEngine:
    def __init__(self):
        self.retriever = self._init_retriever()
        self.llm = LLMGenerator()

    def _init_retriever(self):
        try:
            r = Neo4jRetriever()
            r._run("RETURN 1")          # ping
            print("[✓] Dùng Neo4j retriever")
            return r
        except Exception:
            return PandasRetriever()

    def _parse_intent(self, query: str):
        q = query.lower()
        intent = {'type': 'general', 'category': None, 'keyword': None}

        for cat in CATEGORIES:
            if cat.lower() in q:
                intent['category'] = cat
                break

        for word in ['tìm', 'muốn', 'cần', 'mua', 'search']:
            if word in q:
                intent['type'] = 'search'
                parts = re.split(r'tìm|muốn|cần|mua|search', q)
                kw = parts[-1].strip().split()[0] if parts[-1].strip() else ''
                intent['keyword'] = kw if kw else query
                break

        if any(w in q for w in ['hot', 'trending', 'phổ biến', 'bán chạy']):
            intent['type'] = 'trending'
        if any(w in q for w in ['giới thiệu', 'gợi ý', 'recommend']):
            intent['type'] = 'recommend'

        return intent

    def _retrieve(self, intent, user_id=None):
        itype = intent['type']
        try:
            if itype == 'search' and intent['keyword']:
                return self.retriever.search_products(intent['keyword'])
            elif itype == 'trending':
                return self.retriever.get_trending_products()
            elif itype == 'recommend' and user_id:
                return self.retriever.get_user_favorites(user_id)
            elif intent['category']:
                return self.retriever.get_products_by_category(intent['category'])
            else:
                return self.retriever.get_trending_products()
        except Exception as e:
            print(f"[!] Lỗi retrieval: {e}")
            return []

    def chat(self, user_query: str, user_id: str = None):
        intent   = self._parse_intent(user_query)
        products = self._retrieve(intent, user_id)

        context = f"Intent: {intent['type']}"
        if intent['category']:
            context += f" | Category: {intent['category']}"
        context += f" | Products found: {len(products)}"

        message = self.llm.generate(context, user_query, products)
        return {
            'message':  message,
            'products': products[:6],
            'intent':   intent,
        }

    def get_recommendations(self, product_id=None, user_id=None, top_n=6):
        try:
            if product_id:
                return self.retriever.get_similar_products(product_id, top_n)
            if user_id:
                return self.retriever.get_user_favorites(user_id, top_n)
            return self.retriever.get_trending_products(top_n)
        except Exception:
            return []


# ──── CLI test ────────────────────────────────────────────
if __name__ == '__main__':
    engine = RAGChatEngine()
    print("\n─── Test RAG Chat Engine ───────────────────")
    tests = [
        ("Tìm laptop cho tôi",           "U0001"),
        ("Gợi ý sản phẩm hot nhất",      None),
        ("Muốn mua đồ Electronics",      "U0002"),
    ]
    for query, uid in tests:
        print(f"\nQ: {query}")
        resp = engine.chat(query, uid)
        print(f"A: {resp['message']}")
        print(f"   → {len(resp['products'])} sản phẩm gợi ý")
