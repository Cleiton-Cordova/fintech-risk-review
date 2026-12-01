with ranked_transactions as (
    select
        transaction_date,
        transaction_time,
        source_file_sha256,
        source_record_no,
        sender_bank,
        sender_account,
        receiver_bank,
        receiver_account,
        amount_paid,
        payment_currency,
        payment_format,
        row_number() over (
            partition by transaction_date
            order by
                amount_paid desc,
                transaction_time asc,
                source_file_sha256 asc,
                source_record_no asc
        ) as review_rank
    from {{ ref('stg_transactions') }}
    where payment_currency = 'Euro'
)

select *
from ranked_transactions
where review_rank <= 20