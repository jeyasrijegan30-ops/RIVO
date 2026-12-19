import random
import re
from pathlib import Path
from app.extensions import db
from app.models import Category, Subcategory, Brand, Product, ProductImage, ProductVariant

CATEGORIES_20 = [
    ("Beauty & Personal Care", "beauty-and-personal-care", "sparkles", ["Face Care", "Hair Care", "Makeup", "Body Care"], ["Lakme", "Mamaearth", "PureBotanica", "Minimalist", "Nivea"], (199, 1999)),
    ("Mobiles & Accessories", "mobiles-and-accessories", "smartphone", ["5G Smartphones", "Chargers & Cables", "Cases & Covers"], ["Samsung", "Apple", "OnePlus", "Redmi", "Realme"], (499, 79999)),
    ("Electronics", "electronics", "headphones", ["Audio & Earbuds", "Smartwatches", "Speakers"], ["Boat", "Samsung", "Philips", "Sony", "JBL"], (799, 29999)),
    ("Laptops & Computers", "laptops-and-computers", "laptop", ["Laptops", "Monitors", "Keyboards & Mice"], ["HP", "Dell", "Lenovo", "Apple", "Asus"], (1299, 119999)),
    ("Men's Fashion", "mens-fashion", "shirt", ["T-Shirts", "Jeans", "Formal Shirts", "Jackets"], ["Levi's", "Puma", "Adidas", "Nike", "Allen Solly"], (499, 4999)),
    ("Women's Fashion", "womens-fashion", "shirt", ["Kurtis", "Dresses", "Tops", "Jeans"], ["Biba", "Levi's", "UrbanThread", "W"], (599, 5499)),
    ("Kids' Fashion", "kids-fashion", "smile", ["Boys Wear", "Girls Wear", "Infant Sets"], ["Puma", "Adidas", "UrbanThread", "Hopscotch"], (349, 2499)),
    ("Footwear", "footwear", "footprints", ["Running Shoes", "Sneakers", "Sandals", "Formal Shoes"], ["Nike", "Adidas", "Puma", "StridePro", "Bata"], (699, 9999)),
    ("Home & Furniture", "home-and-furniture", "home", ["Chairs & Tables", "Bedsheets", "Lighting"], ["Hearth & Brew", "Philips", "Wakefit", "UrbanThread"], (599, 29999)),
    ("Kitchen Appliances", "kitchen-appliances", "utensils", ["Mixer Grinders", "Air Fryers", "Cookware"], ["Prestige", "Philips", "Bajaj", "Hearth & Brew"], (999, 14999)),
    ("Grocery", "grocery", "shopping-basket", ["Atta & Rice", "Cooking Oils", "Pulses & Spices"], ["Aashirvaad", "Tata", "Fortune", "Saffola"], (99, 1499)),
    ("Food & Beverages", "food-and-beverages", "coffee", ["Coffee & Tea", "Snacks", "Health Drinks"], ["Tata", "FreshHarvest", "Nescafe", "Britannia"], (149, 1299)),
    ("Books & Stationery", "books-and-stationery", "book-open", ["Books", "Notebooks", "Pens & Art"], ["Classmate", "Penguin India", "Camlin"], (149, 1499)),
    ("Toys & Baby Products", "toys-and-baby-products", "baby", ["Board Games", "Action Toys", "Baby Care"], ["Funskool", "Mamaearth", "Johnson's"], (249, 3999)),
    ("Sports & Fitness", "sports-and-fitness", "dumbbell", ["Yoga & Gym", "Cricket", "Badminton"], ["Nike", "Adidas", "Puma", "Zenith Athletics"], (399, 8999)),
    ("Watches", "watches", "watch", ["Analog Watches", "Smartwatches", "Chronographs"], ["Titan", "Fastrack", "Boat", "Casio"], (899, 19999)),
    ("Bags & Luggage", "bags-and-luggage", "briefcase", ["Backpacks", "Trolley Bags", "Laptop Bags"], ["Skybags", "Wildcraft", "American Tourister"], (799, 8999)),
    ("Jewellery", "jewellery", "gem", ["Earrings", "Necklaces", "Bracelets"], ["Tanishq", "Titan", "Giva"], (799, 49999)),
    ("Automotive Accessories", "automotive-accessories", "car", ["Helmets", "Car Care", "Phone Mounts"], ["Philips", "Boat", "Vega"], (299, 5999)),
    ("Pet Supplies", "pet-supplies", "paw-print", ["Dog Food", "Cat Food", "Pet Toys"], ["Pedigree", "Whiskas", "PureBotanica"], (249, 2999)),
]

ITEMS_BY_CATEGORY = {
    "Beauty & Personal Care": [
        ("Face Wash", "tube"), ("SPF 50 Sunscreen", "tube"), ("Hydrating Moisturizer", "jar"),
        ("Vitamin C Serum", "bottle"), ("Anti-Hairfall Shampoo", "bottle"), ("Smooth Conditioner", "bottle"),
        ("Matte Lipstick", "lipstick"), ("Waterproof Kajal", "lipstick"), ("Liquid Foundation", "bottle"),
        ("Nourishing Body Lotion", "bottle"),
    ],
    "Mobiles & Accessories": [
        ("5G Smartphone 128GB", "phone"), ("Pro Max 256GB Phone", "phone"), ("Fast GaN Charger 65W", "gadget"),
        ("Braided USB-C Cable", "gadget"), ("MagSafe Silicone Case", "phone"), ("Tempered Glass Guard", "phone"),
    ],
    "Electronics": [
        ("ANC Wireless Headphones", "audio"), ("True Wireless Earbuds", "audio"), ("Bluetooth Soundbar", "audio"),
        ("AMOLED Smartwatch", "watch"), ("Portable Party Speaker", "audio"), ("Neckband Earphones", "audio"),
    ],
    "Laptops & Computers": [
        ("15.6-inch FHD Laptop", "laptop"), ("Thin & Light Ultrabook", "laptop"), ("24-inch IPS Monitor", "laptop"),
        ("Mechanical Keyboard", "gadget"), ("Wireless Ergonomic Mouse", "gadget"), ("USB-C Hub Adapter", "gadget"),
    ],
    "Men's Fashion": [
        ("Slim Fit Jeans", "apparel"), ("Cotton Polo T-Shirt", "apparel"), ("Formal Oxford Shirt", "apparel"),
        ("Hooded Sweatshirt", "apparel"), ("Chino Trousers", "apparel"), ("Denim Jacket", "apparel"),
    ],
    "Women's Fashion": [
        ("Printed Cotton Kurti", "apparel"), ("Floral Midi Dress", "apparel"), ("High-Rise Jeans", "apparel"),
        ("Linen Casual Top", "apparel"), ("Ethnic Anarkali Set", "apparel"), ("Knit Cardigan", "apparel"),
    ],
    "Kids' Fashion": [
        ("Cotton Graphic Tee", "apparel"), ("Denim Dungaree Set", "apparel"), ("Festive Kurta Set", "apparel"),
        ("Fleece Kids Hoodie", "apparel"), ("Printed Party Frock", "apparel"), ("Track Pant Set", "apparel"),
    ],
    "Footwear": [
        ("Air Cushion Running Shoes", "shoe"), ("Classic Court Sneakers", "shoe"), ("Lightweight Training Shoes", "shoe"),
        ("Comfort Walking Sandals", "shoe"), ("Leather Formal Loafers", "shoe"), ("Canvas Casual Shoes", "shoe"),
    ],
    "Home & Furniture": [
        ("Ergonomic Study Chair", "home"), ("Cotton Double Bedsheet", "home"), ("Solid Wood Coffee Table", "home"),
        ("LED Study Table Lamp", "home"), ("Blackout Curtains Pair", "home"), ("Memory Foam Pillow", "home"),
    ],
    "Kitchen Appliances": [
        ("750W Mixer Grinder", "kitchen"), ("Digital Air Fryer 4L", "kitchen"), ("Non-Stick Cookware Set", "kitchen"),
        ("Electric Kettle 1.5L", "kitchen"), ("Induction Cooktop", "kitchen"), ("Hand Blender 300W", "kitchen"),
    ],
    "Grocery": [
        ("Whole Wheat Atta 5kg", "grocery"), ("Basmati Rice 5kg", "grocery"), ("Cold Pressed Mustard Oil", "grocery"),
        ("Toor Dal 2kg", "grocery"), ("Iodized Salt 1kg", "grocery"), ("Turmeric Powder 500g", "grocery"),
    ],
    "Food & Beverages": [
        ("Arabica Filter Coffee", "grocery"), ("Assam Gold Tea 500g", "grocery"), ("Masala Oats 1kg", "grocery"),
        ("Roasted Almonds 500g", "grocery"), ("Green Tea 100 Bags", "grocery"), ("Dark Chocolate Granola", "grocery"),
    ],
    "Books & Stationery": [
        ("Spiral Notebook Pack of 6", "book"), ("Atomic Habits Paperback", "book"), ("Gel Pen Set 12s", "book"),
        ("Desk Organizer Caddy", "book"), ("A4 Sketchbook", "book"), ("Acrylic Paint Set", "book"),
    ],
    "Toys & Baby Products": [
        ("Classic Board Game", "toy"), ("Building Blocks 120pcs", "toy"), ("Gentle Baby Lotion", "bottle"),
        ("Remote Control Car", "toy"), ("Soft Plush Teddy", "toy"), ("Baby Wet Wipes Pack", "grocery"),
    ],
    "Sports & Fitness": [
        ("Non-Slip Yoga Mat 6mm", "sport"), ("Adjustable Dumbbell Set", "sport"), ("Willow Cricket Bat", "sport"),
        ("Graphite Badminton Racket", "sport"), ("Resistance Bands Set", "sport"), ("Skipping Rope Pro", "sport"),
    ],
    "Watches": [
        ("Chronograph Leather Watch", "watch"), ("Minimalist Mesh Watch", "watch"), ("AMOLED Smart Watch", "watch"),
        ("Classic Analog Watch", "watch"), ("Steel Strap Watch", "watch"), ("Digital Sports Watch", "watch"),
    ],
    "Bags & Luggage": [
        ("Waterproof Laptop Backpack", "bag"), ("Hardside Cabin Trolley", "bag"), ("Trekking Rucksack 45L", "bag"),
        ("Casual Daypack 25L", "bag"), ("Duffel Gym Bag", "bag"), ("Office Messenger Bag", "bag"),
    ],
    "Jewellery": [
        ("Gold Plated Jhumka", "jewellery"), ("Minimalist Pendant Necklace", "jewellery"), ("Sterling Silver Bracelet", "jewellery"),
        ("Pearl Drop Studs", "jewellery"), ("Kundan Festive Set", "jewellery"), ("Rose Gold Ring", "jewellery"),
    ],
    "Automotive Accessories": [
        ("Full Face Riding Helmet", "auto"), ("Fast Car Charger Dual USB", "gadget"), ("Dashboard Phone Mount", "auto"),
        ("Microfiber Car Wash Kit", "auto"), ("Digital Tyre Inflator", "auto"), ("LED Headlight Bulb", "auto"),
    ],
    "Pet Supplies": [
        ("Adult Dog Dry Food 3kg", "pet"), ("Ocean Fish Cat Food 1.2kg", "pet"), ("Chew Rope Dog Toy", "pet"),
        ("Pet Grooming Brush", "pet"), ("Stainless Steel Pet Bowl", "pet"), ("Puppy Training Treats", "pet"),
    ],
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _shape_svg(shape: str, accent: str) -> str:
    if shape in ("bottle", "tube"):
        return f'<rect x="172" y="74" width="56" height="96" rx="14" fill="{accent}"/><rect x="186" y="56" width="28" height="20" rx="4" fill="#3B1261"/>'
    if shape == "jar":
        return f'<rect x="158" y="96" width="84" height="68" rx="14" fill="{accent}"/><rect x="164" y="80" width="72" height="18" rx="6" fill="#3B1261"/>'
    if shape == "lipstick":
        return f'<rect x="184" y="106" width="32" height="64" rx="6" fill="#3B1261"/><polygon points="188,106 212,106 206,72 194,72" fill="#DB2777"/>'
    if shape == "phone":
        return f'<rect x="168" y="64" width="64" height="112" rx="12" fill="{accent}"/><rect x="174" y="74" width="52" height="86" rx="6" fill="#EDE9FE"/>'
    if shape == "laptop":
        return f'<rect x="140" y="78" width="120" height="74" rx="8" fill="{accent}"/><rect x="148" y="85" width="104" height="58" rx="4" fill="#EDE9FE"/><rect x="128" y="154" width="144" height="10" rx="4" fill="#3B1261"/>'
    if shape == "shoe":
        return f'<path d="M135 148 Q165 110 205 128 L255 138 Q265 154 250 158 L138 158 Z" fill="{accent}"/>'
    if shape == "watch":
        return f'<rect x="186" y="62" width="28" height="116" rx="6" fill="#3B1261"/><circle cx="200" cy="120" r="34" fill="{accent}"/><circle cx="200" cy="120" r="24" fill="#EDE9FE"/>'
    return f'<rect x="156" y="78" width="88" height="88" rx="20" fill="{accent}"/>'


def _make_svg(title: str, brand: str, shape: str, accent: str, label: str = "") -> str:
    safe_title = title.replace("&", "&amp;")[:30]
    safe_brand = brand.replace("&", "&amp;")
    shape_markup = _shape_svg(shape, accent)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 320" width="400" height="320">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#F5F3FF"/>
      <stop offset="100%" stop-color="#EDE9FE"/>
    </linearGradient>
  </defs>
  <rect width="400" height="320" rx="18" fill="url(#g)"/>
  <circle cx="200" cy="120" r="64" fill="{accent}" opacity="0.10"/>
  {shape_markup}
  <text x="200" y="218" font-family="Inter, Arial, sans-serif" font-size="16" font-weight="700" fill="{accent}" text-anchor="middle">{safe_title}</text>
  <text x="200" y="244" font-family="Inter, Arial, sans-serif" font-size="13" fill="#4B5563" text-anchor="middle">{safe_brand} {label}</text>
</svg>"""


def seed_1000_products() -> dict:
    """Idempotently seed 1020+ unique products across 20 categories with product-specific images."""
    random.seed(1000)
    img_dir = Path("app/static/images/products")
    img_dir.mkdir(parents=True, exist_ok=True)
    palette = ["#4B1E78", "#5B21B6", "#6D28D9", "#3B1261", "#7C3AED"]

    existing_skus = {s[0] for s in db.session.query(Product.sku).all()}
    inserted = 0

    for c_idx, (cat_name, cat_slug, icon, subcats, brand_names, (p_min, p_max)) in enumerate(CATEGORIES_20, start=1):
        cat = Category.query.filter((Category.slug == cat_slug) | (Category.name == cat_name)).first()
        if not cat:
            cat = Category(name=cat_name, slug=cat_slug, icon=icon, description=f"Explore {cat_name} on RIVO")
            db.session.add(cat)
            db.session.flush()

        subcat_objs = []
        for s_name in subcats:
            s_slug = _slugify(f"{cat_slug}-{s_name}")
            sub = Subcategory.query.filter_by(slug=s_slug).first()
            if not sub:
                sub = Subcategory(name=s_name, slug=s_slug, category_id=cat.id)
                db.session.add(sub)
                db.session.flush()
            subcat_objs.append(sub)

        brand_objs = []
        for b_name in brand_names:
            b_slug = _slugify(b_name)
            brand = Brand.query.filter((Brand.slug == b_slug) | (Brand.name == b_name)).first()
            if not brand:
                brand = Brand(name=b_name, slug=b_slug, description=f"Official {b_name} Store")
                db.session.add(brand)
                db.session.flush()
            brand_objs.append(brand)

        items = ITEMS_BY_CATEGORY[cat_name]
        # 52 products per category -> 20 * 52 = 1040 products
        for i in range(52):
            sku = f"RIVO-1K-C{c_idx:02d}-{i+1:03d}"
            if sku in existing_skus:
                continue

            item_name, shape = items[i % len(items)]
            brand = brand_objs[i % len(brand_objs)]
            subcat = subcat_objs[i % len(subcat_objs)]
            variant_tag = ["Classic", "Pro", "Plus", "2026", "Essential", "Ultra", "Max", "Lite", "Prime"][i // len(items) % 9]
            name = f"{brand.name} {item_name} — {variant_tag}"
            slug = _slugify(f"{name}-{sku}")

            orig_price = max(99, round(random.randint(p_min, p_max) / 10) * 10 - 1)
            disc_pct = random.choice([10, 15, 20, 25, 30, 35, 40])
            disc_price = max(49, round((orig_price * (100 - disc_pct) / 100) / 10) * 10 - 1)
            stock = 0 if i % 25 == 24 else random.randint(4, 90)
            rating = round(random.uniform(3.5, 4.9), 1)
            reviews = random.randint(8, 820)
            popularity = random.randint(35, 100)

            prod = Product(
                name=name,
                slug=slug,
                description=f"Authentic {brand.name} {item_name} in {cat_name}. Quality-checked for Indian shoppers with fast doorstep delivery.",
                specifications=f"Brand: {brand.name}\nCategory: {cat_name}\nSubcategory: {subcat.name}\nCountry of Origin: India",
                price=orig_price,
                discounted_price=disc_price,
                sku=sku,
                stock_quantity=stock,
                rating=rating,
                review_count=reviews,
                popularity=popularity,
                category_id=cat.id,
                subcategory_id=subcat.id,
                brand_id=brand.id,
            )
            db.session.add(prod)
            db.session.flush()

            accent = palette[(c_idx + i) % len(palette)]
            fname = f"{sku.lower()}.svg"
            (img_dir / fname).write_text(_make_svg(item_name, brand.name, shape, accent), encoding="utf-8")
            db.session.add(ProductImage(product_id=prod.id, image_url=f"images/products/{fname}", is_primary=True, sort_order=0))
            db.session.add(ProductVariant(product_id=prod.id, color="Default", size="Standard", stock_quantity=stock))

            existing_skus.add(sku)
            inserted += 1

        db.session.commit()

    return {
        "inserted": inserted,
        "total_products": Product.query.count(),
        "total_categories": Category.query.count(),
        "total_brands": Brand.query.count(),
    }
