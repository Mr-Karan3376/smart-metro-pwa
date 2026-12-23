"""Hyderabad Metro network data: stations, lines, fares, indoor navigation, and smart facilities."""

STATIONS = [
    {
        "id": "miyapur",
        "name": "Miyapur",
        "line": "Red Line",
        "line_color": "#dc2626",
        "km_marker": 0.0,
        "interchange": False,
        "base_demand": 1.15,
        "facilities": ["Parking (2W/4W)", "Lift & Escalator", "Restroom", "ATM", "Feeder Bus", "First Aid", "Smart Card Kiosk"],
        "indoor_guide": {
            "concourse": "Ticket Counters (East), Security Check (Center), ATM & Smart Card Kiosk (North)",
            "platform_1": "Trains towards LB Nagar via Ameerpet",
            "platform_2": "Terminating Platform / Alighting Only",
            "exits": ["Gate A: NH-65 Bus Stop & Auto Stand", "Gate B: Multi-Level Parking & Feeder Buses"],
        },
    },
    {
        "id": "ameerpet",
        "name": "Ameerpet (Interchange)",
        "line": "Red & Blue Interchange",
        "line_color": "#7c3aed",
        "km_marker": 12.5,
        "interchange": True,
        "base_demand": 1.65,
        "facilities": ["Red-Blue Interchange Bridge", "Lift & Escalator", "Restroom", "Food Court", "ATM", "Lost & Found Desk", "Wheelchair Assist"],
        "indoor_guide": {
            "concourse": "Central Interchange Concourse — Follow Blue signs for Raidurg/Nagole, Red signs for Miyapur/LB Nagar",
            "platform_1": "Red Line: LB Nagar / Miyapur (Level 2)",
            "platform_2": "Blue Line: Raidurg / Nagole (Level 3)",
            "exits": ["Gate A: Sarathi Studios & Coaching Hub", "Gate B: Mythrivanam & Bus Bay", "Gate C: Big Bazaar Road"],
        },
    },
    {
        "id": "hitec_city",
        "name": "HITEC City",
        "line": "Blue Line",
        "line_color": "#2563eb",
        "km_marker": 21.0,
        "interchange": False,
        "base_demand": 1.50,
        "facilities": ["IT Shuttle Bay", "Lift & Escalator", "Restroom", "Cafe", "EV Charging", "Wheelchair Assist"],
        "indoor_guide": {
            "concourse": "Digital Fare Gates (West), Coffee Kiosk & Restrooms (East)",
            "platform_1": "Towards Raidurg (Mindspace)",
            "platform_2": "Towards Nagole via Ameerpet",
            "exits": ["Gate A: Cyber Towers & IT Park", "Gate B: Shilparamam & Shuttle Pick-up"],
        },
    },
    {
        "id": "raidurg",
        "name": "Raidurg",
        "line": "Blue Line",
        "line_color": "#2563eb",
        "km_marker": 23.0,
        "interchange": False,
        "base_demand": 1.45,
        "facilities": ["Skywalk to Mindspace", "Parking (2W/4W)", "Lift & Escalator", "Restroom", "ATM", "Feeder Bus"],
        "indoor_guide": {
            "concourse": "Direct Skywalk Entry to Mindspace IT Park (Level 1)",
            "platform_1": "Towards Nagole via HITEC City & Ameerpet",
            "platform_2": "Terminating Platform",
            "exits": ["Gate A: Mindspace Skywalk", "Gate B: Gachibowli Road & Cab Bay"],
        },
    },
    {
        "id": "secunderabad_east",
        "name": "Secunderabad East",
        "line": "Blue Line",
        "line_color": "#2563eb",
        "km_marker": 18.0,
        "interchange": False,
        "base_demand": 1.40,
        "facilities": ["Railway Station Footbridge", "Lift & Escalator", "Restroom", "Luggage Scanner", "ATM", "First Aid"],
        "indoor_guide": {
            "concourse": "Wide Luggage Security Lanes, Railway Transfer Signage",
            "platform_1": "Towards Raidurg via Ameerpet",
            "platform_2": "Towards Nagole via Uppal",
            "exits": ["Gate A: Secunderabad Railway Station (Platform 10 Side)", "Gate B: Rathifile Bus Station"],
        },
    },
    {
        "id": "nagole",
        "name": "Nagole",
        "line": "Blue Line",
        "line_color": "#2563eb",
        "km_marker": 28.0,
        "interchange": False,
        "base_demand": 1.05,
        "facilities": ["Large Parking (2W/4W)", "Lift & Escalator", "Restroom", "Feeder Bus", "Smart Card Kiosk"],
        "indoor_guide": {
            "concourse": "Ticket Office (South), Smart Card Recharge Kiosks (North)",
            "platform_1": "Towards Raidurg via Uppal & Secunderabad",
            "platform_2": "Terminating Platform",
            "exits": ["Gate A: Nagole Crossroads", "Gate B: Metro Parking & Auto Bay"],
        },
    },
    {
        "id": "mgbs",
        "name": "MGBS (Interchange)",
        "line": "Red & Green Interchange",
        "line_color": "#15803d",
        "km_marker": 20.5,
        "interchange": True,
        "base_demand": 1.35,
        "facilities": ["Red-Green Interchange", "Intercity Bus Terminal Link", "Lift & Escalator", "Restroom", "First Aid", "Lost & Found Desk"],
        "indoor_guide": {
            "concourse": "MGBS Bus Terminal Pedestrian Bridge, Red/Green Transfer Hall",
            "platform_1": "Red Line: Miyapur / LB Nagar",
            "platform_2": "Green Line: JBS Parade Ground",
            "exits": ["Gate A: Mahatma Gandhi Bus Station", "Gate B: Musi Riverfront & Auto Stand"],
        },
    },
    {
        "id": "lb_nagar",
        "name": "LB Nagar",
        "line": "Red Line",
        "line_color": "#dc2626",
        "km_marker": 29.0,
        "interchange": False,
        "base_demand": 1.30,
        "facilities": ["Parking (2W/4W)", "Lift & Escalator", "Restroom", "ATM", "Feeder Bus", "Wheelchair Assist"],
        "indoor_guide": {
            "concourse": "Express Token Counters, Wide Entry Gates",
            "platform_1": "Towards Miyapur via MGBS & Ameerpet",
            "platform_2": "Terminating Platform",
            "exits": ["Gate A: LB Nagar Ring Road", "Gate B: Vijayawada Highway Bus Stop"],
        },
    },
]

STATION_MAP = {s["id"]: s for s in STATIONS}


def compute_route_and_fare(origin_id: str, dest_id: str) -> dict:
    """Computes realistic fare (INR), estimated travel time, and interchange guidance."""
    if origin_id not in STATION_MAP or dest_id not in STATION_MAP:
        raise ValueError("Invalid origin or destination station ID.")
    if origin_id == dest_id:
        raise ValueError("Origin and destination stations must be different.")

    orig = STATION_MAP[origin_id]
    dest = STATION_MAP[dest_id]
    dist_km = round(max(2.0, abs(orig["km_marker"] - dest["km_marker"]) + (3.5 if orig["line"] != dest["line"] else 0.0)), 1)

    if dist_km <= 3:
        fare = 15
    elif dist_km <= 6:
        fare = 25
    elif dist_km <= 10:
        fare = 35
    elif dist_km <= 15:
        fare = 45
    elif dist_km <= 22:
        fare = 55
    else:
        fare = 60

    needs_interchange = (
        ("Red" in orig["line"] and "Blue" in dest["line"] and not orig["interchange"] and not dest["interchange"])
        or ("Blue" in orig["line"] and "Red" in dest["line"] and not orig["interchange"] and not dest["interchange"])
    )
    est_mins = int(round(dist_km * 2.1 + (6 if needs_interchange else 2)))

    return {
        "origin": orig["name"],
        "destination": dest["name"],
        "distance_km": dist_km,
        "fare_inr": fare,
        "smart_card_fare_inr": max(10, int(round(fare * 0.9))),
        "estimated_minutes": est_mins,
        "interchange_station": "Ameerpet (Interchange)" if needs_interchange else "Direct (No Interchange)",
    }
