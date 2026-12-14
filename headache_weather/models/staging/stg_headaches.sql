select
    started_at,
    severity,
    location_id,
    nullif(notes, '') as notes,
    _loaded_at
from {{ source('raw', 'headaches') }}
