# RIVO — Everything, One Place.

RIVO is a full-stack multi-vendor e-commerce marketplace built with **Python Flask** and **PostgreSQL**, supporting **Customer**, **Seller**, and **Admin** roles.

## Key Features
- **Customer Storefront:** Responsive purple-and-white UI, promotional banner carousel, category & brand browsing, multi-word PostgreSQL search with live suggestions, combined filters (category, brand, INR price range, rating, discount, availability), sorting, pagination, and product detail pages with image gallery & zoom.
- **Customer Account & Shopping:** Registration (email, username, Indian mobile, profile picture), login (email/username, Remember Me, Forgot/Reset Password), profile & address management (Indian PIN code validation), persistent PostgreSQL Cart & Wishlist (with guest cart merge on login), coupon discounts (`RIVO10`, `SAVE200`), checkout, order confirmation, order cancellation with stock restoration, return requests, 6-stage live order tracking, and real-time notifications.
- **Seller Portal (`/seller/portal`):** Independent seller registration & approval workflow, shop management, product creation with Pillow-verified multi-image uploads, inventory management, order fulfilment & tracking updates, return request moderation, sales & earnings reports, and seller notifications.
- **Admin Dashboard (`/admin/login`):** Real-time PostgreSQL overview, seller approval/rejection/suspension, customer management, product verification & moderation, order & refund management, coupon & banner management, CSV report export, and Bulk Product Image Importer (`/admin/bulk-image-import`) with ZIP/CSV validation and rollback.

## Tech Stack
- **Backend:** Python Flask (`3.1.0`), Application Factory + Blueprints (`main`, `auth`, `seller`, `admin`)
- **Database & ORM:** PostgreSQL 18 (`pg8000`) + `Flask-SQLAlchemy` + `Flask-Migrate`
- **Security & Validation:** `Flask-Login`, `Flask-WTF` (`CSRFProtect`), `Werkzeug` password hashing, `Pillow` image verification, `python-dotenv`
- **Frontend:** HTML5, CSS3, JavaScript

## Setup & Run Instructions
1. **Activate the virtual environment:**
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure environment variables:**
   Copy `.env.example` to `.env` and set `SECRET_KEY` and `DATABASE_URL` (`postgresql+pg8000://...`).
4. **Run the application:**
   ```powershell
   python run.py
   ```
   Open `http://127.0.0.1:5000` in your browser.
