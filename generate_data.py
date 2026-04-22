"""
Sinh tập dữ liệu data_user500.csv với 500 user và 8 loại hành vi.
Chạy: python generate_data.py
"""
import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
from config import DATA_PATH, PRODUCTS_PATH, ACTIONS, ACTION_TO_IDX
from config import CATEGORIES, PRODUCT_INFO, N_USERS, N_PRODUCTS

random.seed(42)
np.random.seed(42)


def generate_products(n_products=100):
    """Tạo catalog 100 sản phẩm"""
    products = []
    pid = 1
    per_cat = n_products // len(CATEGORIES)

    for cat in CATEGORIES:
        info  = PRODUCT_INFO[cat]
        pmin, pmax = info['price_range']
        names = info['names']
        for i in range(per_cat):
            name = names[i % len(names)]
            if i >= len(names):
                name = f"{name} v{i // len(names) + 2}"
            products.append({
                'product_id':   f'P{pid:04d}',
                'name':         name,
                'category':     cat,
                'price':        round(random.uniform(pmin, pmax), 2),
                'rating':       round(random.uniform(3.0, 5.0), 1),
                'stock':        random.randint(0, 200),
                'description':  f"High-quality {name.lower()} in the {cat} category.",
                'image_url':    f"https://picsum.photos/seed/{pid}/300/300",
            })
            pid += 1

    df = pd.DataFrame(products)
    df.to_csv(PRODUCTS_PATH, index=False)
    print(f"[✓] Đã tạo {len(df)} sản phẩm → {PRODUCTS_PATH}")
    return df


def generate_behavior_data(products_df, n_users=500):
    """
    Tạo hành vi người dùng với Markov transitions thực tế.
    Mỗi hành vi kế tiếp phụ thuộc vào hành vi hiện tại → giúp RNN/LSTM học được pattern.
    """
    # Ma trận chuyển tiếp Markov: P(next_action | current_action)
    # Thứ tự: view, click, add_to_cart, purchase, wishlist, review, share, remove_from_cart
    transition = {
        'view':             [0.20, 0.35, 0.10, 0.05, 0.15, 0.05, 0.05, 0.05],
        'click':            [0.15, 0.10, 0.35, 0.10, 0.10, 0.05, 0.05, 0.10],
        'add_to_cart':      [0.10, 0.10, 0.05, 0.40, 0.10, 0.05, 0.05, 0.15],
        'purchase':         [0.20, 0.10, 0.05, 0.05, 0.10, 0.35, 0.10, 0.05],
        'wishlist':         [0.25, 0.25, 0.20, 0.10, 0.05, 0.05, 0.05, 0.05],
        'review':           [0.30, 0.20, 0.15, 0.10, 0.10, 0.05, 0.05, 0.05],
        'share':            [0.25, 0.20, 0.15, 0.10, 0.15, 0.05, 0.05, 0.05],
        'remove_from_cart': [0.30, 0.25, 0.10, 0.05, 0.15, 0.05, 0.05, 0.05],
    }
    # Trọng số khởi đầu (first action của session)
    start_weights = [0.40, 0.25, 0.10, 0.05, 0.08, 0.04, 0.04, 0.04]

    start = datetime(2024, 1, 1)
    end   = datetime(2024, 12, 31)
    total_days = (end - start).days

    records = []
    for uid in range(1, n_users + 1):
        user_id  = f'U{uid:04d}'
        fav_cat  = random.choice(CATEGORIES)
        n_events = random.randint(20, 35)  # nhiều hơn để có đủ sequences

        fav_products  = products_df[products_df['category'] == fav_cat]['product_id'].tolist()
        other_products = products_df[products_df['category'] != fav_cat]['product_id'].tolist()
        n_fav   = min(int(n_events * 0.6), len(fav_products))
        n_other = min(n_events - n_fav, len(other_products))
        chosen_products = (
            random.sample(fav_products, n_fav) +
            random.sample(other_products, n_other)
        )

        base_ts = start + timedelta(days=random.randint(0, total_days - 60))
        # Hành vi đầu tiên
        cur_action = random.choices(ACTIONS, weights=start_weights)[0]

        for _ in range(n_events):
            base_ts += timedelta(minutes=random.randint(5, 300))
            records.append({
                'user_id':    user_id,
                'product_id': random.choice(chosen_products),
                'action':     cur_action,
                'timestamp':  base_ts.strftime('%Y-%m-%d %H:%M:%S'),
            })
            # Chuyển sang hành vi tiếp theo theo Markov transition
            cur_action = random.choices(ACTIONS, weights=transition[cur_action])[0]

    df = pd.DataFrame(records).sort_values('timestamp').reset_index(drop=True)
    df.to_csv(DATA_PATH, index=False)
    print(f"[✓] Đã tạo {len(df)} bản ghi cho {n_users} users → {DATA_PATH}")
    print(f"\nPhân phối hành vi:\n{df['action'].value_counts()}")
    return df


if __name__ == '__main__':
    print("=" * 50)
    print("  SINH TẬP DỮ LIỆU data_user500.csv")
    print("=" * 50)
    products_df = generate_products(N_PRODUCTS)
    behavior_df = generate_behavior_data(products_df, N_USERS)
    print(f"\nMẫu dữ liệu:\n{behavior_df.head(10)}")
    print("\n[✓] Hoàn thành sinh dữ liệu!")
