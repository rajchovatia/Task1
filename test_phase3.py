"""
Phase 3 - Activity Logging Tests
Tests all activity log creation and retrieval.
"""
import requests
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE = "http://localhost:8008/api/v1"
PASS = 0
FAIL = 0
TOTAL = 0


def test(name, condition, detail=""):
    global PASS, FAIL, TOTAL
    TOTAL += 1
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} -- {detail}")


def auth(email, password):
    """Get access token."""
    r = requests.post(f"{BASE}/users/auth/login/", json={
        "email": email, "password": password,
    })
    if r.status_code == 200:
        return r.json()["access"]
    return None


def h(token):
    """Auth header."""
    return {"Authorization": f"Bearer {token}"}


# --- LOGIN -------------------------------------------------------
print("\n=== Login ===")
admin_token = auth("admin@acme.com", "SecurePass1234")
if not admin_token:
    admin_token = auth("admin@acme.com", "NewSecure12345")
test("Admin login", admin_token is not None, "Could not login")

dev_token = auth("dev@acme.com", "DevPass12345")
if not dev_token:
    print("  [INFO] dev@acme.com not found, will create one")

if not admin_token:
    print("\n[ERROR] Cannot proceed without admin token.")
    sys.exit(1)


# --- 1. PROJECT CREATE -> LOG ------------------------------------
print("\n=== Project Activity Logs ===")

r = requests.post(f"{BASE}/projects/", json={
    "name": "Log Test Project",
    "description": "Testing activity logs",
}, headers=h(admin_token))
test("Create project", r.status_code == 201, f"{r.status_code} {r.text[:100]}")
project_id = r.json().get("id") if r.status_code == 201 else None

# Check activity log for project create
r = requests.get(f"{BASE}/activity/?entity_type=project&entity_id={project_id}", headers=h(admin_token))
test("Activity log: project created", r.status_code == 200, f"{r.status_code}")
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 1 entry (create)", len(results) == 1, f"got {len(results)}")
    if results:
        test("Action is 'create'", results[0]["action"] == "create", f"got {results[0]['action']}")
        test("Changes has project name", results[0]["changes"].get("name") == "Log Test Project",
             f"got {results[0]['changes']}")
        test("User info present", results[0]["user"] is not None and "full_name" in results[0]["user"])


# --- 2. PROJECT UPDATE -> LOG ------------------------------------
r = requests.patch(f"{BASE}/projects/{project_id}/", json={
    "name": "Log Test Project Updated",
}, headers=h(admin_token))
test("Update project", r.status_code == 200, f"{r.status_code} {r.text[:100]}")

r = requests.get(f"{BASE}/activity/?entity_type=project&entity_id={project_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 2 entries (create + update)", len(results) == 2, f"got {len(results)}")
    # Latest first (ordered by -created_at)
    update_log = results[0]
    test("Action is 'update'", update_log["action"] == "update", f"got {update_log['action']}")
    test("Changes has old/new name", "name" in update_log["changes"] and "old" in update_log["changes"]["name"],
         f"got {update_log['changes']}")


# --- 3. PROJECT ARCHIVE -> LOG -----------------------------------
r = requests.delete(f"{BASE}/projects/{project_id}/", headers=h(admin_token))
test("Archive project", r.status_code == 200, f"{r.status_code}")

r = requests.get(f"{BASE}/activity/?entity_type=project&entity_id={project_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 3 entries (create + update + archive)", len(results) == 3, f"got {len(results)}")
    archive_log = results[0]
    test("Action is 'archive'", archive_log["action"] == "archive", f"got {archive_log['action']}")


# --- 4. TASK ACTIVITY LOGS ---------------------------------------
print("\n=== Task Activity Logs ===")

# Create a fresh project for tasks
r = requests.post(f"{BASE}/projects/", json={
    "name": "Task Log Project",
}, headers=h(admin_token))
task_project_id = r.json().get("id") if r.status_code == 201 else None

# Create task
r = requests.post(f"{BASE}/tasks/", json={
    "project": task_project_id,
    "title": "Activity Log Task",
    "priority": "high",
}, headers=h(admin_token))
test("Create task", r.status_code == 201, f"{r.status_code} {r.text[:100]}")
task_id = r.json().get("id") if r.status_code == 201 else None

# Check task create log
r = requests.get(f"{BASE}/activity/?entity_type=task&entity_id={task_id}", headers=h(admin_token))
test("Activity log: task created", r.status_code == 200)
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 1 entry (create)", len(results) == 1, f"got {len(results)}")
    if results:
        test("Action is 'create'", results[0]["action"] == "create")
        test("Changes has title", results[0]["changes"].get("title") == "Activity Log Task")
        test("Changes has priority", results[0]["changes"].get("priority") == "high")


# --- 5. TASK STATUS UPDATE -> LOG --------------------------------
r = requests.patch(f"{BASE}/tasks/{task_id}/", json={
    "status": "in_progress",
}, headers=h(admin_token))
test("Update task status", r.status_code == 200, f"{r.status_code}")

r = requests.get(f"{BASE}/activity/?entity_type=task&entity_id={task_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 2 entries", len(results) == 2, f"got {len(results)}")
    status_log = results[0]
    test("Action is 'update'", status_log["action"] == "update", f"got {status_log['action']}")
    test("Status change: old=todo, new=in_progress",
         status_log["changes"].get("status", {}).get("old") == "todo"
         and status_log["changes"].get("status", {}).get("new") == "in_progress",
         f"got {status_log['changes']}")


# --- 6. TASK ASSIGN -> LOG ---------------------------------------
# Get admin user id
r = requests.get(f"{BASE}/users/me/", headers=h(admin_token))
admin_user_id = r.json().get("id") if r.status_code == 200 else None

r = requests.patch(f"{BASE}/tasks/{task_id}/", json={
    "assigned_to": admin_user_id,
}, headers=h(admin_token))
test("Assign task", r.status_code == 200, f"{r.status_code}")

r = requests.get(f"{BASE}/activity/?entity_type=task&entity_id={task_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 3 entries", len(results) == 3, f"got {len(results)}")
    assign_log = results[0]
    test("Action is 'assign'", assign_log["action"] == "assign", f"got {assign_log['action']}")
    test("Assigned_to has old/new", "assigned_to" in assign_log["changes"],
         f"got {assign_log['changes']}")


# --- 7. TASK DELETE -> LOG ----------------------------------------
r = requests.delete(f"{BASE}/tasks/{task_id}/", headers=h(admin_token))
test("Delete task", r.status_code == 200, f"{r.status_code}")

r = requests.get(f"{BASE}/activity/?entity_type=task&entity_id={task_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 4 entries", len(results) == 4, f"got {len(results)}")
    delete_log = results[0]
    test("Action is 'delete'", delete_log["action"] == "delete", f"got {delete_log['action']}")


# --- 8. USER ACTIVITY LOGS ---------------------------------------
print("\n=== User Activity Logs ===")

# Create user
r = requests.post(f"{BASE}/users/", json={
    "email": "logtest@acme.com",
    "password": "LogTest12345",
    "full_name": "Log Test User",
    "role": "member",
}, headers=h(admin_token))
test("Create user", r.status_code == 201, f"{r.status_code} {r.text[:100]}")
new_user_id = r.json().get("id") if r.status_code == 201 else None

# Check user create log
r = requests.get(f"{BASE}/activity/?entity_type=user&entity_id={new_user_id}", headers=h(admin_token))
test("Activity log: user created", r.status_code == 200)
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 1 entry (create)", len(results) == 1, f"got {len(results)}")
    if results:
        test("Action is 'create'", results[0]["action"] == "create")
        test("Changes has email (no password)", "email" in results[0]["changes"] and "password" not in results[0]["changes"])


# --- 9. USER DEACTIVATE -> LOG -----------------------------------
r = requests.delete(f"{BASE}/users/{new_user_id}/", headers=h(admin_token))
test("Deactivate user", r.status_code == 200, f"{r.status_code}")

r = requests.get(f"{BASE}/activity/?entity_type=user&entity_id={new_user_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Log has 2 entries (create + deactivate)", len(results) == 2, f"got {len(results)}")
    deactivate_log = results[0]
    test("Action is 'deactivate'", deactivate_log["action"] == "deactivate", f"got {deactivate_log['action']}")
    test("Changes: is_active old=true new=false",
         deactivate_log["changes"].get("is_active", {}).get("new") == False,
         f"got {deactivate_log['changes']}")


# --- 10. FILTER TESTS --------------------------------------------
print("\n=== Activity Log Filters ===")

# Filter by entity_type only
r = requests.get(f"{BASE}/activity/?entity_type=task", headers=h(admin_token))
test("Filter by entity_type=task", r.status_code == 200)
if r.status_code == 200:
    results = r.json().get("results", [])
    all_task = all(log["entity_type"] == "task" for log in results)
    test("All results are task type", all_task, f"found non-task entries")

# Filter by action
r = requests.get(f"{BASE}/activity/?action=create", headers=h(admin_token))
test("Filter by action=create", r.status_code == 200)
if r.status_code == 200:
    results = r.json().get("results", [])
    all_create = all(log["action"] == "create" for log in results)
    test("All results are create action", all_create)

# Get all logs (no filter)
r = requests.get(f"{BASE}/activity/", headers=h(admin_token))
test("Get all activity logs", r.status_code == 200)
if r.status_code == 200:
    data = r.json()
    test("Response has count", "count" in data)
    test("Response has results", "results" in data)
    test("Total logs >= 9", data["count"] >= 9, f"got {data['count']}")

# Unauthenticated access
r = requests.get(f"{BASE}/activity/")
test("Unauthenticated -> 401", r.status_code == 401)


# --- DB VERIFICATION ---------------------------------------------
print("\n=== DB Verification ===")

# Verify logs match DB by checking specific entity
r = requests.get(f"{BASE}/activity/?entity_type=project&entity_id={project_id}", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    test("Project logs in correct order (newest first)",
         len(results) == 3
         and results[0]["action"] == "archive"
         and results[1]["action"] == "update"
         and results[2]["action"] == "create",
         f"got actions: {[r['action'] for r in results]}")

# Verify each log has required fields
r = requests.get(f"{BASE}/activity/", headers=h(admin_token))
if r.status_code == 200:
    results = r.json().get("results", [])
    if results:
        log = results[0]
        test("Log has 'id' field", "id" in log)
        test("Log has 'action' field", "action" in log)
        test("Log has 'entity_type' field", "entity_type" in log)
        test("Log has 'entity_id' field", "entity_id" in log)
        test("Log has 'user' field", "user" in log)
        test("Log has 'changes' field", "changes" in log)
        test("Log has 'created_at' field", "created_at" in log)


# --- SUMMARY ------------------------------------------------------
print(f"\n{'='*50}")
print(f"  Phase 3 Results: {PASS}/{TOTAL} passed", end="")
if FAIL:
    print(f" ({FAIL} failed)")
else:
    print(" -- ALL PASSED!")
print(f"{'='*50}\n")

sys.exit(0 if FAIL == 0 else 1)
