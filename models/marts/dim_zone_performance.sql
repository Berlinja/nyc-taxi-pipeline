-- Pickup-zone leaderboard: which neighbourhoods drive trips and revenue.
-- Joins trips to the zone lookup so rows read as places, not LocationIDs.
select
    z.zone,
    z.borough,
    count(*)                        as pickups,
    round(sum(t.total_amount), 2)   as revenue,
    round(avg(t.trip_distance_mi), 2) as avg_distance_mi,
    round(avg(t.tip_amount), 2)     as avg_tip
from stg_trips t
join stg_zones z on t.pickup_location_id = z.location_id
group by 1, 2
order by pickups desc
