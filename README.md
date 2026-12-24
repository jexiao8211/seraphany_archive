# Seraphany Archive

A modern full-stack e-commerce platform for archival designer clothing, built with FastAPI and React.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![React](https://img.shields.io/badge/React-19-61DAFB.svg)
![TypeScript](https://img.shields.io/badge/TypeScript-5+-3178C6.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)



https://github.com/user-attachments/assets/c3bd0f1f-5bbf-4a27-b25a-306245682745




## ✨ Features

### Customer Features
- 🛍️ **Product Browsing** - Browse products with category filtering and search
- 🖼️ **Image Galleries** - Multiple product images with hover preview
- 🛒 **Shopping Cart** - Persistent cart (survives page refresh)
- 📦 **Order Management** - Place orders, view history, cancel pending orders
- 🔐 **User Authentication** - Secure JWT-based authentication

### Admin Features
- 📝 **Product Management** - Create, edit, delete products
- 🖼️ **Image Upload** - Drag-and-drop multi-image upload
- 👥 **User Management** - API only: list users, grant or remove admin rights
- 📊 **Order Status** - API only: update the status of an order

### Technical Features
- 🏗️ **Modular Architecture** - Clean separation of concerns with routers
- ✅ **Type Safety** - Full TypeScript frontend, Pydantic validation backend
- 🧪 **Test Coverage** - Backend and frontend tests, run by CI on every push
- 🔔 **Toast Notifications** - Professional user feedback system
- 📱 **Responsive Design** - Works on desktop and mobile

## 🛠️ Tech Stack

### Backend
- **Framework:** FastAPI (Python 3.11+)
- **Database:** PostgreSQL with SQLAlchemy ORM
- **Authentication:** JWT tokens (PyJWT), passwords hashed with passlib
- **Migrations:** Alembic
- **Validation:** Pydantic v2

### Frontend
- **Framework:** React 19 with TypeScript
- **Routing:** React Router v7
- **State Management:** React Context + React Query
- **Build Tool:** Vite
- **Styling:** Plain CSS, see [CSS_ORGANIZATION.md](frontend/CSS_ORGANIZATION.md)

## 📁 Project Structure

```
seraphany_archive/
├── backend/
│   ├── app/
│   │   ├── routers/          # API route handlers
│   │   │   ├── auth.py       # Authentication endpoints
│   │   │   ├── products.py   # Product CRUD
│   │   │   ├── orders.py     # Order management
│   │   │   ├── uploads.py    # Image uploads
│   │   │   └── users.py      # Admin user management
│   │   ├── main.py           # FastAPI app initialization
│   │   ├── schemas.py        # Pydantic models
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── database.py       # Database connection
│   │   ├── auth.py           # Passwords and login tokens
│   │   ├── config.py         # App configuration
│   │   └── storage.py        # File upload handling
│   ├── alembic/              # Database migrations
│   ├── tests/                # API tests (run on in-memory SQLite)
│   └── uploads/              # Uploaded images
│
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Page components
│   │   ├── contexts/         # React contexts (Auth, Cart, Toast)
│   │   ├── services/         # API client and cache keys
│   │   ├── hooks/            # Custom hooks
│   │   ├── utils/            # Formatting, errors, image addresses
│   │   ├── test/             # Tests
│   │   ├── types/            # TypeScript definitions
│   │   ├── styles/           # CSS files
│   │   └── config/           # Frontend configuration
│   └── public/               # Static assets
│
└── TODO.md                   # Project roadmap & progress
```

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- Node.js 20.19+ or 22.12+
- PostgreSQL 14+ (the migrations do not run on SQLite)
- Poetry (Python package manager)

### Backend Setup

```bash
# Navigate to backend directory
cd backend

# Install dependencies
poetry install

# Copy environment file and configure
cp .example_env .env
# Edit .env: set DATABASE_URL, and SECRET_KEY to a long random string

# Run database migrations
poetry run alembic upgrade head

# Start development server
poetry run uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .example_env .env

# Start development server
npm run dev
```

The frontend will be available at `http://localhost:5173` and the API at `http://localhost:8000`.

## ⚙️ Environment Variables

### Backend (`.env`)

```env
# Database
DATABASE_URL="postgresql://user:password@localhost:5432/vintage_store"

# Security
SECRET_KEY="your-secret-key-change-in-production"

# CORS (comma-separated or JSON array)
CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173"

# Debug mode
DEBUG=True
```

### Frontend (`.env`)

```env
VITE_API_BASE_URL=http://localhost:8000
```

## 📚 API Documentation

Once the backend is running, visit:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

### Key Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| `POST` | `/auth/register` | Register new user | ❌ |
| `POST` | `/auth/login` | Login, get JWT token | ❌ |
| `GET` | `/auth/me` | Get current user | ✅ |
| `GET` | `/products` | List products (with filters) | ❌ |
| `GET` | `/products/{id}` | Get product details | ❌ |
| `POST` | `/products` | Create product | 🔒 Admin |
| `PUT` | `/products/{id}` | Update product | 🔒 Admin |
| `DELETE` | `/products/{id}` | Soft delete product | 🔒 Admin |
| `POST` | `/orders` | Create order | ✅ |
| `GET` | `/orders` | Get user's orders | ✅ |
| `GET` | `/orders/{id}` | Get one of the user's orders | ✅ |
| `POST` | `/orders/{id}/cancel` | Cancel order, until it ships | ✅ |
| `PUT` | `/orders/{id}/status` | Update order status | 🔒 Admin |
| `GET` | `/admin/users` | List users | 🔒 Admin |
| `PUT` | `/admin/users/{id}/admin-status` | Grant or remove admin rights | 🔒 Admin |
| `POST` | `/upload/product-images` | Upload images | 🔒 Admin |

## 🧪 Testing

```bash
cd backend
poetry run pytest             # tests
poetry run ruff check .       # lint
poetry run mypy app           # types

cd frontend
npm test                      # tests
npm run lint                  # lint
npm run build                 # types and production build
npm run format                # formatting
```

## 🚢 Hosting

The shop is not online at the moment. Both halves have a Dockerfile, so any host that runs containers
will do. To put it back online:

1. Create a new PostgreSQL database and run `poetry run alembic upgrade head` with `DATABASE_URL`
   pointing at it.
2. Backend: set `DATABASE_URL`, a new long random `SECRET_KEY` and `CORS_ORIGINS` (the frontend's
   address), and leave `DEBUG` off. The app refuses to start without a real `SECRET_KEY`. Mount a
   volume at `UPLOAD_DIR`, or photos are lost on every deploy.
3. Frontend: set `VITE_API_BASE_URL` to the backend's address before building.

## 🏗️ Architecture Decisions

- **Soft Deletes:** Products are marked unavailable instead of deleted (preserves order history)
- **JWT Authentication:** Stateless; a login lasts 30 minutes
- **Local Image Storage:** Uploads go to `UPLOAD_DIR` on disk. On hosts with a temporary disk, mount a volume there or uploads are lost on redeploy
- **Cart Persistence:** Uses localStorage for cross-session cart retention
- **Modular Routers:** Each domain (auth, products, orders) has its own router file

## 📝 Development Notes

### Creating an Admin User

```bash
cd backend
poetry run python create_admin.py
```

### Seeding Sample Products

```bash
cd backend
poetry run python seed_products.py
```

### Database Migrations

```bash
# Create new migration
poetry run alembic revision --autogenerate -m "description"

# Apply migrations
poetry run alembic upgrade head

# Rollback
poetry run alembic downgrade -1
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---
