import random
import re
from pathlib import Path
from app.extensions import db
from app.models import Category, Subcategory, Brand, Product, ProductImage, ProductVariant, ProductReview

CATEGORIES_SPEC = [
    ("Mobiles", "mobiles", "smartphone", ["Smartphones", "5G Phones", "Feature Phones"], ["Samsung", "Apple", "OnePlus", "Redmi"], (8999, 79999)),
    ("Electronics", "electronics", "headphones", ["Audio & Headphones", "Smartwatches", "Speakers"], ["Samsung", "Boat", "Philips", "Apple"], (999, 24999)),
    ("Laptops and Computers", "laptops-and-computers", "laptop", ["Laptops", "Monitors", "Accessories"], ["HP", "Dell", "Lenovo", "Apple"], (24999, 119999)),
    ("Men's Fashion", "mens-fashion", "shirt", ["T-Shirts", "Jeans", "Formal Shirts"], ["Levi's", "Puma", "Adidas", "Nike"], (599, 4999)),
    ("Women's Fashion", "womens-fashion", "sparkles", ["Kurtis & Ethnic", "Tops & Tees", "Dresses"], ["Levi's", "UrbanThread", "Puma"], (699, 5499)),
    ("Kids Fashion", "kids-fashion", "smile", ["Boys Wear", "Girls Wear", "Infant Sets"], ["Puma", "Adidas", "UrbanThread"], (399, 2499)),
    ("Footwear", "footwear", "footprints", ["Running Shoes", "Sneakers", "Sandals"], ["Nike", "Adidas", "Puma", "StridePro"], (999, 9999)),
    ("Home and Furniture", "home-and-furniture", "home", ["Sofas & Chairs", "Bedsheets", "Decor"], ["Hearth & Brew", "Philips", "UrbanThread"], (799, 29999)),
    ("Kitchen Appliances", "kitchen-appliances", "utensils", ["Mixer Grinders", "Air Fryers", "Cookware"], ["Prestige", "Philips", "Hearth & Brew"], (1299, 14999)),
    ("Beauty and Personal Care", "beauty-and-personal-care", "heart", ["Sunscreen & Skincare", "Makeup", "Hair Care"], ["Lakme", "Mamaearth", "PureBotanica"], (249, 1999)),
    ("Grocery and Food", "grocery-and-food", "shopping-basket", ["Staples & Grains", "Beverages", "Snacks"], ["Aashirvaad", "Tata", "FreshHarvest"], (149, 1499)),
    ("Books and Stationery", "books-and-stationery", "book-open", ["Fiction & Self-Help", "Notebooks", "Office Supplies"], ["Classmate", "Penguin India"], (199, 1499)),
    ("Toys and Baby Products", "toys-and-baby-products", "baby", ["Board Games", "Action Toys", "Baby Care"], ["Funskool", "Mamaearth"], (299, 3999)),
    ("Sports and Fitness", "sports-and-fitness", "dumbbell", ["Yoga & Gym", "Cricket Gear", "Badminton"], ["Nike", "Adidas", "Puma", "Zenith Athletics"], (499, 7999)),
    ("Watches and Accessories", "watches-and-accessories", "watch", ["Analog Watches", "Smart Wearables", "Sunglasses"], ["Titan", "Boat", "Apple"], (999, 19999)),
    ("Bags and Luggage", "bags-and-luggage", "briefcase", ["Backpacks", "Trolley Bags", "Laptop Bags"], ["Skybags", "Wildcraft", "Nike"], (899, 8999)),
    ("Jewellery", "jewellery", "gem", ["Earrings", "Necklaces", "Bracelets"], ["Tanishq", "Titan"], (999, 49999)),
    ("Automotive Accessories", "automotive-accessories", "car", ["Car Care", "Helmets", "Mobile Mounts"], ["Philips", "Boat"], (399, 5999)),
    ("Pet Supplies", "pet-supplies", "paw-print", ["Dog Food", "Cat Food", "Pet Toys"], ["Pedigree", "PureBotanica"], (299, 2999)),
]

PRODUCT_TEMPLATES = {
    "Mobiles": ["5G Smartphone 128GB", "Pro Max 256GB", "AMOLED 5G Phone", "Lite 5G Edition", "Ultra Camera Phone", "Dual SIM 4G Phone"],
    "Electronics": ["Wireless ANC Headphones", "Bluetooth Soundbar", "True Wireless Earbuds", "AMOLED Smartwatch", "Portable Party Speaker", "Noise Cancelling Neckband"],
    "Laptops and Computers": ["15.6-inch FHD Laptop", "Thin & Light Ultrabook", "Gaming Laptop RTX", "24-inch IPS Monitor", "Wireless Keyboard Mouse", "Business Notebook i5"],
    "Men's Fashion": ["Slim Fit Denim Jeans", "Cotton Polo T-Shirt", "Formal Oxford Shirt", "Graphic Crewneck Tee", "Chino Trousers", "Zipper Sweatshirt"],
    "Women's Fashion": ["Printed Cotton Kurti", "High-Rise Skinny Jeans", "Floral Midi Dress", "Relaxed Linen Top", "Ethnic Anarkali Set", "Casual Tunic"],
    "Kids Fashion": ["Cotton Graphic T-Shirt", "Denim Dungaree Set", "Festive Kurta Pyjama", "Fleece Hoodie", "Printed Frock", "Track Pant Set"],
    "Footwear": ["Air Cushion Running Shoes", "Classic Court Sneakers", "Lightweight Training Shoes", "Comfort Walking Sandals", "Canvas Casual Shoes", "Trail Grip Shoes"],
    "Home and Furniture": ["Ergonomic Study Chair", "Cotton Double Bedsheet", "Solid Wood Coffee Table", "Blackout Window Curtains", "LED Table Lamp", "Memory Foam Pillow"],
    "Kitchen Appliances": ["750W Mixer Grinder", "Digital Air Fryer 4L", "Non-Stick Cookware Set", "Electric Kettle 1.5L", "Induction Cooktop", "Hand Blender"],
    "Beauty and Personal Care": ["SPF 50 Matte Sunscreen", "Vitamin C Face Serum", "Matte Liquid Lipstick", "Onion Hair Fall Shampoo", "Hydrating Face Wash", "Aloe Vera Gel"],
    "Grocery and Food": ["Whole Wheat Atta 5kg", "Classic Masala Oats", "Arabica Filter Coffee", "Organic Basmati Rice", "Green Tea Bags 100s", "Roasted Almonds 500g"],
    "Books and Stationery": ["Spiral Notebook Pack of 6", "Atomic Habits Paperback", "Gel Pen Set 12s", "Desk Organizer Caddy", "Financial Freedom Guide", "Sketchbook A4"],
    "Toys and Baby Products": ["Classic Board Game", "Building Blocks 120pcs", "Gentle Baby Lotion", "Remote Control Car", "Soft Plush Teddy", "Baby Wet Wipes Pack"],
    "Sports and Fitness": ["Non-Slip Yoga Mat 6mm", "Adjustable Dumbbell Set", "Willow Cricket Bat", "Graphite Badminton Racket", "Resistance Bands Set", "Gym Duffle Bag"],
    "Watches and Accessories": ["Chronograph Leather Watch", "Minimalist Mesh Watch", "Polarized Aviator Sunglasses", "Fitness Band Pro", "Classic Analog Watch", "Steel Strap Watch"],
    "Bags and Luggage": ["Waterproof Laptop Backpack", "Hardside Cabin Trolley", "Travel Trekking Rucksack", "Casual Daypack 25L", "Duffel Gym Bag", "Office Messenger Bag"],
    "Jewellery": ["Gold Plated Jhumka Earrings", "Minimalist Pendant Necklace", "Sterling Silver Bracelet", "Pearl Drop Studs", "Kundan Festive Set", "Rose Gold Ring"],
    "Automotive Accessories": ["Fast Car Charger Dual USB", "Full Face Riding Helmet", "Dashboard Phone Mount", "Microfiber Car Wash Kit", "Digital Tyre Inflator", "LED Headlight Bulb"],
    "Pet Supplies": ["Adult Dog Dry Food 3kg", "Ocean Fish Cat Food", "Chew Rope Dog Toy", "Pet Grooming Brush", "Stainless Steel Pet Bowl", "Puppy Training Treats"],
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _make_product_svg(title: str, brand: str, bg: str, accent: str, variant_label: str = "") -> str:
    safe_title = title.replace("&", "&amp;")[:28]
    safe_brand = brand.replace("&", "&amp;")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 320" width="400" height="320">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="#EDE9FE"/>
    </linearGradient>
  </defs>
  <rect width="400" height="320" rx="18" fill="url(#bg)"/>
  <circle cx="200" cy="128" r="58" fill="{accent}" opacity="0.14"/>
  <rect x="158" y="86" width="84" height="84" rx="20" fill="{accent}"/>
  <text x="200" y="142" font-family="Inter, Arial, sans-serif" font-size="38" font-weight="800" fill="#FFFFFF" text-anchor="middle">{safe_brand[:2].upper()}</text>
  <text x="200" y="224" font-family="Inter, Arial, sans-serif" font-size="16" font-weight="700" fill="{accent}" text-anchor="middle">{safe_title}</text>
  <text x="200" y="248" font-family="Inter, Arial, sans-serif" font-size="13" fill="#4B5563" text-anchor="middle">{safe_brand} {variant_label}</text>
</svg>"""


def seed_large_catalogue() -> dict:
    """Idempotently seed 19 categories, subcategories, Indian brands, and 342+ products."""
    random.seed(42)
    img_dir = Path("app/static/images/products")
    img_dir.mkdir(parents=True, exist_ok=True)

    palette = ["#4B1E78", "#5B21B6", "#6D28D9", "#3B1261", "#7C3AED"]
    existing_skus = {s[0] for s in db.session.query(Product.sku).all()}
    inserted = 0

    for cat_idx, (cat_name, cat_slug, icon, subcats, brand_names, (p_min, p_max)) in enumerate(CATEGORIES_SPEC, start=1):
        cat = Category.query.filter_by(slug=cat_slug).first()
        if not cat:
            cat = Category(name=cat_name, slug=cat_slug, icon=icon, description=f"Explore {cat_name} on RIVO")
            db.session.add(cat)
            db.session.flush()

        subcat_objs = []
        for sub_name in subcats:
            sub_slug = _slugify(f"{cat_slug}-{sub_name}")
            sub = Subcategory.query.filter_by(slug=sub_slug).first()
            if not sub:
                sub = Subcategory(name=sub_name, slug=sub_slug, category_id=cat.id)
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

        templates = PRODUCT_TEMPLATES[cat_name]
        # 18 products per category -> 19 * 18 = 342 products
        for i in range(18):
            sku = f"RIVO-C{cat_idx:02d}-{i+1:03d}"
            if sku in existing_skus:
                continue

            brand = brand_objs[i % len(brand_objs)]
            subcat = subcat_objs[i % len(subcat_objs)]
            base_name = templates[i % len(templates)]
            edition = ["Pro", "Plus", "Classic", "2026 Edition", "Essential", "Ultra"][i // len(templates)]
            name = f"{brand.name} {base_name} ({edition})"
            slug = _slugify(f"{name}-{sku}")

            orig_price = round(random.randint(p_min, p_max) / 10) * 10 - 1
            disc_pct = random.choice([10, 15, 20, 25, 30, 35, 40])
            disc_price = round((orig_price * (100 - disc_pct) / 100) / 10) * 10 - 1
            stock = 0 if i == 17 else random.randint(5, 85)
            rating = round(random.uniform(3.6, 4.9), 1)
            reviews = random.randint(12, 640)
            popularity = random.randint(40, 100)

            prod = Product(
                name=name,
                slug=slug,
                description=f"Authentic {brand.name} {base_name} from our {cat_name} collection. Designed for everyday Indian shoppers with verified quality and doorstep delivery.",
                specifications=f"Brand: {brand.name}\nCategory: {cat_name}\nSubcategory: {subcat.name}\nWarranty: 1 Year Brand Warranty",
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

            accent = palette[(cat_idx + i) % len(palette)]
            for img_idx, label in enumerate(["", "• Gallery View"]):
                fname = f"{sku.lower()}-{img_idx+1}.svg"
                (img_dir / fname).write_text(
                    _make_product_svg(base_name, brand.name, "#F5F3FF", accent, label),
                    encoding="utf-8",
                )
                db.session.add(
                    ProductImage(
                        product_id=prod.id,
                        image_url=f"images/products/{fname}",
                        is_primary=(img_idx == 0),
                        sort_order=img_idx,
                    )
                )

            db.session.add(ProductVariant(product_id=prod.id, color="Deep Purple", size="Standard", stock_quantity=max(0, stock // 2)))
            db.session.add(ProductVariant(product_id=prod.id, color="Midnight Black", size="Standard", stock_quantity=max(0, stock - stock // 2)))
            db.session.add(
                ProductReview(
                    product_id=prod.id,
                    reviewer_name="Verified Buyer",
                    rating=5 if rating >= 4.3 else 4,
                    title="Value for money",
                    comment=f"Great {base_name.lower()} from {brand.name}. Fast delivery and genuine packaging.",
                )
            )
            existing_skus.add(sku)
            inserted += 1

    db.session.commit()
    return {
        "inserted": inserted,
        "total_products": Product.query.count(),
        "total_categories": Category.query.count(),
        "total_brands": Brand.query.count(),
    }
