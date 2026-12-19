from app.extensions import db
from app.models import Category, Brand, Product, ProductImage, ProductVariant, ProductReview

DEFAULT_CATEGORIES = [
    ("Mobiles and Electronics", "mobiles-and-electronics", "smartphone", "Smartphones, laptops, audio & accessories"),
    ("Fashion", "fashion", "shirt", "Men's, women's & everyday apparel"),
    ("Home and Kitchen", "home-and-kitchen", "home", "Appliances, cookware & home decor"),
    ("Beauty and Personal Care", "beauty-and-personal-care", "sparkles", "Skincare, grooming & wellness"),
    ("Grocery", "grocery", "shopping-basket", "Daily essentials, snacks & beverages"),
    ("Footwear", "footwear", "footprints", "Sneakers, formal & casual shoes"),
    ("Books and Stationery", "books-and-stationery", "book-open", "Books, notebooks & office supplies"),
    ("Toys and Sports", "toys-and-sports", "dumbbell", "Fitness gear, outdoor & games"),
]


def seed_initial_data() -> None:
    """Seed initial categories, brands, and sample products if empty."""
    if Category.query.count() == 0:
        for name, slug, icon, desc in DEFAULT_CATEGORIES:
            db.session.add(Category(name=name, slug=slug, icon=icon, description=desc))
        db.session.commit()

    if Brand.query.count() == 0:
        brands = [
            ("SoundCraft", "soundcraft", "Premium audio gear"),
            ("UrbanThread", "urbanthread", "Modern everyday fashion"),
            ("Hearth & Brew", "hearth-and-brew", "Smart kitchen essentials"),
            ("PureBotanica", "purebotanica", "Clean skincare & beauty"),
            ("PulseTech", "pulsetech", "Wearables & smart electronics"),
            ("StridePro", "stridepro", "Performance footwear"),
            ("Zenith Athletics", "zenith-athletics", "Fitness & sports equipment"),
            ("FreshHarvest", "freshharvest", "Organic pantry & grocery"),
        ]
        for name, slug, desc in brands:
            db.session.add(Brand(name=name, slug=slug, description=desc))
        db.session.commit()

    if Product.query.count() == 0:
        cats = {c.slug: c for c in Category.query.all()}
        brands = {b.slug: b for b in Brand.query.all()}

        sample_products = [
            {
                "name": "SoundCraft ANC Wireless Headphones",
                "slug": "soundcraft-anc-wireless-headphones",
                "description": "Active noise-cancelling over-ear headphones with 40-hour battery life, crisp studio sound, and ultra-soft memory foam earcups.",
                "specifications": "Driver: 40mm Dynamic\nBattery: 40 Hours\nBluetooth: 5.3\nCharging: USB-C Fast Charge",
                "price": 179.99,
                "discounted_price": 129.99,
                "sku": "RIVO-EL-1001",
                "stock_quantity": 28,
                "rating": 4.8,
                "review_count": 2,
                "popularity": 95,
                "category": cats["mobiles-and-electronics"],
                "brand": brands["soundcraft"],
                "variants": [("Matte Black", "Standard", 18), ("Lavender Mist", "Standard", 10)],
            },
            {
                "name": "UrbanThread Oversized Cotton Hoodie",
                "slug": "urbanthread-oversized-cotton-hoodie",
                "description": "Heavyweight 100% organic cotton fleece hoodie with relaxed drop-shoulder fit and reinforced ribbed cuffs.",
                "specifications": "Material: 100% Organic Cotton\nGSM: 380 GSM\nFit: Relaxed Oversized\nCare: Machine Wash Cold",
                "price": 55.00,
                "discounted_price": 39.50,
                "sku": "RIVO-FA-2001",
                "stock_quantity": 45,
                "rating": 4.6,
                "review_count": 1,
                "popularity": 88,
                "category": cats["fashion"],
                "brand": brands["urbanthread"],
                "variants": [("Deep Purple", "M", 15), ("Deep Purple", "L", 15), ("Cloud White", "M", 15)],
            },
            {
                "name": "Hearth & Brew Smart Pour-Over Kettle",
                "slug": "hearth-brew-smart-pour-over-kettle",
                "description": "Precision gooseneck electric kettle with variable temperature control and 60-minute keep-warm mode.",
                "specifications": "Capacity: 0.9L\nPower: 1200W\nMaterial: 304 Stainless Steel\nTemp Range: 40°C - 100°C",
                "price": 85.00,
                "discounted_price": 64.00,
                "sku": "RIVO-HK-3001",
                "stock_quantity": 19,
                "rating": 4.9,
                "review_count": 1,
                "popularity": 91,
                "category": cats["home-and-kitchen"],
                "brand": brands["hearth-and-brew"],
                "variants": [("Matte White", "0.9L", 19)],
            },
            {
                "name": "PureBotanica Vitamin C Glow Serum",
                "slug": "purebotanica-vitamin-c-glow-serum",
                "description": "Dermatologist-tested brightening serum with 15% Vitamin C, Hyaluronic Acid, and Ferulic Acid.",
                "specifications": "Volume: 30ml\nSkin Type: All Skin Types\nKey Actives: 15% Vitamin C, Hyaluronic Acid\nCruelty-Free: Yes",
                "price": 34.99,
                "discounted_price": 24.99,
                "sku": "RIVO-BP-4001",
                "stock_quantity": 62,
                "rating": 4.7,
                "review_count": 1,
                "popularity": 93,
                "category": cats["beauty-and-personal-care"],
                "brand": brands["purebotanica"],
                "variants": [("Standard", "30ml", 62)],
            },
            {
                "name": "StridePro Air Cushion Running Shoes",
                "slug": "stridepro-air-cushion-running-shoes",
                "description": "Lightweight breathable mesh running shoes engineered with responsive foam cushioning for daily miles.",
                "specifications": "Upper: Breathable Knit Mesh\nSole: High-Rebound EVA\nWeight: 245g\nDrop: 8mm",
                "price": 110.00,
                "discounted_price": 79.00,
                "sku": "RIVO-FW-5001",
                "stock_quantity": 30,
                "rating": 4.7,
                "review_count": 1,
                "popularity": 84,
                "category": cats["footwear"],
                "brand": brands["stridepro"],
                "variants": [("Purple/White", "UK 8", 10), ("Purple/White", "UK 9", 10), ("Midnight", "UK 10", 10)],
            },
            {
                "name": "FreshHarvest Organic Arabica Coffee Beans",
                "slug": "freshharvest-organic-arabica-coffee-beans",
                "description": "Single-origin medium roast whole coffee beans with notes of dark chocolate and toasted hazelnut.",
                "specifications": "Weight: 500g\nRoast: Medium\nOrigin: Chikmagalur\nCertification: 100% Organic",
                "price": 18.00,
                "discounted_price": 14.50,
                "sku": "RIVO-GR-6001",
                "stock_quantity": 0,
                "rating": 4.5,
                "review_count": 1,
                "popularity": 76,
                "category": cats["grocery"],
                "brand": brands["freshharvest"],
                "variants": [("Whole Bean", "500g", 0)],
            },
        ]

        for item in sample_products:
            p = Product(
                name=item["name"],
                slug=item["slug"],
                description=item["description"],
                specifications=item["specifications"],
                price=item["price"],
                discounted_price=item["discounted_price"],
                sku=item["sku"],
                stock_quantity=item["stock_quantity"],
                rating=item["rating"],
                review_count=item["review_count"],
                popularity=item["popularity"],
                category=item["category"],
                brand=item["brand"],
            )
            db.session.add(p)
            db.session.flush()

            for color, size, qty in item["variants"]:
                db.session.add(ProductVariant(product_id=p.id, color=color, size=size, stock_quantity=qty))

            db.session.add(
                ProductReview(
                    product_id=p.id,
                    reviewer_name="Verified Buyer",
                    rating=5,
                    title="Great quality and fast delivery",
                    comment="Exceeded expectations for the price. Packaging was neat and works as described.",
                )
            )

        db.session.commit()
