-- Taxi zone lookup: LocationID -> borough / neighbourhood name.
select
    locationid   as location_id,
    borough,
    zone,
    service_zone
from raw_zones
