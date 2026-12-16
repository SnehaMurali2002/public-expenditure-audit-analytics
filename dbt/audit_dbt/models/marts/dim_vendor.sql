select
    vendor_id,
    vendor_name,
    city,
    bank_account,
    address,
    registered_on,
    count(*) over (partition by bank_account) as vendors_on_account,
    count(*) over (partition by bank_account) > 1 as shares_bank_account
from {{ ref('stg_vendors') }}