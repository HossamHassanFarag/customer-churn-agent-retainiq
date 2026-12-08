import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

RISK_NAMES = {
    "high": "High Risk",
    "high risk": "High Risk",
    "medium": "Medium Risk",
    "medium risk": "Medium Risk",
    "low": "Low Risk",
    "low risk": "Low Risk",
}

# An offer is not eligible when the customer matches a Condition that
# the offer is connected to with NOT_FOR.
ELIGIBILITY_FILTER = """
    NOT EXISTS {
        MATCH (offer)-[:NOT_FOR]->(condition:Condition)
        WHERE $customer[condition.field] = condition.value
    }
"""


class GraphQueryTool:
    """Independent Neo4j query tool for the Customer Churn Agent."""

    def __init__(self):
        uri = os.getenv("NEO4J_URI")
        username = os.getenv("NEO4J_USERNAME")
        password = os.getenv("NEO4J_PASSWORD")

        if not uri:
            raise ValueError("NEO4J_URI is not configured.")

        if not username:
            raise ValueError("NEO4J_USERNAME is not configured.")

        if not password:
            raise ValueError("NEO4J_PASSWORD is not configured.")

        self.driver = GraphDatabase.driver(
            uri,
            auth=(username, password),
        )

        try:
            self.driver.verify_connectivity()
        except Exception:
            # Do not leak an open driver when the server is unreachable.
            self.driver.close()
            raise

    def get_eligible_offers(
        self,
        risk_level: str,
        contract: str | None = None,
        customer_data: dict | None = None,
    ) -> dict:
        """Return offers linked to a risk segment and allowed by the rules."""

        if not isinstance(risk_level, str) or not risk_level.strip():
            return {
                "success": False,
                "error": "risk_level must be a non-empty string.",
            }

        normalized_risk = risk_level.strip().lower()

        if normalized_risk not in RISK_NAMES:
            return {
                "success": False,
                "error": (
                    "Invalid risk level. "
                    "Expected High, Medium, or Low."
                ),
            }

        neo4j_risk = RISK_NAMES[normalized_risk]
        customer = customer_data if isinstance(customer_data, dict) else {}

        query = """
        MATCH (segment:CustomerSegment {name: $risk_level})
              -[:ELIGIBLE_FOR]->(offer:Offer)
        WHERE ($contract IS NULL
               OR NOT (offer)-[:REQUIRES_CONTRACT]->(:Contract)
               OR (offer)-[:REQUIRES_CONTRACT]->(:Contract {name: $contract}))
          AND """ + ELIGIBILITY_FILTER + """
        RETURN
            offer.name AS offer_name,
            offer.description AS description
        ORDER BY offer.name
        """

        try:
            with self.driver.session() as session:
                records = session.run(
                    query,
                    risk_level=neo4j_risk,
                    contract=contract,
                    customer=customer,
                )

                offers = [
                    {
                        "name": record["offer_name"],
                        "description": record["description"],
                    }
                    for record in records
                ]

            return {
                "success": True,
                "query_type": "eligible_offers",
                "risk_level": neo4j_risk,
                "contract": contract,
                "offers": offers,
                "count": len(offers),
            }

        except Exception as e:
            return {
                "success": False,
                "query_type": "eligible_offers",
                "error": str(e),
            }

    def get_related_offers(
        self,
        service: str | None = None,
        contract: str | None = None,
        contracts: list[str] | None = None,
        customer_data: dict | None = None,
    ) -> dict:
        """Return offers connected to a service or to one or more contracts."""

        if contracts is None:
            contracts = [contract] if contract else []

        contracts = [
            value.strip()
            for value in contracts
            if isinstance(value, str) and value.strip()
        ]

        if not service and not contracts:
            return {
                "success": False,
                "error": "At least one of service or contract is required.",
            }

        customer = customer_data if isinstance(customer_data, dict) else {}
        results = []

        try:
            with self.driver.session() as session:

                if service:
                    service_query = """
                    MATCH (service:Service)-[:RELATED_TO]->(offer:Offer)
                    WHERE toLower(service.name) = toLower($service)
                      AND """ + ELIGIBILITY_FILTER + """
                    RETURN
                        service.name AS source,
                        offer.name AS offer_name,
                        offer.description AS description
                    ORDER BY offer.name
                    """

                    for record in session.run(
                        service_query,
                        service=service.strip(),
                        customer=customer,
                    ):
                        results.append(
                            {
                                "relationship": "RELATED_TO",
                                "source": record["source"],
                                "offer": record["offer_name"],
                                "description": record["description"],
                            }
                        )

                if contracts:
                    contract_query = """
                    MATCH (offer:Offer)-[:REQUIRES_CONTRACT]->(contract:Contract)
                    WHERE contract.name IN $contracts
                      AND """ + ELIGIBILITY_FILTER + """
                    RETURN
                        contract.name AS source,
                        offer.name AS offer_name,
                        offer.description AS description
                    ORDER BY source, offer.name
                    """

                    for record in session.run(
                        contract_query,
                        contracts=contracts,
                        customer=customer,
                    ):
                        results.append(
                            {
                                "relationship": "REQUIRES_CONTRACT",
                                "source": record["source"],
                                "offer": record["offer_name"],
                                "description": record["description"],
                            }
                        )

            return {
                "success": True,
                "query_type": "related_offers",
                "service": service,
                "contract": contract,
                "contracts": contracts,
                "results": results,
                "count": len(results),
            }

        except Exception as e:
            return {
                "success": False,
                "query_type": "related_offers",
                "error": str(e),
            }

    def close(self):
        """Close the Neo4j driver."""

        if self.driver:
            self.driver.close()


def main():
    tool = GraphQueryTool()

    try:
        print("\n========== NEO4J TOOL TEST ==========")

        for risk in ("High", "Medium", "Low"):
            print(f"\n--- {risk} Risk Offers ---")
            print(tool.get_eligible_offers(risk))

        print("\n--- Month-to-month and Two year ---")
        print(
            tool.get_related_offers(
                contracts=["Month-to-month", "Two year"]
            )
        )

        print("\n--- Internet Service ---")
        print(tool.get_related_offers(service="Internet Service"))

    finally:
        tool.close()


if __name__ == "__main__":
    main()
