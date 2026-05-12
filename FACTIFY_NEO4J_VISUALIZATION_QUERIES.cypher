// Factify Neo4j visualization queries
// Use these AFTER running FACTIFY_NEO4J_GRAPH_EXPORT.cypher.
// Copy ONE query at a time into Neo4j Query and run it.

// 1. Show the latest full prediction graph
MATCH path = (post:SocialMediaPost)-[*1..3]-(connected)
WITH path, post
ORDER BY post.record_id DESC
LIMIT 80
RETURN path;

// 2. Show one complete graph for a specific prediction record
// Change record_id: 16 to any prediction record you want.
MATCH path = (post:SocialMediaPost {record_id: 16})-[*1..3]-(connected)
RETURN path;

// 3. Show the important hybrid decision flow only
MATCH path =
  (post:SocialMediaPost)-[:HAS_INFORMATION_LABEL]->
  (label:InformationLabel)-[:HAS_FUSION_DECISION]->
  (fusion:HybridFusion)
RETURN path
ORDER BY post.record_id DESC
LIMIT 10;

// 4. Show BERT + LIME explanation connection
MATCH path =
  (post:SocialMediaPost)-[:HAS_INFORMATION_LABEL]->
  (label:InformationLabel)-[:GENERATED_BY]->
  (model:MLModel)-[:EXPLAINED_BY]->
  (xai:XAIExplanation)
RETURN path
LIMIT 20;

// 5. Show post, claim, domain, label, fusion, and entities
MATCH path = (post:SocialMediaPost)-[
  rel:HAS_CLAIM|BELONGS_TO_DOMAIN|HAS_INFORMATION_LABEL|MENTIONS_ENTITY
]->(node)
RETURN path
LIMIT 60;

// 6. Show misinformation-only prediction graphs
MATCH path = (post:SocialMediaPost)-[*1..3]-(connected)
WHERE EXISTS {
  MATCH (post)-[:HAS_INFORMATION_LABEL]->(label:InformationLabel)
  WHERE label.final_label = "misinformation"
}
RETURN path
LIMIT 80;

// 7. Show compact result table for explanation during presentation
MATCH (post:SocialMediaPost)-[:HAS_INFORMATION_LABEL]->(label:InformationLabel)
MATCH (label)-[:HAS_FUSION_DECISION]->(fusion:HybridFusion)
RETURN
  post.record_id AS record_id,
  post.text AS post_text,
  label.bert_label AS bert_label,
  label.bert_misinformation_probability AS bert_misinformation_probability,
  fusion.gat_label AS gat_label,
  fusion.gat_probability AS gat_probability,
  fusion.graph_score AS graph_score,
  fusion.hybrid_score AS hybrid_score,
  fusion.final_label AS final_label
ORDER BY record_id DESC
LIMIT 10;

