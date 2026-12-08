import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

from src.graph.offer_data import (
    CONTRACTS,
    OFFERS,
    RISK_SEGMENTS,
    SERVICES,
    conditions,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def get_driver():
    uri = os.getenv("NEO4J_URI")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")

    if not uri:
        raise ValueError("NEO4J_URI is not configured.")

    if not username:
        raise ValueError("NEO4J_USERNAME is not configured.")

    if not password:
        raise ValueError("NEO4J_PASSWORD is not configured.")

    return GraphDatabase.driver(uri, auth=(username, password))


def create_database():
    driver = get_driver()

    try:
        driver.verify_connectivity()
        print("Neo4j connection successful.")

        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

            for name in RISK_SEGMENTS:
                session.run(
                    "CREATE (:CustomerSegment {name: $name})",
                    name=name,
                )

            for name in SERVICES:
                session.run(
                    "CREATE (:Service {name: $name})",
                    name=name,
                )

            for name in CONTRACTS:
                session.run(
                    "CREATE (:Contract {name: $name})",
                    name=name,
                )

            for field, value in conditions():
                session.run(
                    """
                    CREATE (:Condition {field: $field, value: $value})
                    """,
                    field=field,
                    value=value,
                )

            for name, offer in OFFERS.items():
                session.run(
                    "CREATE (:Offer {name: $name, description: $description})",
                    name=name,
                    description=offer["description"],
                )

                for risk in offer["risk_levels"]:
                    session.run(
                        """
                        MATCH (segment:CustomerSegment {name: $risk}),
                              (offer:Offer {name: $offer})
                        CREATE (segment)-[:ELIGIBLE_FOR]->(offer)
                        """,
                        risk=risk,
                        offer=name,
                    )

                for service in offer["services"]:
                    session.run(
                        """
                        MATCH (service:Service {name: $service}),
                              (offer:Offer {name: $offer})
                        CREATE (service)-[:RELATED_TO]->(offer)
                        """,
                        service=service,
                        offer=name,
                    )

                if offer["contract"]:
                    session.run(
                        """
                        MATCH (offer:Offer {name: $offer}),
                              (contract:Contract {name: $contract})
                        CREATE (offer)-[:REQUIRES_CONTRACT]->(contract)
                        """,
                        offer=name,
                        contract=offer["contract"],
                    )

                for rule in offer["not_for"]:
                    field, _, value = rule.partition("=")
                    session.run(
                        """
                        MATCH (offer:Offer {name: $offer}),
                              (condition:Condition {field: $field, value: $value})
                        CREATE (offer)-[:NOT_FOR]->(condition)
                        """,
                        offer=name,
                        field=field.strip(),
                        value=value.strip(),
                    )

        print("Neo4j graph created successfully.")

    finally:
        driver.close()


if __name__ == "__main__":
    create_database()
