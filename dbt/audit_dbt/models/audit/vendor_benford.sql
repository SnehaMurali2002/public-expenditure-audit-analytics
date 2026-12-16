{{ config(materialized='table') }}

with digits as (
    select
        vendor_id,
        cast(floor(amount / pow(10, floor(log10(amount)))) as int64) as digit
    from {{ ref('fct_payments') }}
),

vendor_n as (
    select vendor_id, count(*) as n_payments
    from digits
    group by vendor_id
    having count(*) >= 15
),

observed as (
    select
        d.vendor_id,
        d.digit,
        count(*) / v.n_payments as share
    from digits d
    join vendor_n v on d.vendor_id = v.vendor_id
    group by d.vendor_id, d.digit, v.n_payments
),

expected as (
    select
        v.vendor_id,
        v.n_payments,
        digit,
        log10(1 + 1 / digit) as expected_share
    from vendor_n v
    cross join unnest(generate_array(1, 9)) as digit
),

mad as (
    select
        e.vendor_id,
        e.n_payments,
        avg(abs(coalesce(o.share, 0) - e.expected_share)) as benford_mad
    from expected e
    left join observed o
        on e.vendor_id = o.vendor_id and e.digit = o.digit
    group by e.vendor_id, e.n_payments
)

select
    vendor_id,
    n_payments,
    round(benford_mad, 4) as benford_mad,
    benford_mad > 0.12 as is_benford_anomaly
from mad