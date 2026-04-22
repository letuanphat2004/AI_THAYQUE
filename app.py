"""
Flask E-Commerce App — tích hợp AI/RAG
Chạy: python app.py
URL : http://localhost:5000
"""
import json, uuid
import numpy as np
import pandas as pd
from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS

from config import (SECRET_KEY, PORT, PRODUCTS_PATH, DATA_PATH,
                    ACTION_TO_IDX, IDX_TO_ACTION, N_ACTIONS, SEQ_LEN, MODEL_DIR)
from rag_chat import RAGChatEngine

app = Flask(__name__)
app.secret_key = SECRET_KEY
CORS(app)

# ── Khởi tạo ─────────────────────────────────────────────
products_df  = pd.read_csv(PRODUCTS_PATH)
behaviors_df = pd.read_csv(DATA_PATH)
rag_engine   = RAGChatEngine()

# Load model nếu có
_model = None
def get_model():
    global _model
    if _model is None:
        try:
            from tensorflow.keras.models import load_model
            mp = MODEL_DIR / 'model_best.h5'
            if mp.exists():
                _model = load_model(str(mp))
                print(f"[✓] Loaded model_best")
        except Exception as e:
            print(f"[!] Không load được model: {e}")
    return _model


# ── Tiện ích ─────────────────────────────────────────────
def products_to_list(df):
    return df.fillna('').to_dict('records')


def predict_next_action(action_history: list):
    """Dùng model để dự đoán hành vi tiếp theo"""
    model = get_model()
    if model is None or len(action_history) < 1:
        return 'view'
    seq = [ACTION_TO_IDX.get(a, 0) for a in action_history[-SEQ_LEN:]]
    seq = [0] * (SEQ_LEN - len(seq)) + seq
    arr = np.array([seq])
    pred = model.predict(arr, verbose=0)[0]
    return IDX_TO_ACTION[int(np.argmax(pred))]


def get_session_user():
    if 'user_id' not in session:
        # Lấy ngẫu nhiên một user có trong data để demo
        session['user_id'] = f"U{np.random.randint(1, 501):04d}"
        session['history'] = []
        session['cart']    = []
    return session['user_id']


def record_action(product_id, action):
    get_session_user()
    hist = session.get('history', [])
    hist.append(action)
    session['history'] = hist[-20:]


# ── Routes ───────────────────────────────────────────────
@app.route('/')
def index():
    user_id = get_session_user()
    featured = products_to_list(
        products_df.sort_values('rating', ascending=False).head(12)
    )
    categories = products_df['category'].unique().tolist()
    return render_template('index.html',
                           featured=featured,
                           categories=categories,
                           user_id=user_id)


# ── API: Sản phẩm ──────────────────────────────────────
@app.route('/api/products')
def api_products():
    cat = request.args.get('category', '')
    q   = request.args.get('q', '')
    df  = products_df.copy()
    if cat:
        df = df[df['category'] == cat]
    if q:
        mask = (df['name'].str.lower().str.contains(q.lower()) |
                df['category'].str.lower().str.contains(q.lower()))
        df = df[mask]
    return jsonify({'products': products_to_list(df.head(24)), 'total': len(df)})


# ── API: Tìm kiếm → gợi ý ML ──────────────────────────
@app.route('/api/search', methods=['POST'])
def api_search():
    data    = request.get_json()
    query   = data.get('query', '')
    user_id = get_session_user()
    record_action(None, 'click')

    # 1. Tìm trong catalog
    mask = (products_df['name'].str.lower().str.contains(query.lower()) |
            products_df['category'].str.lower().str.contains(query.lower()))
    results = products_to_list(products_df[mask].head(12))

    # 2. RAG gợi ý
    rag_resp = rag_engine.chat(f"Tìm {query}", user_id)

    # 3. Dự đoán hành vi tiếp theo
    hist = session.get('history', [])
    next_action = predict_next_action(hist + ['click'])

    return jsonify({
        'results':     results,
        'suggestions': rag_resp['products'][:6],
        'rag_message': rag_resp['message'],
        'next_action': next_action,
    })


# ── API: Thêm vào giỏ hàng → gợi ý tương tự ──────────
@app.route('/api/add_to_cart', methods=['POST'])
def api_add_to_cart():
    data       = request.get_json()
    product_id = data.get('product_id')
    user_id    = get_session_user()

    # Cập nhật giỏ
    cart = session.get('cart', [])
    if product_id not in cart:
        cart.append(product_id)
        session['cart'] = cart

    record_action(product_id, 'add_to_cart')

    # Gợi ý sản phẩm tương tự từ KB_Graph
    similar = rag_engine.get_recommendations(product_id=product_id, top_n=6)

    # Thông tin sản phẩm vừa thêm
    prod_info = products_df[products_df['product_id'] == product_id]
    prod = prod_info.iloc[0].to_dict() if len(prod_info) > 0 else {}

    hist = session.get('history', [])
    next_action = predict_next_action(hist)

    return jsonify({
        'success':      True,
        'product':      prod,
        'cart_count':   len(cart),
        'similar':      similar,
        'next_action':  next_action,
        'message':      f"Đã thêm '{prod.get('name','sản phẩm')}' vào giỏ hàng!",
    })


# ── API: Giỏ hàng ─────────────────────────────────────
@app.route('/api/cart')
def api_cart():
    user_id  = get_session_user()
    cart_ids = session.get('cart', [])
    cart_items = products_to_list(
        products_df[products_df['product_id'].isin(cart_ids)]
    )
    total = sum(float(p.get('price', 0)) for p in cart_items)
    return jsonify({'items': cart_items, 'total': round(total, 2)})


@app.route('/api/cart/remove', methods=['POST'])
def api_cart_remove():
    pid  = request.get_json().get('product_id')
    cart = session.get('cart', [])
    if pid in cart:
        cart.remove(pid)
        session['cart'] = cart
    return jsonify({'success': True, 'cart_count': len(cart)})


# ── API: Chat ─────────────────────────────────────────
@app.route('/api/chat', methods=['POST'])
def api_chat():
    data    = request.get_json()
    message = data.get('message', '')
    user_id = get_session_user()

    resp = rag_engine.chat(message, user_id)

    # Enrich products với full catalog info nếu thiếu
    enriched = []
    for p in resp['products']:
        pid = p.get('product_id', '')
        row = products_df[products_df['product_id'] == pid]
        if len(row) > 0:
            enriched.append(row.iloc[0].to_dict())
        else:
            enriched.append(p)

    return jsonify({
        'reply':    resp['message'],
        'products': enriched[:6],
        'intent':   resp['intent'],
    })


# ── API: Gợi ý cá nhân hoá ───────────────────────────
@app.route('/api/recommendations')
def api_recommendations():
    user_id = get_session_user()
    recs = rag_engine.get_recommendations(user_id=user_id, top_n=8)
    if not recs:
        recs = products_to_list(
            products_df.sort_values('rating', ascending=False).head(8)
        )
    return jsonify({'recommendations': recs})


# ── API: Danh mục ─────────────────────────────────────
@app.route('/api/categories')
def api_categories():
    cats = products_df.groupby('category').agg(
        count=('product_id', 'count'),
        avg_rating=('rating', 'mean'),
    ).reset_index()
    return jsonify({'categories': cats.to_dict('records')})


if __name__ == '__main__':
    print("=" * 55)
    print("  E-COMMERCE AI APP — http://localhost:5000")
    print("=" * 55)
    app.run(debug=True, port=PORT, use_reloader=False)
