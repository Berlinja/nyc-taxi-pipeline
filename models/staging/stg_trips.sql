-- Clean, typed trip records. One row per valid taxi trip.
-- Filters out the malformed rows that the raw TLC feed is full of:
-- missing timestamps, dropoff-before-pickup, negative money, impossible distances.
select
    row_number() over (order by tpep_pickup_datetime) as trip_id,
    vendorid                                          as vendor_id,
    tpep_pickup_datetime                              as pickup_at,
    tpep_dropoff_datetime                             as dropoff_at,
    date_diff('minute', tpep_pickup_datetime, tpep_dropoff_datetime) as trip_minutes,
    passenger_count,
    trip_distance                                     as trip_distance_mi,
    pulocationid                                      as pickup_location_id,
    dolocationid                                      as dropoff_location_id,
    payment_type,
    fare_amount,
    tip_amount,
    tolls_amount,
    total_amount
from raw_trips
where tpep_pickup_datetime is not null
  and tpep_dropoff_datetime > tpep_pickup_datetime
  and trip_distance between 0 and 200        -- 200mi caps GPS/meter glitches
  and fare_amount >= 0
  and total_amount >= 0
  and passenger_count between 0 and 9
