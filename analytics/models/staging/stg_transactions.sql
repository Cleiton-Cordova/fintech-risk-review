select
    source_file_sha256,
    source_record_no,
    transaction_time,
    cast(transaction_time as date) as transaction_date,
    sender_bank,
    sender_account,
    receiver_bank,
    receiver_account,
    amount_paid,
    payment_currency,
    payment_format
from {{ source('raw', 'transactions') }}