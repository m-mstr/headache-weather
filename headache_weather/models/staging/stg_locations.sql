select
    location_id,
    name,
    latitude,
    longitude,
    timezone,
    _loaded_at
from {{ source('raw', 'locations') }}
