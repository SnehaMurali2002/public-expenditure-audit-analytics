select
    po_id,
    dept_id,
    vendor_id,
    po_date
from {{ source('raw', 'purchase_orders') }}