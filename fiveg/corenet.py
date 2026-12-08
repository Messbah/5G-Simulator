"""The 5G core network: who does what, and how long it takes.

The core is a set of *network functions* (software services):

* AMF  - Access and Mobility: knows which phones are registered and where.
* AUSF / UDM - Authentication and the subscriber database (your SIM's keys).
* SMF  - Session Management: sets up data sessions and picks a UPF.
* UPF  - User Plane: the router your data actually flows through.
* PCF  - Policy: decides the quality of service (QoS) for each flow.

Signalling ("control plane") goes phone -> base station -> AMF -> other
functions. Data ("user plane") goes phone -> base station -> UPF -> internet.
Where the UPF sits decides the data latency: far away in a central data
centre, or at the **edge** next to the base station.

Light in optical fibre covers about 200 km per millisecond (5 us per km).
Delays here are teaching values.
"""
from __future__ import annotations

FIBRE_MS_PER_KM = 0.005

FUNCTIONS = {
    "UE": "the phone",
    "gNB": "the 5G base station",
    "AMF": "registration and mobility: who you are and where you are",
    "AUSF": "checks that your SIM is genuine",
    "UDM": "subscriber database: your plan and your keys",
    "SMF": "sets up data sessions and chooses a UPF",
    "PCF": "rules: which quality of service you get",
    "UPF": "the router your data flows through",
    "DN": "the internet (or a company network)",
}
CORE = ("AMF", "AUSF", "UDM", "SMF", "PCF", "UPF")

# Simplified message flows (TS 23.502). Each step: (from, to, message).
PROCEDURES = {
    "registration": [
        ("UE", "gNB", "Registration request"), ("gNB", "AMF", "Registration request"),
        ("AMF", "AUSF", "Authenticate this phone"), ("AUSF", "UDM", "Get the keys"),
        ("UDM", "AUSF", "Keys"), ("AUSF", "AMF", "Challenge"),
        ("AMF", "gNB", "Challenge"), ("gNB", "UE", "Challenge"),
        ("UE", "gNB", "Answer"), ("gNB", "AMF", "Answer"),
        ("AMF", "AUSF", "Check the answer"), ("AUSF", "AMF", "OK, genuine"),
        ("AMF", "UDM", "Get the subscription"), ("UDM", "AMF", "Subscription"),
        ("AMF", "gNB", "Registration accept"), ("gNB", "UE", "Registration accept"),
    ],
    "pdu_session": [
        ("UE", "gNB", "Session request"), ("gNB", "AMF", "Session request"),
        ("AMF", "SMF", "Create a session"), ("SMF", "PCF", "Which rules?"),
        ("PCF", "SMF", "Rules (QoS)"), ("SMF", "UPF", "Set up the data path"),
        ("UPF", "SMF", "Path ready"), ("SMF", "AMF", "Session ready"),
        ("AMF", "gNB", "Set up radio for the session"), ("gNB", "UE", "Session accept"),
    ],
    "service_request": [
        ("UE", "gNB", "I have data again"), ("gNB", "AMF", "Service request"),
        ("AMF", "SMF", "Wake the session"), ("SMF", "UPF", "Resume the data path"),
        ("UPF", "SMF", "OK"), ("SMF", "AMF", "OK"),
        ("AMF", "gNB", "Restore the radio"), ("gNB", "UE", "Service accept"),
    ],
}

# Standardised QoS identifiers (5QI), TS 23.501 Table 5.7.4-1 (subset).
QOS = [
    {"5qi": 1, "type": "guaranteed bit rate", "priority": 20, "delay_ms": 100, "error_rate": 1e-2, "use": "voice call"},
    {"5qi": 2, "type": "guaranteed bit rate", "priority": 40, "delay_ms": 150, "error_rate": 1e-3, "use": "video call"},
    {"5qi": 3, "type": "guaranteed bit rate", "priority": 30, "delay_ms": 50, "error_rate": 1e-3, "use": "online gaming"},
    {"5qi": 82, "type": "delay critical", "priority": 19, "delay_ms": 10, "error_rate": 1e-4, "use": "factory automation"},
    {"5qi": 85, "type": "delay critical", "priority": 21, "delay_ms": 5, "error_rate": 1e-5, "use": "power-grid control"},
    {"5qi": 5, "type": "best effort", "priority": 10, "delay_ms": 100, "error_rate": 1e-6, "use": "call signalling (IMS)"},
    {"5qi": 9, "type": "best effort", "priority": 90, "delay_ms": 300, "error_rate": 1e-6, "use": "web, video streaming"},
]


def qos(five_qi: int) -> dict:
    for q in QOS:
        if q["5qi"] == five_qi:
            return dict(q)
    raise ValueError(f"5QI {five_qi} is not in the table")


def fibre_ms(km: float) -> float:
    if km < 0:
        raise ValueError("distance must be >= 0")
    return km * FIBRE_MS_PER_KM


def hop_ms(a: str, b: str, core_km: float, radio_ms: float, proc_ms: float) -> float:
    """One message from a to b: radio for phone<->base station, fibre for
    base station<->core, short hops inside the core data centre."""
    pair = {a, b}
    if "UE" in pair:
        return radio_ms
    if "gNB" in pair:
        return fibre_ms(core_km) + proc_ms
    return proc_ms


def procedure_steps(name: str) -> list:
    if name not in PROCEDURES:
        raise ValueError(f"procedure must be one of {list(PROCEDURES)}")
    return list(PROCEDURES[name])


def procedure_time_ms(name: str, core_km: float = 300.0, radio_ms: float = 2.0, proc_ms: float = 1.0) -> float:
    return sum(hop_ms(a, b, core_km, radio_ms, proc_ms) for a, b, _ in procedure_steps(name))


def user_plane_rtt_ms(upf_km: float, server_km: float = 0.0, radio_rtt_ms: float = 4.0,
                      node_ms: float = 0.2) -> float:
    """Ping time: phone -> base station -> UPF -> server and back.
    ``upf_km`` is the fibre from the base station to the UPF, ``server_km``
    from the UPF to the server."""
    return radio_rtt_ms + 2 * fibre_ms(upf_km + server_km) + 2 * node_ms


def edge_saving_ms(central_km: float, edge_km: float = 5.0, **kw) -> float:
    return user_plane_rtt_ms(central_km, **kw) - user_plane_rtt_ms(edge_km, **kw)
