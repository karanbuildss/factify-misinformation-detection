# Knowledge Graph and Neo4j Interview Q&A Guide

This guide explains `misdetect_publication_final.cypher` and the knowledge graph part of your Factify/MisDetect project in beginner-friendly interview style.

## 1. Big Picture

### Q1. What is a knowledge graph?

A knowledge graph is a graph-based representation of knowledge. It stores entities as nodes and relationships as edges.

### Q2. What is Neo4j?

Neo4j is a graph database. It stores data as nodes, relationships, labels, and properties.

### Q3. What is Cypher?

Cypher is Neo4j's query language. It is used to create, query, and update graph data.

### Q4. What does `misdetect_publication_final.cypher` do?

It creates a Neo4j property graph version of the MisDetect ontology. It creates ontology nodes, class nodes, property nodes, entity nodes, and relationships between them.

### Q5. Is this script a data scraper?

No. It does not scrape data. It creates the ontology/KG structure and sample individuals in Neo4j.

### Q6. Is this the complete Factify KG?

It is the ontology publication KG and sample graph. A full Factify KG would also include many real scraped tweets, extracted claims, annotations, and evidence.

## 2. Ontology vs Knowledge Graph

### Q7. What is the difference between ontology and KG?

The ontology is the schema: classes, properties, and meaning. The KG is the actual graph data using that schema.

### Q8. What is the TTL file?

`misinformation_ontology (1).ttl` is the semantic web ontology in RDF/OWL Turtle format.

### Q9. What is the Cypher file?

`misdetect_publication_final.cypher` maps the ontology into Neo4j's property graph model.

### Q10. Why convert TTL ontology to Neo4j?

Neo4j is easier for interactive graph querying, visualization, and application integration. It is useful for showing relationships and explanation paths.

### Q11. Does Neo4j store RDF triples directly?

Not by default. Neo4j stores property graphs. This script represents ontology concepts as nodes and relationships.

## 3. Neo4j Basics

### Q12. What is a node?

A node is an entity in the graph, such as a class, property, tweet, user, or claim.

### Q13. What is a relationship?

A relationship is a directed edge connecting two nodes.

### Q14. What is a label in Neo4j?

A label categorizes nodes. In your script, labels include:

- `Ontology`
- `Class`
- `Property`
- `Entity`
- `BlankNode`

### Q15. What is a property in Neo4j?

A property is a key-value pair stored on a node or relationship.

Example:

```cypher
SET c.localName = "Tweet"
```

### Q16. What is `MERGE`?

`MERGE` finds an existing pattern or creates it if it does not exist. It is useful for idempotent scripts.

### Q17. What does idempotent mean?

It means the script can be run multiple times without creating duplicate data.

### Q18. Why does the script use `MERGE` instead of `CREATE`?

`CREATE` always creates new nodes. `MERGE` avoids duplicates by matching existing nodes first.

### Q19. What is `MATCH`?

`MATCH` finds existing nodes or relationships.

### Q20. What is `SET`?

`SET` assigns properties to nodes or relationships.

## 4. Script Structure

### Q21. How many main sections does the Cypher script have?

It has 14 sections:

1. Constraints and indexes
2. Ontology declaration node
3. External vocabulary class stubs
4. MisDetect class nodes
5. Class hierarchy
6. Equivalent class edges
7. SKOS broader edges
8. AllDisjointClasses blank nodes
9. Object property nodes
10. Datatype property nodes
11. Named individual/entity nodes
12. Instance-level object property edges
13. IS_DEFINED_BY sweep
14. Graph connectivity fixes

### Q22. Why must constraints run first?

Constraints enforce uniqueness before data insertion. This prevents duplicate nodes with the same URI.

### Q23. Why does the script say Neo4j 5+?

The constraint syntax used is Neo4j 5 compatible:

```cypher
CREATE CONSTRAINT ... IF NOT EXISTS FOR (n:Label) REQUIRE n.uri IS UNIQUE;
```

## 5. Constraints and Indexes

### Q24. What is a constraint?

A constraint enforces a rule in the database.

### Q25. What uniqueness constraints are created?

The script creates unique URI constraints for:

- `Ontology`
- `Class`
- `Property`
- `Entity`
- `BlankNode`

### Q26. Why is `uri` unique?

URI is the stable identifier for ontology resources. Two nodes with the same URI would represent the same thing, causing duplicates and confusion.

### Q27. What is an index?

An index speeds up lookup by a property.

### Q28. What indexes are created?

Indexes are created for:

- class local name
- class qualified name
- entity local name
- property local name

### Q29. Why are indexes useful?

They make queries faster when searching by names.

## 6. Ontology Node

### Q30. What is the `Ontology` node?

It represents the ontology declaration itself.

### Q31. What properties are stored on the ontology node?

Examples:

- URI
- local name
- title
- description
- creator
- publisher
- license
- version
- prior version
- comment
- seeAlso

### Q32. Why store ontology metadata in Neo4j?

It makes the graph self-describing. Users can query who created it, what version it is, and what it represents.

## 7. Class Nodes

### Q33. What is a `Class` node?

A `Class` node represents an ontology class such as `Tweet`, `User`, or `Claim`.

### Q34. How many MisDetect classes does the script create?

The script comments state it creates 33 MisDetect classes.

### Q35. What external class stubs are created?

Examples:

- `sioc:Post`
- `sioc:UserAccount`
- `prov:Entity`
- `prov:Agent`
- `prov:Activity`
- `foaf:Agent`
- `foaf:Person`
- `nif:String`
- `oa:Annotation`
- `schema:Place`

### Q36. Why create external vocabulary stubs?

The MisDetect ontology aligns with external vocabularies. Stubs allow Neo4j to represent those external classes and connect them with relationships.

### Q37. What is `localName`?

It is the short name of the resource, such as `Tweet`.

### Q38. What is `localNameQualified`?

It is the prefix plus local name, such as `mis:Tweet`.

### Q39. What is `isDefinedBy`?

It stores the URI of the ontology that defines the node.

## 8. Class Hierarchy

### Q40. What relationship represents subclassing?

```text
SUBCLASS_OF
```

### Q41. Example of subclassing?

```text
OriginalTweet SUBCLASS_OF Tweet
Tweet SUBCLASS_OF SocialMediaPost
```

### Q42. Why represent class hierarchy in Neo4j?

It allows graph queries and visualizations of the ontology taxonomy.

### Q43. Does `SUBCLASS_OF` automatically infer instance types in Neo4j?

No. Neo4j does not automatically infer that an `OriginalTweet` instance is also a `Tweet` unless you query hierarchy paths or add reasoning logic.

## 9. Equivalent Classes and Broader Edges

### Q44. What is `EQUIVALENT_CLASS`?

It represents OWL equivalent class alignment.

### Q45. Why are equivalent class edges bidirectional?

Equivalence is symmetric. If A is equivalent to B, B is equivalent to A.

### Q46. What is `SKOS_BROADER`?

It represents broader concept relationships, especially for concept hierarchy semantics.

## 10. Blank Nodes

### Q47. What is a blank node?

In RDF, a blank node is an unnamed resource. In this script, blank nodes represent anonymous OWL axiom groups.

### Q48. What is `BlankNode` used for here?

It represents `owl:AllDisjointClasses` groups.

### Q49. What is `HAS_DISJOINT_MEMBER`?

It connects a blank node axiom group to the classes that are disjoint.

### Q50. Why model disjoint classes?

It documents that certain classes should not overlap, such as `VerifiedUser` and `UnverifiedUser`.

## 11. Property Nodes

### Q51. What is a `Property` node?

It represents an ontology property, either object property or datatype property.

### Q52. What are object property nodes?

They represent relationships between entities, such as:

- `hasAuthor`
- `hasClaim`
- `belongsToDomain`
- `hasInformationLabel`
- `annotatedBy`

### Q53. What are datatype property nodes?

They represent literal fields, such as:

- `tweetText`
- `likeCount`
- `labelValue`
- `annotationConfidence`

### Q54. What is `HAS_DOMAIN`?

It links a property node to its domain class.

### Q55. What is `HAS_RANGE`?

It links a property node to its range class.

### Q56. Why model domain and range in Neo4j?

It preserves ontology semantics. Users can query what class a property starts from and what class it points to.

### Q57. What is `INVERSE_OF`?

It links inverse properties such as `hasAuthor` and `authored`.

### Q58. What is `SUBPROPERTY_OF`?

It models property hierarchy. For example, some MisDetect properties may be subproperties of PROV-O properties.

## 12. Entity Nodes

### Q59. What is an `Entity` node?

An `Entity` node represents a named individual or instance, such as a specific tweet, user, claim, label, or dataset.

### Q60. What example entity nodes exist?

Examples:

- `tweet_001`
- `tweet_002`
- `claim_001`
- `user_samriddha_pathak`
- `user_retweeter_01`
- `label_tweet001`
- `label_tweet002`
- `CAIRDataset_v1`
- `annotator_expert_01`
- `annotationEvent_001`

### Q61. What is `INSTANCE_OF`?

It connects an entity node to its class node.

Example:

```text
tweet_001 INSTANCE_OF OriginalTweet
```

### Q62. Why use `INSTANCE_OF` instead of Neo4j labels like `:Tweet`?

The script uses a generic `Entity` label and represents ontology class membership as graph edges. This keeps the ontology model explicit and queryable.

### Q63. Can an entity have multiple `INSTANCE_OF` edges?

Yes. For example, `SamriddhaPathak` is both `foaf:Person` and `prov:Agent`.

## 13. Instance-Level Relationships

### Q64. What does Section 12 create?

It creates real relationships between example individuals.

### Q65. What relationship connects tweet to user?

```text
HAS_AUTHOR
```

### Q66. What relationship connects user back to tweet?

```text
AUTHORED
```

### Q67. What relationship connects tweet to claim?

```text
HAS_CLAIM
```

### Q68. What relationship connects claim back to tweet?

```text
IS_CLAIM_OF
```

### Q69. What relationship connects tweet to domain?

```text
BELONGS_TO_DOMAIN
```

### Q70. What relationship connects tweet to label?

```text
HAS_INFORMATION_LABEL
```

### Q71. What relationship connects tweet to hashtags?

```text
HAS_HASHTAG
```

### Q72. What relationship connects tweet to dataset?

```text
DERIVED_FROM_DATASET
```

### Q73. What relationship connects retweet to original tweet?

```text
IS_RETWEET_OF
```

### Q74. What relationship connects label to annotator?

```text
ANNOTATED_BY
```

### Q75. What relationship connects label to annotation event?

```text
ANNOTATION_METHOD
```

### Q76. What relationship connects claim to evidence?

```text
REFUTED_BY
```

## 14. Connectivity Fixes

### Q77. What is the `IS_DEFINED_BY` sweep?

It connects all classes, properties, and entities defined by the ontology back to the ontology node.

### Q78. Why is `IS_DEFINED_BY` useful?

It makes the ontology node a central hub and helps users understand which ontology defines each resource.

### Q79. What are graph connectivity fixes?

They are extra relationships added so that external vocabulary nodes and blank nodes are not disconnected islands.

### Q80. What is `IMPORTS_FROM`?

It connects the ontology node to external vocabulary stubs such as PROV-O, FOAF, SIOC, NIF, OA, and Schema.org.

### Q81. Why avoid disconnected islands?

Disconnected nodes are harder to explore and explain in graph visualization. Connectivity fixes make the graph more navigable.

## 15. Running the Cypher Script

### Q82. How do you run the KG script?

Open Neo4j Browser or Neo4j Desktop, connect to a Neo4j 5+ database, and run the content of `misdetect_publication_final.cypher`.

### Q83. What should be run first?

Section 1 constraints and indexes should run first.

### Q84. Can the full script be rerun?

Yes, it is designed to be idempotent because it uses `MERGE` and `IF NOT EXISTS`.

### Q85. What could go wrong when running it?

Possible issues:

- Neo4j version too old
- syntax mismatch
- constraints fail due to duplicate URI nodes
- partial previous import with conflicting data
- copy/paste execution problems

## 16. Useful Verification Queries

### Q86. How do you count nodes by label?

```cypher
MATCH (n)
RETURN labels(n) AS labels, count(*) AS count;
```

### Q87. How do you count relationship types?

```cypher
MATCH ()-[r]->()
RETURN type(r) AS relationship, count(*) AS count
ORDER BY count DESC;
```

### Q88. How do you view the ontology class hierarchy?

```cypher
MATCH (child:Class)-[:SUBCLASS_OF]->(parent:Class)
RETURN child.localName, parent.localName;
```

### Q89. How do you find tweets and their authors?

```cypher
MATCH (t:Entity)-[:HAS_AUTHOR]->(u:Entity)
RETURN t.localName, u.localName;
```

### Q90. How do you find tweets and labels?

```cypher
MATCH (t:Entity)-[:HAS_INFORMATION_LABEL]->(l:Entity)
RETURN t.localName, l.localName, l.labelValue, l.annotationConfidence;
```

### Q91. How do you find claims and evidence?

```cypher
MATCH (c:Entity)-[:REFUTED_BY]->(u:Entity)
RETURN c.localName, c.label, u.urlValue, u.urlDomain;
```

### Q92. How do you find retweets?

```cypher
MATCH (rt:Entity)-[:IS_RETWEET_OF]->(orig:Entity)
RETURN rt.localName, orig.localName;
```

## 17. Interview Reasoning Questions

### Q93. Interviewer: Why use Neo4j for Factify?

Answer:

Factify needs to explain relationships among tweets, users, claims, labels, domains, hashtags, and evidence. Neo4j is strong for relationship-heavy data and graph visualization.

### Q94. Interviewer: Why not just use SQLite?

Answer:

SQLite is good for tabular storage, but a knowledge graph is better for connected reasoning and explanation paths. For example, "tweet -> claim -> evidence -> label -> annotator" is naturally graph-shaped.

### Q95. Interviewer: What does this KG explain?

Answer:

It can explain how a tweet is connected to its author, claim, domain, label, annotation provenance, hashtags, dataset, and evidence.

### Q96. Interviewer: What is the role of URI?

Answer:

URI is the global unique identifier for ontology resources. It prevents ambiguity and supports interoperability.

### Q97. Interviewer: Why does the script use generic labels like `Class` and `Entity`?

Answer:

It models the ontology itself as data. Classes are nodes, properties are nodes, and instances are entity nodes connected by `INSTANCE_OF`.

### Q98. Interviewer: What is the limitation of this Neo4j KG?

Answer:

Neo4j does not automatically perform full OWL reasoning. Also, this script contains sample individuals, not a large real scraped dataset.

### Q99. Interviewer: How would you connect scraper data to Neo4j?

Answer:

Create a Python importer that reads `twitter_data.db`, maps each tweet row to ontology concepts, and uses the Neo4j driver to create `Tweet`, `User`, `Hashtag`, `Claim`, `Domain`, and `InformationLabel` entity nodes plus relationships.

### Q100. Interviewer: What is the next practical step?

Answer:

Build the SQLite-to-Neo4j import pipeline. The scraper already stores tweets in SQLite, and the ontology/KG schema exists. The missing bridge is mapping scraped tweets into KG nodes and relationships.

## 18. KG Extension Pipeline

### Q101. What should a real Factify KG pipeline look like?

```text
scraper.py -> twitter_data.db -> preprocessing -> claim/entity extraction
-> annotation/classification -> Neo4j importer -> Factify KG
```

### Q102. What nodes should be created from scraper data?

At minimum:

- Tweet
- User
- Hashtag
- URL
- Dataset

Later:

- Claim
- Domain
- InformationLabel
- Annotator
- Evidence URL

### Q103. What relationships should be created?

At minimum:

- Tweet `HAS_AUTHOR` User
- Tweet `HAS_HASHTAG` Hashtag
- Tweet `CONTAINS_URL` URL
- Tweet `DERIVED_FROM_DATASET` Dataset

Later:

- Tweet `HAS_CLAIM` Claim
- Tweet `BELONGS_TO_DOMAIN` Domain
- Tweet `HAS_INFORMATION_LABEL` InformationLabel
- InformationLabel `ANNOTATED_BY` Annotator

### Q104. What properties from `scraper.py` map to KG?

Scraper fields:

- `tweet_id` -> `tweetID`
- `tweet_text` -> `tweetText`
- `timestamp` -> `tweetDate`
- `like_count` -> `likeCount`
- `reply_count` -> `replyCount`
- `retweet_count` -> `retweetCount`
- `author_username` -> `userName`
- `author_display_name` -> `userDisplayName`

## 19. Best Short Interview Answer

### Q105. Explain the KG script in one minute.

The Cypher script converts the MisDetect ontology into a Neo4j property graph. It creates unique constraints and indexes, then creates nodes for the ontology, classes, properties, external vocabulary stubs, and sample individuals. It represents ontology structure using relationships such as `SUBCLASS_OF`, `EQUIVALENT_CLASS`, `HAS_DOMAIN`, `HAS_RANGE`, and `INSTANCE_OF`. It also creates instance-level relationships such as `HAS_AUTHOR`, `HAS_CLAIM`, `BELONGS_TO_DOMAIN`, `HAS_INFORMATION_LABEL`, and `ANNOTATED_BY`. The result is a navigable graph that supports transparent explanation of misinformation data.

