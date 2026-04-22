import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

# Neo4j
NEO4J_URI      = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER     = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Paths
DATA_DIR      = BASE_DIR / "data"
MODEL_DIR     = BASE_DIR / "models"
PLOTS_DIR     = BASE_DIR / "plots"
DATA_PATH     = DATA_DIR / "data_user500.csv"
PRODUCTS_PATH = DATA_DIR / "products.csv"

for d in [DATA_DIR, MODEL_DIR, PLOTS_DIR]:
    d.mkdir(exist_ok=True)

# Sequences
SEQ_LEN    = 10
N_USERS    = 500
N_PRODUCTS = 100

# 8 hành vi người dùng
ACTIONS = [
    'view', 'click', 'add_to_cart', 'purchase',
    'wishlist', 'review', 'share', 'remove_from_cart'
]
N_ACTIONS     = len(ACTIONS)
ACTION_TO_IDX = {a: i for i, a in enumerate(ACTIONS)}
IDX_TO_ACTION = {i: a for i, a in enumerate(ACTIONS)}

CATEGORIES = [
    'Electronics', 'Clothing', 'Books', 'Home & Garden',
    'Sports', 'Beauty', 'Food & Drinks', 'Toys'
]

PRODUCT_INFO = {
    'Electronics':   {'names': ['Smartphone X12','Laptop Pro','Wireless Headphones','Smart Watch','Tablet 10"','DSLR Camera','Bluetooth Speaker','Gaming Monitor','4K TV','Smart TV','Wireless Earbuds','Gaming Mouse'],       'price_range': (50,  1500)},
    'Clothing':      {'names': ['Classic T-Shirt','Slim Jeans','Summer Dress','Winter Jacket','Running Sneakers','Baseball Cap','Wool Scarf','Cotton Socks','Leather Belt','Casual Hoodie','Business Shirt','Yoga Pants'],     'price_range': (10,  200)},
    'Books':         {'names': ['The Great Novel','Python Mastery','Manga Collection','Steve Jobs Bio','Atomic Habits','Italian Cuisine','Cosmos','World History','Art of War','Think & Grow Rich','Deep Work','Clean Code'],    'price_range': (8,   60)},
    'Home & Garden': {'names': ['3-Seat Sofa','Dining Table','Office Chair','LED Lamp','Linen Curtains','Succulent Plant','Wall Mirror','Area Rug','Bookshelf','Coffee Table','Garden Tools','Storage Box'],                    'price_range': (20,  800)},
    'Sports':        {'names': ['Trail Running Shoes','Thick Yoga Mat','Iron Dumbbell','Mountain Bike','Safety Helmet','Steel Water Bottle','Sports Gym Bag','Jump Rope','Tennis Racket','Basketball','Swim Goggles','Resistance Band'], 'price_range': (10, 600)},
    'Beauty':        {'names': ['Matte Lipstick','Full Coverage Foundation','Floral Perfume','Vitamin C Moisturizer','Argan Shampoo','Gel Nail Polish','Eye Shadow Palette','Lengthening Mascara','Face Serum','Sunscreen SPF50','Exfoliating Scrub','Tinted Lip Balm'], 'price_range': (5, 150)},
    'Food & Drinks': {'names': ['Premium Coffee Beans','Green Tea Set','Whey Protein Bar','Daily Vitamins','Healthy Snack Pack','Cold-Press Juice','Organic Granola','Dark Chocolate Box','Herbal Tea','Energy Drink','Almond Butter','Chia Seeds'], 'price_range': (3, 80)},
    'Toys':          {'names': ['LEGO City Set','Barbie Doll','Monopoly Board','Jigsaw Puzzle 1000','RC Racing Car','Iron Man Figure','Play-Doh Pack','Giant Teddy Bear','Mini Drone','Building Blocks','Card Game Set','Kinetic Sand'],          'price_range': (10, 120)},
}

SECRET_KEY = "ecommerce-ai-2024-secret"
PORT = 5000
