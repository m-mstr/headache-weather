select
    p.location_id,
    p.observed_at,
    (p.observed_at at time zone l.timezone)::date as local_date,
    p.pressure_msl,
    p.temperature_2m,
    p.relative_humidity_2m,
    p.precipitation,
    c.change_3h_hpa,
    c.change_12h_hpa,
    c.change_24h_hpa
from {{ ref('int_weather_hourly_pivoted') }} p
left join {{ ref('int_weather_hourly_pressure_changes') }} c on
    p.location_id = c.location_id
    and p.observed_at = c.observed_at
left join {{ ref('stg_locations') }} l on p.location_id = l.location_id

