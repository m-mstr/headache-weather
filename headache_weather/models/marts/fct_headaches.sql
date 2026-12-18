select
    h.started_at,
    (h.started_at at time zone l.timezone)::date as local_date,
    h.location_id,
    h.severity,
    h.notes
from {{ ref('stg_headaches') }} h
left join {{ ref('stg_locations') }} l on h.location_id = l.location_id
