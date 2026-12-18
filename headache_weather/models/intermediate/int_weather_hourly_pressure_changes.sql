select
    location_id,
    observed_at,
    pressure_msl,
    case
        when lag(observed_at, 3) over (w) = observed_at - interval 3 hour
        then round(pressure_msl - lag(pressure_msl, 3) over (w), 1)
    end as change_3h_hpa,
    case
        when lag(observed_at, 12) over (w) = observed_at - interval 12 hour
        then round(pressure_msl - lag(pressure_msl, 12) over (w), 1)
    end as change_12h_hpa,
    case
        when lag(observed_at, 24) over (w) = observed_at - interval 24 hour
        then round(pressure_msl - lag(pressure_msl, 24) over (w), 1)
    end as change_24h_hpa
from {{ ref('int_weather_hourly_pivoted') }}
window w as (partition by location_id order by observed_at asc)
