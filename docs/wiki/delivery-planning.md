# Delivery planning

A rules-based planner proposes who drives which van where, for one week. It is not AI.

- **Packing.** Orders that are ready go first-fit into van-days, preferring a van-day already serving the same area, with weight and size limits from the catalogue. Stop order is nearest-neighbour from the workshop.
- **Vans and drivers.** Tail-lift vans get drivers first; each van takes the free driver who can drive the fewest vans.
- **Confirming.** `confirm_plan` writes the bookings and returns the orders it skipped (status changed meanwhile). The page disables Confirm for a week that already has bookings.
- **Problems shown, not hidden.** Orders that can't be placed come back with a reason.

Decisions: [decisions.md](decisions.md). Journal: [17](../journal/17-task11-delivery-planner.md), [24](../journal/24-task14-paperwork-commissions-deliveries.md).

## Sources

- `orderdesk/delivery/planner.py`, `app/pages/5_Deliveries.py`
- `tests/delivery/`
