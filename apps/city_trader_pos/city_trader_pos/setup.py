import frappe
from frappe import _

ROLES = {
    "CT Store Owner": {
        "desk_access": 1,
        "doctypes": [
            ("POS Invoice",        1,1,1,0,1),
            ("POS Opening Entry",  1,1,1,0,1),
            ("POS Closing Entry",  1,1,1,0,1),
            ("Sales Invoice",      1,1,1,0,1),
            ("Stock Entry",        1,1,1,0,1),
            ("Purchase Receipt",   1,1,1,0,1),
            ("Item",               1,1,1,0,0),
            ("Item Price",         1,1,1,0,0),
            ("Customer",           1,1,1,0,0),
            ("Supplier",           1,1,1,0,0),
            ("Bin",                1,0,0,0,0),
            ("Warehouse",          1,0,0,0,0),
            ("Report",             1,0,0,0,0),
            ("POS Profile",        1,1,1,0,0),
            ("Payment Entry",      1,1,0,0,0),
            ("UOM",                1,0,0,0,0),
        ]
    },
    "CT Manager": {
        "desk_access": 1,
        "doctypes": [
            ("POS Invoice",        1,1,1,0,1),
            ("POS Opening Entry",  1,1,1,0,1),
            ("POS Closing Entry",  1,1,1,0,1),
            ("Sales Invoice",      1,1,0,0,0),
            ("Stock Entry",        1,1,1,0,1),
            ("Purchase Receipt",   1,1,1,0,1),
            ("Item",               1,0,0,0,0),
            ("Item Price",         1,0,0,0,0),
            ("Customer",           1,1,1,0,0),
            ("Bin",                1,0,0,0,0),
            ("Warehouse",          1,0,0,0,0),
            ("POS Profile",        1,0,0,0,0),
            ("Payment Entry",      1,0,0,0,0),
            ("UOM",                1,0,0,0,0),
        ]
    },
    "CT Cashier": {
        "desk_access": 1,
        "doctypes": [
            ("POS Invoice",        1,1,1,0,1),
            ("POS Opening Entry",  1,1,1,0,1),
            ("POS Closing Entry",  1,1,1,0,1),
            ("Sales Invoice",      1,1,0,0,0),
            ("Customer",           1,1,1,0,0),
            ("Item",               1,0,0,0,0),
            ("Item Price",         1,0,0,0,0),
            ("Bin",                1,0,0,0,0),
            ("POS Profile",        1,0,0,0,0),
            ("Payment Entry",      1,0,0,0,0),
            ("UOM",                1,0,0,0,0),
        ]
    },
}

def after_install():
    """Auto-runs when app is installed on any site."""
    print("\n========================================")
    print("  CITY TRADER POS — AUTO SETUP")
    print("========================================")
    setup_roles()
    setup_custom_fields()
    setup_server_scripts()
    setup_gst_report()
    setup_stock_settings()
    frappe.db.commit()
    frappe.clear_cache()
    print("\n✔ City Trader POS setup complete")
    print("  Roles: CT Store Owner, CT Manager, CT Cashier")
    print("  GST fields, report, and stock scripts ready")
    print("========================================\n")


def setup_roles():
    print("\n── Creating roles ──")
    for role_name, config in ROLES.items():
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": config["desk_access"],
                "is_custom": 1,
            }).insert(ignore_permissions=True)
            print(f"  ✔ Created: {role_name}")
        else:
            print(f"  ✔ Exists: {role_name}")

        for dt, r, w, c, d, s in config["doctypes"]:
            if not frappe.db.exists("Custom DocPerm",
                    {"parent": dt, "role": role_name}):
                try:
                    frappe.get_doc({
                        "doctype": "Custom DocPerm",
                        "parent": dt, "role": role_name,
                        "permlevel": 0,
                        "read": r, "write": w, "create": c,
                        "delete": d, "submit": s,
                    }).insert(ignore_permissions=True)
                except Exception as e:
                    print(f"    ⚠ {dt}: {e}")

    frappe.db.commit()


def setup_custom_fields():
    print("\n── Creating custom fields ──")
    fields = [
        {
            "dt": "Item",
            "fieldname": "gst_applicable",
            "label": "GST Applicable",
            "fieldtype": "Check",
            "insert_after": "item_group",
            "default": "0",
        },
        {
            "dt": "Item",
            "fieldname": "minimum_shop_qty",
            "label": "Minimum Shop Qty",
            "fieldtype": "Float",
            "insert_after": "stock_uom",
            "default": "5",
        },
        {
            "dt": "Sales Invoice Item",
            "fieldname": "gst_applicable",
            "label": "GST Applicable",
            "fieldtype": "Check",
            "insert_after": "item_code",
            "read_only": 1,
            "default": "0",
        },
        {
            "dt": "POS Invoice Item",
            "fieldname": "gst_applicable",
            "label": "GST Applicable",
            "fieldtype": "Check",
            "insert_after": "item_code",
            "read_only": 1,
            "default": "0",
        },
    ]
    for f in fields:
        if not frappe.db.exists("Custom Field",
                {"dt": f["dt"], "fieldname": f["fieldname"]}):
            frappe.get_doc({"doctype": "Custom Field", **f}).insert(
                ignore_permissions=True)
            print(f"  ✔ {f['dt']}.{f['fieldname']}")
        else:
            print(f"  ✔ Exists: {f['dt']}.{f['fieldname']}")
    frappe.db.commit()


def setup_server_scripts():
    print("\n── Creating server scripts ──")

    scripts = [
        {
            "name": "CT Copy GST Flag - Sales Invoice",
            "reference_doctype": "Sales Invoice",
            "script": _gst_copy_script(),
        },
        {
            "name": "CT Copy GST Flag - POS Invoice",
            "reference_doctype": "POS Invoice",
            "script": _gst_copy_script(),
        },
        {
            "name": "CT Force Update Stock on POS Invoice",
            "reference_doctype": "Sales Invoice",
            "doctype_event": "Before Submit",
            "script": "if doc.is_pos:\n    doc.update_stock = 1",
        },
    ]

    for s in scripts:
        if frappe.db.exists("Server Script", s["name"]):
            frappe.delete_doc("Server Script", s["name"],
                ignore_permissions=True)
        frappe.get_doc({
            "doctype": "Server Script",
            "name": s["name"],
            "script_type": "DocType Event",
            "reference_doctype": s["reference_doctype"],
            "doctype_event": s.get("doctype_event", "Before Save"),
            "enabled": 1,
            "script": s["script"],
        }).insert(ignore_permissions=True)
        print(f"  ✔ {s['name']}")

    frappe.db.commit()


def _gst_copy_script():
    return """
unique_codes = list({row.item_code for row in doc.items if row.item_code})
if unique_codes:
    rows = frappe.get_all("Item",
        filters={"name": ["in", unique_codes]},
        fields=["name", "gst_applicable"])
    gst_map = {r.name: r.gst_applicable for r in rows}
else:
    gst_map = {}
for row in doc.items:
    row.gst_applicable = gst_map.get(row.item_code, 0)
"""


def setup_gst_report():
    print("\n── Creating GST report ──")
    import json

    script = '''
import frappe
from frappe import _
from frappe.utils import getdate, today, get_first_day
from datetime import timedelta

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
        SELECT sii.item_code, sii.item_name,
               SUM(sii.qty) AS qty, AVG(sii.rate) AS rate, SUM(sii.amount) AS amount
        FROM `tabSales Invoice Item` sii
        INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
        WHERE si.docstatus = 1
          AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
          AND sii.gst_applicable = 1
        GROUP BY sii.item_code, sii.item_name
        ORDER BY amount DESC
    """, {"from_date": from_date, "to_date": to_date}, as_dict=True)
    if data:
        data.append({"item_code": "", "item_name": "── TOTAL ──",
            "qty": sum(r.qty or 0 for r in data),
            "rate": None, "amount": sum(r.amount or 0 for r in data)})
    return columns, data
'''

    filters_json = json.dumps({"filters": [
        {"fieldname": "date_preset", "label": "Date Range",
         "fieldtype": "Select",
         "options": "today\nthis_week\nthis_month\ncustom",
         "default": "today"},
        {"fieldname": "from_date", "label": "From Date",
         "fieldtype": "Date",
         "depends_on": "eval:doc.date_preset=='custom'"},
        {"fieldname": "to_date", "label": "To Date",
         "fieldtype": "Date",
         "depends_on": "eval:doc.date_preset=='custom'"},
    ]})

    if frappe.db.exists("Report", "GST Item Sales Summary"):
        doc = frappe.get_doc("Report", "GST Item Sales Summary")
    else:
        doc = frappe.new_doc("Report")
        doc.report_name = "GST Item Sales Summary"

    doc.update({
        "ref_doctype": "Sales Invoice",
        "report_type": "Script Report",
        "is_standard": "No",
        "module": "Accounts",
        "report_script": script,
        "json": filters_json,
    })
    doc.save(ignore_permissions=True)
    frappe.db.commit()
    print("  ✔ GST Item Sales Summary report")


def setup_stock_settings():
    print("\n── Stock settings ──")
    frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 0)
    print("  ✔ Negative stock blocked")
    frappe.db.commit()
