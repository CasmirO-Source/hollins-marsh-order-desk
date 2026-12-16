"""Reference data that rarely changes: trade partners, vans, drivers and postcode areas.

Why a separate file: these are facts about the business (who refers work, what
the vans can carry, where we deliver), not customers or orders. The seed writes
them to their own tabs, and the delivery planner reads them back from the Sheet.
All names are invented; postcode centroids are approximate and public.
"""

PARTNERS: list[dict] = [
    {"partner_id": "P-01", "name": "Studio Fenwick Interiors", "type": "Interior designer", "commission_rate": 0.10, "email": "clara@studiofenwick.example.co.uk"},
    {"partner_id": "P-02", "name": "Ashdown Bathroom Showroom", "type": "Showroom", "commission_rate": 0.08, "email": "sales@ashdownbathrooms.example.co.uk"},
    {"partner_id": "P-03", "name": "Kemp & Rowe Builders", "type": "Builder", "commission_rate": 0.05, "email": "office@kempandrowe.example.co.uk"},
    {"partner_id": "P-04", "name": "Hazel Okafor Design", "type": "Interior designer", "commission_rate": 0.12, "email": "hazel@hazelokafor.example.com"},
    {"partner_id": "P-05", "name": "Greywell Homes", "type": "Developer", "commission_rate": 0.06, "email": "projects@greywellhomes.example.co.uk"},
    {"partner_id": "P-06", "name": "The Tiled House", "type": "Showroom", "commission_rate": 0.07, "email": "hello@thetiledhouse.example.co.uk"},
]

VANS: list[dict] = [
    {"van_id": "V1", "name": "Transit (medium)", "load_volume_m3": 9.5, "max_payload_kg": 1100.0, "tail_lift": "no"},
    {"van_id": "V2", "name": "Transit (medium)", "load_volume_m3": 9.5, "max_payload_kg": 1100.0, "tail_lift": "no"},
    {"van_id": "V3", "name": "Luton", "load_volume_m3": 19.0, "max_payload_kg": 1000.0, "tail_lift": "yes"},
]

# can_drive and works_days are comma-separated lists, easy to edit by hand in the Sheet.
DRIVERS: list[dict] = [
    {"driver_id": "DR1", "name": "Dean Fletcher", "can_drive": "V1,V2,V3", "works_days": "Mon,Tue,Wed,Thu,Fri"},
    {"driver_id": "DR2", "name": "Marek Nowak", "can_drive": "V1,V2", "works_days": "Mon,Tue,Wed,Thu"},
    {"driver_id": "DR3", "name": "Sam", "can_drive": "V1,V2,V3", "works_days": "Fri"},
]

# The workshop: Guildford, Surrey. Every delivery round starts and ends here.
WORKSHOP = ("GU1", 51.2362, -0.5704)


def _district(code: str, lat: float, lon: float, area: str) -> dict:
    return {"district": code, "lat": lat, "lon": lon, "area_name": area}


# Postcode districts we deliver to, grouped into areas a van can cover in a day.
POSTCODES: list[dict] = [
    _district("SW4", 51.4622, -0.1385, "South West London"),
    _district("SW6", 51.4751, -0.2003, "South West London"),
    _district("SW11", 51.4648, -0.1652, "South West London"),
    _district("SW15", 51.4589, -0.2242, "South West London"),
    _district("SW18", 51.4520, -0.1927, "South West London"),
    _district("SW19", 51.4214, -0.2064, "South West London"),
    _district("W4", 51.4921, -0.2654, "West London"),
    _district("W5", 51.5112, -0.3048, "West London"),
    _district("W12", 51.5085, -0.2335, "West London"),
    _district("N1", 51.5383, -0.0984, "North London"),
    _district("N6", 51.5718, -0.1466, "North London"),
    _district("N16", 51.5627, -0.0763, "North London"),
    _district("NW3", 51.5527, -0.1721, "North London"),
    _district("SE10", 51.4804, -0.0049, "South East London"),
    _district("SE21", 51.4409, -0.0884, "South East London"),
    _district("SE22", 51.4547, -0.0707, "South East London"),
    _district("GU1", 51.2362, -0.5704, "Guildford & Woking"),
    _district("GU2", 51.2421, -0.6018, "Guildford & Woking"),
    _district("GU7", 51.1859, -0.6119, "Guildford & Woking"),
    _district("GU21", 51.3190, -0.5687, "Guildford & Woking"),
    _district("KT1", 51.4101, -0.2995, "North Surrey"),
    _district("KT10", 51.3693, -0.3640, "North Surrey"),
    _district("KT22", 51.2972, -0.3297, "North Surrey"),
    _district("RH1", 51.2400, -0.1701, "Dorking & Reigate"),
    _district("RH2", 51.2371, -0.2063, "Dorking & Reigate"),
    _district("RH4", 51.2322, -0.3329, "Dorking & Reigate"),
    _district("BN1", 50.8292, -0.1406, "Sussex"),
    _district("BN3", 50.8332, -0.1762, "Sussex"),
    _district("BN7", 50.8730, 0.0098, "Sussex"),
    _district("RH12", 51.0680, -0.3300, "Sussex"),
    _district("RH16", 51.0003, -0.1007, "Sussex"),
    _district("TN1", 51.1322, 0.2634, "West Kent"),
    _district("TN13", 51.2722, 0.1902, "West Kent"),
    _district("ME14", 51.2812, 0.5354, "West Kent"),
    _district("GU34", 51.1497, -0.9754, "Hampshire"),
    _district("GU51", 51.2832, -0.8402, "Hampshire"),
    _district("RG21", 51.2665, -1.0871, "Hampshire"),
    _district("SO23", 51.0632, -1.3162, "Hampshire"),
    _district("RG1", 51.4551, -0.9702, "Berkshire"),
    _district("RG40", 51.4108, -0.8352, "Berkshire"),
    _district("SL4", 51.4812, -0.6115, "Berkshire"),
    _district("SL6", 51.5222, -0.7196, "Berkshire"),
    _district("AL1", 51.7520, -0.3360, "Hertfordshire"),
    _district("AL5", 51.8150, -0.3550, "Hertfordshire"),
    _district("WD17", 51.6565, -0.3976, "Hertfordshire"),
]
