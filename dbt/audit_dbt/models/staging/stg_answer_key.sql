select
    string_field_0 as level,
    string_field_1 as id,
    string_field_2 as red_flag
from {{ source('raw', 'answer_key') }}
where string_field_0 != 'level'