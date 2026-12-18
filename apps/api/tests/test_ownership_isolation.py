from pathlib import Path
from app.core.security import create_access_token, hash_password
from app.models.user import ApprovalStatus, User, UserRole

EXCEL_PATH = Path(r"E:\SolarCRM\data\Customers Dataaaa.xlsx")


def test_employee_only_sees_own_created_and_xlsx_data_while_owner_sees_all(
    client, test_env, owner_headers, employee_headers
):
    TestingSessionLocal, _ = test_env
    # Create a second approved employee to verify isolation between employees too
    with TestingSessionLocal() as db:
        owner = db.query(User).filter(User.role == UserRole.OWNER.value).first()
        emp2 = User(
            organization_id=owner.organization_id,
            email="emp2@truzonsolar.com",
            full_name="Field Executive Two",
            phone="9876543211",
            password_hash=hash_password("Employee@123"),
            role=UserRole.EMPLOYEE.value,
            approval_status=ApprovalStatus.APPROVED.value,
            is_active=True,
            employee_code="TRZ-0003",
        )
        db.add(emp2)
        db.commit()
        db.refresh(emp2)
        emp2_headers = {
            "Authorization": f"Bearer {create_access_token(user_id=emp2.id, organization_id=emp2.organization_id, role=emp2.role)}"
        }

    # 1. Owner uploads Excel workbook ('Follow-upp' and 'Done')
    with EXCEL_PATH.open("rb") as f:
        up = client.post(
            "/api/v1/imports/upload",
            files={
                "file": (
                    "Customers Dataaaa.xlsx",
                    f.read(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            headers=owner_headers,
        )
    assert up.status_code == 200
    owner_batch_id = up.json()["batch_id"]
    fu_sheet = next(w for w in up.json()["worksheets"] if "follow" in w["name"].lower())
    prev = client.get(
        f"/api/v1/imports/{owner_batch_id}/preview",
        params={"worksheet_name": fu_sheet["name"]},
        headers=owner_headers,
    ).json()
    confirm = client.post(
        f"/api/v1/imports/{owner_batch_id}/confirm",
        json={
            "worksheet_name": fu_sheet["name"],
            "target_module": prev["suggested_module"],
            "header_row_index": prev["header_row_index"],
            "column_mapping": prev["suggested_mapping"],
        },
        headers=owner_headers,
    )
    assert confirm.status_code == 200
    assert confirm.json()["imported_rows"] > 0

    # Owner also creates a lead
    owner_lead = client.post(
        "/api/v1/leads",
        json={"customer_name": "Owner Direct Lead", "phone": "9000011111", "required_kw": 5},
        headers=owner_headers,
    )
    assert owner_lead.status_code == 201

    # 2. Employee 1 MUST NOT see Owner's imported follow-ups, Owner's lead, or Owner's import batches
    emp1_dash = client.get("/api/v1/dashboard/summary", headers=employee_headers).json()
    assert emp1_dash["scoped_to_user"] is True
    assert emp1_dash["total_leads"] == 0
    assert emp1_dash["active_follow_ups"] == 0

    assert client.get("/api/v1/leads", headers=employee_headers).json()["total"] == 0
    assert client.get("/api/v1/follow-ups", headers=employee_headers).json()["total"] == 0
    assert len(client.get("/api/v1/imports/batches", headers=employee_headers).json()) == 0
    assert client.get(f"/api/v1/leads/{owner_lead.json()['id']}", headers=employee_headers).status_code == 403

    # 3. Employee 1 creates own lead and uploads their own Excel sheet
    emp1_lead = client.post(
        "/api/v1/leads",
        json={"customer_name": "Emp1 Own Lead", "phone": "9111122222", "required_kw": 3},
        headers=employee_headers,
    )
    assert emp1_lead.status_code == 201

    with EXCEL_PATH.open("rb") as f2:
        emp_up = client.post(
            "/api/v1/imports/upload",
            files={
                "file": (
                    "Customers Dataaaa.xlsx",
                    f2.read(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            headers=employee_headers,
        )
    assert emp_up.status_code == 200
    emp_batch_id = emp_up.json()["batch_id"]
    done_sheet = next(w for w in emp_up.json()["worksheets"] if "done" in w["name"].lower())
    done_prev = client.get(
        f"/api/v1/imports/{emp_batch_id}/preview",
        params={"worksheet_name": done_sheet["name"]},
        headers=employee_headers,
    ).json()
    emp_confirm = client.post(
        f"/api/v1/imports/{emp_batch_id}/confirm",
        json={
            "worksheet_name": done_sheet["name"],
            "target_module": done_prev["suggested_module"],
            "header_row_index": done_prev["header_row_index"],
            "column_mapping": done_prev["suggested_mapping"],
        },
        headers=employee_headers,
    )
    assert emp_confirm.status_code == 200
    assert emp_confirm.json()["imported_rows"] == 2

    # Employee 1 sees ONLY their 1 lead and 2 completed works, NOT Owner's data
    emp1_leads = client.get("/api/v1/leads", headers=employee_headers).json()
    assert emp1_leads["total"] == 1
    assert emp1_leads["items"][0]["customer_name"] == "Emp1 Own Lead"
    assert client.get("/api/v1/completed-work", headers=employee_headers).json()["total"] == 2
    assert client.get("/api/v1/follow-ups", headers=employee_headers).json()["total"] == 0

    # Employee 2 sees 0 (isolated from both Owner and Employee 1)
    assert client.get("/api/v1/leads", headers=emp2_headers).json()["total"] == 0
    assert client.get("/api/v1/completed-work", headers=emp2_headers).json()["total"] == 0

    # 4. Owner sees ALL leads (Owner's Follow-upp leads + Owner Direct Lead + Emp1) AND knows who owns each record
    owner_leads = client.get("/api/v1/leads?page_size=200", headers=owner_headers).json()
    assert owner_leads["total"] >= 43
    creators = {l["customer_name"]: l["created_by_name"] for l in owner_leads["items"]}
    assert creators["Owner Direct Lead"] == "Truzon Owner"
    assert creators["Emp1 Own Lead"] == "Field Executive One"

    owner_dash = client.get("/api/v1/dashboard/summary", headers=owner_headers).json()
    assert owner_dash["scoped_to_user"] is False
    assert owner_dash["total_leads"] >= 43
    breakdown_map = {b["user_name"]: b for b in owner_dash["owner_breakdown"]}
    assert breakdown_map["Truzon Owner"]["leads_count"] >= 42
    assert breakdown_map["Field Executive One"]["leads_count"] == 1
    assert breakdown_map["Field Executive One"]["completed_work_count"] == 2
