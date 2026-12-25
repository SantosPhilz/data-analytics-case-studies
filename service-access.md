# Service accessibility and capacity-constrained facility siting

**Decision brief • synthetic planning sample • Python, spatial networks and operations research**

A service planning team can open one additional service hub, with capacity for 300 weekly visits. The decision is where to put it, given two existing hubs, a river that restricts travel, and a 20-minute service standard. This analysis distinguishes geographic proximity from actual reachable capacity and tests whether the decision holds under a bridge closure.

![Road network, demand locations, allocated coverage and sensitivity](service-access-results.png)

## Recommendation

Prioritize the **north-east candidate** for further feasibility review. In the 20-minute base case, all three new locations serve 1,210 of 1,429 requested weekly visits, so total coverage alone cannot distinguish them. The north-east location achieves that coverage with the lowest average allocated journey time (8.72 minutes), and serves 1,158 visits under the tighter 15-minute standard. Closing the northern bridge does not reduce its modelled 20-minute coverage; the south-west candidate loses 104 visits. The far-east candidate is a reasonable alternative if site cost or district priorities differ.

| Option | Within 20 minutes, regardless of capacity | Allocated visits | Coverage | Mean travel, served visits | Under north bridge closure |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing only | 1,289 | 910 | 63.68% | 9.58 min | 910 |
| North-east | 1,383 | 1,210 | 84.67% | 8.72 min | 1,210 |
| South-west | 1,335 | 1,210 | 84.67% | 9.31 min | 1,106 |
| Far east | 1,383 | 1,210 | 84.67% | 9.36 min | 1,210 |

All figures are generated from the documented synthetic inputs, not measured outcomes or an actual site recommendation.

## Analysis design

- 42 demand locations on an arbitrary local 2 km grid; coordinates are schematic, not geographic longitude/latitude.
- Demand is 1,429 weekly visits (not unique residents). Each existing hub can serve at most 480 or 430 visits, and exactly one candidate is considered at a time with an equal 300-visit capacity. Demand, road weights and capacity are deterministic sample inputs.
- Roads are undirected, with edge travel times of 4–6 minutes except the two river crossings (additional 3 minutes). The two bridges are the only links across the river.
- Dijkstra shortest paths provide travel minutes from each hub to each location. An unreachable location cannot be allocated. Euclidean distances are not substituted.
- For each eligible origin/hub pair define a non-negative number of weekly visits. Maximize total allocated visits subject to each location's demand and each hub's capacity, with eligible travel at or below the selected limit. Then fix the maximum and minimize total visit-minutes. SciPy HiGHS solves the two linear programs; integer allocations are verified, not silently rounded. This bipartite flow formulation with integer limits admits integer solutions.
- Separate travel gap (demand outside all catchments) from capacity gap (demand inside one or more catchments but not allocated). These quantities plus served visits must sum to all demand; they are not overlapping categories.

## Distributional review

| District | Demand | Existing allocation | North-east candidate allocation | Difference |
| --- | ---: | ---: | ---: | ---: |
| West | 573 | 420 | 466 | +46 |
| North-east | 549 | 183 | 437 | +254 |
| South-east | 307 | 307 | 307 | 0 |

The north-east district's allocated fraction rises from 33.33% to 79.60% in this solution. The far-east candidate instead allocates 443 visits there and 460 in the west. These district results describe one minimum-travel optimal assignment; ties can redistribute visits between locations, and the objective has no explicit equity quota. If a minimum district coverage is a policy requirement, test it as a new explicit constraint rather than treating this allocation as an equity guarantee.

## Stress tests

At 15 minutes, north-east coverage is 81.04%, closely followed by far east (80.76%); south-west coverage is 72.50%. At 25 minutes every demand location is geographically reachable, yet the three candidate options still serve only 84.67%: hub capacity, not travel, is binding. With the north bridge closed at 20 minutes, north-east remains at 84.67%, south-west falls to 77.40%, far east stays at 84.67%.

The base-case residual 219 unallocated visits after adding north-east comprise 46 outside every catchment and 173 potential visits unserved due to available capacity/allocation. An additional capacity investment alone cannot address the 46 outside the catchment. These are service planning signals, not forecasts of realized uptake.

## Reproduction and quality checks

[Download the Python source, fixtures, outputs and tests](service-access-source.zip). Run in an extracted folder with Python 3.11+:

```sh
python -m pip install -r requirements.txt
python service_access.py
python -m unittest -v
python plot_access.py
```

The included CSVs contain the graph, demand, site capacities, all 16 scenario results, district results and allocation-level detail. Review allocations independently by grouping on site, origin and scenario; the capacity constraints and travel eligibility are directly auditable. Coordinates can be plotted as local planar points in GIS software; do not assign a real geographic CRS to this schematic. Thirteen automated checks cover bridge topology, route symmetry, unreachable demand, nonnegative capacity, allocation conservation, an independent tiny brute-force optimality check, and output regeneration.

## Limitations and next steps

Road weights are static, visits are fungible, facilities are assumed to provide identical services, and no booking preference, public transport, peak demand or opening cost is included. Travel is one-way modelled time, not door-to-door travel or a capacity forecast. The linear model chooses a feasible allocation; actual use may differ. Before a real investment, obtain a licensed or open road network with observed travel times, validated demand by service type, operating hours, facility cost/capacity, accessibility needs and participatory input. Test alternative travel modes, time-of-day road restrictions, budget and equity constraints, and compare predictions to observed utilization. The decision is conditional on equal candidate capacity and cost not being differentiated.

No client data, organization names, personal data or geographic records were used. All fixtures are generated in `service_access.py`.
