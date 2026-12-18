from pathlib import Path


EXCEL_PATH = Path(r"E:\SolarCRM\data\Customers Dataaaa.xlsx")


def test_real_workbook_five_sheets_import_and_duplicate_protection(client, owner_headers):
    assert EXCEL_PATH.exists(), "Company Excel workbook must exist for import test"

    with EXCEL_PATH.open("rb") as f:
        upload = client.post(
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
    assert upload.status_code == 200, upload.text
    up_data = upload.json()
    batch_id = up_data["batch_id"]
    sheet_names = [w["name"] for w in up_data["worksheets"]]
    assert len(sheet_names) == 5

    # Preview and confirm each worksheet using suggested module and column mapping
    for ws in up_data["worksheets"]:
        preview = client.get(
            f"/api/v1/imports/{batch_id}/preview",
            params={"worksheet_name": ws["name"]},
            headers=owner_headers,
        )
        assert preview.status_code == 200, preview.text
        pdata = preview.json()

        validate = client.post(
            f"/api/v1/imports/{batch_id}/validate",
            json={
                "worksheet_name": ws["name"],
                "target_module": pdata["suggested_module"],
                "header_row_index": pdata["header_row_index"],
                "column_mapping": pdata["suggested_mapping"],
            },
            headers=owner_headers,
        )
        assert validate.status_code == 200, validate.text

        # Confirm in a fresh batch per worksheet so batch history tracks each sheet
        with EXCEL_PATH.open("rb") as f2:
            b_resp = client.post(
                "/api/v1/imports/upload",
                files={
                    "file": (
                        "Customers Dataaaa.xlsx",
                        f2.read(),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
                headers=owner_headers,
            )
        b_id = b_resp.json()["batch_id"]
        confirm = client.post(
            f"/api/v1/imports/{b_id}/confirm",
            json={
                "worksheet_name": ws["name"],
                "target_module": pdata["suggested_module"],
                "header_row_index": pdata["header_row_index"],
                "column_mapping": pdata["suggested_mapping"],
                "skip_duplicates": True,
                "import_review_rows": True,
                "auto_link_lead_and_followup": True,
                "default_work_type": "installation",
            },
            headers=owner_headers,
        )
        assert confirm.status_code == 200, confirm.text
        cdata = confirm.json()
        assert cdata["imported_rows"] > 0

        # Re-importing the exact same sheet must detect 100% duplicates and import 0
        with EXCEL_PATH.open("rb") as f3:
            b_resp2 = client.post(
                "/api/v1/imports/upload",
                files={
                    "file": (
                        "Customers Dataaaa.xlsx",
                        f3.read(),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
                headers=owner_headers,
            )
        b_id2 = b_resp2.json()["batch_id"]
        reconfirm = client.post(
            f"/api/v1/imports/{b_id2}/confirm",
            json={
                "worksheet_name": ws["name"],
                "target_module": pdata["suggested_module"],
                "header_row_index": pdata["header_row_index"],
                "column_mapping": pdata["suggested_mapping"],
                "skip_duplicates": True,
                "import_review_rows": True,
            },
            headers=owner_headers,
        )
        assert reconfirm.status_code == 200
        assert reconfirm.json()["imported_rows"] == 0
        assert reconfirm.json()["duplicate_rows"] > 0

        # Download error/review CSV report
        err_csv = client.get(f"/api/v1/imports/{b_id}/errors.csv", headers=owner_headers)
        assert err_csv.status_code == 200
        assert "Row Number" in err_csv.text

    # Verify imported data across modules (cross-linked Lead + Follow-up + Installation)
    followups = client.get("/api/v1/follow-ups?page_size=200", headers=owner_headers).json()
    # 41 from Follow-upp + December rows that have progress notes
    assert followups["total"] >= 50
    assert any(f["lead_id"] is not None for f in followups["items"])

    leads = client.get("/api/v1/leads?page_size=200", headers=owner_headers).json()
    # Deduplicated & linked across Follow-upp, December, Progess
    assert leads["total"] >= 55
    # Verify range chance text preserved (e.g., 50-60)
    assert any(
        l["chance_text"] == "50-60" and l["chance_min"] == 50 and l["chance_max"] == 60
        for l in leads["items"]
    )

    travels = client.get("/api/v1/travel", headers=owner_headers).json()
    assert len(travels) == 7
    assert any(t["has_distance_discrepancy"] for t in travels)
    assert any(t["is_zero_reading"] for t in travels)

    works = client.get("/api/v1/completed-work", headers=owner_headers).json()
    assert works["total"] == 2
    assert all(w["work_type"] == "installation" for w in works["items"])
    assert all(w["lead_id"] is not None for w in works["items"])
