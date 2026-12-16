{{ config(materialized='table') }}

with base as (
    select * from {{ ref('fct_payments') }}
),

duplicate_invoice as (
    select payment_id, 'Duplicate invoice' as red_flag
    from (
        select
            payment_id,
            payment_date,
            lag(payment_date) over (
                partition by vendor_id, po_id, cast(amount as numeric)
                order by payment_date, payment_id
            ) as prev_date
        from base
    )
    where prev_date is not null
      and date_diff(payment_date, prev_date, day) <= 30
),

split_payment as (
    select payment_id, 'Split below approval limit' as red_flag
    from (
        select
            payment_id,
            count(*) over (
                partition by vendor_id, dept_id
                order by unix_date(payment_date)
                range between 6 preceding and 6 following
            ) as n_nearby
        from base
        where amount >= 450000 and amount < 500000
    )
    where n_nearby >= 3
),

round_sum as (
    select payment_id, 'Round-sum amount' as red_flag
    from base
    where amount >= 100000
      and mod(cast(amount as numeric), 100000) = 0
),

before_po as (
    select payment_id, 'Payment before PO' as red_flag
    from base
    where payment_date < po_date
),

weekend as (
    select payment_id, 'Weekend payment' as red_flag
    from base
    where extract(dayofweek from payment_date) in (1, 7)
)

select * from duplicate_invoice
union all select * from split_payment
union all select * from round_sum
union all select * from before_po
union all select * from weekend