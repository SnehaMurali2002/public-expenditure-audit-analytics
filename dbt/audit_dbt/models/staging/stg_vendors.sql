select
    vendor_id,
    initcap(trim(vendor_name)) as vendor_name,
    city,
    cast(bank_account as string) as bank_account,
    address,
    registered_on
from {{ source('raw', 'vendors') }}