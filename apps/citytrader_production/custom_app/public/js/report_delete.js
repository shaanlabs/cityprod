window.delete_invoice = async function (invoice) {

    let confirm_delete = confirm(
        "Delete invoice " + invoice + " ?"
    );

    if (!confirm_delete) {
        return;
    }

    try {

        await frappe.call({
            method: "custom_app.custom_app.api.delete_sales_invoice",
            args: {
                invoice_name: invoice
            }
        });

        frappe.msgprint("Invoice deleted successfully");

        frappe.query_report.refresh();

    } catch (err) {

        frappe.msgprint("Delete failed");

        console.error(err);
    }
};