select
    dept_id,
    dept_name,
    budget_cr
from {{ source('raw', 'departments') }}