-- Demand curve across the 24-hour clock. One row per hour of day.
select
    extract('hour' from pickup_at)  as pickup_hour,
    count(*)                        as trips,
    round(avg(total_amount), 2)     as avg_fare,
    round(avg(trip_distance_mi), 2) as avg_distance_mi
from stg_trips
group by 1
order by 1
