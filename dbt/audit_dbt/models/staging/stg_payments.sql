select
    payment_id,
    vendor_id,
    dept_id,
    payment_date,
    amount,
    coalesce(approver_id, 'UNKNOWN') as approver_id,
    approver_id is null as is_approver_missing,
    invoice_no,
    po_id
from {{ source('raw', 'payments') }}