select
    p.payment_id,
    p.vendor_id,
    p.dept_id,
    p.payment_date,
    p.amount,
    p.approver_id,
    p.is_approver_missing,
    p.invoice_no,
    p.po_id,
    po.po_date,
    date_diff(p.payment_date, po.po_date, day) as days_after_po
from {{ ref('stg_payments') }} p
left join {{ ref('stg_purchase_orders') }} po
    on p.po_id = po.po_id