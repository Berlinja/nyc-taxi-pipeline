-- Daily demand and revenue. One row per calendar day.
select
    cast(pickup_at as date)                              as trip_date,
    count(*)                                             as trips,
    sum(passenger_count)                                 as passengers,
    round(sum(total_amount), 2)                          as revenue,
    round(avg(trip_distance_mi), 2)                      as avg_distance_mi,
    round(avg(trip_minutes), 1)                          as avg_duration_min,
    round(sum(tip_amount) / nullif(sum(fare_amount), 0), 4) as tip_rate
from stg_trips
group by 1
order by 1
