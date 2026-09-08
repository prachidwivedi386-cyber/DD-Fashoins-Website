from __future__ import annotations

import random
import hmac
import os
from datetime import datetime, timedelta, timezone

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
# Render may create these variables with blank values. A blank value should not
# lock the owner out; it falls back to the documented initial credentials.
app.config["OWNER_USERNAME"] = os.environ.get("DD_FASHIONS_OWNER_USERNAME", "").strip() or "Rakesh"
app.config["OWNER_PASSWORD"] = os.environ.get("DD_FASHIONS_OWNER_PASSWORD", "") or "Durga@1234"
app.config["OTP_VALIDITY_SECONDS"] = 120

db = SQLAlchemy(app)

# Helper function to convert UTC to IST (UTC+5:30)
IST = timezone(timedelta(hours=5, minutes=30))

def to_ist(dt):
    """Convert datetime to Indian Standard Time (IST)"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Assume UTC if no timezone info
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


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
    current_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


with app.app_context():
    db.create_all()
    db.create_all(bind_key="auth")

    inspector = db.inspect(db.engine)
    order_columns = [col["name"] for col in inspector.get_columns("order")]
    if "delivery_date" not in order_columns:
        db.session.execute(text("ALTER TABLE `order` ADD COLUMN delivery_date VARCHAR(20) NOT NULL DEFAULT '2026-01-01'"))
        db.session.commit()

    try:
        auth_columns = [col["name"] for col in inspector.get_columns("auth_user")]
        if "current_login_at" not in auth_columns:
            db.session.execute(text("ALTER TABLE auth_user ADD COLUMN current_login_at DATETIME"))
            db.session.commit()
    except:
        pass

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
        {"name": "Women's White Canvas Sneakers", "category": "Footwear", "description": "Classic white canvas sneakers for versatile everyday wear.", "price": 2499, "stock": 25, "image_url": "https://images.unsplash.com/photo-1595777707802-21b287a7dc0f?auto=format&fit=crop&w=900&q=80"},
        {"name": "Women's Leather Ankle Boots", "category": "Footwear", "description": "Elegant leather ankle boots with comfortable everyday sole.", "price": 3899, "stock": 12, "image_url": "https://images.unsplash.com/photo-1543163521-9efcc062db33?auto=format&fit=crop&w=900&q=80"},
        {"name": "Women's Summer Sandals", "category": "Footwear", "description": "Light and breezy summer sandals for warm weather comfort.", "price": 1599, "stock": 20, "image_url": "https://images.unsplash.com/photo-1609899031165-b1e72e27f32a?auto=format&fit=crop&w=900&q=80"},
        {"name": "Men's Classic Oxford Shoes", "category": "Footwear", "description": "Timeless oxford shoes for professional and casual occasions.", "price": 3599, "stock": 15, "image_url": "https://images.unsplash.com/photo-1543163521-9efcc062db33?auto=format&fit=crop&w=900&q=80"},
        {"name": "Men's Athletic Running Shoes", "category": "Footwear", "description": "High-performance running shoes with cushioning and support.", "price": 2899, "stock": 18, "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80"},
        {"name": "Men's Leather Loafers", "category": "Footwear", "description": "Comfortable leather loafers for smart casual styling.", "price": 2699, "stock": 16, "image_url": "https://images.unsplash.com/photo-1533288819495-11fa8d20d1ce?auto=format&fit=crop&w=900&q=80"},
        {"name": "Kids' Colorful Sneakers", "category": "Footwear", "description": "Fun and colorful sneakers designed for active kids.", "price": 1299, "stock": 30, "image_url": "https://images.unsplash.com/photo-1595777707802-21b287a7dc0f?auto=format&fit=crop&w=900&q=80"},
        {"name": "Kids' School Shoes", "category": "Footwear", "description": "Durable school shoes built for comfort and everyday wear.", "price": 1099, "stock": 28, "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80"},
        {"name": "Kids' Summer Flip Flops", "category": "Footwear", "description": "Easy summer flip flops with soft cushioning for kids.", "price": 599, "stock": 35, "image_url": "https://images.unsplash.com/photo-1609899031165-b1e72e27f32a?auto=format&fit=crop&w=900&q=80"},
    ]
    existing_names = {product.name for product in Product.query.all()}
    for item in additional_products:
        if item["name"] not in existing_names:
            db.session.add(Product(**item))
    db.session.commit()

    # Seasonal marketplace drop: 50 additional styles across the three core
    # clothing departments.  The name check makes this safe on every restart.
    new_style_drop = [
        ("Women", "Cora Floral Fit & Flare Dress", 2699), ("Women", "Aster Ribbed Co-ord Set", 2399), ("Women", "Nyla Embroidered Kurta Set", 2999), ("Women", "Sage Oversized Shacket", 2199), ("Women", "Iris Pleated Midi Skirt", 1899), ("Women", "Maya Satin Slip Dress", 2799), ("Women", "Zara Cropped Denim Shirt", 1999), ("Women", "Ava Wide-Leg Jeans", 2499), ("Women", "Lila Printed Cotton Saree", 3299), ("Women", "Veda Tie-Front Top", 1599), ("Women", "Rhea Cable Knit Pullover", 2299), ("Women", "Noor Linen Blend Jumpsuit", 2899), ("Women", "Tara Puff-Sleeve Blouse", 1799), ("Women", "Meera Utility Cargo Pants", 2199), ("Women", "Kiara Sequin Party Dress", 3499), ("Women", "Eden Relaxed Hoodie", 1999), ("Women", "Sia Chikankari Tunic", 2599),
        ("Men", "Arlo Textured Resort Shirt", 1899), ("Men", "Mason Slim Fit Chinos", 2199), ("Men", "Theo Checked Overshirt", 2399), ("Men", "Jude Graphic Cotton Tee", 1099), ("Men", "Finn Relaxed Denim Jeans", 2499), ("Men", "Leo Linen Kurta", 2099), ("Men", "Owen Zip-Up Hoodie", 2299), ("Men", "Kai Performance Track Pants", 1799), ("Men", "Ezra Printed Camp Collar Shirt", 1999), ("Men", "Noah Quilted Puffer Jacket", 3999), ("Men", "Ronan Mandarin Collar Kurta", 2499), ("Men", "Aiden Crewneck Sweatshirt", 1899), ("Men", "Miles Pleated Trousers", 2599), ("Men", "Calvin Varsity Jacket", 3299), ("Men", "Rowan Henley T-Shirt", 1299), ("Men", "Eli Cotton Cargo Shorts", 1599), ("Men", "Dylan Knit Polo", 1999),
        ("Kids", "Poppy Rainbow Tulle Dress", 1499), ("Kids", "Milo Dino Print Co-ord Set", 1299), ("Kids", "Luna Floral Party Frock", 1799), ("Kids", "Theo Adventure Hoodie", 1399), ("Kids", "Ivy Denim Pinafore Set", 1599), ("Kids", "Rory Space Graphic Tee", 799), ("Kids", "Mia Ruffle Sleeve Top", 899), ("Kids", "Ollie Checked Shirt Set", 1499), ("Kids", "Nora Unicorn Sweatshirt", 1199), ("Kids", "Ben Colorblock Jogger Set", 1699), ("Kids", "Zoe Summer Playsuit", 1299), ("Kids", "Max Stripe Polo Tee", 849), ("Kids", "Ella Sequin Celebration Dress", 1899), ("Kids", "Sam Explorer Cargo Pants", 1099), ("Kids", "Ruby Cotton Night Suit", 999), ("Kids", "Jack Denim Shorts Set", 1399),
    ]
    product_photo_pool = [
        "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1519345182560-3f2917c472ef?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1517849845537-4d257902454a?auto=format&fit=crop&w=900&q=85",
    ]
    existing_names = {product.name for product in Product.query.all()}
    for index, (category, name, price) in enumerate(new_style_drop):
        if name not in existing_names:
            db.session.add(Product(name=name, category=category, price=price, stock=10 + (index % 20), image_url=product_photo_pool[index % len(product_photo_pool)], description=f"Fresh {category.lower()}'s style with an easy-to-wear fit and a standout finish."))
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
            "collections": ["Luna", "Mira", "Sienna", "Aria", "Nova", "Ivy", "Dahlia", "Cleo", "Elara", "Vera"],
            "styles": ["Blouse", "Midi Dress", "Tailored Trousers", "Co-ord Set", "Knit Cardigan", "Linen Shirt", "Wrap Dress", "Blazer", "Skirt", "Leggings", "Camisole", "Sweater", "Vest Top", "Palazzo Pants", "Dungarees"],
            "images": [
                "https://images.unsplash.com/photo-1485968579580-b6d095142e6e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1490481651871-ab68de25d43d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506629905607-d9c297d7d8e6?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551163521-9efcc062db33?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1441989981175-41c0f4541856?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506518773649-d34c7fb76e81?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1466215531936-ae94b6ef3510?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1539328295688-86b3c3b4b205?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1554322278-7a82f3cf14de?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1507680434146-d9d3a3eb00d0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1534521173927-c106260418c3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1523293182086-7651a899d37f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1568252543336-12f8a7e6dd7d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1591840468997-6b62b72ede0b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1594752211298-52e34f0a0b38?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1583884570424-b78669b7b979?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1595799091844-c91e28db9daa?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515322188646-50c3f6e86c8b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1548522881-e1c8e1c6e7d1?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1586363104862-3a5e2ab60908?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1564591411423-3a4c4be1b825?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1583391814330-28e1c733f8ca?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1552062407-98eeb64c6a62?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515212335169-2fc51dd2dba3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1598205320877-d73d25b751c5?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1518895949257-7621c3c786d7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1578764665570-a2a0a7907e51?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1593886744253-cd40a2a437d0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1558769299-8baab2a63edd?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1548946526-f69e7b9ca076?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1540036940962-aaf9fa3c7e84?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1545205534-d7a93267ce2b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1555529180-c0a19b4d1f3e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1588359348347-c2f4fa0f0f7a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1537553335914-d53af4f2f73c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1553873622-5864c3f3a5eb?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1541099810516-39a91f2eef5f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1558769132-cb1aea458c5e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1509631179647-0177331693ae?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1567049677904-7fede36cbb20?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1573407036528-ebc87a34185f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1561631130-cc4d0b3538e7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1592078615290-033ee584e267?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1530268729831-4ca59db8c913?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1532453288759-fc2c31c68615?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1595621268128-acc5ff1e189a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1545203588063-6049ce3799ca?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1594905215300-a49ce6d37c53?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1498940336383-fb306d62eeb7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515217864299-d1b2d0b2f9c5?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1536882240095-0379873feb4e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551271335-e94d0264c134?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515623130385-dc2ac81df0e2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1558287537-1bff7b1416c0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1505631346881-b72b27e84530?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1585421514675-7ccccb983e20?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542368291-0b1e4be0cbca?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551624677-99e37da09f4a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506629082632-32341990c6df?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1522268753532-ad1e14387b06?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1495385794356-15371f348c6d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1594876112285-a52bda011fea?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1547211220-ebb58dd0f868?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1559632174-92e8ac80c3cc?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1591205552739-f8033b1645d4?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1560693676-04071c5f467b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1503342564432-c9571e58896b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1571430636066-c1ca2fff7551?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1548024328-c9467d128873?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1487180144351-b8472da7d491?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506395881052-a97190a87b47?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1528348235670-aed59c81b4b0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519156677887-fe8be9f32f1e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542299566564-185d1e29b55c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1597409776374-4235f32b7f1e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1517455261446-56621e9f4e8e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1562080503-6f967368e318?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1573901093682-9601b3b1d6d0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1530917988641-6a6d93c4c3ed?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1600298881974-6be191ceeda1?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1595899676245-25352d2f27eb?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551163323-ebf1870dbf6d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1515623273330-7be0ed5efafa?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556815714827-24ec42a62638?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1558769299-a2e4e4be19d3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1548705230-a5b9e1b7a5b0?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1502823692622-405c67145e32?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1539316994609-de1ef57c52c2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1583522239597-2b32b0fce85e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1545619581-67c68c5e5cdb?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1557949212-b7b93e496462?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1546887348-c61666b7a1d7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1505250967868-ba7c7dd84d34?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1506749410569-1360b3f8e0ac?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1567402761470-c6f0d2f1e3d1?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1599599810694-b5ac4dd64b73?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1552507946-5de405f2913d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1511631579699-430bfe8a04d7?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519046904884-53103b34b206?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551986014-2d02477d4f4f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1513631537007-00651cd8ba2d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1563707902397-e2c461b1c842?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556228578-8c89e6adf883?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1578759375472-dda3ffc6a5f3?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1559827260-dc66d52bef19?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1500718817881-a01c1d7e9a22?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1531746020798-e6953c6e8e04?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1535016066981-93ddb17e0f6f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542318906-fe8f5a9f333d?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1500023541413-c682146f1fbb?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1549887534-7051a2151101?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1502716991390-dba0069c1b5b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1502702646657-cd4628902edf?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1499857118444-bc8d7e646b47?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1516575334481-f410a0fff7ef?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1562048694-74207137f55f?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A considered women's wardrobe piece designed for confident everyday styling.",
            "price": 1799,
        },
        "Men": {
            "collections": ["Atlas", "Rowan", "Cedar", "Harbor", "Monarch", "Vale", "Summit", "Oxford", "Ridge", "Sterling"],
            "styles": ["Overshirt", "Relaxed Shirt", "Tapered Chinos", "Textured Polo", "Lightweight Jacket", "Henley Tee", "Formal Shirt", "Sweatshirt", "Cargo Pants", "Oxford Pants", "Tank Top", "Windbreaker", "Bomber", "Crew Neck", "Hooded Jacket"],
            "images": [
                "https://images.unsplash.com/photo-1488161628813-04466f872be2?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1617127365659-c47fa864d8bc?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1516826957135-700dedea698c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1490578474895-699cd4e2cf59?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1502823692622-405c67145e32?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556821552-107d7cb8d3ad?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542272604-787c62d465d1?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1552902865-b72c031ac5ea?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542992768-5c8e2d50ebbf?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1545628346-915378e21d8f?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A versatile men's essential with clean lines, considered details, and everyday comfort.",
            "price": 1699,
        },
        "Kids": {
            "collections": ["Sunny", "Cloud", "Little", "Play", "Wonder", "Sprout", "Buddy", "Glow", "Merry", "Tiny"],
            "styles": ["Graphic Tee", "Cotton Shorts", "Hoodie", "Party Dress", "Everyday Set", "Sweatshirt", "Polo", "Joggers", "Dungarees", "Cardigan", "Leggings", "Jacket", "Shorts", "Vest", "Sweater"],
            "images": [
                "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519345182560-3f2917c472ef?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1622290291468-a28f7a7dc6a8?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1504674900906-3c7ee1b97267?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556195538326-c5127eaa2e3e?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1516895657985-cde1a8f0e03f?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1570993776185-24648491a681?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1556821552-107d7cb8d3ad?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1517849845537-4d257902454a?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1619983081563-430f63602796?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1542272604-787c62d465d1?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1502824413629-aced34db7364?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1563967511-3f198e4ce842?auto=format&fit=crop&w=900&q=85",
                "https://images.unsplash.com/photo-1520962917960-7d7d7e4ddc7a?auto=format&fit=crop&w=900&q=85",
            ],
            "description": "A playful kidswear favorite made with soft fabrics and room to move.",
            "price": 899,
        },
        "Footwear": {
            "collections": ["Avenue", "Metro", "Drift", "Tempo", "Luxe", "Vista", "Trail", "Muse", "Court", "Stride", "Peak", "Flow", "Echo", "Pulse", "Sprint"],
            "styles": ["Classic Sneakers", "Athletic Running Shoes", "Casual Loafers", "Everyday Slides", "Formal Oxford", "Canvas Slip-ons", "Sporty Trainers", "Comfort Sandals", "Dressy Pumps", "Casual Boots", "High-tops", "Moccasins", "Leather Shoes", "Platform Sneakers", "Minimalist Shoes"],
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
            "collections": ["Sculpt", "Cove", "Halo", "Arc", "Form"],
            "styles": ["Shoulder Bag", "Statement Sunglasses", "Crossbody Bag", "Woven Clutch", "Belt", "Scarf", "Hat", "Keychain"],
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
                image_index = (collection_index * len(section["styles"]) + style_index) % len(section["images"])
                db.session.add(Product(
                    name=product_name,
                    category=category,
                    description=section["description"],
                    price=section["price"] + (collection_index * 150) + (style_index * 100),
                    stock=12 + ((collection_index + style_index) % 18),
                    image_url=section["images"][image_index],
                ))
    db.session.commit()

    # Each clothing card needs its own photograph. The original generated
    # catalog reused a small set of URLs with modulo arithmetic, which made
    # unrelated products appear to have the same image. A stable lock value
    # gives every saved product a distinct, repeatable fashion photograph.
    # Assign real, direct image URLs rather than a random placeholder service.
    # The pool has more images than a single clothing collection, so no image
    # repeats inside Women, Men, or Kids.
    clothing_image_pool = []
    seen_clothing_images = set()
    for source_category in ("Women", "Men", "Kids", "Footwear"):
        for image_url in catalog_sections[source_category]["images"]:
            if image_url not in seen_clothing_images:
                clothing_image_pool.append(image_url)
                seen_clothing_images.add(image_url)

    for category, image_offset in (("Women", 0), ("Men", 9), ("Kids", 18)):
        clothing_products = Product.query.filter_by(category=category).order_by(Product.id).all()
        for index, product in enumerate(clothing_products):
            product.image_url = clothing_image_pool[(index + image_offset) % len(clothing_image_pool)]
            if category == "Women":
                # Keep every women's item within a clear mid-range price band
                # while retaining a different price for every product.
                product.price = 1499 + (index * 10)

    # Curated, clothing-only photos for the products displayed in the store.
    # These replace unreliable generic URLs that produced blank cards or
    # unrelated objects in the catalog.
    curated_clothing_images = {
        "Women": [
            "https://images.squarespace-cdn.com/content/v1/5a402fd22aeba58d4a35a916/1677458638741-ECVKKW7KJHW6W7TYLD7U/E-commerce-product-photography-services-model-clothing-photography-photo-studio-Antwerp-Brussels-Ghent-Hasselt-Leuven-Geel-Knokke-Brugge-Luik-France-Paris-Amsterdam-Rotterdam-Eindhoven-001.jpg?format=2500w",
            "https://images.squarespace-cdn.com/content/v1/5a402fd22aeba58d4a35a916/1677457204948-RM0AB32M9GFKFOJGGXLL/E-commerce-product-photography-services-ghost-mannequin-photography-photo-studio-Antwerp-Brussels-Ghent-Hasselt-Leuven-Geel-Knokke-Brugge-Luik-France-Paris-Amsterdam-Rotterdam-Eindhoven-001.jpg",
            "https://d2v80xjmx68n4w.cloudfront.net/members/portfolios/7Wf5S1751945369.jpg",
            "https://d2v80xjmx68n4w.cloudfront.net/members/portfolios/Y5UqD1751944489.jpg?w=500",
            "https://www.studioepic.com/images2/garments/03_Garment_Lots_Same_Style.jpg",
            "https://static.cdn.kmong.com/gigs/st3rh1755791540.jpg?w=500",
        ],
        "Men": [
            "https://cdn.prod.website-files.com/5e73b0054b9d003622f5c43e/5fc6b9ae238faa43ebe97476_Group%201006.jpg",
            "https://assets-global.website-files.com/5e73b0054b9d003622f5c43e/5fc6ba692d502ca25562359b_Group%201057-p-1600.jpeg",
            "https://vetrinalive.com/wp-content/uploads/2022/01/Apparel-Photography-1024x606.jpg",
            "https://images.squarespace-cdn.com/content/v1/65d14f421e24d15f45e9a66a/da5bf11f-a0f0-4662-87f3-3a933a73bb0b/ecom_banner_v1.png",
            "https://d3n78nkjl8tizo.cloudfront.net/stitch-fix/image/upload/q_auto%3Abest/dpr_1.0/landing-pages/pages/US/men/Introduce/mens-clothes-mobile.jpg",
            "https://maqall.net/wp-content/uploads/2021/09/%D8%A3%D8%B4%D9%87%D8%B1-%D9%85%D8%A7%D8%B1%D9%83%D8%A7%D8%AA-%D8%A7%D9%84%D9%85%D9%84%D8%A7%D8%A8%D8%B3-%D8%A7%D9%84%D8%B1%D8%AC%D8%A7%D9%84%D9%8A-%D9%81%D9%8A-%D9%85%D8%B5%D8%B1.png",
        ],
        "Kids": [
            "https://assets.st-note.com/img/1742757135-q6jMuPaQU8DNYZvErh7z5kCd.jpg",
            "https://vietnam-garment-factory.com/children-clothing-manufacturer_files/stacks-image-cd040d7-1200x658.jpg",
            "https://i.pinimg.com/originals/c6/17/c6/c617c6e6778662bab05c8c07300aa5bf.png",
            "https://s.alicdn.com/%40sc04/kf/H6275c9b8ee174110a205ab99e90ab7fbe/Children-Used-Clothes-Bales-for-Kids-Second-Hand-Clothing-Korean-Thrift-Baby-Wear.png",
            "https://orbitvu.com/application/files/5317/6709/9993/przyklad_flat_lay_.png",
            "https://static.wixstatic.com/media/376b50_08ee044eec66421ebc83cdc26e0946d8~mv2.png/v1/fill/w_640%2Ch_716%2Cal_c%2Cq_90%2Cusm_0.66_1.00_0.01%2Cenc_avif%2Cquality_auto/376b50_08ee044eec66421ebc83cdc26e0946d8~mv2.png",
        ],
    }
    for category, image_urls in curated_clothing_images.items():
        for product, image_url in zip(Product.query.filter_by(category=category).order_by(Product.id).limit(len(image_urls)).all(), image_urls):
            product.image_url = image_url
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

    # Local category photos are served with the app, so these 150 new cards
    # never depend on a third-party image host being available in the browser.
    department_expansion = {
        "Women": {
            "names": ["Aanya", "Ira", "Naina", "Kavya", "Myra", "Riya", "Anika", "Tia", "Vanya", "Diya"],
            "styles": ["Floral Midi Dress", "Cotton Kurta Set", "Wide-Leg Trousers", "Ribbed Co-ord Set", "Oversized Shirt"],
            "image": "/static/women-catalog.jpg",
            "price": 1599,
        },
        "Men": {
            "names": ["Aarav", "Vivaan", "Kabir", "Arjun", "Reyansh", "Ishaan", "Vihaan", "Advik", "Rudra", "Kiaan"],
            "styles": ["Slim Fit Shirt", "Tapered Chinos", "Denim Overshirt", "Cotton Polo", "Zip Hoodie"],
            "image": "/static/men-catalog.jpg",
            "price": 1499,
        },
        "Kids": {
            "names": ["Sunny", "Misty", "Pico", "Berry", "Skye", "Toby", "Momo", "Coco", "Rumi", "Nova"],
            "styles": ["Graphic Tee", "Denim Dungaree", "Playtime Co-ord Set", "Adventure Hoodie", "Celebration Outfit"],
            "image": "/static/kids-catalog.jpg",
            "price": 799,
        },
    }
    existing_names = {product.name for product in Product.query.all()}
    for category, department in department_expansion.items():
        for name_index, collection_name in enumerate(department["names"]):
            for style_index, style in enumerate(department["styles"]):
                name = f"{collection_name} {style}"
                if name not in existing_names:
                    db.session.add(Product(
                        name=name,
                        category=category,
                        description=f"A fresh {category.lower()}'s {style.lower()} made for comfortable everyday style.",
                        price=department["price"] + (name_index * 130) + (style_index * 95),
                        stock=12 + ((name_index * 3 + style_index) % 22),
                        image_url=department["image"],
                    ))
    # Completes the 50-piece kids expansion if an older catalog already
    # contains one of the generated style names.
    final_kids_style = "Zippy Winter Puffer Set"
    if final_kids_style not in existing_names:
        db.session.add(Product(
            name=final_kids_style, category="Kids", price=1799, stock=18,
            description="A warm, playful kids' puffer set for outdoor adventures.",
            image_url="/static/kids-catalog.jpg",
        ))
    db.session.commit()

    # A distinct 50-piece footwear drop, covering casual, formal, sports and
    # occasion styles.  It is idempotent, so restarts do not duplicate stock.
    footwear_collections = ["Nimbus", "Metro", "Terra", "Coast", "Alpine", "Ember", "Orbit", "Echo", "Velo", "Drift"]
    footwear_styles = ["Canvas Sneaker", "Leather Loafer", "Running Shoe", "Strap Sandal", "Ankle Boot"]
    existing_names = {product.name for product in Product.query.all()}
    for collection_index, collection in enumerate(footwear_collections):
        for style_index, style in enumerate(footwear_styles):
            name = f"{collection} {style}"
            if name not in existing_names:
                db.session.add(Product(
                    name=name,
                    category="Footwear",
                    description=f"A versatile {style.lower()} with everyday comfort and a clean modern finish.",
                    price=1599 + (collection_index * 175) + (style_index * 240),
                    stock=10 + ((collection_index + style_index * 2) % 20),
                    image_url="/static/footwear-catalog.jpg",
                ))
    db.session.commit()

    # Second, all-local clothing release: 50 genuinely distinct product names
    # in each core department.  The images are files served by this project,
    # which prevents blank cards when an external photo host is unavailable.
    clothing_release_two = {
        "Women": {
            "collections": ["Saffron", "Aurelia", "Bloom", "Celeste", "Dune", "Fable", "Glimmer", "Harper", "Indigo", "Juniper"],
            "styles": ["Embroidered Anarkali", "Printed Wrap Dress", "Linen Waistcoat", "Relaxed Cargo Jeans", "Soft Knit Cardigan"],
            "image": "/static/women-catalog.jpg", "price": 1699,
        },
        "Men": {
            "collections": ["Atlas", "Briar", "Cedar", "Dover", "Everest", "Forrest", "Grove", "Harlow", "Indie", "Jet"],
            "styles": ["Oxford Button-Down", "Utility Cargo Joggers", "Textured Knit Polo", "Lightweight Bomber", "Printed Vacation Shirt"],
            "image": "/static/men-catalog.jpg", "price": 1599,
        },
        "Kids": {
            "collections": ["Acorn", "Bubbles", "Comet", "Doodle", "Fizz", "Giggles", "Honey", "Jelly", "Kite", "Lucky"],
            "styles": ["Rainbow Cotton Set", "Animal Print Tee", "Corduroy Dungarees", "Fleece Jogger Set", "Festive Party Dress"],
            "image": "/static/kids-catalog.jpg", "price": 849,
        },
    }
    existing_names = {product.name for product in Product.query.all()}
    for category, release in clothing_release_two.items():
        for collection_index, collection in enumerate(release["collections"]):
            for style_index, style in enumerate(release["styles"]):
                name = f"{collection} {style}"
                if name not in existing_names:
                    db.session.add(Product(
                        name=name,
                        category=category,
                        description=f"A distinctive {category.lower()}'s {style.lower()} designed for comfort, colour and everyday confidence.",
                        price=release["price"] + (collection_index * 145) + (style_index * 115),
                        stock=14 + ((collection_index + style_index * 2) % 18),
                        image_url=release["image"],
                    ))
    db.session.commit()

    # Keep the three apparel departments strictly fashion-only. Previous
    # imported URLs included unrelated images and generic placeholders; all
    # clothing cards now use audited local apparel photos.
    local_apparel_images = {
        "Women": [
            "/static/women-catalog.jpg", "/static/women-studio-2.jpg", "/static/women-studio-3.jpg",
            "/static/women-studio-4.jpg", "/static/women-studio-5.jpg", "/static/women-studio-6.jpg",
        ],
        "Men": [
            "/static/men-catalog.jpg", "/static/men-studio-2.jpg", "/static/men-studio-3.jpg",
            "/static/men-studio-4.jpg", "/static/men-studio-5.jpg", "/static/men-studio-6.jpg",
        ],
        "Kids": [
            "/static/kids-clothing.jpg", "/static/kids-studio-2.jpg", "/static/kids-studio-3.png",
            "/static/kids-studio-4.jpg", "/static/kids-studio-5.jpg", "/static/kids-studio-6.jpg",
        ],
    }
    for category, image_urls in local_apparel_images.items():
        clothing_products = Product.query.filter_by(category=category).order_by(Product.id).all()
        for index, product in enumerate(clothing_products):
            product.image_url = image_urls[index % len(image_urls)]
    db.session.commit()

    # Ten new arrivals, each paired with its own local studio-fashion image.
    # These are deliberately limited and quality-checked instead of adding a
    # large catalog of duplicate or unrelated photographs.
    studio_new_arrivals = [
        ("Women", "Elise Satin Occasion Dress", 3299, "/static/women-studio-2.jpg"),
        ("Women", "Mira Tailored Denim Blazer", 2899, "/static/women-studio-3.jpg"),
        ("Women", "Sana Printed Kurta Set", 2699, "/static/women-studio-4.jpg"),
        ("Women", "Aria Summer Wrap Dress", 2499, "/static/women-studio-5.jpg"),
        ("Men", "Liam Checked Overshirt", 2399, "/static/men-studio-2.jpg"),
        ("Men", "Rohan Smart Casual Blazer", 3499, "/static/men-studio-3.jpg"),
        ("Men", "Dev Textured Resort Shirt", 1999, "/static/men-studio-4.jpg"),
        ("Kids", "Avi Playful Winter Set", 1499, "/static/kids-studio-2.jpg"),
        ("Kids", "Nia Colour Pop Outfit", 1399, "/static/kids-studio-3.png"),
        ("Kids", "Ishaan Adventure Hoodie Set", 1599, "/static/kids-studio-4.jpg"),
    ]
    existing_names = {product.name for product in Product.query.all()}
    for category, name, price, image_url in studio_new_arrivals:
        if name not in existing_names:
            db.session.add(Product(
                name=name, category=category, price=price, stock=18,
                image_url=image_url,
                description=f"New {category.lower()}'s studio edit with a distinctive silhouette and comfortable finish.",
            ))
    db.session.commit()
    # Restore the dedicated image assignment on every reload. This must happen
    # after the general catalog image rotation above.
    for category, name, price, image_url in studio_new_arrivals:
        product = Product.query.filter_by(name=name).first()
        if product:
            product.image_url = image_url
    db.session.commit()

    ten_piece_department_drop = {
        "Women": ["Ivy Floral Day Dress", "Rhea Linen Co-ord", "Nora Pleated Skirt Set", "Tia Relaxed Denim Jacket", "Kiara Evening Slip Dress", "Maya Embroidered Tunic", "Veda Wide-Leg Jumpsuit", "Tara Puff Sleeve Top", "Aisha Cotton Kurta", "Leena Cable Knit Cardigan"],
        "Men": ["Arjun Oxford Shirt", "Karan Tapered Chinos", "Neil Denim Overshirt", "Ravi Smart Knit Polo", "Aman Lightweight Bomber", "Yash Textured Kurta", "Veer Cargo Joggers", "Samar Crewneck Sweatshirt", "Rishi Camp Collar Shirt", "Aditya Utility Jacket"],
        "Kids": ["Milo Dino Tee Set", "Pia Rainbow Party Dress", "Kabir Playtime Co-ord", "Zoya Ruffle Top Set", "Arya Explorer Hoodie", "Tara Floral Frock", "Rohan Colourblock Joggers", "Nina Cotton Night Set", "Avi Denim Dungarees", "Mira Celebration Outfit"],
    }
    existing_names = {product.name for product in Product.query.all()}
    for category, names in ten_piece_department_drop.items():
        for index, name in enumerate(names):
            if name not in existing_names:
                db.session.add(Product(
                    name=name, category=category,
                    description=f"New {category.lower()}'s clothing style selected for the DD Fashions studio edit.",
                    price=1199 + (index * 175), stock=15 + index,
                    image_url=local_apparel_images[category][index % len(local_apparel_images[category])],
                ))
    db.session.commit()

    # The customer-facing edit uses a distinct, clothing-only catalog image
    # for every visible card. These are direct external image URLs selected
    # for each department, replacing the previous repeated local-photo cycle.
    storefront_image_library = {
        "Women": [
            "/static/women-catalog.jpg", "/static/women-studio-2.jpg", "/static/women-studio-3.jpg", "/static/women-studio-4.jpg",
            "https://www.bringitonline.in/uploads/2/2/4/5/22456530/fashion-photographers-in-delh-india-bring-it-online-2_3.jpeg",
            "https://www.yellowclothing.net/cdn/shop/files/DSC07873_a72e6e30-3888-474f-a060-9ba9a065036e.jpg?v=1773132838",
            "https://www.bringitonline.in/uploads/2/2/4/5/22456530/best-photography-for-indian-ethnic-wear-brands-317_orig.jpg",
            "https://www.yellowclothing.net/cdn/shop/files/DSC07876_4e7451cd-7cab-4374-8f1f-2f351f6b8e89.jpg?v=1773132838",
            "https://www.bringitonline.in/uploads/2/2/4/5/22456530/suit-photography-in-gurgaon-gurugram-bring-it-online_orig.jpeg",
            "https://1photo-public.s3.amazonaws.com/9c1733e9-670a-4b3e-8c7d-eb6075edbe2d.jpg",
            "https://www.yellowclothing.net/cdn/shop/files/031626_Yellow_1187.jpg?v=1775023374",
            "https://www.yellowclothing.net/cdn/shop/files/DSC03663_25ab4b8c-f9e3-4968-b27c-e471ae6f7b57.jpg?v=1772698560",
            "https://www.ranjanb.com/web/image/13613-2a837f1f/E-Commerce%20Photography%20for%20Amazon%20India%20with%20Actress%20Ankita%20Saha%20by%20Ranjan%20Bhattacharya.webp",
            "https://www.lakshita.com/cdn/shop/files/LakshitaJ2453592.jpg?crop=center&height=1436&v=1721034635&width=1026",
            "https://images.squarespace-cdn.com/content/v1/5516f11ae4b099836263dc40/c4564409-7f13-48d4-ae86-479bbb8bb993/VSP%2BStudios%2BMiami%2BLeah%2BRose-9808.jpg",
            "https://ethnicity.in/cdn/shop/files/MK00341BLUE_1_2048x.jpg?v=1748011703",
        ],
        "Men": [
            "/static/men-catalog.jpg", "/static/men-studio-2.jpg", "/static/men-studio-3.jpg", "/static/men-studio-4.jpg",
            "https://millionaire.com.ua/cdn/shop/files/0M5A4263-scaled.jpg?v=1766749732",
            "https://de-backers.com/cdn/shop/files/m458100106-1.jpg?v=1757514972&width=2520",
            "https://labfresh.de/cdn/shop/files/overshirt_Kingston_Navy_SS24_FB.jpg?v=1764259107&width=1900",
            "https://outra-jackets.com/cdn/shop/files/11_99fac87c-c553-41ee-a66a-c6bbcdc8cd9d.png?v=1774455545&width=3840",
            "https://daniels-shop.de/wp-content/uploads/2025/10/72227-720x960.jpg",
            "https://www.careofcarl.com/bilder/artiklar/zoom/29589311r_2.jpg?m=1753199536",
            "https://thinkseneca.com/cdn/shop/files/grey2_830x.png?v=1696439733",
            "https://barenavenezia.com/cdn/shop/files/OSU5300_0482_OVERSHIRTVISAL_FLAN_NAVY_02_1307d3b3-7f1f-48a8-83ad-8f699263ad3d.jpg?v=1758273871&width=3000",
            "https://cdn.prod.website-files.com/5e73b0054b9d003622f5c43e/6284e76a5a11926ec35cabdd_Menswear-E-commerce-Photography-LRP-London-13.jpg",
            "https://vittorio.com.gr/wp-content/uploads/2025/11/2-10.jpg",
            "/static/men-studio-5.jpg", "/static/men-studio-6.jpg",
        ],
        "Kids": [
            "/static/kids-clothing.jpg", "/static/kids-studio-2.jpg", "/static/kids-studio-3.png", "/static/kids-studio-4.jpg",
            "https://www.mitthukids.ca/cdn/shop/collections/e14b9249-original.png?v=1741889628&width=1500",
            "https://www.the-little-tales.com/cdn/shop/files/IMG_4975.png?v=1714451144&width=2200",
            "https://www.cuddlycubs.co.in/cdn/shop/files/Size_2.png?v=1766531590&width=1000",
            "https://cdn.shopify.com/s/files/1/0031/7865/9909/files/Culture_Meets_Fashion.png?v=1755065266",
            "https://qivii.com/cdn/shop/files/Brown_Modern_Fashion_Banner_Landscape_4.png?v=1765520737&width=3780",
            "https://www.yourdesignerwear.com/media/mageplaza/blog/post/k/i/kid-ethnic-wear-clothing.jpg",
            "https://res.cloudinary.com/jerrick/image/upload/c_scale%2Cf_jpg%2Cq_auto/66f6a92ef5a20e001d2aaeaa.webp",
            "https://www.mitthukids.ca/cdn/shop/collections/original.jpg?v=1741889111&width=1500",
            "https://qivii.com/cdn/shop/files/Simple_Modern_Photo_Collage_Autumn_Fashion_Sale_Banner_2.png?v=1768557048&width=3780",
            "https://assets.st-note.com/img/1742757135-q6jMuPaQU8DNYZvErh7z5kCd.jpg",
            "https://dmgml9qd9iax4.cloudfront.net/media/mageplaza/blog/post/b/e/best-and-adorable-ethnic-wear-for-kids.jpg",
            "https://lovelyweddingmall.com/storage/category/134/SsZNDJG0OoEWN7YhJYyKjJDVMDXcsFxlQ3QNh5Uj.jpeg",
        ],
    }
    for category, image_urls in storefront_image_library.items():
        visible_products = Product.query.filter_by(category=category).order_by(Product.id.desc()).limit(16).all()
        for product, image_url in zip(visible_products, image_urls):
            product.image_url = image_url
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
    user.current_login_at = datetime.utcnow()
    user.otp_code = None
    db.session.commit()

    session["logged_in"] = True
    session["user_name"] = user.name
    session["user_email"] = user.email or user.phone
    session["login_time"] = to_ist(user.current_login_at).strftime("%d %b %Y %H:%M")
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
    return render_template("index.html", user_name=session.get("user_name", "Customer"), login_time=session.get("login_time"))


def curated_products(category, limit=16):
    """Return a quality-first storefront selection, then fill the full edit."""
    selected = []
    seen_images = set()
    products = Product.query.filter_by(category=category).order_by(Product.id.desc()).all()
    for product in products:
        if product.image_url in seen_images:
            continue
        selected.append(product)
        seen_images.add(product.image_url)
        if len(selected) == limit:
            return selected
    # Once every distinct local studio photo has been shown, keep filling the
    # collection with different clothing styles until the requested count.
    selected_ids = {product.id for product in selected}
    for product in products:
        if product.id in selected_ids:
            continue
        selected.append(product)
        if len(selected) == limit:
            break
    return selected


@app.route("/women")
def women_page():
    products = curated_products("Women", limit=16)
    return render_template("category.html", title="Women", products=products, user_name=session.get("user_name", "Customer"), login_time=session.get("login_time"))


@app.route("/men")
def men_page():
    products = curated_products("Men", limit=16)
    return render_template("category.html", title="Men", products=products, user_name=session.get("user_name", "Customer"), login_time=session.get("login_time"))


@app.route("/kids")
def kids_page():
    products = curated_products("Kids", limit=16)
    return render_template("category.html", title="Kids", products=products, user_name=session.get("user_name", "Customer"), login_time=session.get("login_time"))


@app.route("/footwear")
def footwear_page():
    products = curated_products("Footwear", limit=12)
    return render_template("category.html", title="Footwear", products=products, user_name=session.get("user_name", "Customer"), login_time=session.get("login_time"))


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
            "date": to_ist(order.created_at).strftime("%d %b %Y %H:%M"),
        })
    login_users = AuthUser.query.order_by(AuthUser.last_login_at.desc()).all()
    # Convert login times to IST for display
    for user in login_users:
        user.current_login_at_ist = to_ist(user.current_login_at).strftime("%d %b %Y %H:%M") if user.current_login_at else "N/A"
        user.last_login_at_ist = to_ist(user.last_login_at).strftime("%d %b %Y %H:%M") if user.last_login_at else "Never"
    return render_template("admin.html", orders=order_rows, login_users=login_users)


@app.route("/api/products")
def get_products():
    # Category pages request their complete department catalog. The homepage
    # remains a fast, curated overview across departments.
    requested_category = (request.args.get("category") or "").strip()
    supported_categories = {"Women", "Men", "Kids", "Footwear", "Accessories"}
    if requested_category in supported_categories:
        items = curated_products(requested_category, limit=12 if requested_category == "Footwear" else 16)
    else:
        items = []
        for category in ("Women", "Men", "Kids", "Footwear", "Accessories"):
            items.extend(Product.query.filter_by(category=category).order_by(Product.id.asc()).limit(6).all())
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
