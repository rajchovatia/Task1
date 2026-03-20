# Database Schema Diagram

## Multi-Tenant Task Management System

---

## Entity Relationship Diagram

```
┌─────────────────────────────┐
│          TENANT              │
│  (Company)                   │
├─────────────────────────────┤
│  id           UUID (PK)      │
│  name         VARCHAR(255)   │
│  slug         VARCHAR(100)   │  ← UNIQUE
│  is_active    BOOLEAN        │
│  settings     JSONB          │
│  created_at   TIMESTAMPTZ    │
│  updated_at   TIMESTAMPTZ    │
└──────────────┬──────────────┘
               │
               │ 1:N (One tenant has many users, projects, tasks, logs)
               │
    ┌──────────┼──────────┬────────────────┐
    │          │          │                │
    ▼          ▼          ▼                ▼
┌──────────┐ ┌──────────┐ ┌────────────┐ ┌──────────────┐
│   USER   │ │ PROJECT  │ │    TASK    │ │ ACTIVITY_LOG │
└──────────┘ └──────────┘ └────────────┘ └──────────────┘
```

---

## Table Details

### 1. Tenant (Company)
```
┌─────────────────────────────────────────────────────────┐
│  tenants_tenant                                          │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  name        │  VARCHAR(255)    │  NOT NULL             │
│  slug        │  VARCHAR(100)    │  NOT NULL, UNIQUE     │
│  is_active   │  BOOLEAN         │  DEFAULT true         │
│  settings    │  JSONB           │  DEFAULT {}           │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
└──────────────┴──────────────────┴───────────────────────┘
```

### 2. User (Team Member)
```
┌─────────────────────────────────────────────────────────┐
│  users_user                                              │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  tenant_id   │  UUID            │  FK → tenants_tenant  │
│  email       │  VARCHAR(255)    │  NOT NULL             │
│  password    │  VARCHAR(128)    │  hashed               │
│  full_name   │  VARCHAR(150)    │  NOT NULL             │
│  role        │  VARCHAR(20)     │  'admin' / 'member'   │
│  is_active   │  BOOLEAN         │  DEFAULT true         │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
├──────────────┴──────────────────┴───────────────────────┤
│  UNIQUE: (tenant_id, email)  ← same email OK in         │
│          different companies                             │
│  INDEX:  tenant_id                                       │
└─────────────────────────────────────────────────────────┘
```

### 3. Project
```
┌─────────────────────────────────────────────────────────┐
│  projects_project                                        │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  tenant_id   │  UUID            │  FK → tenants_tenant  │
│  name        │  VARCHAR(255)    │  NOT NULL             │
│  description │  TEXT            │  DEFAULT ''           │
│  is_archived │  BOOLEAN         │  DEFAULT false        │
│  created_by  │  UUID            │  FK → users_user      │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
├──────────────┴──────────────────┴───────────────────────┤
│  UNIQUE: (tenant_id, name)                               │
│  INDEX:  (tenant_id, is_archived)                        │
└─────────────────────────────────────────────────────────┘
```

### 4. ProjectMember (Many-to-Many: User ↔ Project)
```
┌─────────────────────────────────────────────────────────┐
│  projects_projectmember                                  │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  tenant_id   │  UUID            │  FK → tenants_tenant  │
│  project_id  │  UUID            │  FK → projects_project│
│  user_id     │  UUID            │  FK → users_user      │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
├──────────────┴──────────────────┴───────────────────────┤
│  UNIQUE: (project_id, user_id)                           │
│  INDEX:  project_id                                      │
└─────────────────────────────────────────────────────────┘
```

### 5. Task
```
┌─────────────────────────────────────────────────────────┐
│  tasks_task                                              │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  tenant_id   │  UUID            │  FK → tenants_tenant  │
│  project_id  │  UUID            │  FK → projects_project│
│  title       │  VARCHAR(500)    │  NOT NULL             │
│  description │  TEXT            │  DEFAULT ''           │
│  status      │  VARCHAR(20)     │  'todo' / 'in_progress│
│              │                  │   / 'done'            │
│  priority    │  VARCHAR(20)     │  'low' / 'medium' /   │
│              │                  │  'high' / 'urgent'    │
│  assigned_to │  UUID            │  FK → users_user NULL │
│  created_by  │  UUID            │  FK → users_user      │
│  due_date    │  DATE            │  NULL                 │
│  completed_at│  TIMESTAMPTZ     │  NULL (auto when done)│
│  is_deleted  │  BOOLEAN         │  DEFAULT false        │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
├──────────────┴──────────────────┴───────────────────────┤
│  INDEX:  (tenant_id, status)                             │
│  INDEX:  (tenant_id, project_id)                         │
│  INDEX:  assigned_to                                     │
└─────────────────────────────────────────────────────────┘
```

### 6. ActivityLog (Audit Trail)
```
┌─────────────────────────────────────────────────────────┐
│  activity_activitylog                                    │
├──────────────┬──────────────────┬───────────────────────┤
│  Column      │  Type            │  Constraints          │
├──────────────┼──────────────────┼───────────────────────┤
│  id          │  UUID            │  PK, default uuid4    │
│  tenant_id   │  UUID            │  FK → tenants_tenant  │
│  user_id     │  UUID            │  FK → users_user NULL │
│  action      │  VARCHAR(20)     │  'create' / 'update'  │
│              │                  │  / 'delete' / 'assign' │
│              │                  │  / 'archive' /         │
│              │                  │  'deactivate'          │
│  entity_type │  VARCHAR(50)     │  'task' / 'project'   │
│              │                  │  / 'user'             │
│  entity_id   │  UUID            │  NOT NULL             │
│  changes     │  JSONB           │  DEFAULT {}           │
│  created_at  │  TIMESTAMPTZ     │  auto                 │
│  updated_at  │  TIMESTAMPTZ     │  auto                 │
├──────────────┴──────────────────┴───────────────────────┤
│  INDEX:  (entity_type, entity_id)                        │
│  INDEX:  (tenant_id, created_at)                         │
└─────────────────────────────────────────────────────────┘
```

---

## Relationships Diagram

```
                        ┌──────────────┐
                        │    TENANT    │
                        │  (Company)   │
                        └──────┬───────┘
                               │
              ┌────────────────┼────────────────┬──────────────────┐
              │ 1:N            │ 1:N            │ 1:N              │ 1:N
              ▼                ▼                ▼                  ▼
       ┌──────────┐    ┌──────────┐    ┌──────────────┐   ┌──────────────┐
       │   USER   │    │ PROJECT  │    │     TASK     │   │ ACTIVITY_LOG │
       └────┬─────┘    └────┬─────┘    └──────────────┘   └──────────────┘
            │               │                 ▲  ▲
            │               │                 │  │
            │         ┌─────┴──────┐          │  │
            │         │            │          │  │
            │    1:N  ▼       1:N  │          │  │
            │  ┌────────────┐     │   created_by  assigned_to
            │  │ PROJECT    │     │          │  │
            ├──│ MEMBER     │     └──────────┘  │
            │  └────────────┘                   │
            │     (user_id)                     │
            └───────────────────────────────────┘


    Relationship Key:
    ─────────────────
    Tenant  →  User           : 1:N  (company has many users)
    Tenant  →  Project        : 1:N  (company has many projects)
    Tenant  →  Task           : 1:N  (company has many tasks)
    Tenant  →  ActivityLog    : 1:N  (company has many logs)
    User    →  Project        : N:M  (via ProjectMember join table)
    User    →  Task           : 1:N  (created_by)
    User    →  Task           : 1:N  (assigned_to, nullable)
    Project →  Task           : 1:N  (project has many tasks)
    Project →  ProjectMember  : 1:N  (project has many members)
    User    →  ActivityLog    : 1:N  (user performed actions)
```
---

## Index Strategy

All queries go through `TenantQuerysetMixin` which adds `WHERE tenant_id = ?` to every query. So **tenant_id is always the first column** in composite indexes.

| Table | Index | Purpose |
|-------|-------|---------|
| users_user | `(tenant_id, email)` UNIQUE | Login lookup, prevent duplicate emails |
| projects_project | `(tenant_id, name)` UNIQUE | Prevent duplicate project names |
| projects_project | `(tenant_id, is_archived)` | Filter active/archived projects |
| projects_projectmember | `(project_id, user_id)` UNIQUE | Prevent duplicate membership |
| tasks_task | `(tenant_id, status)` | Filter tasks by status |
| tasks_task | `(tenant_id, project_id)` | Filter tasks by project |
| activity_activitylog | `(entity_type, entity_id)` | Lookup logs for specific entity |
| activity_activitylog | `(tenant_id, created_at)` | Company-wide activity timeline |
