import os

from neo4j import GraphDatabase


def get_neo4j_driver():
    uri = os.getenv("NEO4J_URI")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")

    if not uri or not username or not password:
        raise RuntimeError(
            "Missing Neo4j environment variables: "
            "NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD"
        )

    return GraphDatabase.driver(
        uri,
        auth=(username, password),
    )


def safe_ratio(numerator, denominator):
    if denominator == 0:
        return 0.0

    return numerator / denominator


def get_entity_misinformation_ratio(session, entity_name):
    result = session.run(
        """
        MATCH (e:Entity {name: $entity_name})<-[:MENTIONS_ENTITY]-(p:SocialMediaPost)
        OPTIONAL MATCH (p)-[:HAS_INFORMATION_LABEL]->(l:InformationLabel)
        RETURN
            count(l) AS total_count,
            sum(CASE WHEN l.final_label = "misinformation" OR l.value = "misinformation" THEN 1 ELSE 0 END) AS misinformation_count
        """,
        entity_name=entity_name,
    ).single()

    total_count = result["total_count"] or 0
    misinformation_count = result["misinformation_count"] or 0

    return safe_ratio(misinformation_count, total_count)


def get_domain_misinformation_ratio(session, domain_name):
    result = session.run(
        """
        MATCH (d:Domain {name: $domain_name})<-[:BELONGS_TO_DOMAIN]-(p:SocialMediaPost)
        OPTIONAL MATCH (p)-[:HAS_INFORMATION_LABEL]->(l:InformationLabel)
        RETURN
            count(l) AS total_count,
            sum(CASE WHEN l.final_label = "misinformation" OR l.value = "misinformation" THEN 1 ELSE 0 END) AS misinformation_count
        """,
        domain_name=domain_name,
    ).single()

    total_count = result["total_count"] or 0
    misinformation_count = result["misinformation_count"] or 0

    return safe_ratio(misinformation_count, total_count)


def build_graph_context(domain, entities):
    driver = get_neo4j_driver()

    entity_scores = []

    try:
        with driver.session() as session:
            domain_ratio = get_domain_misinformation_ratio(
                session,
                domain,
            )

            for entity in entities:
                entity_name = entity.get("name")

                if not entity_name:
                    continue

                entity_scores.append(
                    {
                        "entity": entity_name,
                        "misinformation_ratio": get_entity_misinformation_ratio(
                            session,
                            entity_name,
                        ),
                    }
                )

    finally:
        driver.close()

    if entity_scores:
        entity_ratio = sum(
            item["misinformation_ratio"]
            for item in entity_scores
        ) / len(entity_scores)
    else:
        entity_ratio = 0.0

    graph_context_score = (
        0.5 * domain_ratio
        + 0.5 * entity_ratio
    )

    return {
        "domain_misinformation_ratio": domain_ratio,
        "entity_misinformation_ratios": entity_scores,
        "graph_context_score": graph_context_score,
    }
