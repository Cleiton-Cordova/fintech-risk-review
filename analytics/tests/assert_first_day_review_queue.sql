with queue_summary as (
    select
        count(*) as payment_count,
        count(distinct review_rank) as distinct_rank_count,
        min(review_rank) as minimum_rank,
        max(review_rank) as maximum_rank,
        max(case when review_rank = 1 then source_record_no end) as first_record,
        max(case when review_rank = 20 then source_record_no end) as last_record
    from {{ ref('daily_review_queue') }}
    where transaction_date = date '2022-09-01'
      and payment_currency = 'Euro'
)

select *
from queue_summary
where payment_count <> 20
   or distinct_rank_count <> 20
   or minimum_rank is distinct from 1
   or maximum_rank is distinct from 20
   or first_record is distinct from 652516
   or last_record is distinct from 160457
