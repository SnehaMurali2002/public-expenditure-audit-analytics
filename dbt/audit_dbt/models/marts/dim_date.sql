with days as (
    select date_day
    from unnest(generate_date_array('2025-04-01', '2026-03-31')) as date_day
),

parts as (
    select
        date_day,
        extract(month from date_day) as month_number,
        case
            when extract(month from date_day) >= 4 then extract(month from date_day) - 3
            else extract(month from date_day) + 9
        end as fiscal_month_number
    from days
)

select
    date_day,
    month_number,
    format_date('%b %Y', date_day) as month_label,
    format_date('%A', date_day) as day_name,
    extract(dayofweek from date_day) in (1, 7) as is_weekend,
    fiscal_month_number,
    concat('Q', cast(div(fiscal_month_number - 1, 3) + 1 as string)) as fiscal_quarter
from parts