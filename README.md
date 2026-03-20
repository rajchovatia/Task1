# Multi-Tenant Task Management System

A SaaS backend where multiple companies can sign up, manage their teams, create projects, assign tasks, and track all changes through activity logs. Each company's data is completely isolated.

---

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python 3.12 | Language |
| Django 5.x | Web framework |
| Django REST Framework | API layer |
| PostgreSQL 16 | Database |
| Redis | Cache + Celery broker |
| JWT (simplejwt) | Authentication |

---

## Quick Start

### 1. Clone and setup

```bash
git clone <repo-url>
cd Task1

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure environment

Copy `.env.example` to `.env` and update your database credentials:

```env
SECRET_KEY=your-secret-key
DEBUG=True
DATABASE_URL=postgresql://postgres:password@localhost:5432/TMS
```

### 3. Run migrations and start server

```bash
python manage.py migrate
python manage.py runserver 8008
```

Server runs at: `http://localhost:8008`

---

## Architecture

### Multi-Tenancy: Shared Database + Row-Level Isolation

All companies share one database, but every table has a `tenant_id` column. Data isolation is enforced at 3 levels:

```
Level 1: TenantMiddleware     -> Sets PostgreSQL session variable (SET LOCAL app.current_tenant_id)
Level 2: TenantBaseModel      -> Every model has tenant_id foreign key
Level 3: TenantQuerysetMixin  -> All queries auto-filter by tenant_id
```

**Why not separate databases per company?**
- Single database is easy to manage, migrate, and backup
- No connection explosion (100 companies = 100 connections, not 100 databases)
- Cross-company analytics possible with one query
- Scales to 10,000+ users with proper indexing

### Authentication: JWT with Custom Claims

Tokens contain `tenant_id`, `role`, `email`, and `full_name` as custom claims. This means most API requests don't need extra database queries to check user identity.

```
Access Token:  Valid for 60 hours (configurable)
Refresh Token: Valid for 30 days, rotated on use, old tokens blacklisted
```

### Authorization: Role-Based Access Control (RBAC)

| Role | Can Do |
|------|--------|
| **Admin** | Create users, create/update/archive projects, manage members, full task control |
| **Member** | View projects, create tasks, update own/assigned tasks |

### Activity Logging

Every important action is logged with old/new values in JSONB format:

- Task: created, status changed, assigned, updated, deleted
- Project: created, updated, archived
- User: created, deactivated

Logs are created explicitly from views using `log_activity()` utility function. No signals, no magic -- easy to understand and debug.

---

## Database Design

### Tables

```
Tenant          - Companies (id, name, slug, is_active)
User            - Team members (id, tenant_id, email, full_name, role, is_active)
Project         - Projects (id, tenant_id, name, description, is_archived, created_by)
ProjectMember   - Project membership (id, tenant_id, project_id, user_id)
Task            - Tasks (id, tenant_id, project_id, title, status, priority, assigned_to, due_date)
ActivityLog     - Audit trail (id, tenant_id, user_id, action, entity_type, entity_id, changes)
```

### Key Design Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| Primary Keys | UUID | No sequential guessing, safe for public URLs |
| Soft Delete | `is_deleted` / `is_active` flags | Data recovery possible, audit compliance |
| Tenant Isolation | `tenant_id` FK on every table | Simple, scalable, single migration path |
| Unique Constraints | Per-tenant (not global) | Same email can exist in different companies |

### Indexes

- All `tenant_id` columns are indexed (used in every query)
- Composite indexes: `(tenant, status)` on tasks, `(tenant, archived)` on projects
- Activity logs: `(entity_type, entity_id)` for fast lookups

---

## API Endpoints

### Auth
```
POST   /api/v1/users/auth/register/          Register new company + admin user
POST   /api/v1/users/auth/login/             Login (returns JWT tokens)
POST   /api/v1/users/auth/token/refresh/     Refresh access token
POST   /api/v1/users/auth/logout/            Logout (blacklist refresh token)
POST   /api/v1/users/auth/password/change/   Change password
```

### Users (Admin only)
```
GET    /api/v1/users/me/                     Current user profile
GET    /api/v1/users/                        List all users in company
POST   /api/v1/users/                        Create new user
GET    /api/v1/users/{id}/                   Get user details
PATCH  /api/v1/users/{id}/                   Update user
DELETE /api/v1/users/{id}/                   Deactivate user (soft delete)
```

### Projects (Admin creates, all can view)
```
GET    /api/v1/projects/                     List projects
POST   /api/v1/projects/                     Create project (Admin)
GET    /api/v1/projects/{id}/                Get project details
PATCH  /api/v1/projects/{id}/                Update project (Admin)
DELETE /api/v1/projects/{id}/                Archive project (Admin)
```

### Project Members
```
GET    /api/v1/projects/{id}/members/        List project members
POST   /api/v1/projects/{id}/members/        Add member (Admin)
DELETE /api/v1/projects/{id}/members/{uid}/  Remove member (Admin)
```

### Tasks
```
GET    /api/v1/tasks/                        List tasks (filter by project, status, priority)
POST   /api/v1/tasks/                        Create task
GET    /api/v1/tasks/{id}/                   Get task details
PATCH  /api/v1/tasks/{id}/                   Update task (status, assign, etc.)
DELETE /api/v1/tasks/{id}/                   Delete task (soft delete)
GET    /api/v1/tasks/my-tasks/               My assigned tasks
```

### Activity Logs (Read-only)
```
GET    /api/v1/activity/                             All activity logs
GET    /api/v1/activity/?entity_type=task             Filter by type
GET    /api/v1/activity/?entity_type=task&entity_id=  Filter by specific entity
GET    /api/v1/activity/?action=create                Filter by action
```

### System
```
GET    /api/v1/health/                       Health check (DB status)
```

---

## Scaling Strategy

| Strategy | How | Impact |
|----------|-----|--------|
| Database Indexing | Composite indexes with `tenant_id` first | Queries < 50ms at 1M rows |
| Connection Pooling | PgBouncer (transaction mode) | 10K users on 100 DB connections |
| Rate Limiting | DRF throttling (env-configurable) | Anon: 20/min, User: 100/min |
| Pagination | Page-based (20 per page, configurable) | Consistent response times |
| JWT Auth | Stateless tokens with custom claims | No DB lookup per request |
| Async Tasks | Celery + Redis for heavy operations | API response < 200ms |

---

## Security

| Measure | Implementation |
|---------|---------------|
| Authentication | JWT tokens (access + refresh), token blacklisting on logout |
| Authorization | Role-based (Admin/Member), permission classes per view |
| Data Isolation | tenant_id FK + queryset filtering + PostgreSQL RLS |
| Password | Django validators (min 8 chars, not common, not numeric) |
| Rate Limiting | Per-user and anonymous throttling, configurable via .env |
| CORS | Configurable allowed origins, credentials supported |
| Security Headers | X-Frame-Options: DENY, XSS filter, Content-Type nosniff |
| Soft Delete | No permanent deletion, data always recoverable |

---

## Project Structure

```
Task1/
|-- config/
|   |-- settings.py          # Single settings file
|   |-- urls.py               # Root URL routing
|   |-- wsgi.py
|   +-- asgi.py
|
|-- apps/
|   |-- tenants/              # Company management
|   |-- users/                # Auth + user CRUD
|   |-- projects/             # Project + member management
|   |-- tasks/                # Task CRUD + assignment
|   |-- activity/             # Audit trail (read-only API)
|   +-- common/               # Shared: base models, pagination, mixins
|
|-- Docs/
|   |-- Task1.txt             # Requirements
|   |-- Task1_Architecture_Blueprint.md
|   +-- DB_Schema_Diagram.md
|
|-- .env                      # Environment config
|-- manage.py
+-- README.md                 # This file
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | (required) | Django secret key |
| `DEBUG` | `False` | Debug mode |
| `DATABASE_URL` | (required) | PostgreSQL connection URL |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Allowed hosts |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | CORS origins |
| `THROTTLE_ANON` | `20/minute` | Rate limit for anonymous users |
| `THROTTLE_USER` | `100/minute` | Rate limit for authenticated users |
| `THROTTLE_LOGIN` | `5/minute` | Rate limit for login attempts |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Celery broker |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/2` | Celery results |

---

## API Documentation

Import the Postman collection from `Docs/TMS_Postman_Collection.json` into Postman to test all endpoints with pre-configured requests and examples.
