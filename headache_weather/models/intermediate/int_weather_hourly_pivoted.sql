select
    location_id,
    observed_at,
    max(case when variable = 'pressure_msl' then value end) as pressure_msl,
    max(case when variable = 'temperature_2m' then value end) as temperature_2m,
    max(case when variable = 'relative_humidity_2m' then value end) as relative_humidity_2m,
    max(case when variable = 'precipitation' then value end) as precipitation
from {{ ref('stg_weather_hourly') }}
group by location_id, observed_at
