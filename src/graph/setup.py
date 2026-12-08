import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")


def get_driver():
    if not NEO4J_URI:
        raise ValueError("NEO4J_URI is not configured.")

    if not NEO4J_USERNAME:
        raise ValueError("NEO4J_USERNAME is not configured.")

    if not NEO4J_PASSWORD:
        raise ValueError("NEO4J_PASSWORD is not configured.")

    return GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD),
    )


def create_database():
    driver = get_driver()

    try:
        driver.verify_connectivity()
        print("Neo4j connection successful.")

        with driver.session() as session:

            # Clear existing project graph
            session.run("MATCH (n) DETACH DELETE n")

            # Customer risk segments
            session.run(
                """
                CREATE
                    (high:CustomerSegment {
                        name: "High Risk"
                    }),
                    (medium:CustomerSegment {
                        name: "Medium Risk"
                    }),
                    (low:CustomerSegment {
                        name: "Low Risk"
                    })
                """
            )

            # Services
            session.run(
                """
                CREATE
                    (internet:Service {
                        name: "Internet Service"
                    }),
                    (support:Service {
                        name: "Technical Support"
                    }),
                    (security:Service {
                        name: "Online Security"
                    })
                """
            )

            # Contract types
            session.run(
                """
                CREATE
                    (month:Contract {
                        name: "Month-to-month"
                    }),
                    (one_year:Contract {
                        name: "One year"
                    }),
                    (two_year:Contract {
                        name: "Two year"
                    })
                """
            )

            # Conditions that make an offer ineligible
            session.run(
                """
                CREATE
                    (no_internet:Condition {
                        field: "InternetService",
                        value: "No"
                    }),
                    (has_support:Condition {
                        field: "TechSupport",
                        value: "Yes"
                    }),
                    (has_security:Condition {
                        field: "OnlineSecurity",
                        value: "Yes"
                    })
                """
            )

            # Retention offers
            session.run(
                """
                CREATE
                    (contract_offer:Offer {
                        name: "Contract Upgrade Incentive",
                        description:
                        "Encourage customers on month-to-month contracts to move to a longer-term contract."
                    }),

                    (support_offer:Offer {
                        name: "Technical Support Assistance",
                        description:
                        "Provide additional technical support assistance to customers who may be experiencing service difficulties."
                    }),

                    (security_offer:Offer {
                        name: "Security Service Promotion",
                        description:
                        "Promote an online security service as an additional value-added service."
                    }),

                    (communication_offer:Offer {
                        name: "Retention Communication",
                        description:
                        "Send personalized retention communication explaining available services and benefits."
                    })
                """
            )

            # Risk segment -> eligible offers
            session.run(
                """
                MATCH
                    (high:CustomerSegment {name: "High Risk"}),
                    (medium:CustomerSegment {name: "Medium Risk"}),
                    (low:CustomerSegment {name: "Low Risk"}),

                    (contract_offer:Offer {
                        name: "Contract Upgrade Incentive"
                    }),

                    (support_offer:Offer {
                        name: "Technical Support Assistance"
                    }),

                    (security_offer:Offer {
                        name: "Security Service Promotion"
                    }),

                    (communication_offer:Offer {
                        name: "Retention Communication"
                    })

                CREATE
                    (high)-[:ELIGIBLE_FOR]->(contract_offer),
                    (high)-[:ELIGIBLE_FOR]->(support_offer),
                    (high)-[:ELIGIBLE_FOR]->(security_offer),
                    (high)-[:ELIGIBLE_FOR]->(communication_offer),

                    (medium)-[:ELIGIBLE_FOR]->(contract_offer),
                    (medium)-[:ELIGIBLE_FOR]->(support_offer),
                    (medium)-[:ELIGIBLE_FOR]->(security_offer),
                    (medium)-[:ELIGIBLE_FOR]->(communication_offer),

                    (low)-[:ELIGIBLE_FOR]->(communication_offer)
                """
            )

            # Service -> related offers
            session.run(
                """
                MATCH
                    (internet:Service {
                        name: "Internet Service"
                    }),

                    (support:Service {
                        name: "Technical Support"
                    }),

                    (security:Service {
                        name: "Online Security"
                    }),

                    (support_offer:Offer {
                        name: "Technical Support Assistance"
                    }),

                    (security_offer:Offer {
                        name: "Security Service Promotion"
                    })

                CREATE
                    (internet)-[:RELATED_TO]->(support_offer),
                    (internet)-[:RELATED_TO]->(security_offer),
                    (support)-[:RELATED_TO]->(support_offer),
                    (security)-[:RELATED_TO]->(security_offer)
                """
            )

            # Eligibility rules for the offers
            session.run(
                """
                MATCH
                    (contract_offer:Offer {
                        name: "Contract Upgrade Incentive"
                    }),
                    (month:Contract {
                        name: "Month-to-month"
                    }),

                    (support_offer:Offer {
                        name: "Technical Support Assistance"
                    }),
                    (security_offer:Offer {
                        name: "Security Service Promotion"
                    }),
                    (no_internet:Condition {
                        field: "InternetService",
                        value: "No"
                    }),
                    (has_support:Condition {
                        field: "TechSupport",
                        value: "Yes"
                    }),
                    (has_security:Condition {
                        field: "OnlineSecurity",
                        value: "Yes"
                    })

                CREATE
                    (contract_offer)-[:REQUIRES_CONTRACT]->(month),
                    (support_offer)-[:NOT_FOR]->(no_internet),
                    (support_offer)-[:NOT_FOR]->(has_support),
                    (security_offer)-[:NOT_FOR]->(no_internet),
                    (security_offer)-[:NOT_FOR]->(has_security)
                """
            )

        print("Neo4j graph created successfully.")

    finally:
        driver.close()


if __name__ == "__main__":
    create_database()
