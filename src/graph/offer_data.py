"""Retention offer definitions used to build the Neo4j graph.

This is the only place where offer data is defined. The setup script
turns each entry into Offer nodes and relationships:

* ``risk_levels`` -> CustomerSegment -[:ELIGIBLE_FOR]-> Offer
* ``services``   -> Service -[:RELATED_TO]-> Offer
* ``contract``   -> Offer -[:REQUIRES_CONTRACT]-> Contract
* ``not_for``    -> Offer -[:NOT_FOR]-> Condition

The graph query filters by these relationships in Cypher.
"""

OFFERS = {
    "Contract Upgrade Incentive": {
        "description": (
            "Encourage customers on month-to-month contracts to move "
            "to a longer-term contract."
        ),
        "risk_levels": ["High Risk", "Medium Risk"],
        "contract": "Month-to-month",
        "services": [],
        "not_for": [],
    },
    "Technical Support Assistance": {
        "description": (
            "Provide additional technical support assistance to "
            "customers who may be experiencing service difficulties."
        ),
        "risk_levels": ["High Risk", "Medium Risk"],
        "contract": None,
        "services": ["Internet Service", "Technical Support"],
        "not_for": ["InternetService=No", "TechSupport=Yes"],
    },
    "Security Service Promotion": {
        "description": (
            "Promote an online security service as an additional "
            "value-added service."
        ),
        "risk_levels": ["High Risk", "Medium Risk"],
        "contract": None,
        "services": ["Internet Service", "Online Security"],
        "not_for": ["InternetService=No", "OnlineSecurity=Yes"],
    },
    "Retention Communication": {
        "description": (
            "Send personalized retention communication explaining "
            "available services and benefits."
        ),
        "risk_levels": ["High Risk", "Medium Risk", "Low Risk"],
        "contract": None,
        "services": [],
        "not_for": [],
    },
}

RISK_SEGMENTS = ["High Risk", "Medium Risk", "Low Risk"]
SERVICES = ["Internet Service", "Technical Support", "Online Security"]
CONTRACTS = ["Month-to-month", "One year", "Two year"]


def conditions() -> list[tuple[str, str]]:
    """Return the unique (field, value) conditions used by the offers."""

    pairs = []

    for offer in OFFERS.values():
        for rule in offer["not_for"]:
            field, _, value = rule.partition("=")
            pair = (field.strip(), value.strip())

            if pair not in pairs:
                pairs.append(pair)

    return pairs
