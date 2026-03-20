# Multi-Tenant Task Management System — Architecture Blueprint

> **Project Type:** SaaS Platform
> **Interview Task:** System Design + Full Implementation
> **Tech Stack:** Python 3.12 · Django 5.x · DRF · PostgreSQL 16 · Docker
> **Prepared by:** Raj | **Date:** March 2026

---

## Table of Contents

1. [Requirement Analysis](#1-requirement-analysis)
2. [Architecture Overview](#2-architecture-overview)
3. [Multi-Tenancy Strategy](#3-multi-tenancy-strategy)
4. [Technology Stack & Justification](#4-technology-stack--justification)
5. [Database Schema Design](#5-database-schema-design)
6. [API Design](#6-api-design)
7. [Authentication & Authorization](#7-authentication--authorization)
8. [Activity Logging System](#8-activity-logging-system)
9. [Performance & Scaling Strategy](#9-performance--scaling-strategy)
10. [Security Considerations](#10-security-considerations)
11. [Docker & Deployment Architecture](#11-docker--deployment-architecture)
12. [Project Structure](#12-project-structure)
13. [Implementation Phases](#13-implementation-phases)

---

## 1. Requirement Analysis

### Functional Requirements (FR)

| # | Requirement | Priority | Complexity |
|---|-----------|----------|------------|
| FR-1 | Multiple companies can sign up (tenant registration) | High | Medium |
| FR-2 | Each company's data must be completely isolated | High | High |
| FR-3 | Admin → Create users within their company | High | Medium |
| FR-4 | Admin → Create projects | High | Low |
| FR-5 | Users → Create tasks with due dates | High | Low |
| FR-6 | Users → Update task status (Todo → In Progress → Done) | High | Low |
| FR-7 | Users → Assign tasks to team members | High | Low |
| FR-8 | Activity log must track all changes | High | Medium |

### Non-Functional Requirements (NFR)

| # | Requirement | Target | How We Achieve It |
|---|-----------|--------|-------------------|
| NFR-1 | Handle 10,000+ users | Concurrent load | Connection pooling, DB indexing, caching |
| NFR-2 | Secure authentication | JWT + RBAC | simplejwt + custom permission classes |
| NFR-3 | API-based architecture | RESTful | Django REST Framework |
| NFR-4 | Proper database indexing | Query < 50ms | Composite indexes, tenant-first indexing |
| NFR-5 | Clean code structure | Maintainable | Django apps separation, SOLID principles |
| NFR-6 | Proper pagination | Cursor-based | DRF CursorPagination for large datasets |

### What's NOT Explicitly Asked (But We'll Add for Production Readiness)

- **Rate limiting** — API abuse protection
- **Soft delete** — Data recovery capability
- **Email notifications** — Task assignment alerts (async via Celery)
- **Health check endpoints** — For monitoring & Docker orchestration
- **Structured logging** — For debugging in production

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                             │
│              (Postman / Swagger UI / Frontend App)               │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTPS
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      NGINX (Reverse Proxy)                      │
│              SSL Termination · Rate Limiting · Static Files     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                   APPLICATION LAYER                              │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │          Gunicorn + Uvicorn Workers (ASGI)                │  │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐  │  │
│  │  │  Auth App    │  │  Tenants App │  │  Tasks App      │  │  │
│  │  │  (JWT+RBAC)  │  │  (Companies) │  │  (Core Logic)   │  │  │
│  │  └─────────────┘  └──────────────┘  └─────────────────┘  │  │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐  │  │
│  │  │ Projects App│  │ Activity App │  │  Notifications  │  │  │
│  │  │             │  │ (Audit Log)  │  │  (Celery Tasks) │  │  │
│  │  └─────────────┘  └──────────────┘  └─────────────────┘  │  │
│  └───────────────────────────────────────────────────────────┘  │
│                    Django REST Framework                         │
│              Middleware: Tenant · Auth · Throttle                │
└────────┬──────────────────┬──────────────────┬──────────────────┘
         │                  │                  │
         ▼                  ▼                  ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
│ PostgreSQL   │  │ Redis Cache  │  │ Redis Broker     │
│ (Primary DB) │  │ (Sessions,   │  │ (Celery Queue)   │
│ + RLS        │  │  Throttle)   │  │                  │
└──────────────┘  └──────────────┘  └────────┬─────────┘
                                              │
                                    ┌─────────▼─────────┐
                                    │  Celery Workers    │
                                    │  (Email, Cleanup,  │
                                    │   Bulk Operations) │
                                    └───────────────────┘
```

---

## 3. Multi-Tenancy Strategy

### What is Multi-Tenancy?

Multi-tenancy means **one application serves multiple companies (tenants)**, where each company's data is completely isolated from others. When "Acme Corp" and "XYZ Corp" both use our system, neither can see the other's users, projects, or tasks.

### Three Approaches to Multi-Tenancy

```
┌─────────────────────────────────────────────────────────────────────┐
│  Approach 1: Separate Database per Tenant                          │
│                                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                         │
│  │ acme_db  │  │  xyz_db  │  │  abc_db  │  ... × N databases      │
│  │ 13 tables│  │ 13 tables│  │ 13 tables│                         │
│  └──────────┘  └──────────┘  └──────────┘                         │
│  Isolation: Physical │ Complexity: Very High │ Scale: Poor         │
├─────────────────────────────────────────────────────────────────────┤
│  Approach 2: Separate Schema per Tenant (django-tenants)           │
│                                                                     │
│  ┌─────────── TMS Database ───────────────┐                        │
│  │ ┌─────────┐ ┌─────────┐ ┌─────────┐   │                        │
│  │ │ acme.   │ │  xyz.   │ │  abc.   │   │  ... × N schemas       │
│  │ │ tasks   │ │  tasks  │ │  tasks  │   │                        │
│  │ │ users   │ │  users  │ │  users  │   │                        │
│  │ └─────────┘ └─────────┘ └─────────┘   │                        │
│  └────────────────────────────────────────┘                        │
│  Isolation: Schema │ Complexity: High │ Scale: Poor                │
├─────────────────────────────────────────────────────────────────────┤
│  Approach 3: Shared Schema + Row-Level Isolation  ✅ OUR CHOICE    │
│                                                                     │
│  ┌─────────── TMS Database ───────────────┐                        │
│  │           public schema                 │                        │
│  │  ┌──────────────────────────────────┐   │                        │
│  │  │ users table                      │   │                        │
│  │  │  tenant_id=aaa │ admin@acme.com  │   │ ← Acme Corp rows     │
│  │  │  tenant_id=bbb │ admin@xyz.com   │   │ ← XYZ Corp rows      │
│  │  └──────────────────────────────────┘   │                        │
│  └────────────────────────────────────────┘                        │
│  Isolation: Row (tenant_id FK) │ Complexity: Low │ Scale: Excellent│
└─────────────────────────────────────────────────────────────────────┘
```

### Decision: **Shared Database + Row-Level Isolation + PostgreSQL RLS**

| Criteria | Separate DB | Separate Schema | **Shared Schema (Ours)** |
|----------|-------------|-----------------|--------------------------|
| Data Isolation | Best (physical) | Good (logical) | **Good (row-level)** |
| Setup Complexity | Very High | High | **Low** |
| Scale at 10K+ users | Poor | Poor | **Excellent** |
| Migration at 200 tenants | 200 × `migrate` | 200 × schema migrate | **1 × `migrate`** |
| DB Connections (200 tenants) | 200 × pool = overflow | 200 × search_path | **1 pool for all** |
| Cross-tenant reporting | Impossible (separate DBs) | Hard (union queries) | **Simple (`Model.objects.count()`)** |
| Backup | 200 separate backups | 1 backup, complex restore | **1 simple backup** |
| Add new tenant | Create DB + migrate + connect | Create schema + migrate | **Just 1 DB row insert** |
| Server RAM | 200 DBs × 50MB = 10GB+ | 1 DB but index explosion | **1 DB, 1 index set** |
| Best for | 3-5 enterprise clients | Regulated (banking, govt) | **SaaS with many tenants** |

### Why Separate Database Was NOT Chosen

1. **Connection explosion** — PostgreSQL default = 100 connections. At 50 tenants × 5 connections/pool = 250, limit is crossed
2. **Migration nightmare** — Every schema change must run on every DB separately. 1 migration × 200 DBs = 200 runs
3. **Server cost** — Each DB needs its own memory buffer. 200 DBs × ~50MB = 10GB+ just for DB overhead
4. **Cross-company analytics impossible** — "Total users across all companies" requires connecting to 200 DBs and combining results
5. **Backup complexity** — 200 separate `pg_dump` commands to schedule and manage
6. **Only makes sense for** — 3-5 large enterprise clients who legally require physical data separation (banking, government, healthcare)

### Why NOT `django-tenants` (Schema per Tenant)?

1. **Migration nightmare** — At 200 tenants, each migration runs 200 times. Deploy time: 45+ minutes
2. **Index explosion** — 15 indexes × 200 tenants = 3,000 indexes in memory
3. **Connection pooling issues** — Each schema needs its own connection search path
4. **Overkill for this use case** — Schema isolation is for regulated industries (healthcare, finance)

### Why Shared Schema + RLS? (Our Choice)

1. **Single migration** runs once for all tenants — add 1000 companies, still 1 migration
2. **One set of indexes** serves everyone efficiently — 13 tables, not 13 × N
3. **PostgreSQL RLS** enforces isolation at the database engine level — even if app code has a bug, data cannot leak
4. **Simplest to scale** — add tenants with zero infrastructure changes, just insert a row
5. **Used by** — Slack, Notion, Asana, and most modern SaaS platforms

### How RLS Works

```sql
-- Every tenant-scoped table has a tenant_id column
-- PostgreSQL policy ensures queries only see their own tenant's data

ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tasks
    USING (tenant_id = current_setting('app.current_tenant_id')::uuid);
```

Django middleware sets `app.current_tenant_id` on every request → PostgreSQL automatically filters all queries.

---

## 4. Technology Stack & Justification

### Core Stack

| Technology | Version | Why This Choice |
|-----------|---------|-----------------|
| **Python** | 3.12 | Latest stable, 30% faster than 3.10, best ecosystem |
| **Django** | 5.x | Most mature Python web framework, built-in ORM, admin, auth |
| **Django REST Framework** | 3.15+ | Industry standard for Django APIs, using **APIView** for simple readable code |
| **PostgreSQL** | 16 | RLS support, JSONB for audit logs, best for multi-tenant |
| **Redis** | 7 | Single instance — Cache (DB0), Celery broker (DB1), Celery results (DB2) |

### Authentication & Security

| Package | Purpose | Why |
|---------|---------|-----|
| `djangorestframework-simplejwt` | JWT Access + Refresh tokens | Stateless auth, no DB lookup per request, tenant_id in claims |
| Custom Auth Views (APIView) | Registration, Login, Logout, Password change | Full control, simple code, easy to explain and review |
| Custom Permission Classes | RBAC (Admin, Member roles) | Tenant-scoped roles, more flexible than django-role-permissions |

### Performance

| Package | Purpose | Why |
|---------|---------|-----|
| `Celery` | Async task queue | Email notifications, bulk operations, scheduled cleanup |
| `django-filter` | Query filtering | Clean filterset classes, integrates with DRF |

### API Documentation

| Tool | Purpose | Why |
|------|---------|-----|
| **Postman Collection** | API documentation & testing | Interactive, shareable, team-friendly |

### DevOps & Utilities

| Package | Purpose | Why |
|---------|---------|-----|
| `gunicorn` + `uvicorn` | Production ASGI server | Gunicorn manages processes, Uvicorn handles async |
| `django-environ` | Environment variable management | 12-factor app config, secrets out of code |
| `django-cors-headers` | CORS handling | Required for frontend integration |
| `whitenoise` | Static file serving | No need for separate static file server |
| `psycopg[binary]` | PostgreSQL adapter | psycopg3 — async support, better performance |
| `pytest-django` + `factory_boy` | Testing | Composable fixtures, parallel test execution |
| `sentry-sdk` | Error tracking | Production error monitoring |

---

## 5. Database Schema Design

### Entity Relationship Overview

```
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│   Tenant     │       │     User     │       │   Project    │
│  (Company)   │──1:N──│  (Member)    │──N:M──│              │
│              │       │              │       │              │
│ id (PK,UUID) │       │ id (PK,UUID) │       │ id (PK,UUID) │
│ name         │       │ tenant_id(FK)│       │ tenant_id(FK)│
│ slug (unique)│       │ email        │       │ name         │
│ is_active    │       │ role (enum)  │       │ description  │
│ created_at   │       │ is_active    │       │ created_by   │
│ updated_at   │       │ created_at   │       │ created_at   │
└──────────────┘       └──────────────┘       └──────────────┘
                              │                      │
                              │                      │
                              ▼                      ▼
                       ┌──────────────┐       ┌──────────────┐
                       │ ActivityLog  │       │    Task      │
                       │              │       │              │
                       │ id (PK,UUID) │       │ id (PK,UUID) │
                       │ tenant_id(FK)│       │ tenant_id(FK)│
                       │ user_id (FK) │       │ project_id   │
                       │ action       │       │ title        │
                       │ model_name   │       │ description  │
                       │ object_id    │       │ status(enum) │
                       │ changes(JSON)│       │ assigned_to  │
                       │ created_at   │       │ created_by   │
                       └──────────────┘       │ due_date     │
                                              │ priority     │
                                              │ created_at   │
                                              │ updated_at   │
                                              └──────────────┘
```

### Detailed Schema

#### `tenants_tenant` (Company/Organization)

```sql
CREATE TABLE tenants_tenant (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL,
    slug            VARCHAR(100) UNIQUE NOT NULL,       -- URL-safe identifier
    is_active       BOOLEAN DEFAULT TRUE,
    settings        JSONB DEFAULT '{}',                  -- Tenant-specific config
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_tenant_slug ON tenants_tenant(slug);
CREATE INDEX idx_tenant_active ON tenants_tenant(is_active) WHERE is_active = TRUE;
```

#### `users_user` (Custom User Model)

```sql
CREATE TABLE users_user (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants_tenant(id) ON DELETE CASCADE,
    email           VARCHAR(255) NOT NULL,
    password        VARCHAR(128) NOT NULL,               -- Django hashed password
    full_name       VARCHAR(255) NOT NULL,
    role            VARCHAR(20) NOT NULL DEFAULT 'member',  -- 'admin' | 'member'
    is_active       BOOLEAN DEFAULT TRUE,
    is_staff        BOOLEAN DEFAULT FALSE,               -- Django admin access
    last_login      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(tenant_id, email)                             -- Email unique per tenant
);

-- Composite index: tenant_id FIRST for RLS filtering
CREATE INDEX idx_user_tenant ON users_user(tenant_id);
CREATE INDEX idx_user_tenant_email ON users_user(tenant_id, email);
CREATE INDEX idx_user_tenant_role ON users_user(tenant_id, role);
```

#### `projects_project`

```sql
CREATE TABLE projects_project (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants_tenant(id) ON DELETE CASCADE,
    name            VARCHAR(255) NOT NULL,
    description     TEXT DEFAULT '',
    is_archived     BOOLEAN DEFAULT FALSE,
    created_by_id   UUID NOT NULL REFERENCES users_user(id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(tenant_id, name)                              -- No duplicate project names per tenant
);

CREATE INDEX idx_project_tenant ON projects_project(tenant_id);
CREATE INDEX idx_project_tenant_archived ON projects_project(tenant_id, is_archived);
```

#### `projects_projectmember` (Many-to-Many — which users are in which project)

```sql
CREATE TABLE projects_projectmember (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants_tenant(id) ON DELETE CASCADE,
    project_id      UUID NOT NULL REFERENCES projects_project(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(project_id, user_id)
);

CREATE INDEX idx_projectmember_tenant ON projects_projectmember(tenant_id);
CREATE INDEX idx_projectmember_project ON projects_projectmember(tenant_id, project_id);
```

#### `tasks_task`

```sql
CREATE TABLE tasks_task (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants_tenant(id) ON DELETE CASCADE,
    project_id      UUID NOT NULL REFERENCES projects_project(id) ON DELETE CASCADE,
    title           VARCHAR(500) NOT NULL,
    description     TEXT DEFAULT '',
    status          VARCHAR(20) NOT NULL DEFAULT 'todo',  -- 'todo' | 'in_progress' | 'done'
    priority        VARCHAR(20) NOT NULL DEFAULT 'medium', -- 'low' | 'medium' | 'high' | 'urgent'
    assigned_to_id  UUID REFERENCES users_user(id) ON DELETE SET NULL,
    created_by_id   UUID NOT NULL REFERENCES users_user(id) ON DELETE RESTRICT,
    due_date        DATE,
    completed_at    TIMESTAMPTZ,
    is_deleted      BOOLEAN DEFAULT FALSE,               -- Soft delete
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Performance-critical indexes
CREATE INDEX idx_task_tenant ON tasks_task(tenant_id);
CREATE INDEX idx_task_tenant_project ON tasks_task(tenant_id, project_id);
CREATE INDEX idx_task_tenant_status ON tasks_task(tenant_id, status);
CREATE INDEX idx_task_tenant_assigned ON tasks_task(tenant_id, assigned_to_id);
CREATE INDEX idx_task_due_date ON tasks_task(tenant_id, due_date) WHERE due_date IS NOT NULL;
CREATE INDEX idx_task_not_deleted ON tasks_task(tenant_id, is_deleted) WHERE is_deleted = FALSE;
```

#### `activity_activitylog` (Audit Trail)

```sql
CREATE TABLE activity_activitylog (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants_tenant(id) ON DELETE CASCADE,
    user_id         UUID REFERENCES users_user(id) ON DELETE SET NULL,
    action          VARCHAR(20) NOT NULL,                -- 'create' | 'update' | 'delete' | 'assign'
    entity_type     VARCHAR(50) NOT NULL,                -- 'task' | 'project' | 'user'
    entity_id       UUID NOT NULL,
    changes         JSONB DEFAULT '{}',                  -- {"field": {"old": X, "new": Y}}
    ip_address      INET,
    user_agent      VARCHAR(500),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Activity log is append-only, optimized for reads
CREATE INDEX idx_activity_tenant ON activity_activitylog(tenant_id);
CREATE INDEX idx_activity_tenant_entity ON activity_activitylog(tenant_id, entity_type, entity_id);
CREATE INDEX idx_activity_tenant_user ON activity_activitylog(tenant_id, user_id);
CREATE INDEX idx_activity_created ON activity_activitylog(tenant_id, created_at DESC);
```

### Indexing Strategy Summary

| Pattern | Why |
|---------|-----|
| `tenant_id` as **first column** in every composite index | RLS filter always runs first, index is usable |
| Partial indexes (`WHERE is_deleted = FALSE`) | Skip deleted records, smaller index size |
| `TIMESTAMPTZ` over `TIMESTAMP` | Multi-timezone SaaS requirement |
| UUID primary keys | No sequential ID guessing, safe for external exposure |
| JSONB for changes/settings | Flexible schema for audit diffs and tenant config |

---

## 6. API Design

### API Versioning: URL-based (`/api/v1/`)

### Endpoints Overview

#### Auth Endpoints (under `/api/v1/users/auth/`)
```
POST   /api/v1/users/auth/register/              # Company + Admin registration
POST   /api/v1/users/auth/login/                 # JWT token pair
POST   /api/v1/users/auth/token/refresh/         # Refresh access token
POST   /api/v1/users/auth/logout/                # Blacklist refresh token
POST   /api/v1/users/auth/password/change/       # Change password
```

#### User Management (Admin Only)
```
GET    /api/v1/users/                      # List company users (paginated)
POST   /api/v1/users/                      # Create user (invite to company)
GET    /api/v1/users/me/                   # Current user profile
GET    /api/v1/users/{id}/                 # Get user details
PATCH  /api/v1/users/{id}/                 # Update user
DELETE /api/v1/users/{id}/                 # Deactivate user (soft delete)
```

#### Projects (Admin creates, all users view)
```
GET    /api/v1/projects/                   # List projects (filtered, paginated)
POST   /api/v1/projects/                   # Create project (Admin only)
GET    /api/v1/projects/{id}/              # Project details
PATCH  /api/v1/projects/{id}/              # Update project (Admin only)
DELETE /api/v1/projects/{id}/              # Archive project (Admin only)
GET    /api/v1/projects/{id}/members/      # List project members
POST   /api/v1/projects/{id}/members/      # Add member to project (Admin only)
DELETE /api/v1/projects/{id}/members/{uid}/ # Remove member (Admin only)
```

#### Tasks (all users create, update status, assign)
```
GET    /api/v1/tasks/                      # List tasks (filter by ?project=, ?status=, ?priority=, ?assigned_to=)
POST   /api/v1/tasks/                      # Create task (project ID in request body)
GET    /api/v1/tasks/my-tasks/             # Tasks assigned to current user
GET    /api/v1/tasks/{id}/                 # Task details
PATCH  /api/v1/tasks/{id}/                 # Update task (status, assignee, priority, due_date)
DELETE /api/v1/tasks/{id}/                 # Soft delete task
```

> **Note:** Task assignment is done via `PATCH /api/v1/tasks/{id}/` with `{"assigned_to": "user-uuid"}`.
> No separate assign endpoint needed — keeps the API simple.

#### Activity Logs (Read-Only) — Phase 3
```
GET    /api/v1/activity/                   # Company-wide activity (paginated)
GET    /api/v1/activity/?entity_type=task&entity_id={id}  # Activity for specific entity
```

#### System
```
GET    /api/v1/health/                     # Health check (DB status)
```

### Request/Response Examples

#### Register Company
```json
// POST /api/v1/users/auth/register/
{
    "company_name": "Acme Corp",
    "company_slug": "acme-corp",
    "email": "admin@acme.com",
    "password": "SecurePass1234",
    "full_name": "Raj Patel"
}

// Response 201
{
    "company": {
        "id": "550e8400-...",
        "name": "Acme Corp",
        "slug": "acme-corp"
    },
    "admin": {
        "id": "660e8400-...",
        "email": "admin@acme.com",
        "full_name": "Raj Patel",
        "role": "admin",
        "is_active": true,
        "created_at": "2026-03-20T04:11:09Z"
    },
    "tokens": {
        "access": "eyJhbGciOiJI...",
        "refresh": "eyJhbGciOiJI..."
    }
}
```

#### Create Task
```json
// POST /api/v1/tasks/
// Header: Authorization: Bearer eyJhbGci...
{
    "project": "550e8400-...",
    "title": "Design database schema",
    "description": "Create ERD and SQL scripts",
    "priority": "high",
    "assigned_to": "660e8400-...",
    "due_date": "2026-03-25"
}

// Response 201
{
    "id": "770e8400-...",
    "project": "550e8400-...",
    "project_name": "Backend API",
    "title": "Design database schema",
    "status": "todo",
    "priority": "high",
    "assigned_to": "660e8400-...",
    "assigned_to_name": "Dev Shah",
    "created_by": "744dd8b6-...",
    "created_by_name": "Raj Patel",
    "due_date": "2026-03-25",
    "completed_at": null,
    "created_at": "2026-03-20T10:30:00Z",
    "updated_at": "2026-03-20T10:30:00Z"
}
```

### Filtering & Pagination

```
# Filter tasks by project
GET /api/v1/tasks/?project={project_id}

# Filter by status
GET /api/v1/tasks/?status=in_progress

# Filter by assigned user
GET /api/v1/tasks/?assigned_to={user_id}

# Search by title
GET /api/v1/tasks/?search=database

# Ordering
GET /api/v1/tasks/?ordering=-due_date

# Pagination
GET /api/v1/tasks/?page=2&page_size=10

# Combined filters
GET /api/v1/tasks/?project={pid}&status=todo&ordering=-due_date
```

---

## 7. Authentication & Authorization

### JWT Flow

```
┌──────┐                  ┌──────────┐                ┌────────────┐
│Client│                  │  Django   │                │ PostgreSQL │
└──┬───┘                  └────┬─────┘                └─────┬──────┘
   │                           │                            │
   │  POST /auth/login/        │                            │
   │  {email, password}        │                            │
   │──────────────────────────>│                            │
   │                           │  Verify credentials        │
   │                           │───────────────────────────>│
   │                           │        User + tenant_id    │
   │                           │<───────────────────────────│
   │    {access, refresh}      │                            │
   │    access token contains: │                            │
   │    - user_id              │                            │
   │    - tenant_id            │                            │
   │    - role                 │                            │
   │<──────────────────────────│                            │
   │                           │                            │
   │  GET /tasks/  (+Bearer)   │                            │
   │──────────────────────────>│                            │
   │                           │  Decode JWT (no DB call)   │
   │                           │  Set tenant context        │
   │                           │  SET app.current_tenant_id │
   │                           │───────────────────────────>│
   │                           │  RLS filters by tenant     │
   │                           │  Return tenant's tasks     │
   │                           │<───────────────────────────│
   │      {tasks: [...]}       │                            │
   │<──────────────────────────│                            │
```

### JWT Custom Claims

```python
# Access token payload
{
    "token_type": "access",
    "exp": 1711234567,
    "user_id": "660e8400-...",
    "tenant_id": "550e8400-...",   # Custom claim
    "role": "admin",                # Custom claim
    "email": "admin@acme.com"       # Custom claim
}
```

### Role-Based Access Control (RBAC)

| Resource | Admin | Member |
|----------|-------|--------|
| Create users | ✅ | ❌ |
| Deactivate users | ✅ | ❌ |
| Create projects | ✅ | ❌ |
| Archive projects | ✅ | ❌ |
| Create tasks | ✅ | ✅ (own projects only) |
| Update task status | ✅ | ✅ (assigned or created) |
| Assign tasks | ✅ | ✅ (within project) |
| View activity logs | ✅ | ✅ (own actions only) |

### Permission Classes (Custom DRF)

```python
class IsAdmin(BasePermission):
    """Only tenant admins can access."""
    def has_permission(self, request, view):
        return request.user.role == 'admin'

class IsAdminOrReadOnly(BasePermission):
    """Admins can write, members can only read."""
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request.user.role == 'admin'

class IsTaskOwnerOrAssignee(BasePermission):
    """Task creator or assignee can modify."""
    def has_object_permission(self, request, view, obj):
        return (
            request.user.role == 'admin' or
            obj.created_by == request.user or
            obj.assigned_to == request.user
        )
```

---

## 8. Activity Logging System

### What Gets Logged

| Event | Trigger | Changes Recorded |
|-------|---------|-----------------|
| Task created | `POST /api/v1/tasks/` | All initial field values |
| Task status changed | `PATCH /api/v1/tasks/{id}/` | `{"status": {"old": "todo", "new": "in_progress"}}` |
| Task assigned | `PATCH /api/v1/tasks/{id}/` | `{"assigned_to": {"old": null, "new": "user-uuid"}}` |
| Task updated | `PATCH /api/v1/tasks/{id}/` | All changed fields with old/new values |
| Project created | `POST /api/v1/projects/` | All initial field values |
| User created | `POST /api/v1/users/` | Non-sensitive fields only |
| User deactivated | `DELETE /api/v1/users/{id}/` | `{"is_active": {"old": true, "new": false}}` |

### Implementation: Custom ActivityLog Model + Explicit Utility Function

```python
# apps/activity/utils.py — called explicitly from views
from apps.activity.models import ActivityLog

def log_activity(*, tenant, user, action, entity_type, entity_id, changes=None):
    ActivityLog.objects.create(
        tenant=tenant, user=user, action=action,
        entity_type=entity_type, entity_id=entity_id,
        changes=changes or {},
    )

# Example usage in task views:
log_activity(
    tenant=request.user.tenant,
    user=request.user,
    action='update',
    entity_type='task',
    entity_id=task.id,
    changes={"status": {"old": "todo", "new": "in_progress"}},
)
```

Explicit calls from views (not signals) — simple, predictable, easy to explain in code review.

### Activity Log Response

```json
// GET /api/v1/activity/?entity_type=task&entity_id=770e...
{
    "count": 3,
    "results": [
        {
            "id": "880e...",
            "action": "update",
            "entity_type": "task",
            "entity_id": "770e...",
            "user": {"id": "660e...", "full_name": "Jane Smith"},
            "changes": {
                "status": {"old": "todo", "new": "in_progress"}
            },
            "created_at": "2026-03-19T14:30:00Z"
        },
        {
            "id": "890e...",
            "action": "assign",
            "entity_type": "task",
            "entity_id": "770e...",
            "user": {"id": "660e...", "full_name": "John Doe"},
            "changes": {
                "assigned_to": {"old": null, "new": "Jane Smith"}
            },
            "created_at": "2026-03-19T10:31:00Z"
        }
    ]
}
```

---

## 9. Performance & Scaling Strategy

### Current Design Handles: 10,000+ Users

| Strategy | Implementation | Impact |
|----------|---------------|--------|
| **Database Indexing** | Composite indexes with `tenant_id` first | Queries: < 50ms at 1M rows |
| **Connection Pooling** | PgBouncer (transaction mode) | 10K users → 100 DB connections |
| **Caching (Redis)** | Project lists, user profiles, throttle counters | 80% fewer DB reads for hot data |
| **Cursor Pagination** | `CursorPagination` over offset-based | Consistent O(1) vs O(n) for deep pages |
| **Async Tasks (Celery)** | Email, bulk operations, log cleanup | API response < 200ms even for heavy ops |
| **Read Replicas** | PostgreSQL streaming replication | Read-heavy endpoints hit replica |
| **Query Optimization** | `select_related`, `prefetch_related` | N+1 query elimination |

### Scaling Roadmap (Future)

```
Phase 1 (Current): Single Server
  └── Docker Compose: Django + PG + Redis + Celery
  └── Handles: ~10K users, ~100 concurrent requests

Phase 2: Horizontal Scaling
  └── Load Balancer → Multiple Django containers
  └── PostgreSQL connection pooling (PgBouncer)
  └── Handles: ~50K users

Phase 3: Full Production
  └── Kubernetes / AWS ECS
  └── Managed PostgreSQL (RDS) with read replicas
  └── Managed Redis (ElastiCache)
  └── CDN for static assets
  └── Handles: ~500K users
```

### Database Optimization Details

```python
# Django QuerySet optimization examples

# BAD: N+1 queries
tasks = Task.objects.filter(project=project)
for task in tasks:
    print(task.assigned_to.full_name)  # DB hit per task!

# GOOD: Single query with JOIN
tasks = Task.objects.filter(project=project)\
    .select_related('assigned_to', 'created_by')\
    .only('id', 'title', 'status', 'assigned_to__full_name')
```

---

## 10. Security Considerations

### Authentication Security

| Measure | Implementation |
|---------|---------------|
| Password hashing | Django's PBKDF2 with SHA256 (260,000 iterations) |
| JWT access token expiry | 15 minutes |
| JWT refresh token expiry | 7 days |
| Refresh token rotation | Each refresh issues new pair, old token blacklisted |
| Brute force protection | DRF throttling: 5 login attempts/minute |

### Data Isolation

| Layer | Protection |
|-------|-----------|
| Database | PostgreSQL RLS — impossible to query other tenant's data |
| Application | Middleware sets tenant context from JWT |
| API | Every queryset filtered by `request.user.tenant_id` |
| Admin Panel | Superuser only, not exposed in production |

### API Security

| Measure | Implementation |
|---------|---------------|
| HTTPS only | Nginx SSL termination |
| CORS | Whitelist of allowed origins |
| Rate limiting | DRF throttling: 100/min authenticated, 20/min anonymous |
| Input validation | DRF serializers validate all input |
| SQL injection | Django ORM parameterized queries |
| XSS prevention | DRF JSON responses (no HTML rendering) |
| CSRF | Not needed for JWT-based API |
| Secret management | `django-environ` reads from `.env` file |
| Dependency audit | `pip-audit` in CI pipeline |

### Headers (via Middleware)

```python
# Security headers added to all responses
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = 31536000
```

---

## 11. Docker & Deployment Architecture

### Docker Compose Services

```yaml
services:
  # ── Application ──────────────────────────────
  web:
    build: .
    command: gunicorn config.asgi:application -k uvicorn.workers.UvicornWorker --workers 4
    volumes: [./:/app]
    env_file: .env
    depends_on: [postgres, redis-cache]
    ports: ["8000:8000"]

  # ── Background Workers ───────────────────────
  celery-worker:
    build: .
    command: celery -A config worker -l info --concurrency=4
    env_file: .env
    depends_on: [postgres, redis-broker]

  celery-beat:
    build: .
    command: celery -A config beat -l info
    env_file: .env
    depends_on: [redis-broker]

  # ── Data Layer ───────────────────────────────
  postgres:
    image: postgres:16-alpine
    volumes: [postgres_data:/var/lib/postgresql/data]
    environment:
      POSTGRES_DB: TMS
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    ports: ["5432:5432"]

  redis-cache:
    image: redis:7-alpine
    command: redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru

  redis-broker:
    image: redis:7-alpine
    command: redis-server --appendonly yes

  # ── Reverse Proxy ───────────────────────────
  nginx:
    image: nginx:alpine
    volumes: [./nginx/nginx.conf:/etc/nginx/nginx.conf]
    ports: ["80:80", "443:443"]
    depends_on: [web]
```

### Dockerfile (Multi-Stage Build)

```dockerfile
# Stage 1: Builder
FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY . .
RUN python manage.py collectstatic --noinput
EXPOSE 8000
CMD ["gunicorn", "config.asgi:application", "-k", "uvicorn.workers.UvicornWorker"]
```

---

## 12. Project Structure

```
Task1/
├── config/                          # Django project settings
│   ├── __init__.py
│   ├── settings.py                  # Single settings file (all environments)
│   ├── urls.py                      # Root URL configuration
│   ├── asgi.py
│   ├── wsgi.py
│   └── celery.py                    # Celery configuration
│
├── apps/
│   ├── tenants/                     # Multi-tenancy
│   │   ├── models.py                # Tenant model (Company)
│   │   ├── middleware.py            # Tenant context middleware (sets PostgreSQL RLS)
│   │   ├── serializers.py           # Tenant serializer
│   │   └── admin.py                 # Django admin registration
│   │
│   ├── users/                       # Custom user + auth
│   │   ├── models.py                # Custom User model (AbstractBaseUser)
│   │   ├── managers.py              # Custom UserManager
│   │   ├── backends.py              # TenantAwareAuthBackend (email per-tenant)
│   │   ├── serializers.py           # Registration, user CRUD serializers
│   │   ├── views.py                 # Auth + User CRUD views (all APIView)
│   │   ├── permissions.py           # IsAdmin, IsAdminOrReadOnly, IsTaskOwnerOrAssignee
│   │   ├── jwt.py                   # Custom JWT claims (tenant_id, role, etc.)
│   │   ├── urls.py                  # Auth + User routes
│   │   └── admin.py
│   │
│   ├── projects/                    # Project management
│   │   ├── models.py                # Project, ProjectMember
│   │   ├── serializers.py           # Project CRUD + Member serializers
│   │   ├── views.py                 # Project CRUD + Member views (all APIView)
│   │   ├── urls.py                  # Project routes
│   │   └── admin.py
│   │
│   ├── tasks/                       # Task management (core)
│   │   ├── models.py                # Task model (status, priority, assignment)
│   │   ├── serializers.py           # Task CRUD serializers
│   │   ├── views.py                 # Task CRUD + My Tasks views (all APIView)
│   │   ├── urls.py                  # Task routes
│   │   └── admin.py
│   │
│   ├── activity/                    # Audit trail (Phase 3)
│   │   ├── models.py                # ActivityLog model
│   │   ├── utils.py                 # log_activity() helper function
│   │   ├── serializers.py           # Read-only serializer
│   │   ├── views.py                 # Read-only activity log API
│   │   ├── urls.py                  # Activity routes
│   │   └── admin.py
│   │
│   └── common/                      # Shared utilities
│       ├── models.py                # BaseModel (UUID, timestamps), TenantBaseModel
│       ├── pagination.py            # StandardPagination, CursorPagination
│       ├── exceptions.py            # Custom error response format
│       ├── mixins.py                # TenantQuerysetMixin
│       ├── views.py                 # HealthCheckView
│       └── urls.py                  # Health check route
│
├── Docs/                            # Documentation
│   ├── Task1.txt                    # Original requirements
│   ├── Task1_Architecture_Blueprint.md  # This file
│   ├── DB_Schema_Diagram.md         # Database ER diagram + table details
│   ├── TMS_Postman_Collection.json  # Postman collection (all 24 endpoints)
│
├── requirements.txt                 # All dependencies with exact versions (pip freeze)
├── requirements-flexible.txt        # Same packages without version pins
├── docker-compose.yml               # Optional — for production deployment
├── .env                             # Environment variables (not in git)
├── .gitignore
├── README.md                        # Setup, architecture, scaling, security
└── manage.py
```

---

## 13. Implementation Phases

### Phase 1: Foundation ✅ COMPLETE
- [x] Django project setup with single settings.py
- [x] Custom User model (AbstractBaseUser, UUID PK, tenant FK)
- [x] Tenant model + TenantMiddleware (sets PostgreSQL RLS context)
- [x] JWT authentication (simplejwt + custom claims: tenant_id, role, email)
- [x] Custom TenantAwareAuthBackend (email unique per-tenant)
- [x] Company registration endpoint (creates Tenant + Admin + JWT tokens)
- [x] Login / Logout / Token refresh / Password change endpoints
- [x] User CRUD (List, Create, Detail, Update, Deactivate) — Admin only
- [x] User profile (/me/ endpoint)
- [x] RBAC permission classes (IsAdmin, IsAdminOrReadOnly, IsTaskOwnerOrAssignee)
- [x] Custom error response format
- [x] Health check endpoint
- [x] **All 15 API tests passed** (see Phase1_API_Testing.md)

### Phase 2: Core Features ✅ COMPLETE
- [x] Project model + CRUD API (APIView)
- [x] ProjectMember model + member management (add/remove members)
- [x] Task model + CRUD API (APIView)
- [x] Task status transitions (Todo → In Progress → Done)
- [x] Task assignment (via PATCH update)
- [x] My Tasks endpoint (tasks assigned to current user)
- [x] Filtering (project, status, priority, assigned_to, search)
- [x] Ordering (created_at, due_date, priority, status)
- [x] Pagination (StandardPagination, page_size configurable)
- [x] Soft delete for tasks (is_deleted flag)
- [x] Auto-set completed_at when status changes to 'done'

### Phase 3: Activity & Polish ✅ COMPLETE
- [x] ActivityLog model (TenantBaseModel, JSONB changes, indexes)
- [x] log_activity() utility function (explicit calls from views)
- [x] Activity log API (read-only, filtered by entity_type/entity_id/action)
- [x] Task logging: create, update (status/assign/fields), delete
- [x] Project logging: create, update, archive
- [x] User logging: create, deactivate

### Phase 4: Production Readiness ✅ COMPLETE
- [x] Rate limiting / throttling (env-configurable: THROTTLE_ANON, THROTTLE_USER, THROTTLE_LOGIN)
- [x] README with setup instructions, architecture, scaling, security, DB design
- [x] Postman collection (Docs/TMS_Postman_Collection.json — all 24 endpoints)
- [x] Database schema diagram (Docs/DB_Schema_Diagram.md — all 6 tables with indexes)

---

## Quick Reference: Key Technical Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| Multi-tenancy | Shared DB + tenant_id FK + RLS | Scales to 10K+ users, single migration, no index explosion |
| Auth | JWT (simplejwt) + custom claims | Stateless, tenant_id/role/email in claims, no DB lookup per request |
| Auth views | Custom APIView (not dj-rest-auth) | Full control, simple code, easy to explain |
| Primary keys | UUID | No sequential guessing, safe for public URLs |
| Soft delete | `is_deleted` / `is_active` flag | Data recovery, audit compliance |
| Pagination | StandardPagination (page-based) | Simple, supports page_size param, covers most use cases |
| Audit log | Custom ActivityLog + explicit log_activity() | No extra dependencies, full control, JSONB diffs |
| Caching | Single Redis (3 DBs: cache/broker/results) | Simple setup, DB numbers for isolation |
| API docs | Postman Collection | Interactive, shareable, team-friendly |
| Testing | pytest-django + factory_boy | Less boilerplate, parallel execution, composable fixtures |
| Views | APIView (not ViewSets) | Simple, explicit, easy to read and explain in code review |

---

> **Status:** Phase 1 ✅ Complete | Phase 2 ✅ Complete | Phase 3 ✅ Complete | Phase 4 ✅ Complete
