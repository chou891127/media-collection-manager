
# Media Collection Manager

A full-stack web application for managing personal anime, movie, and game collections.

Users can register, log in, manage their own collections, search and filter titles, and export their data to CSV.

## Live Demo

**Website:** https://media-collection-manager.onrender.com/app

**API Documentation:** https://media-collection-manager.onrender.com/docs

> The application is hosted on Render's free tier. The server may take some time to start after a period of inactivity.

## Features

### Authentication
- User registration and login
- Password hashing with Argon2
- JWT-based authentication
- Protected API endpoints
- Separate collections for each user
- Password visibility toggle
- Session restoration while the JWT is valid

### Collection Management
- Add anime, movies, and games
- View personal collections
- Update existing collections
- Delete collections
- Rating system from 1 to 10
- Duplicate-title prevention within each user's category
- Case-insensitive and whitespace-normalized title matching

### Search and Organization
- Search collections by title
- Filter by multiple categories
- Filter by multiple ratings
- Sort by ID, rating, or category
- Ascending and descending sorting
- Server-side pagination
- Collection statistics by category

### Data Export
- Export personal collections as CSV
- UTF-8 BOM support for Excel compatibility
- User-specific data access

## Tech Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL (Neon) |
| Authentication | JWT, Argon2 |
| Database Driver | psycopg |
| Deployment | Render |
| Version Control | Git, GitHub |

## Architecture

```text
Browser (HTML / CSS / JavaScript)
             |
             | HTTP / REST API
             v
       FastAPI Backend
             |
             | SQL Queries
             v
       Neon PostgreSQL
```

## Project Structure

```text
media-collection-manager/
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── main.py
├── database_postgres.py
├── database.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/chou891127/media-collection-manager.git
cd media-collection-manager
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```dotenv
JWT_SECRET_KEY=replace_with_your_own_secure_secret
DATABASE_URL=replace_with_your_postgresql_connection_string
```

A PostgreSQL database with the required `users` and `collections` tables must be configured before starting the application.

Never commit `.env` or database credentials to Git.

### 5. Start the server

```bash
python -m uvicorn main:app --reload
```

Open:

- Website: http://127.0.0.1:8000/
- API documentation: http://127.0.0.1:8000/docs

## Main API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/users/register` | Register a user |
| POST | `/users/login` | Log in and obtain JWT |
| GET | `/users/me` | Get current user |
| GET | `/collections` | Search, filter, sort, and paginate |
| GET | `/collections/count` | Get collection count |
| GET | `/collections/{category}/count` | Get count by category |
| GET | `/collections/{id}` | Get one collection |
| POST | `/collections` | Add a collection |
| PUT | `/collections/{id}` | Update a collection |
| DELETE | `/collections/{id}` | Delete a collection |
| GET | `/collections/export/csv` | Export personal data to CSV |

Protected endpoints require a valid JWT Bearer token.

## Screenshots

### Login Page

![Login Page](docs/images/login.png)

### Collection Dashboard

![Collection Dashboard](docs/images/dashboard.png)
## Database Migration

The project initially used SQLite for local development and was later migrated to Neon PostgreSQL.

The migration preserves:
- User IDs
- Password hashes
- Collection IDs
- Ratings and categories
- User ownership relationships

## Author

GitHub: [chou891127](https://github.com/chou891127)
