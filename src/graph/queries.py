import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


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

        self.driver.verify_connectivity()

    def get_eligible_offers(self, risk_level: str) -> dict:
        """
        Return offers connected to a customer risk segment.
        """

        if not isinstance(risk_level, str) or not risk_level.strip():
            return {
                "success": False,
                "error": "risk_level must be a non-empty string.",
            }

        normalized_risk = risk_level.strip().lower()

        risk_mapping = {
            "high": "High Risk",
            "high risk": "High Risk",
            "medium": "Medium Risk",
            "medium risk": "Medium Risk",
            "low": "Low Risk",
            "low risk": "Low Risk",
        }

        if normalized_risk not in risk_mapping:
            return {
                "success": False,
                "error": (
                    "Invalid risk level. "
                    "Expected High, Medium, or Low."
                ),
            }

        neo4j_risk = risk_mapping[normalized_risk]

        query = """
        MATCH (segment:CustomerSegment)-[:ELIGIBLE_FOR]->(offer:Offer)
        WHERE segment.name = $risk_level
        RETURN
            segment.name AS risk_level,
            offer.name AS offer_name,
            offer.description AS description
        ORDER BY offer.name
        """

        try:
            with self.driver.session() as session:
                result = session.run(
                    query,
                    risk_level=neo4j_risk,
                )

                offers = [
                    {
                        "name": record["offer_name"],
                        "description": record["description"],
                    }
                    for record in result
                ]

            return {
                "success": True,
                "query_type": "eligible_offers",
                "risk_level": neo4j_risk,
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
    ) -> dict:
        """
        Return offers related to a service and/or contract.
        """

        if not service and not contract:
            return {
                "success": False,
                "error": "At least one of service or contract is required.",
            }

        results = []

        try:
            with self.driver.session() as session:

                if service:
                    service_query = """
                    MATCH (service:Service)-[:RELATED_TO]->(offer:Offer)
                    WHERE toLower(service.name) = toLower($service)
                    RETURN
                        service.name AS source,
                        offer.name AS offer_name,
                        offer.description AS description
                    ORDER BY offer.name
                    """

                    service_result = session.run(
                        service_query,
                        service=service.strip(),
                    )

                    for record in service_result:
                        results.append(
                            {
                                "relationship": "RELATED_TO",
                                "source": record["source"],
                                "offer": record["offer_name"],
                                "description": record["description"],
                            }
                        )

                if contract:
                    contract_query = """
                    MATCH (contract:Contract)-[:ELIGIBLE_FOR]->(offer:Offer)
                    WHERE toLower(contract.name) = toLower($contract)
                    RETURN
                        contract.name AS source,
                        offer.name AS offer_name,
                        offer.description AS description
                    ORDER BY offer.name
                    """

                    contract_result = session.run(
                        contract_query,
                        contract=contract.strip(),
                    )

                    for record in contract_result:
                        results.append(
                            {
                                "relationship": "ELIGIBLE_FOR",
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

        print("\n--- High Risk Offers ---")

        result = tool.get_eligible_offers("High")

        print(result)

        print("\n--- Medium Risk Offers ---")

        result = tool.get_eligible_offers("Medium")

        print(result)

        print("\n--- Low Risk Offers ---")

        result = tool.get_eligible_offers("Low")

        print(result)

        print("\n--- Month-to-month Contract ---")

        result = tool.get_related_offers(
            contract="Month-to-month"
        )

        print(result)

        print("\n--- Internet Service ---")

        result = tool.get_related_offers(
            service="Internet Service"
        )

        print(result)

    finally:
        tool.close()


if __name__ == "__main__":
    main()
