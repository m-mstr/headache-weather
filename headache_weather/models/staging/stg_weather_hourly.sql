select
    location_id,
    observed_at,
    variable,
    value,
    _loaded_at
from {{ source('raw', 'weather_hourly') }}
qualify row_number() over (partition by location_id, observed_at, variable order by _loaded_at desc) = 1
