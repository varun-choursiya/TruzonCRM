from datetime import date


def _minimal_png_bytes() -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def test_lead_crud_duplicate_phone_and_customer_conversion(client, owner_headers):
    # Create lead
    r1 = client.post(
        "/api/v1/leads",
        json={
            "customer_name": "Lakhan Chauhan",
            "phone": "9111623955",
            "required_kw": 3,
            "area": "Indore",
            "chance_text": "50-60",
            "progress_notes": "He will give a call when he is available at home",
        },
        headers=owner_headers,
    )
    assert r1.status_code == 201, r1.text
    lead = r1.json()
    assert lead["chance_text"] == "50-60"
    assert lead["chance_min"] == 50
    assert lead["chance_max"] == 60

    # Duplicate phone blocked unless allow_duplicate_phone=True
    dup = client.post(
        "/api/v1/leads",
        json={
            "customer_name": "Lakhan Chauhan Second Site",
            "phone": "+91 91116 23955",
            "required_kw": 5,
        },
        headers=owner_headers,
    )
    assert dup.status_code == 409

    dup_allowed = client.post(
        "/api/v1/leads",
        json={
            "customer_name": "Lakhan Chauhan Commercial",
            "phone": "9111623955",
            "required_kw": 10,
            "allow_duplicate_phone": True,
        },
        headers=owner_headers,
    )
    assert dup_allowed.status_code == 201

    # Convert to customer
    conv = client.post(
        f"/api/v1/leads/{lead['id']}/convert",
        json={"notes": "Signed solar agreement"},
        headers=owner_headers,
    )
    assert conv.status_code == 200
    customer = conv.json()
    assert customer["customer_code"].startswith("TRZ-CUS-")

    # Follow-up creation via Send to Follow-up
    fu = client.post(
        f"/api/v1/leads/{lead['id']}/send-to-followup",
        json={"notes": "Contacted — meeting scheduled"},
        headers=owner_headers,
    )
    assert fu.status_code == 201
    fu_data = fu.json()
    assert fu_data["status"] == "pending"

    # Move follow-up to Customer (quotation/visit)
    cust2 = client.post(
        f"/api/v1/follow-ups/{fu_data['id']}/move-to-customer",
        json={"quotation_sent": True, "site_visit_done": True, "notes": "Quotation sent"},
        headers=owner_headers,
    )
    assert cust2.status_code == 200
    assert cust2.json()["quotation_sent"] is True
    assert cust2.json()["site_visit_done"] is True

    # Shift customer to Completed/Progress once solar is installed
    shifted = client.post(
        f"/api/v1/customers/{cust2.json()['id']}/shift-to-progress",
        json={"project_status": "completed", "work_type": "installation", "notes": "Installed"},
        headers=owner_headers,
    )
    assert shifted.status_code == 201
    assert shifted.json()["work_type"] == "installation"


def test_attendance_selfie_gps_and_duplicate_prevention(client, employee_headers):
    files = {"selfie": ("selfie.png", _minimal_png_bytes(), "image/png")}
    form = {
        "latitude": "22.7196",
        "longitude": "75.8577",
        "gps_accuracy_meters": "210.5",
        "notes": "Morning field check-in",
    }
    res = client.post("/api/v1/attendance/check-in", data=form, files=files, headers=employee_headers)
    assert res.status_code == 201, res.text
    att = res.json()
    assert att["verification_status"] == "flagged"
    assert "low_gps_accuracy_over_150m" in att["suspicious_flags"]

    # Retrieve selfie from protected endpoint
    img_res = client.get(att["selfie_url"], headers=employee_headers)
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/png"

    # Duplicate check-in on same date rejected
    files2 = {"selfie": ("selfie.png", _minimal_png_bytes(), "image/png")}
    dup = client.post("/api/v1/attendance/check-in", data=form, files=files2, headers=employee_headers)
    assert dup.status_code == 409


def test_travel_odometer_and_historical_petrol_reimbursement(client, owner_headers, employee_headers):
    # Evening < Morning must fail validation
    bad_travel = client.post(
        "/api/v1/travel",
        json={
            "travel_date": "2026-11-28",
            "morning_odometer": 3550,
            "evening_odometer": 3500,
        },
        headers=employee_headers,
    )
    assert bad_travel.status_code == 422

    # Admin configures petrol rate effective 2026-11-01 (no hardcoded rate!)
    rate_res = client.post(
        "/api/v1/petrol/rates",
        json={"rate_per_km": 4.5, "effective_from": "2026-11-01", "policy_notes": "Nov policy"},
        headers=owner_headers,
    )
    assert rate_res.status_code == 201

    # Employee submits valid travel log
    ok_travel = client.post(
        "/api/v1/travel",
        json={
            "travel_date": "2026-11-28",
            "morning_odometer": 3509,
            "evening_odometer": 3548,
        },
        headers=employee_headers,
    )
    assert ok_travel.status_code == 201
    tlog = ok_travel.json()
    assert tlog["calculated_distance_km"] == 39

    # Owner approves travel -> auto-creates pending unpaid reimbursement at 4.50/km = 175.50
    app_res = client.post(
        f"/api/v1/travel/{tlog['id']}/approval",
        json={"decision": "approved"},
        headers=owner_headers,
    )
    assert app_res.status_code == 200

    claims = client.get("/api/v1/petrol/reimbursements", headers=owner_headers).json()
    assert len(claims) == 1
    claim = claims[0]
    assert float(claim["rate_per_km_snapshot"]) == 4.5
    assert float(claim["amount"]) == 175.50
    assert claim["approval_status"] == "pending"
    assert claim["payment_status"] == "unpaid"

    # Update global rate effective 2026-12-01 -> old claim MUST NOT change
    client.post(
        "/api/v1/petrol/rates",
        json={"rate_per_km": 6.0, "effective_from": "2026-12-01"},
        headers=owner_headers,
    )

    # Approve claim -> MUST remain unpaid until explicitly marked paid!
    c_app = client.post(
        f"/api/v1/petrol/reimbursements/{claim['id']}/approval",
        json={"decision": "approved"},
        headers=owner_headers,
    )
    assert c_app.status_code == 200
    assert c_app.json()["approval_status"] == "approved"
    assert c_app.json()["payment_status"] == "unpaid"
    assert float(c_app.json()["amount"]) == 175.50

    # Mark paid explicitly
    paid = client.post(
        f"/api/v1/petrol/reimbursements/{claim['id']}/pay",
        json={"payment_reference": "UTR-998877"},
        headers=owner_headers,
    )
    assert paid.status_code == 200
    assert paid.json()["payment_status"] == "paid"

    # Dashboard uses real DB counts
    dash = client.get("/api/v1/dashboard/summary", headers=owner_headers)
    assert dash.status_code == 200
    assert float(dash.json()["petrol_reimbursement_paid_amount"]) == 175.50
    assert "estimated_travel_petrol_amount" in dash.json()
