"""Build a single offline HTML trade explorer with the same scenario coefficients as Python."""

import json
from pathlib import Path

import numpy as np


def write_dashboard(path, case, sc, portfolio, terms):
    families = list(dict.fromkeys(sc.family))
    ids = {family: i for i, family in enumerate(families)}
    # Ten decimal places preserve sub-dollar accuracy on this case's million-dollar grid.
    data = {
        "case": case,
        "families": families,
        "names": sc.names,
        "groups": [ids[f] for f in sc.family],
        "terms": terms,
        "coeff": np.round(
            np.column_stack(
                [
                    portfolio.receiving,
                    portfolio.other_positive,
                    portfolio.other_signed,
                    portfolio.claim,
                    portfolio.long_sale,
                    portfolio.short_sale,
                ]
            ),
            10,
        ).tolist(),
    }
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
    path.write_text(
        template.replace("__SCENARIO_PAYLOAD__", payload), encoding="utf-8"
    )
