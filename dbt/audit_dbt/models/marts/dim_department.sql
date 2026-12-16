select
    dept_id,
    dept_name,
    budget_cr
from {{ ref('stg_departments') }}