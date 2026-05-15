import frappe
import json

def log(msg):
    print(msg)

def add_custom_field(dt, fieldname, label, after, read_only=False):
    exists = frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname})
    if exists:
        log(f"  ✔ Already exists  →  {dt}.{fieldname}")
        return False
    doc = frappe.get_doc({
        "doctype": "Custom Field",
        "dt": dt,
        "label": label,
        "fieldname": fieldname,
        "fieldtype": "Check",
        "default": "0",
        "read_only": 1 if read_only else 0,
        "insert_after": after,
        "in_list_view": 0,
        "in_standard_filter": 1 if not read_only else 0,
    })
    doc.insert(ignore_permissions=True)
    log(f"  ✔ Created          →  {dt}.{fieldname}")
    return True

def setup_custom_fields():
    log("\n── STEP 1/2/3 : Custom Fields ───────────────────────────────────")
    add_custom_field("Item", "gst_applicable", "GST Applicable", "item_group", False)
    add_custom_field("Sales Invoice Item", "gst_applicable", "GST Applicable", "item_code", True)
    add_custom_field("POS Invoice Item", "gst_applicable", "GST Applicable", "item_code", True)

def _gst_copy_script():
    return """
unique_codes = list({row.item_code for row in doc.items if row.item_code})
if unique_codes:
    rows = frappe.get_all("Item", filters={"name": ["in", unique_codes]}, fields=["name", "gst_applicable"])
    gst_map = {r.name: r.gst_applicable for r in rows}
else:
    gst_map = {}
for row in doc.items:
    row.gst_applicable = gst_map.get(row.item_code, 0)
"""

def setup_server_script():
    log("\n── STEP 4 : Server Scripts ──────────────────────────────────────")
    for doctype, sname in [("Sales Invoice", "CT Copy GST Flag - Sales Invoice"), ("POS Invoice", "CT Copy GST Flag - POS Invoice")]:
        if frappe.db.exists("Server Script", sname):
            frappe.delete_doc("Server Script", sname, ignore_permissions=True)
            log(f"  ↺ Recreating      →  {sname}")
        else:
            log(f"  ✔ Creating        →  {sname}")
        frappe.get_doc({
            "doctype": "Server Script",
            "name": sname,
            "script_type": "DocType Event",
            "reference_doctype": doctype,
            "doctype_event": "Before Save",
            "enabled": 1,
            "script": _gst_copy_script(),
        }).insert(ignore_permissions=True)

def setup_report():
    log("\n── STEP 5 : Script Report ───────────────────────────────────────")
    REPORT_NAME = "GST Item Sales Summary"
    report_script = '''
import frappe
from frappe import _
from frappe.utils import getdate, today, get_first_day, nowdate
from datetime import timedelta, date

def execute(filters=None):
    filters = filters or {}
    columns = [
        {"label": _("Item Code"),    "fieldname": "item_code",  "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Item Name"),    "fieldname": "item_name",  "fieldtype": "Data",                    "width": 200},
        {"label": _("Qty Sold"),     "fieldname": "qty",        "fieldtype": "Float",                   "width": 100},
        {"label": _("Avg Rate"),     "fieldname": "rate",       "fieldtype": "Currency",                "width": 110},
        {"label": _("Total Amount"), "fieldname": "amount",     "fieldtype": "Currency",                "width": 130},
    ]
    preset = filters.get("date_preset") or "today"
    today_date = getdate(today())
    if preset == "today":
        from_date = to_date = today_date
    elif preset == "this_week":
        from_date = today_date - timedelta(days=today_date.weekday())
        to_date = today_date
    elif preset == "this_month":
        from_date = getdate(get_first_day(today_date))
        to_date = today_date
    else:
        from_date = getdate(filters.get("from_date") or today_date)
        to_date   = getdate(filters.get("to_date")   or today_date)
    data = frappe.db.sql("""
        SELECT pii.item_code, pii.item_name,
               SUM(pii.qty) AS qty, AVG(pii.rate) AS rate, SUM(pii.amount) AS amount
        FROM `tabPOS Invoice Item` pii
        INNER JOIN `tabPOS Invoice` pi ON pi.name = pii.parent
        WHERE pi.docstatus = 1
          AND pi.posting_date BETWEEN %(from_date)s AND %(to_date)s
          AND pii.gst_applicable = 1
        GROUP BY pii.item_code, pii.item_name
        ORDER BY amount DESC
    """, {"from_date": from_date, "to_date": to_date}, as_dict=True)
    if data:
        data.append({
            "item_code": "", "item_name": "── TOTAL ──",
            "qty": sum(r.qty or 0 for r in data),
            "rate": None,
            "amount": sum(r.amount or 0 for r in data),
        })
    return columns, data
'''
    filters_json = json.dumps({"filters": [
        {"fieldname": "date_preset", "label": "Date Range", "fieldtype": "Select",
         "options": "today\nthis_week\nthis_month\ncustom", "default": "today"},
        {"fieldname": "from_date", "label": "From Date", "fieldtype": "Date",
         "depends_on": "eval:doc.date_preset=='custom'"},
        {"fieldname": "to_date",   "label": "To Date",   "fieldtype": "Date",
         "depends_on": "eval:doc.date_preset=='custom'"},
    ]})
    if frappe.db.exists("Report", REPORT_NAME):
        doc = frappe.get_doc("Report", REPORT_NAME)
        log(f"  ↺ Updating        →  {REPORT_NAME}")
    else:
        doc = frappe.new_doc("Report")
        doc.report_name = REPORT_NAME
        log(f"  ✔ Creating        →  {REPORT_NAME}")
    doc.update({
        "ref_doctype": "POS Invoice",
        "report_type": "Script Report",
        "is_standard": "No",
        "module": "Accounts",
        "report_script": report_script,
        "json": filters_json,
    })
    doc.save(ignore_permissions=True)

def setup_stock_settings():
    log("\n── STEP 6 : Stock Settings ──────────────────────────────────────")
    frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 0)
    log("  ✔ Negative stock   →  BLOCKED")

def execute():
    print("\n" + "=" * 60)
    print("  CITY TRADER — GST SYSTEM SETUP")
    print("=" * 60)
    setup_custom_fields()
    setup_server_script()
    setup_report()
    setup_stock_settings()
    frappe.db.commit()
    frappe.clear_cache()
    print("\n" + "=" * 60)
    print("  SETUP COMPLETE ✔")
    print("=" * 60)
    print("""
  Item master        → GST Applicable checkbox added
  POS Invoice rows   → GST flag auto-copied
  Sales Invoice rows → GST flag auto-copied
  Negative stock     → BLOCKED
  Report             → Accounts > GST Item Sales Summary
""")
