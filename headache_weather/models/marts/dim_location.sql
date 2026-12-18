select
    location_id,
    name,
    latitude,
    longitude,
    timezone
from {{ ref('stg_locations') }}
