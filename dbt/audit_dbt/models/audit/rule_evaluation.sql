{{ config(materialized='table') }}

with truth as (
    select red_flag, id
    from {{ ref('stg_answer_key') }}
),

pred as (
    select red_flag, payment_id as id from {{ ref('payment_flags') }}
    union all
    select 'Benford anomaly', vendor_id from {{ ref('vendor_benford') }} where is_benford_anomaly
    union all
    select 'Shared bank account', vendor_id from {{ ref('dim_vendor') }} where shares_bank_account
),

t as (select red_flag, count(*) as planted from truth group by red_flag),
p as (select red_flag, count(*) as flagged from pred group by red_flag),
c as (
    select t2.red_flag, count(*) as caught
    from truth t2
    join pred p2 on t2.red_flag = p2.red_flag and t2.id = p2.id
    group by t2.red_flag
)

select
    t.red_flag,
    t.planted,
    coalesce(p.flagged, 0) as flagged,
    coalesce(c.caught, 0) as caught,
    round(100 * safe_divide(c.caught, p.flagged), 1) as precision_pct,
    round(100 * safe_divide(c.caught, t.planted), 1) as recall_pct
from t
left join p on t.red_flag = p.red_flag
left join c on t.red_flag = c.red_flag
order by t.red_flag