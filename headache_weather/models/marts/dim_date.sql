with spine as (
    {{ dbt_utils.date_spine(
            datepart="day",
            start_date="cast('2024-01-01' as date)",
            end_date="cast('2031-01-01' as date)"
    ) }}
),

dates as (
    select
        date_day::date as date_day
    from spine
)

select
    date_day,
    isodow(date_day) as day_of_week,
    dayname(date_day) as day_name,
    month(date_day) as month_num,
    monthname(date_day) as month_name,
    year(date_day) as year,
    isodow(date_day) in (6, 7) as is_weekend
from dates

