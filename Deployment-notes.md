# Deployment Notes - Multi-Tenant Task Management System

## Prerequisites

| Software | Version | Required? | Purpose |
|----------|---------|-----------|---------|
| Python | 3.11+ | Yes | Runtime |
| PostgreSQL | 14+ | Yes | Database |
| Redis | 7+ | **Optional** | Cache + Celery background tasks |
| Celery | 5.4+ | **Optional** | Background activity logging |
| Docker + Docker Compose | Latest | **Optional** | Container deployment |

> **Important:** The app works perfectly with just Python + PostgreSQL.
> Redis and Celery are optional — without them, activity logs save synchronously and caching uses in-memory.

---

## Option 1: Simple Run (Python + PostgreSQL Only)

No Redis, no Celery, no Docker. Just Python and PostgreSQL.

### Step 1: Install PostgreSQL

Download and install PostgreSQL from https://www.postgresql.org/download/

After installation, create the database:

```bash
# Open psql terminal
psql -U postgres

# Inside psql, run:
CREATE DATABASE TMS;
\q
```

### Step 2: Enter Project

```bash
cd D:\Raj Python Dev\Test\Task1
```

### Step 3: Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate it
# Windows (CMD):
venv\Scripts\activate

# Windows (PowerShell):
venv\Scripts\Activate.ps1

# Windows (Git Bash):
source venv/Scripts/activate

# Linux / Mac:
source venv/bin/activate
```

### Step 4: Install Dependencies

```bash
pip install -r requirements.txt
```

> If you don't want Redis/Celery packages, you can skip them — the app auto-detects
> and falls back to synchronous mode. But installing them won't cause issues even without
> a running Redis server.

### Step 5: Configure Environment Variables

```bash
# Windows
copy .env.example .env

# Linux / Mac
cp .env.example .env
```

Open `.env` and update:

```env
SECRET_KEY=django-insecure-dev-key-change-in-production-xk29dj3k
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Update with your PostgreSQL password
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/TMS

# Redis lines can stay as-is — they are ignored if Redis is not running
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8080
```

### Step 6: Run Migrations

```bash
python manage.py migrate
```

### Step 7: Run the Server

```bash
python manage.py runserver 8008
```

### Step 8: Verify

```
GET http://localhost:8008/api/v1/health/
```

Response (without Redis):
```json
{
  "status": "healthy",
  "services": {
    "database": "up",
    "redis": "down"
  }
}
```

> `redis: down` is normal if Redis is not installed. The app works fine without it.

### What happens without Redis/Celery?

| Feature | With Redis + Celery | Without (Simple Run) |
|---------|-------------------|---------------------|
| Activity Logs | Saved in background (async) | Saved immediately (sync) |
| User Profile Cache | Cached in Redis for 5 min | No cache, DB query every time |
| Rate Limiting | Counts stored in Redis | Counts stored in memory |
| Health Check | Shows redis: up | Shows redis: down |
| **API Functionality** | **Same** | **Same — nothing breaks** |

---

## Option 2: Full Run (Python + PostgreSQL + Redis + Celery)

Everything running, background tasks enabled, caching active.

### Extra Step: Install Redis

**Windows:**
- Download from https://github.com/tporadowski/redis/releases
- Or use WSL: `sudo apt install redis-server && redis-server`

**Mac:**
```bash
brew install redis && brew services start redis
```

**Linux:**
```bash
sudo apt install redis-server
sudo systemctl start redis
```

Verify Redis is running:
```bash
redis-cli ping
# Should return: PONG
```

### Run 2 Terminals

```bash
# Terminal 1: Django Server
venv\Scripts\activate
python manage.py runserver 8008

# Terminal 2: Celery Worker (for background activity logging)
venv\Scripts\activate
celery -A config worker --loglevel=info --pool=solo
```

> `--pool=solo` is needed on Windows. Linux/Mac can skip it.

### Verify Full Setup

```
GET http://localhost:8008/api/v1/health/
```

Response (with Redis):
```json
{
  "status": "healthy",
  "services": {
    "database": "up",
    "redis": "up"
  }
}
```

Celery terminal should show:
```
[2026-03-20 10:00:00] Connected to redis://localhost:6379/1
[2026-03-20 10:00:00] celery@hostname ready.
```

Now when you create tasks, update status, etc. — activity logs save in background via Celery.

---

## Option 3: Docker Deployment

Docker automatically runs PostgreSQL, Redis, and the Django app together.

### Step 1: Configure Environment

```bash
# Windows
copy .env.example .env
```

Update `.env` for Docker (hosts change to Docker service names):

```env
SECRET_KEY=django-insecure-dev-key-change-in-production-xk29dj3k
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0

# Host is "postgres" (Docker service name), not "localhost"
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/TMS

# Host is "redis" (Docker service name)
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8080
```

### Step 2: Build and Start

```bash
docker-compose up --build
```

This starts: PostgreSQL + Redis + Django app

> **Migrations run automatically!** The `docker-compose.yml` command runs
> `python manage.py migrate --noinput` before starting the server.
> No need to run migrate manually.

### Step 3: Verify

```
GET http://localhost:8000/api/v1/health/
```

> Docker uses port **8000**, local uses **8008**.

### Stop Docker

```bash
docker-compose down

# Remove all data (WARNING):
docker-compose down -v
```

---

## Quick Start After First Setup

### Simple (no Redis):
```bash
venv\Scripts\activate
python manage.py runserver 8008
```

### Full (with Redis + Celery):
```bash
# Terminal 1
venv\Scripts\activate
python manage.py runserver 8008

# Terminal 2
venv\Scripts\activate
celery -A config worker --loglevel=info --pool=solo
```

### Docker:
```bash
docker-compose up
```

---

## How the App Auto-Detects Redis/Celery

The app has built-in fallbacks at every level:

```
1. config/__init__.py
   → try: import celery   ← if not installed, skip it

2. config/settings.py
   → try: import redis     ← if not installed, use LocMemCache

3. apps/activity/utils.py → log_activity()
   → try: celery.delay()   ← if Celery/Redis down, save to DB directly

Result: App NEVER crashes due to missing Redis/Celery
```

---

## Testing the API with Postman

1. Import `Docs/TMS_Postman_Collection.json` into Postman
2. The collection `base_url` is set to `http://localhost:8008/api/v1`
   - Change port to `8000` if using Docker
3. Start with **Register Company** API (no token needed)
4. Then use **Login** API — it auto-saves the access token
5. All other APIs use the saved token automatically

### Test Flow (Recommended Order):

```
1.  Register Company     → Creates company + admin + tokens
2.  Login                → Gets fresh tokens (auto-saved)
3.  My Profile           → Verify your user info
4.  Create User          → Add a team member (auto-saves user_id)
5.  Create Project       → Create a project (auto-saves project_id)
6.  Add Project Member   → Add the created user to project
7.  Create Task          → Create a task in the project (auto-saves task_id)
8.  Update Task Status   → Change status to in_progress
9.  Assign Task          → Assign to the team member
10. My Assigned Tasks    → View tasks assigned to you
11. All Activity Logs    → See all tracked changes
12. Health Check         → Verify system status (DB + Redis)
```

---

## Common Issues and Fixes

### 1. "could not connect to server" (PostgreSQL)

```
Make sure PostgreSQL is running:
- Windows: Check Services (services.msc) → postgresql service should be "Running"
- Or run: pg_isready
```

### 2. "FATAL: password authentication failed"

```
Update DATABASE_URL in .env with correct password:
DATABASE_URL=postgresql://postgres:YOUR_CORRECT_PASSWORD@localhost:5432/TMS
```

### 3. "FATAL: database TMS does not exist"

```bash
psql -U postgres -c "CREATE DATABASE TMS;"
```

### 4. "No module named 'xxx'"

```bash
# Make sure virtual environment is activated, then:
pip install -r requirements.txt
```

### 5. Port already in use

```bash
# Use a different port:
python manage.py runserver 8009

# Or find and kill the process:
# Windows:
netstat -ano | findstr :8008
taskkill /PID <PID_NUMBER> /F
```

### 6. "redis.exceptions.ConnectionError"

```
This is normal if Redis is not running. The app handles this automatically:
- Cache falls back to in-memory
- Activity logs save synchronously
No action needed unless you want Redis features.
```

### 7. Celery not processing tasks

```bash
# Make sure Redis is running first:
redis-cli ping

# Then start Celery worker:
celery -A config worker --loglevel=info --pool=solo
```

---

## Environment Variables Reference

| Variable | Default | Required? | Description |
|----------|---------|-----------|-------------|
| `SECRET_KEY` | (insecure default) | Yes | Django secret key. Change in production! |
| `DEBUG` | `False` | Yes | Set `True` for development |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Yes | Comma-separated allowed hosts |
| `DATABASE_URL` | - | **Yes** | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | No | Redis for cache (optional) |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | No | Celery broker (optional) |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/2` | No | Celery results (optional) |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | No | Frontend URLs allowed |
| `THROTTLE_ANON` | `20/minute` | No | Rate limit for anonymous users |
| `THROTTLE_USER` | `100/minute` | No | Rate limit for authenticated users |
| `THROTTLE_LOGIN` | `5/minute` | No | Rate limit for login attempts |

---

## Port Summary

| Service | Simple Run | Full Run | Docker |
|---------|-----------|----------|--------|
| Django API | `localhost:8008` | `localhost:8008` | `localhost:8000` |
| PostgreSQL | `localhost:5432` | `localhost:5432` | `localhost:5432` |
| Redis | Not needed | `localhost:6379` | `localhost:6379` |
| Celery Worker | Not needed | Background process | (add to docker-compose) |
| Django Admin | `localhost:8008/admin/` | `localhost:8008/admin/` | `localhost:8000/admin/` |
