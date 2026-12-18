def test_public_signup_approval_and_login_flow(client, owner_headers):
    # 1. Public registration creates pending employee even if client tries to sneak role=admin
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Rohan Verma",
            "email": "rohan@truzonsolar.com",
            "phone": "9988776655",
            "password": "Password@123",
            "role": "admin",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["role"] == "employee"
    assert data["approval_status"] == "pending"
    user_id = data["id"]

    # 2. Pending employee cannot log in
    login_pending = client.post(
        "/api/v1/auth/login",
        json={"email": "rohan@truzonsolar.com", "password": "Password@123"},
    )
    assert login_pending.status_code == 403
    assert login_pending.json()["detail"] == "ACCOUNT_PENDING_APPROVAL"

    # 3. Unauthenticated user cannot access protected CRM routes
    unauth = client.get("/api/v1/leads")
    assert unauth.status_code == 401

    # 4. Owner sees pending employee and approves
    pending_list = client.get("/api/v1/employees/pending", headers=owner_headers)
    assert pending_list.status_code == 200
    assert any(u["id"] == user_id for u in pending_list.json())

    approve = client.post(
        f"/api/v1/employees/{user_id}/approval",
        json={"decision": "approved", "role": "employee"},
        headers=owner_headers,
    )
    assert approve.status_code == 200
    assert approve.json()["approval_status"] == "approved"
    assert approve.json()["employee_code"].startswith("TRZ-")

    # 5. Approved employee can now log in and access CRM
    login_ok = client.post(
        "/api/v1/auth/login",
        json={"email": "rohan@truzonsolar.com", "password": "Password@123"},
    )
    assert login_ok.status_code == 200
    emp_token = login_ok.json()["access_token"]
    emp_headers = {"Authorization": f"Bearer {emp_token}"}

    me = client.get("/api/v1/auth/me", headers=emp_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "rohan@truzonsolar.com"

    # 6. Employee cannot approve users or access admin audit logs
    forbidden_admin = client.get("/api/v1/admin/audit-logs", headers=emp_headers)
    assert forbidden_admin.status_code == 403
    forbidden_pending = client.get("/api/v1/employees/pending", headers=emp_headers)
    assert forbidden_pending.status_code == 403


def test_rejected_user_cannot_login(client, owner_headers):
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Test Reject",
            "email": "reject@truzonsolar.com",
            "phone": "9123456780",
            "password": "Password@123",
        },
    )
    user_id = resp.json()["id"]

    rej = client.post(
        f"/api/v1/employees/{user_id}/approval",
        json={"decision": "rejected", "rejection_reason": "Not on roster"},
        headers=owner_headers,
    )
    assert rej.status_code == 200
    assert rej.json()["approval_status"] == "rejected"

    login_rej = client.post(
        "/api/v1/auth/login",
        json={"email": "reject@truzonsolar.com", "password": "Password@123"},
    )
    assert login_rej.status_code == 403
    assert login_rej.json()["detail"] == "ACCOUNT_REJECTED"
