select
    variable,
    unit,
    description,
    min_plausible,
    max_plausible
from {{ ref('variables') }}

