# Factify Django System Explanation

This document explains the current Factify Django project from basic structure to the advanced hybrid AI pipeline. It is written so you can explain the project in a presentation, viva, report, or handoff.

## 1. Project Goal

Factify is a misinformation detection system for social media posts. The system combines:

- **Django web application** for dataset viewing, annotation, prediction, and UI.
- **BERT** for text-based misinformation classification.
- **LIME** for explainable AI word-importance explanation.
- **spaCy-assisted claim evidence** for detecting known misinformation claim themes.
- **Ontology/KG mapping** to structure posts, claims, domains, labels, models, entities, and explanations.
- **Neo4j Knowledge Graph** for storing graph relationships.
- **GAT** for graph-based learning from the exported knowledge graph.
- **Hybrid fusion** to combine BERT text output, claim evidence, graph score, and GAT output into a final decision.

Full forms:

- **BERT**: Bidirectional Encoder Representations from Transformers
- **LIME**: Local Interpretable Model-agnostic Explanations
- **KG**: Knowledge Graph
- **GAT**: Graph Attention Network
- **XAI**: Explainable Artificial Intelligence
- **Neo4j**: Graph database used for storing nodes and relationships
- **spaCy**: Natural Language Processing library used for text normalization and claim evidence preprocessing

## 2. Main Folder Structure

Workspace:

```text
D:\000SCRAPPINGG
```

Django project:

```text
D:\000SCRAPPINGG\factify_app
```

Important project files:

```text
factify_app/
  manage.py
  factify_app/
    settings.py
    urls.py
  dashboard/
  datasets/
  annotation/
  kg/
  ontology/
  mlmodel/
```

Important root files:

```text
annotated_dataset.csv
political_dataset_misinfo_X.csv
healthcare_x.csv
curated_health_examples.csv
misinformation_ontology (1).ttl
misdetect_publication_final.cypher
requirements.txt
.gitignore
```

Generated/local files that should not be committed:

```text
factify_app/db.sqlite3
factify_app/env/
factify_app/.env
factify_app/media/
factify_app/mlmodel/saved_models/
factify_app/mlmodel/graph_data/
```

## 3. Django Apps

The project contains these Django apps:

```text
dashboard
datasets
annotation
kg
ontology
mlmodel
```

Registered in:

```text
factify_app/factify_app/settings.py
```

Inside `INSTALLED_APPS`:

```python
'dashboard',
'datasets',
'annotation',
'kg',
'ontology',
'mlmodel',
```

## 4. Main URL Routing

File:

```text
factify_app/factify_app/urls.py
```

Important routes:

```python
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("datasets/", include("datasets.urls")),
    path("annotation/", include("annotation.urls")),
    path("mlmodel/", include("mlmodel.urls")),
]
```

Meaning:

- `/` opens dashboard.
- `/datasets/posts/` opens social media post list.
- `/annotation/` opens annotation review.
- `/mlmodel/predict/` opens BERT prediction page.
- `/admin/` opens Django admin.

## 5. Authentication

The prediction page is login protected.

File:

```text
factify_app/mlmodel/views.py
```

Code:

```python
@login_required(login_url="/admin/login/")
def predict_view(request):
```

Meaning:

- User must log in before using the prediction page.
- Login uses Django admin login.

Navbar login/logout status was added to templates:

```text
dashboard/templates/dashboard/home.html
datasets/templates/datasets/post_list.html
datasets/templates/datasets/post_detail.html
annotation/templates/annotation/annotation_list.html
annotation/templates/annotation/annotate_post.html
mlmodel/templates/mlmodel/predict.html
```

It shows:

```text
Logged in as username | Logout
```

or:

```text
Logged out | Login
```

Logout uses POST because Django does not allow logout by GET.

## 6. Dataset Model

File:

```text
factify_app/datasets/models.py
```

Main model:

```python
class SocialMediaPost(models.Model):
```

This was renamed from `Tweet` to `SocialMediaPost` to better match the ontology and future multi-platform data.

Important fields:

```text
post_id
platform
post_text
post_type
domain
claim_type
is_misinformation
sensitive_content
post_url
like_count
reply_count
repost_count
source_type
source_query
created_at
```

Ontology meaning:

```text
SocialMediaPost -> generic social media content
post_type -> OriginalTweet / Retweet / ReplyTweet
domain -> POL / HLT / EDU
claim_type -> AccurateClaim / MisinformationClaim / UnverifiedClaim
```

## 7. Dataset Import Command

File:

```text
factify_app/datasets/management/commands/import_annotated_dataset.py
```

Command:

```powershell
py manage.py import_annotated_dataset ..\healthcare_x.csv --name "Healthcare X Dataset"
```

It reads CSV columns like:

```text
text
tweet_type
domain
claim_type
is_misinformation
label_value
annotation_confidence
sensitive_content
rationale
```

It maps:

```text
label_value = 1 -> misinformation
label_value = 0 -> accurate
```

It creates:

```text
SocialMediaPost
InformationLabel
```

## 8. Annotation Model

File:

```text
factify_app/annotation/models.py
```

Main model:

```python
class InformationLabel(models.Model):
```

Important fields:

```text
post
label
confidence
annotator_type
annotator_name
annotation_method
annotation_notes
annotated_at
```

Allowed labels:

```text
misinformation
accurate
unverified
satire
```

Ontology meaning:

```text
SocialMediaPost -> hasInformationLabel -> InformationLabel
```

## 9. Dashboard

File:

```text
factify_app/dashboard/views.py
```

Dashboard computes:

```text
total_posts
total_labels
misinformation_count
accurate_count
sensitive_count
domain_counts
claim_type_counts
```

Template:

```text
factify_app/dashboard/templates/dashboard/home.html
```

## 10. Dataset Views

Files:

```text
factify_app/datasets/views.py
factify_app/datasets/urls.py
```

Routes:

```text
/datasets/posts/
/datasets/posts/<id>/
```

The list page uses pagination to avoid loading tens of thousands of rows at once.

Templates:

```text
factify_app/datasets/templates/datasets/post_list.html
factify_app/datasets/templates/datasets/post_detail.html
```

## 11. ML App

App:

```text
factify_app/mlmodel
```

Purpose:

- BERT training
- BERT prediction
- LIME explanation
- spaCy-assisted claim evidence detection
- prediction persistence
- Neo4j export
- graph feature extraction
- GAT dataset export
- GAT training
- hybrid fusion

## 12. BERT Training

File:

```text
factify_app/mlmodel/management/commands/train_bert_model.py
```

Command:

```powershell
py manage.py train_bert_model --epochs 2 --batch-size 4 --max-samples-per-class 1000 --curated-csv ..\curated_health_examples.csv --curated-repeat 10
```

Model:

```text
bert-base-uncased
```

Training flow:

```text
SocialMediaPost.post_text
-> BERT tokenizer
-> BertForSequenceClassification
-> accurate / misinformation
```

The command saves model files to:

```text
factify_app/mlmodel/saved_models/bert_factify/
```

This folder is ignored by Git because BERT model files are large.

## 13. Curated Health Examples

File:

```text
curated_health_examples.csv
```

Purpose:

- Correct known model weaknesses.
- Teach clear misinformation examples.
- Improve prediction on health conspiracy claims.

Example:

```text
COVID vaccines contain microchips -> misinformation
The World Health Organization recommends vaccination -> accurate
```

## 14. BERT Prediction Command

File:

```text
factify_app/mlmodel/management/commands/predict_bert_label.py
```

Command:

```powershell
py manage.py predict_bert_label "COVID vaccines contain microchips"
```

Output:

```text
Prediction
Confidence
Class probabilities
```

## 15. Prediction Web Page

Files:

```text
factify_app/mlmodel/views.py
factify_app/mlmodel/urls.py
factify_app/mlmodel/templates/mlmodel/predict.html
```

URL:

```text
/mlmodel/predict/
```

The page lets a logged-in user enter text and returns:

```text
BERT label
BERT confidence
accurate probability
misinformation probability
hybrid fusion result
LIME word explanation
KG preview nodes
KG preview relationships
interactive graph
```

## 16. LIME XAI

File:

```text
factify_app/mlmodel/views.py
```

LIME import:

```python
from lime.lime_text import LimeTextExplainer
```

Function:

```python
get_lime_explanation(text, predicted_label)
```

Meaning:

LIME creates many modified versions of the input sentence, asks BERT to predict each one, and estimates which words locally influenced the prediction.

LIME table columns:

```text
Word / Phrase
Weight
Effect
```

Meaning:

- Word/Phrase: the token or phrase LIME tested.
- Weight: strength of influence.
- Effect: supports or opposes the predicted label.

## 17. Rule-Based Explanation Layer

In addition to LIME, the system also produces a simple explanation summary:

```text
review_status
domain
claim_hint
highlighted_cues
ontology_mapping
limitations
```

This helps the UI show:

```text
Detected Domain
Important Text Cues
Review Status
Ontology Mapping
```

## 17.1 spaCy-Assisted Claim Evidence Layer

File:

```text
factify_app/mlmodel/claim_evidence.py
```

Purpose:

This layer detects known misinformation claim themes before the final hybrid decision is made. It is important because BERT can misclassify unusual or paraphrased misinformation. For example:

```text
The COVID vaccine changes your DNA as computer programs it
```

BERT may classify this as accurate, but the claim evidence layer detects:

```text
theme: vaccine_dna_alteration
label: misinformation
score: 0.9500
```

The evidence explanation shown in the UI is:

```text
Known false health claim: COVID vaccines do not alter human DNA or rewrite genetic code.
```

How spaCy is used:

```text
Input text
-> spaCy tokenization / lemmatization / text normalization
-> claim theme matching
-> evidence score and explanation
```

Current claim evidence themes include:

```text
vaccine_dna_alteration
vaccine_microchip_tracking
vaccine_infertility_claim
dangerous_fake_cure
trusted_vaccine_safety_statement
```

Why this improves the system:

- BERT is a statistical text classifier and may miss uncommon wording.
- Claim evidence catches known misinformation themes directly.
- The final system becomes more reliable than BERT alone.
- The explanation becomes clearer because the system can say which claim theme matched.

Important integrity note:

This is not hidden hardcoding. It is a curated knowledge/evidence layer. In a hybrid misinformation system, curated claim patterns are valid when they are documented and used transparently as graph/evidence signals rather than presented as pure model learning.

## 18. Claim Extraction

File:

```text
factify_app/mlmodel/views.py
```

Function:

```python
extract_claim_text(text)
```

Current version:

```text
Uses cleaned full input text as claim text.
```

Future improvement:

```text
Use advanced claim extraction or natural language processing.
```

## 19. Entity Extraction

File:

```text
factify_app/mlmodel/views.py
```

Function:

```python
extract_entities(text)
```

Current rule-based entities:

```text
COVID-19
Vaccine
World Health Organization
FDA
Government
5G
DNA
Microchip
Clinical Trial
```

Purpose:

These become KG entity nodes:

```text
SocialMediaPost -> MENTIONS_ENTITY -> Entity
```

## 20. PredictionRecord Model

File:

```text
factify_app/mlmodel/models.py
```

Model:

```python
class PredictionRecord(models.Model):
```

Purpose:

Every web prediction is saved permanently in SQLite.

Important fields:

```text
input_text
predicted_label
confidence
accurate_probability
misinformation_probability
detected_domain
claim_text
extracted_entities
lime_explanation
bert_embedding
kg_nodes
kg_relationships
claim_evidence
claim_evidence_score
claim_evidence_label
graph_embedding
graph_score
gat_probability
gat_label
hybrid_score
final_label
model_name
xai_method
created_at
```

This is the bridge from prediction UI to Neo4j and hybrid fusion.

## 21. BERT Embedding

Function:

```python
get_bert_embedding(text)
```

It extracts the BERT `[CLS]` vector:

```text
BERT [CLS] embedding -> text representation
```

This supports the hybrid architecture:

```text
text embedding + graph embedding -> fusion
```

## 22. KG Preview In UI

Function:

```python
build_kg_preview(text, result)
```

Creates preview nodes:

```text
SocialMediaPost
Claim
Domain
InformationLabel
BERTInformationLabel
BERTAccurateLabel / BERTMisinformationLabel
HybridFusionDecision
FinalAccurateLabel / FinalMisinformationLabel
MLModel
XAIExplanation
ClaimEvidence
```

Creates preview relationships:

```text
HAS_CLAIM
BELONGS_TO_DOMAIN
HAS_INFORMATION_LABEL
GENERATED_BY
PREDICTS_INITIAL_LABEL
HAS_FUSION_DECISION
USES_TEXT_MODEL
HAS_FINAL_LABEL
HAS_CLAIM_EVIDENCE
USES_CLAIM_EVIDENCE
EXPLAINED_BY
```

This is shown in the web UI before real Neo4j export.

Important:

The KG preview now separates:

```text
BERT initial label
Final hybrid label
```

This is necessary because BERT can be wrong while the hybrid fusion layer can correct the final decision.

## 23. Interactive JS Graph

Template:

```text
factify_app/mlmodel/templates/mlmodel/predict.html
```

Library:

```text
vis-network
```

Loaded by CDN:

```html
https://unpkg.com/vis-network/standalone/umd/vis-network.min.js
```

Purpose:

Shows KG preview interactively in browser.

Important:

This graph is UI preview only. The real KG is in Neo4j.

## 24. Neo4j Connection

Neo4j local URI:

```text
neo4j://127.0.0.1:7687
```

Credentials stored in:

```text
factify_app/.env
```

Example:

```env
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password
```

Settings load `.env` in:

```text
factify_app/factify_app/settings.py
```

With:

```python
from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")
```

## 25. Neo4j Export

File:

```text
factify_app/mlmodel/management/commands/export_predictions_to_neo4j.py
```

Command:

```powershell
py manage.py export_predictions_to_neo4j
```

It exports `PredictionRecord` rows to Neo4j.

Neo4j nodes:

```text
SocialMediaPost
Claim
Domain
InformationLabel
MLModel
XAIExplanation
HybridFusion
Entity
ClaimEvidence
```

Neo4j relationships:

```text
SocialMediaPost - HAS_CLAIM -> Claim
SocialMediaPost - BELONGS_TO_DOMAIN -> Domain
SocialMediaPost - HAS_INFORMATION_LABEL -> InformationLabel
Claim - HAS_CLAIM_EVIDENCE -> ClaimEvidence
InformationLabel - GENERATED_BY -> MLModel
InformationLabel - HAS_FUSION_DECISION -> HybridFusion
HybridFusion - USES_TEXT_MODEL -> MLModel
HybridFusion - USES_CLAIM_EVIDENCE -> ClaimEvidence
MLModel - EXPLAINED_BY -> XAIExplanation
SocialMediaPost - MENTIONS_ENTITY -> Entity
```

## 26. Useful Neo4j Queries

View all nodes:

```cypher
MATCH (n)
RETURN n
LIMIT 25;
```

View post relationships:

```cypher
MATCH (p:SocialMediaPost)-[r]->(n)
RETURN p, r, n;
```

View fusion results:

```cypher
MATCH (l:InformationLabel)-[:HAS_FUSION_DECISION]->(f:HybridFusion)
RETURN
  l.bert_label,
  f.gat_label,
  f.gat_probability,
  f.graph_score,
  f.hybrid_score,
  f.final_label
ORDER BY l.record_id DESC
LIMIT 10;
```

View explanation path:

```cypher
MATCH path =
(p:SocialMediaPost)-[:HAS_INFORMATION_LABEL]->(l:InformationLabel)-[:HAS_FUSION_DECISION]->(f:HybridFusion)-[:USES_TEXT_MODEL]->(m:MLModel)
RETURN path;
```

Clear graph if needed:

```cypher
MATCH (n)
DETACH DELETE n;
```

## 27. Graph Context Features

File:

```text
factify_app/mlmodel/graph_features.py
```

Purpose:

Queries Neo4j to calculate graph context features:

```text
domain_misinformation_ratio
entity_misinformation_ratios
graph_context_score
```

Example:

If `Vaccine` and `Microchip` are often connected to misinformation labels in the graph, graph context score increases.

## 28. Hybrid Fusion

File:

```text
factify_app/mlmodel/fusion.py
```

Purpose:

Combines:

```text
BERT misinformation probability
claim evidence score
graph score
GAT probability, if available
```

This is the highest-priority part of the final architecture. BERT is not the final answer. BERT produces an initial text probability, then the hybrid fusion layer combines it with graph/evidence signals.

Main variables:

```text
B = BERT misinformation probability
G = graph-based score
C = claim evidence probability
A = GAT misinformation probability
H = final hybrid score
```

Claim evidence conversion:

```text
If claim evidence label = misinformation:
    C = claim_evidence_score

If claim evidence label = accurate:
    C = 1 - claim_evidence_score
```

Fusion without claim evidence and without GAT:

```text
H = 0.70 * B + 0.30 * G
```

Fusion with claim evidence but without GAT:

```text
H = 0.55 * B + 0.25 * G + 0.20 * C
```

Fusion with GAT but without claim evidence:

```text
H = 0.55 * B + 0.20 * G + 0.25 * A
```

Fusion with both claim evidence and GAT:

```text
H = 0.45 * B + 0.20 * G + 0.20 * A + 0.15 * C
```

Claim evidence graph-score adjustment:

If a strong claim evidence theme matches, it also adjusts the graph score before final fusion:

```text
For misinformation evidence:
G = 0.65 * existing_graph_score + 0.35 * claim_evidence_score

For accurate evidence:
G = 0.75 * existing_graph_score + 0.25 * claim_evidence_score
```

Strong-evidence override:

For very strong known misinformation evidence, the system prevents BERT from dominating incorrectly:

```text
If claim evidence label = misinformation and score >= 0.90:
    H = max(H, 0.72)
```

For strong accurate evidence:

```text
If claim evidence label = accurate and score <= 0.15:
    H = min(H, 0.28)
```

Final label:

```text
hybrid_score >= 0.5 -> misinformation
hybrid_score < 0.5 -> accurate
```

This is the core hybrid architecture.

Example:

Input:

```text
The COVID vaccine changes your DNA as computer programs it
```

BERT result:

```text
BERT label = accurate
B = 0.1735
```

Claim evidence:

```text
theme = vaccine_dna_alteration
label = misinformation
C = 0.9500
```

Final fusion result:

```text
H = 0.7200
final_label = misinformation
```

Explanation:

BERT alone was wrong, but the hybrid layer corrected the result using claim evidence and graph score.

## 29. Update Hybrid Scores Command

File:

```text
factify_app/mlmodel/management/commands/update_hybrid_scores.py
```

Command:

```powershell
py manage.py update_hybrid_scores
```

Purpose:

Recomputes claim evidence, graph score, hybrid score, and final label for saved predictions.

## 30. Update Graph Context Scores Command

File:

```text
factify_app/mlmodel/management/commands/update_graph_context_scores.py
```

Command:

```powershell
py manage.py update_graph_context_scores
```

Purpose:

Uses Neo4j graph context to update saved prediction fusion values.

## 31. GAT-Ready Graph Dataset Export

File:

```text
factify_app/mlmodel/management/commands/export_gat_graph_dataset.py
```

Command:

```powershell
py manage.py export_gat_graph_dataset
```

Exports Neo4j graph into:

```text
factify_app/mlmodel/graph_data/
```

Generated files:

```text
nodes.json
edges.json
features.json
edge_index.json
edge_features.json
labels.json
metadata.json
```

These files prepare data for GAT training.

## 32. GAT Model

File:

```text
factify_app/mlmodel/gat.py
```

Classes:

```python
SimpleGATLayer
FactifyGAT
```

Full form:

```text
GAT = Graph Attention Network
```

Why GAT:

- It learns from graph neighborhood.
- It uses attention over connected nodes.
- It supports explainable graph reasoning better than a simple GCN.

## 33. GAT Training Command

File:

```text
factify_app/mlmodel/management/commands/train_gat_model.py
```

Command:

```powershell
py manage.py train_gat_model --epochs 100
```

Input:

```text
mlmodel/graph_data/*.json
```

Output:

```text
mlmodel/saved_models/gat_factify/gat_model.pt
```

This saved model is ignored by Git.

## 34. GAT Score Update Command

File:

```text
factify_app/mlmodel/management/commands/update_gat_scores.py
```

Command:

```powershell
py manage.py update_gat_scores
```

Purpose:

Loads:

```text
gat_model.pt
graph_data/*.json
```

Then updates each `PredictionRecord` with:

```text
gat_probability
gat_label
hybrid_score
final_label
```

## 35. Full Pipeline Command Flow

After adding predictions in the web UI:

```powershell
py manage.py export_predictions_to_neo4j
py manage.py update_graph_context_scores
py manage.py export_predictions_to_neo4j
py manage.py export_gat_graph_dataset
py manage.py train_gat_model --epochs 100
py manage.py update_gat_scores
py manage.py export_predictions_to_neo4j
```

Meaning:

1. Export saved predictions to Neo4j.
2. Use Neo4j graph context to update fusion.
3. Re-export updated fusion values.
4. Export graph data for GAT.
5. Train GAT.
6. Update records with GAT scores.
7. Re-export final GAT/fusion results to Neo4j.

## 36. Requirements

Important Python packages:

```text
django
python-dotenv
neo4j
torch
transformers
scikit-learn
tqdm
lime
spacy
pandas
```

Install example:

```powershell
pip install django python-dotenv neo4j torch transformers scikit-learn tqdm lime spacy pandas
```

Optional spaCy English model:

```powershell
python -m spacy download en_core_web_sm
```

## 37. GitHub Notes

Do commit:

```text
Django apps
management commands
migrations
templates
CSV datasets if allowed
ontology files
README/docs
```

Do not commit:

```text
env/
db.sqlite3
.env
media/
saved_models/
graph_data/
*.safetensors
*.pt
```

Reason:

- DB is local/generated.
- BERT/GAT model files are large/generated.
- `.env` contains password.

## 38. Current Architecture Summary

Current implemented architecture:

```text
User Input / Dataset Post
-> BERT text classifier
-> BERT text embedding
-> LIME word explanation
-> Claim extraction
-> Entity extraction
-> spaCy-assisted claim evidence detection
-> PredictionRecord saved in SQLite
-> Neo4j KG export
-> Graph context feature extraction
-> GAT graph model
-> Hybrid fusion
-> Final Factify decision
```

Final output includes:

```text
BERT label
BERT probability
LIME explanation
claim evidence theme and score
KG relationships
GAT probability
graph score
hybrid score
final label
```

## 39. What Is Still Future Work

Important future improvements:

```text
More prediction records for stronger GAT training
Educational dataset import
Better claim extraction
Better entity extraction with transformer NER
More curated claim-evidence themes with trusted references
Evidence links from WHO/CDC/FDA/Reuters/Snopes/PolitiFact
Graph visualization from live Neo4j inside Django
Model evaluation report tables
Full final report integration
```

## 40. One-Minute Explanation

Factify is a Django-based transparent misinformation detection system. It stores social media posts and labels, trains a BERT classifier for text-based misinformation prediction, and uses LIME to explain which words influenced the BERT prediction. Each web prediction is saved as a `PredictionRecord` with BERT probabilities, extracted claim, entities, LIME explanation, BERT embedding, claim evidence, graph score, hybrid score, and final label. The claim-evidence layer uses spaCy-assisted preprocessing to detect known misinformation themes such as vaccine DNA alteration or microchip tracking. The system exports saved predictions into Neo4j as a knowledge graph containing posts, claims, domains, labels, entities, BERT model nodes, LIME explanation nodes, claim evidence nodes, and hybrid fusion nodes. It can then extract graph data for a GAT model, train a graph attention network, update predictions with graph probabilities, and fuse BERT, claim evidence, graph score, and GAT score into a final hybrid misinformation decision.

## 41. How The Updated Version Is Better

Earlier version:

```text
BERT prediction
-> graph score / GAT
-> final fusion
```

Updated version:

```text
BERT prediction
-> spaCy-assisted claim evidence
-> graph score
-> optional GAT
-> final hybrid fusion
```

Why this is better:

- BERT can misclassify unusual wording.
- Claim evidence catches known misinformation themes directly.
- The ontology now shows both the BERT initial label and final hybrid label.
- The KG preview now includes `HybridFusionDecision` and `ClaimEvidence`.
- The final decision is more transparent because the UI explains why the hybrid system corrected or supported BERT.

Example improvement:

```text
Input: The COVID vaccine changes your DNA as computer programs it
BERT label: accurate
Claim evidence: vaccine_dna_alteration, misinformation, score 0.9500
Final hybrid label: misinformation
```

This proves the system is not simply a BERT classifier. It is a hybrid text, claim-evidence, graph, and fusion architecture.
