import frappe

@frappe.whitelist()
def delete_sales_invoice(invoice_name):
    
    doc = frappe.get_doc("Sales Invoice", invoice_name)

    # Cancel first if submitted
    if doc.docstatus == 1:
        
        # Delete linked Payment Ledger Entries first
        frappe.db.delete("Payment Ledger Entry", {
            "voucher_no": invoice_name
        })
        frappe.db.commit()
        
        # Now cancel
        doc.cancel()

    # Delete the invoice
    frappe.delete_doc("Sales Invoice", invoice_name, force=True)

    return {"status": "success"}