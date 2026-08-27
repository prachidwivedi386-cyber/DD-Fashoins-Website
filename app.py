from __future__ import annotations

import random
import hmac
import os
from datetime import datetime, timedelta

from flask import Flask, jsonify, redirect, render_template, request, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)
app.secret_key = os.environ.get("DD_FASHIONS_SECRET_KEY", "dd_fashions_secret_key_2026")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DD_FASHIONS_DATABASE_URI", "sqlite:///dd_fashions.db")
app.config["SQLALCHEMY_BINDS"] = {
    "auth": os.environ.get("DD_FASHIONS_AUTH_DATABASE_URI", "sqlite:///dd_fashions_auth.db")
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["OWNER_USERNAME"] = os.environ.get("DD_FASHIONS_OWNER_USERNAME", "Rakesh")
app.config["OWNER_PASSWORD"] = os.environ.get("DD_FASHIONS_OWNER_PASSWORD", "Durga@1234")
app.config["OTP_VALIDITY_SECONDS"] = 120

db = SQLAlchemy(app)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=10)
    image_url = db.Column(db.String(500), nullable=False)


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=False, unique=True)
    phone = db.Column(db.String(50), nullable=False)
    address = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(100), nullable=False)
    postcode = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    delivery_date = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    customer = db.relationship("Customer", backref=db.backref("orders", lazy=True))


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    order = db.relationship("Order", backref=db.backref("items", lazy=True))
    product = db.relationship("Product")


class AuthUser(db.Model):
    __bind_key__ = "auth"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=True, unique=True)
    phone = db.Column(db.String(50), nullable=True, unique=True)
    otp_code = db.Column(db.String(10), nullable=True)
    otp_created_at = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


with app.app_context():
    db.create_all()
    db.create_all(bind_key="auth")

    inspector = db.inspect(db.engine)
    order_columns = [col["name"] for col in inspector.get_columns("order")]
    if "delivery_date" not in order_columns:
        db.session.execute(text("ALTER TABLE `order` ADD COLUMN delivery_date VARCHAR(20) NOT NULL DEFAULT '2026-01-01'"))
        db.session.commit()

    if Product.query.count() == 0:
        products = [
            {"name": "Velvet Evening Dress", "category": "Women", "description": "Statement elegance with soft texture and tailored structure.", "price": 2499, "stock": 12, "image_url": "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=900&q=80"},
            {"name": "Classic Denim Jacket", "category": "Women", "description": "Versatile layer with modern edge and comfort wear styling.", "price": 3199, "stock": 8, "image_url": "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=900&q=80"},
            {"name": "Premium Knit Set", "category": "Women", "description": "Soft knit texture for all-day comfort and easy styling.", "price": 2799, "stock": 9, "image_url": "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=900&q=80"},
            {"name": "Minimalist Linen Shirt", "category": "Men", "description": "Breathable and polished for relaxed professional looks.", "price": 2199, "stock": 15, "image_url": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=900&q=80"},
            {"name": "Structured Cotton Blazer", "category": "Men", "description": "Sharp silhouette with premium comfort and smart styling.", "price": 3599, "stock": 10, "image_url": "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=900&q=80"},
            {"name": "Everyday Polo Tee", "category": "Men", "description": "Easy daily wear with clean fit and relaxed comfort.", "price": 1499, "stock": 25, "image_url": "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=900&q=80"},
            {"name": "Playtime Cotton Set", "category": "Kids", "description": "Soft and cheerful outfit for playful everyday adventures.", "price": 1299, "stock": 30, "image_url": "https://images.unsplash.com/photo-1519345182560-3f2917c472ef?auto=format&fit=crop&w=900&q=80"},
            {"name": "Mini Hero Hoodie", "category": "Kids", "description": "Cozy warmth and easy movement for active young ones.", "price": 1599, "stock": 22, "image_url": "https://images.unsplash.com/photo-1517849845537-4d257902454a?auto=format&fit=crop&w=900&q=80"},
            {"name": "Urban Leather Tote", "category": "Accessories", "description": "A practical and refined everyday carry for daily essentials.", "price": 1899, "stock": 20, "image_url": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=80"},
            {"name": "Gold Accent Watch", "category": "Accessories", "description": "A subtle luxury statement builder for elevated looks.", "price": 4299, "stock": 18, "image_url": "https://images.unsplash.com/photo-1523170335258-f5ed11844a49?auto=format&fit=crop&w=900&q=80"},
        ]
        for item in products:
            db.session.add(Product(**item))
        db.session.commit()

    additional_products = [
        {"name": "Satin Wrap Blouse", "category": "Women", "description": "A fluid satin blouse with an elegant wrap front for day-to-night dressing.", "price": 1899, "stock": 14, "image_url": "https://images.unsplash.com/photo-1564257577054-2e7b2e7a7f3b?auto=format&fit=crop&w=900&q=80"},
        {"name": "High-Rise Wide Leg Trousers", "category": "Women", "description": "Clean tailoring and a flattering wide-leg fit for polished everyday outfits.", "price": 2399, "stock": 18, "image_url": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=900&q=80"},
        {"name": "Printed Resort Midi Dress", "category": "Women", "description": "A breezy printed midi made for sunny days and relaxed celebrations.", "price": 2899, "stock": 11, "image_url": "https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?auto=format&fit=crop&w=900&q=80"},
        {"name": "Relaxed Fit Oxford Shirt", "category": "Men", "description": "A dependable cotton Oxford with a relaxed fit for smart casual layering.", "price": 1799, "stock": 20, "image_url": "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?auto=format&fit=crop&w=900&q=80"},
        {"name": "Tapered Cargo Joggers", "category": "Men", "description": "Utility-inspired joggers with a tapered profile and everyday stretch comfort.", "price": 1999, "stock": 16, "image_url": "https://images.unsplash.com/photo-1552902865-b72c031ac5ea?auto=format&fit=crop&w=900&q=80"},
        {"name": "Classic Bomber Jacket", "category": "Men", "description": "A lightweight bomber with a clean finish for effortless streetwear looks.", "price": 3299, "stock": 9, "image_url": "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=900&q=80"},
        {"name": "Rainbow Graphic Tee", "category": "Kids", "description": "A soft cotton tee with a cheerful graphic for everyday adventures.", "price": 799, "stock": 28, "image_url": "https://images.unsplash.com/photo-1622290291468-a28f7a7dc6a8?auto=format&fit=crop&w=900&q=80"},
        {"name": "Denim Dungaree Set", "category": "Kids", "description": "A playful denim dungaree set designed for comfort and easy movement.", "price": 1499, "stock": 17, "image_url": "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=900&q=80"},
        {"name": "Cozy Fleece Track Set", "category": "Kids", "description": "Warm fleece layers for cool mornings, travel days, and playtime.", "price": 1799, "stock": 21, "image_url": "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=80"},
    ]
    existing_names = {product.name for product in Product.query.all()}
    for item in additional_products:
        if item["name"] not in existing_names:
            db.session.add(Product(**item))
    db.session.commit()

    image_updates = {
        "Velvet Evening Dress": "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=900&q=85",
        "Classic Denim Jacket": "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=900&q=85",
        "Premium Knit Set": "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=900&q=85",
        "Minimalist Linen Shirt": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=900&q=85",
        "Structured Cotton Blazer": "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=900&q=85",
        "Everyday Polo Tee": "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=900&q=85",
        "Playtime Cotton Set": "https://images.unsplash.com/photo-1519345182560-3f2917c472ef?auto=format&fit=crop&w=900&q=85",
        "Mini Hero Hoodie": "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=85",
        "Urban Leather Tote": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=85",
        "Gold Accent Watch": "https://images.unsplash.com/photo-1523170335258-f5ed11844a49?auto=format&fit=crop&w=900&q=85",
        "Satin Wrap Blouse": "https://images.unsplash.com/photo-1564257577054-2e7b2e7a7f3b?auto=format&fit=crop&w=900&q=85",
        "High-Rise Wide Leg Trousers": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=900&q=85",
        "Printed Resort Midi Dress": "https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?auto=format&fit=crop&w=900&q=85",
        "Relaxed Fit Oxford Shirt": "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?auto=format&fit=crop&w=900&q=85",
        "Tapered Cargo Joggers": "https://images.unsplash.com/photo-1552902865-b72c031ac5ea?auto=format&fit=crop&w=900&q=85",
        "Classic Bomber Jacket": "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=900&q=85",
        "Rainbow Graphic Tee": "https://images.unsplash.com/photo-1622290291468-a28f7a7dc6a8?auto=format&fit=crop&w=900&q=85",
        "Denim Dungaree Set": "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=900&q=85",
        "Cozy Fleece Track Set": "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=85",
    }
    for product in Product.query.all():
        if product.name in image_updates:
            product.image_url = image_updates[product.name]
    db.session.commit()

    # Build a larger catalog without duplicating products when the app restarts.
    catalog_sections = {
        "Women": {
            "collections": ["Luna", "Mira", "Sienna", "Aria", "Nova", "Ivy", "Dahlia", "Cleo", "Elara", "Vera", "Maris", "Opal", "Freya", "Naya", "Solene", "Talia", "Ember", "Livia", "Romy", "Ayla"],
            "styles": ["Blouse", "Midi Dress", "Tailored Trousers", "Co-ord Set", "Knit Cardigan"],
            "images": [
                "https://images.unsplash.com/photo-1485968579580-b6d095142e6e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1490481651871-ab68de25d43d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506629905607-d9c297d7d8e6?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A considered women's wardrobe piece designed for confident everyday styling.",
            "price": 1799,
        },
        "Men": {
            "collections": ["Atlas", "Rowan", "Cedar", "Harbor", "Monarch", "Vale", "Summit", "Oxford", "Ridge", "Sterling", "Mason", "Everest", "Franklin", "Hudson", "Kingsley", "Lennox", "Marlow", "Orion", "Porter", "Wilder"],
            "styles": ["Overshirt", "Relaxed Shirt", "Tapered Chinos", "Textured Polo", "Lightweight Jacket"],
            "images": [
                "https://images.unsplash.com/photo-1488161628813-04466f872be2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1617127365659-c47fa864d8bc?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1516826957135-700dedea698c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1490578474895-699cd4e2cf59?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A versatile men's essential with clean lines, considered details, and everyday comfort.",
            "price": 1699,
        },
        "Kids": {
            "collections": ["Sunny", "Cloud", "Little", "Play", "Wonder", "Sprout", "Buddy", "Glow", "Merry", "Tiny", "Bumble", "Coco", "Doodle", "Jolly", "Kite", "Lumi", "Pebble", "Pip", "Skye", "Twinkle"],
            "styles": ["Graphic Tee", "Cotton Shorts", "Hoodie", "Party Dress", "Everyday Set"],
            "images": [
                "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519345182560-3f2917c472ef?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1622290291468-a28f7a7dc6a8?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A playful kidswear favorite made with soft fabrics and room to move.",
            "price": 899,
        },
        "Footwear": {
            "collections": ["Avenue", "Metro", "Drift", "Tempo", "Luxe", "Vista", "Trail", "Muse", "Court", "Stride"],
            "styles": ["Sneakers", "Everyday Slides"],
            "images": [
                "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1600185365483-26d7a4cc7519?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1560769629-975ec94e6a86?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551107696-a4b0c5a0d9a2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1552346154-21d32810aba3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1512374382149-233c42b6a83b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1460353581641-37baddab0fa2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1495555961986-6d4c1ecb7be3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1491553895911-0055eca6402d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1465453869711-7e174808ace9?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1553732800-7f3d4b5c4f7c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1539185441755-769473a23570?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1543508282-6319a3e2621f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1554132227-7d4f4f4f8a8d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1518002171953-a080ee817e1f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556048219-bb6978360b84?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1584735175315-9d5df23860e6?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1581101767113-1677fc2beaa8?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1607522370275-f14206abe5d3?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A comfortable footwear essential with modern shape and all-day wearability.",
            "price": 1499,
        },
        "Accessories": {
            "collections": ["Sculpt", "Cove", "Halo", "Arc", "Form", "Muse", "Edit", "Line", "Mode", "Frame"],
            "styles": ["Shoulder Bag", "Statement Sunglasses"],
            "images": [
                "https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1576053139778-7f17f0e5c6aa?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1523779917675-b6ed3a42a561?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1611652022419-a9419f74343d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1492707892479-7bc8d5a4ee93?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1520962917960-7d7d7e4ddc7a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1535632066927-ab7c9ab60908?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556306535-38febf6782e7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1575032617751-6ddec2089882?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1627123424574-724758594e93?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1585488433659-7d20c8e0f3aa?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1566150905458-1bf1fc113f0d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1491637639811-60e2756cc1c7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1583292650898-7d22cd27ca6f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1577803645773-f96470509666?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1590735213920-68192a487bc2?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A considered finishing touch designed to elevate everyday outfits.",
            "price": 1299,
        },
    }
    existing_names = {product.name for product in Product.query.all()}
    for category, section in catalog_sections.items():
        for collection_index, collection in enumerate(section["collections"]):
            for style_index, style in enumerate(section["styles"]):
                product_name = f"{collection} {style}"
                if product_name in existing_names:
                    continue
                db.session.add(Product(
                    name=product_name,
                    category=category,
                    description=section["description"],
                    price=section["price"] + (collection_index * 150) + (style_index * 100),
                    stock=12 + ((collection_index + style_index) % 18),
                    image_url=section["images"][collection_index * len(section["styles"]) + style_index],
                ))
    db.session.commit()

    accessories = Product.query.filter_by(category="Accessories").order_by(Product.id).all()
    accessory_images = catalog_sections["Accessories"]["images"]
    for index, product in enumerate(accessories):
        product.image_url = accessory_images[index % len(accessory_images)]

    footwear = Product.query.filter_by(category="Footwear").order_by(Product.id).all()
    footwear_images = catalog_sections["Footwear"]["images"]
    for index, product in enumerate(footwear):
        product.image_url = footwear_images[index % len(footwear_images)]
    db.session.commit()


@app.before_request
def protect_pages():
    if request.path.startswith("/static"):
        return None
    public_paths = ["/login", "/request-otp", "/verify-otp", "/logout", "/owner-login", "/owner-auth", "/owner-logout"]
    if request.path in public_paths:
        return None
    if request.path == "/admin":
        if not session.get("owner_logged_in"):
            return redirect("/owner-login")
        return None
    if not session.get("logged_in"):
        return redirect("/login")


@app.route("/login")
def login_page():
    if session.get("logged_in"):
        return redirect("/")
    return render_template("login.html")


@app.route("/request-otp", methods=["POST"])
def request_otp():
    data = request.get_json(force=True) or {}
    contact = (data.get("contact") or "").strip()
    if not contact:
        return jsonify({"message": "Enter your email or phone number."}), 400

    contact_lower = contact.lower()
    if "@" in contact_lower:
        email = contact_lower
        phone = ""
        name = contact.split("@", 1)[0].title()
    else:
        email = ""
        phone = contact
        name = contact.title()

    user = AuthUser.query.filter((AuthUser.email == email) | (AuthUser.phone == phone)).first()
    if user is None:
        user = AuthUser(name=name, email=email or None, phone=phone or None)
        db.session.add(user)

    otp = str(random.randint(100000, 999999))
    user.otp_code = otp
    user.otp_created_at = datetime.utcnow()
    db.session.commit()

    return jsonify({"message": "OTP sent successfully.", "otp": otp, "demo": True})


@app.route("/verify-otp", methods=["POST"])
def verify_otp():
    data = request.get_json(force=True) or {}
    contact = (data.get("contact") or "").strip()
    otp_code = (data.get("otp") or "").strip()

    if not contact or not otp_code:
        return jsonify({"message": "Please provide both your contact and OTP."}), 400

    user = AuthUser.query.filter((AuthUser.email == contact.lower()) | (AuthUser.phone == contact)).first()
    otp_expired = not user or not user.otp_created_at or datetime.utcnow() - user.otp_created_at > timedelta(seconds=app.config["OTP_VALIDITY_SECONDS"])
    if otp_expired or user.otp_code != otp_code:
        if user and otp_expired:
            user.otp_code = None
            db.session.commit()
        return jsonify({"message": "This OTP has expired. Please request a new one." if otp_expired else "Invalid OTP. Please try again."}), 401

    user.last_login_at = datetime.utcnow()
    user.otp_code = None
    db.session.commit()

    session["logged_in"] = True
    session["user_name"] = user.name
    session["user_email"] = user.email or user.phone
    return jsonify({"message": "Login successful.", "redirect": "/"})


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/owner-login")
def owner_login_page():
    if session.get("owner_logged_in"):
        return redirect("/admin")
    return render_template("owner_login.html")


@app.route("/owner-auth", methods=["POST"])
def owner_auth():
    data = request.get_json(force=True) or {}
    username = str(data.get("username") or "")
    password = str(data.get("password") or "")
    valid_username = hmac.compare_digest(username, app.config["OWNER_USERNAME"])
    valid_password = hmac.compare_digest(password, app.config["OWNER_PASSWORD"])
    if not (valid_username and valid_password):
        return jsonify({"message": "Invalid owner credentials."}), 401

    session["owner_logged_in"] = True
    return jsonify({"redirect": "/admin"})


@app.route("/owner-logout")
def owner_logout():
    session.pop("owner_logged_in", None)
    return redirect("/owner-login")


@app.route("/")
def index():
    if not session.get("logged_in"):
        return redirect("/login")
    return render_template("index.html", user_name=session.get("user_name", "Customer"))


@app.route("/women")
def women_page():
    products = Product.query.filter_by(category="Women").all()
    return render_template("category.html", title="Women", products=products, user_name=session.get("user_name", "Customer"))


@app.route("/men")
def men_page():
    products = Product.query.filter_by(category="Men").all()
    return render_template("category.html", title="Men", products=products, user_name=session.get("user_name", "Customer"))


@app.route("/kids")
def kids_page():
    products = Product.query.filter_by(category="Kids").all()
    return render_template("category.html", title="Kids", products=products, user_name=session.get("user_name", "Customer"))


@app.route("/footwear")
def footwear_page():
    products = Product.query.filter_by(category="Footwear").all()
    return render_template("category.html", title="Footwear", products=products, user_name=session.get("user_name", "Customer"))


@app.route("/admin")
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    order_rows = []
    for order in orders:
        items = []
        for item in order.items:
            product = Product.query.get(item.product_id)
            items.append({
                "name": product.name if product else "Unknown product",
                "quantity": item.quantity,
                "price": item.price,
            })
        order_rows.append({
            "id": order.id,
            "name": order.customer.name,
            "email": order.customer.email,
            "phone": order.customer.phone,
            "address": order.customer.address,
            "city": order.customer.city,
            "postcode": order.customer.postcode,
            "delivery_date": order.delivery_date,
            "items": items,
            "total": order.total_amount,
            "date": order.created_at.strftime("%d %b %Y %H:%M"),
        })
    login_users = AuthUser.query.order_by(AuthUser.last_login_at.desc()).all()
    return render_template("admin.html", orders=order_rows, login_users=login_users)


@app.route("/api/products")
def get_products():
    items = Product.query.order_by(Product.id.asc()).all()
    return jsonify([
        {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "description": product.description,
            "price": product.price,
            "stock": product.stock,
            "image_url": product.image_url,
        }
        for product in items
    ])


@app.route("/api/checkout", methods=["POST"])
def checkout():
    data = request.get_json(force=True) or {}
    customer_data = data.get("customer") or {}
    cart_items = data.get("cart") or []
    delivery_date = data.get("delivery_date")

    if not customer_data or not cart_items:
        return jsonify({"message": "Missing customer or cart data."}), 400

    required_fields = ["name", "email", "phone", "address", "city", "postcode"]
    if not all(customer_data.get(field) for field in required_fields):
        return jsonify({"message": "Please complete all required buyer details."}), 400
    if not delivery_date:
        return jsonify({"message": "Please choose a delivery date."}), 400

    customer = Customer.query.filter_by(email=customer_data["email"]).first()
    if customer is None:
        customer = Customer(
            name=customer_data["name"],
            email=customer_data["email"],
            phone=customer_data["phone"],
            address=customer_data["address"],
            city=customer_data["city"],
            postcode=customer_data["postcode"],
        )
        db.session.add(customer)
        db.session.flush()

    total_amount = 0.0
    order_items = []

    for entry in cart_items:
        product = Product.query.get(entry.get("id"))
        quantity = int(entry.get("quantity", 0))
        if not product or quantity <= 0:
            continue

        total_amount += product.price * quantity
        order_items.append({
            "product": product,
            "quantity": quantity,
            "price": product.price,
        })

    if not order_items:
        return jsonify({"message": "Your cart is empty or contains invalid items."}), 400

    order = Order(
        customer_id=customer.id,
        total_amount=total_amount,
        delivery_date=delivery_date,
        created_at=datetime.utcnow(),
    )
    db.session.add(order)
    db.session.flush()

    for item in order_items:
        db.session.add(OrderItem(
            order_id=order.id,
            product_id=item["product"].id,
            quantity=item["quantity"],
            price=item["price"],
        ))

    db.session.commit()

    return jsonify({
        "message": "Order placed successfully.",
        "order_id": order.id,
        "customer_id": customer.id,
        "total_amount": total_amount,
    }), 201


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")
