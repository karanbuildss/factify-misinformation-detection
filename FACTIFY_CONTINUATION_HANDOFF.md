# Factify Continuation Handoff

Use this file to continue the project in a new chat/session. It summarizes the aim, folder state, what has been completed, important decisions, current dataset status, and next tasks.

## 1. Project Aim

Project name:

```text
Factify: AI for Transparent Information
```

Goal:

Build a working prototype of a transparent misinformation detection system using:

```text
Dataset
-> Django Web Interface
-> Annotation
-> ML / Semantic Model
-> Ontology
-> Neo4j Knowledge Graph
-> Explainable AI
```

The full conceptual architecture from the report is:

```text
Data collection / Dataset
-> Preprocessing
-> Claim + Entity + Domain Extraction
-> Transformer / ML Classification
-> Knowledge Graph construction in Neo4j
-> Explainable AI
-> Web dashboard
```

We are not building everything at once. We are building in phases.

## 2. Main Workspace

Main folder:

```text
D:\000SCRAPPINGG
```

Django project folder:

```text
D:\000SCRAPPINGG\factify_app
```

## 3. Important Files In Main Folder

Important research/project files:

```text
Factify_Case_Study_Final (1).pdf
Technical_Documentation_v1.pdf
Technical_Documntation_v1.tex
misinformation_ontology (1).ttl
misdetect_publication_final.cypher
scraper.py
README.md
PROJECT_PROGRESS_AND_NEXT_TASKS.md
```

Datasets:

```text
annotated_dataset.csv
political_dataset_misinfo_X.csv
```

The political dataset was also copied into Django media:

```text
D:\000SCRAPPINGG\factify_app\media\datasets\political_dataset_misinfo_X.csv
```

## 4. Django Project Structure

Current Django project:

```text
factify_app/
  env/
  manage.py
  db.sqlite3

  factify_app/
    settings.py
    urls.py
    asgi.py
    wsgi.py

  dashboard/
  datasets/
  annotation/
  kg/
  ontology/

  media/
    datasets/
      annotated_dataset.csv
      political_dataset_misinfo_X.csv
```

Django apps created:

```text
dashboard
datasets
annotation
kg
ontology
```

## 5. Django Apps Registered

In:

```text
factify_app/factify_app/settings.py
```

Apps should be included:

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'dashboard',
    'datasets',
    'annotation',
    'kg',
    'ontology',
]
```

## 6. URLs

Main URL file:

```text
factify_app/factify_app/urls.py
```

Should include:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("datasets/", include("datasets.urls")),
    path("annotation/", include("annotation.urls")),
]
```

Important lesson:

```text
Templates are not included in urls.py.
Flow is urls.py -> views.py -> template.html.
```

## 7. Dataset Model

File:

```text
factify_app/datasets/models.py
```

Current important models:

```python
class DatasetSource(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=100, default="existing_dataset")
    uploaded_at = models.DateTimeField(auto_now_add=True)
```

```python
class Tweet(models.Model):
    dataset = models.ForeignKey(
        DatasetSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tweets"
    )

    tweet_id = models.CharField(max_length=100, unique=True)
    author_username = models.CharField(max_length=150, blank=True)
    author_display_name = models.CharField(max_length=200, blank=True)
    tweet_text = models.TextField()

    tweet_type = models.CharField(max_length=100, blank=True)
    domain = models.CharField(max_length=50, blank=True)
    claim_type = models.CharField(max_length=100, blank=True)
    is_misinformation = models.BooleanField(default=False)
    sensitive_content = models.BooleanField(default=False)

    tweet_url = models.URLField(blank=True)

    like_count = models.IntegerField(default=0)
    reply_count = models.IntegerField(default=0)
    retweet_count = models.IntegerField(default=0)

    timestamp = models.DateTimeField(null=True, blank=True)
    scraped_at = models.DateTimeField(null=True, blank=True)

    source_type = models.CharField(max_length=100, blank=True)
    source_query = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
```

Important note:

The model is currently named `Tweet`, but future Reddit data is expected. For now, keep `Tweet` and later add:

```python
platform = models.CharField(max_length=50, default="twitter")
```

This allows:

```text
twitter
reddit
facebook
news
```

At the ontology level, this maps to:

```text
SocialMediaPost
```

## 8. Annotation Model

File:

```text
factify_app/annotation/models.py
```

Important model:

```python
class InformationLabel(models.Model):
    LABEL_CHOICES = [
        ("misinformation", "Misinformation"),
        ("accurate", "Accurate"),
        ("unverified", "Unverified"),
        ("satire", "Satire"),
    ]

    ANNOTATOR_TYPE_CHOICES = [
        ("human", "Human Annotator"),
        ("model", "Automated Model"),
    ]

    tweet = models.OneToOneField(
        Tweet,
        on_delete=models.CASCADE,
        related_name="information_label"
    )

    label = models.CharField(max_length=50, choices=LABEL_CHOICES)
    confidence = models.FloatField(default=0.0)
    annotator_type = models.CharField(max_length=50, choices=ANNOTATOR_TYPE_CHOICES, default="human")
    annotator_name = models.CharField(max_length=200, blank=True)
    annotation_method = models.CharField(max_length=200, blank=True)
    annotation_notes = models.TextField(blank=True)
    annotated_at = models.DateTimeField(auto_now_add=True)
```

This maps to ontology idea:

```text
Tweet -> hasInformationLabel -> InformationLabel
InformationLabel -> annotatedBy -> Annotator
InformationLabel -> annotationMethod -> AnnotationEvent
```

## 9. Dataset Import Command

File:

```text
factify_app/datasets/management/commands/import_annotated_dataset.py
```

Purpose:

Import CSV datasets with this schema:

```text
text,tweet_type,domain,claim_type,is_misinformation,label_value,annotation_confidence,sensitive_content,rationale
```

Important: The importer was updated to accept dataset name:

```powershell
python manage.py import_annotated_dataset media\datasets\political_dataset_misinfo_X.csv --name "Political Misinformation Dataset"
```

The file should import:

```python
from django.utils.text import slugify
```

This is needed for dataset-specific tweet IDs.

Important importer idea:

```python
dataset_name = options["name"]
dataset_slug = slugify(dataset_name)
tweet_id = row.get("tweet_id") or f"{dataset_slug}_{index:06d}"
```

This avoids ID collisions between multiple datasets.

## 10. Current Dataset Status

### Old Small Dataset

File:

```text
annotated_dataset.csv
```

Stats:

```text
100 rows
91 accurate / non-misinformation
9 misinformation
Domains:
POL 86
HLT 11
EDU 3
```

Use:

```text
Small UI/demo testing only.
```

### New Political Dataset

File:

```text
political_dataset_misinfo_X.csv
```

Stats:

```text
24,277 rows
14,233 accurate / non-misinformation
10,044 misinformation
No missing values
No duplicate text
Same schema as 100-row dataset
```

Domain distribution:

```text
POL: 24,266
HLT: 9
EDU: 2
```

Meaning:

This is basically a political misinformation dataset, even though it has a few HLT/EDU rows.

Use:

```text
Main current dataset for ML training and demo.
```

Important explanation:

```text
For this prototype, the larger political misinformation dataset is used for model training. The ontology supports multiple domains, and future Reddit/health/education datasets can be added using the same importer.
```

## 11. Import Status

At one point, the political dataset imported with old IDs:

```text
factify_demo_0001 ...
```

This happened before the slug fix.

Recommended clean state:

1. Add `slugify` import if not already done.
2. Clear current imported data if needed.
3. Reimport political dataset cleanly.

Clear DB data:

```powershell
python manage.py shell
```

Then:

```python
from annotation.models import InformationLabel
from datasets.models import Tweet, DatasetSource

InformationLabel.objects.all().delete()
Tweet.objects.all().delete()
DatasetSource.objects.all().delete()

exit()
```

Reimport:

```powershell
python manage.py import_annotated_dataset media\datasets\political_dataset_misinfo_X.csv --name "Political Misinformation Dataset"
```

Expected:

```text
Imported 24277 tweets. Skipped 0 existing tweets.
```

## 12. Current UI Pages

Dashboard:

```text
http://127.0.0.1:8000/
```

Tweet list:

```text
http://127.0.0.1:8000/datasets/tweets/
```

Tweet detail:

```text
http://127.0.0.1:8000/datasets/tweets/<id>/
```

Annotation list:

```text
http://127.0.0.1:8000/annotation/
```

Admin:

```text
http://127.0.0.1:8000/admin/
```

## 13. Templates Created/Edited

Dashboard:

```text
factify_app/dashboard/templates/dashboard/home.html
```

Tweet list:

```text
factify_app/datasets/templates/datasets/tweet_list.html
```

Tweet detail:

```text
factify_app/datasets/templates/datasets/tweet_detail.html
```

Annotation:

```text
factify_app/annotation/templates/annotation/annotation_list.html
factify_app/annotation/templates/annotation/annotate_tweet.html
```

Tweet detail page now shows:

```text
Tweet text
Ontology Mapping:
  tweet_type
  domain
  claim_type
  is_misinformation
  sensitive_content
Annotation:
  label
  confidence
  annotator
  method
  rationale
```

## 14. Annotation Phase Completed

Annotation phase added:

```text
/annotation/
/annotation/tweet/<id>/
```

Files:

```text
annotation/forms.py
annotation/views.py
annotation/urls.py
annotation/templates/annotation/annotation_list.html
annotation/templates/annotation/annotate_tweet.html
```

Purpose:

Allow viewing and editing labels, confidence, annotator info, method, and rationale.

## 15. Important Concept Clarifications

### AccurateClaim vs AccurateLabel

```text
AccurateClaim = the claim type/content is accurate.
AccurateLabel = annotation/veracity label assigned to tweet or claim.
```

Example:

```text
Tweet -> hasClaim -> AccurateClaim
Tweet -> hasInformationLabel -> AccurateLabel
```

### Domain Source

Domain values come from the dataset column:

```text
domain
```

Current values:

```text
POL
HLT
EDU
```

The system is not generating domains yet. Domains are imported annotations.

## 16. ML Decision Discussion

We paused before ML implementation to discuss method choices.

### TF-IDF + Logistic Regression

Purpose:

```text
Simple, fast, explainable baseline model.
```

Good because:

- works on small/medium data
- easy to explain
- fast on CPU
- good baseline
- interpretable word features

Use:

```text
Tweet text -> TF-IDF -> Logistic Regression -> label + confidence
```

### Sentence Transformer + Logistic Regression

Purpose:

```text
Semantic model without full BERT/RoBERTa fine-tuning.
```

Good because:

- captures meaning better than TF-IDF
- can use pretrained embeddings
- less risky than fine-tuning BERT on small data
- suitable middle ground

Recommended pipeline:

```text
Tweet text -> SentenceTransformer(all-MiniLM-L6-v2) -> embeddings -> Logistic Regression
```

### BERT/RoBERTa

Purpose:

```text
Advanced deep learning semantic classifier.
```

But:

- needs more data
- training is heavier
- may need GPU
- harder to debug
- harder to explain

Recommendation:

```text
Use TF-IDF baseline first.
Then Sentence Transformer semantic model.
Reserve BERT/RoBERTa fine-tuning for later or larger datasets.
```

### Logistic Regression vs Random Forest

Recommended:

```text
Logistic Regression
```

Why:

- better for text features
- works well with TF-IDF and embeddings
- less overfitting than Random Forest for sparse text
- simple probability output

Random Forest may be useful later for structured metadata features.

## 17. Reddit Future Support

Future Reddit datasets are expected.

Important decision:

Do not rename everything right now.

Keep current `Tweet` model for now, but later add:

```python
platform = models.CharField(max_length=50, default="twitter")
```

Then importer can support:

```text
twitter
reddit
```

Future command idea:

```powershell
python manage.py import_annotated_dataset media\datasets\reddit_dataset.csv --name "Reddit Dataset" --platform reddit
```

Ontology future extension:

```text
SocialMediaPost
  Tweet
  RedditPost
  RedditComment
```

But do not implement Reddit ontology extension yet unless Reddit dataset format is confirmed.

## 18. Recommended Next Task

Next task should be:

```text
Start Baseline ML Phase
```

But first ensure importer is clean and political dataset imported cleanly.

Then create:

```text
factify_app/ml_engine/
  __init__.py
  train_baseline.py
  predict.py
  saved_models/
```

Install:

```powershell
python -m pip install scikit-learn joblib
```

Baseline training:

```text
Tweet.tweet_text -> Tweet.is_misinformation
```

Train/test split:

```text
80% train
20% test
stratified by label
```

Use:

```python
LogisticRegression(class_weight="balanced")
```

Metrics:

```text
accuracy
precision
recall
F1-score
confusion matrix
```

Do not rely only on accuracy.

## 19. Commands To Continue

Activate environment:

```powershell
cd D:\000SCRAPPINGG\factify_app
.\env\Scripts\activate
```

Check Django:

```powershell
python manage.py check
```

Run server:

```powershell
python manage.py runserver
```

Reimport political dataset if needed:

```powershell
python manage.py import_annotated_dataset media\datasets\political_dataset_misinfo_X.csv --name "Political Misinformation Dataset"
```

Check counts:

```powershell
python manage.py shell -c "from datasets.models import Tweet, DatasetSource; from annotation.models import InformationLabel; print(DatasetSource.objects.count(), Tweet.objects.count(), InformationLabel.objects.count())"
```

## 20. Best Defense Explanation

Use this:

```text
Factify is a transparent misinformation detection prototype. The current system uses a large annotated political misinformation dataset with tweet text, domain, claim type, label, confidence, sensitive-content flag, and rationale. Django is used for dataset management, dashboard, and annotation review. The ontology and Neo4j scripts provide the knowledge representation layer for tweets, claims, domains, labels, annotators, datasets, and evidence. The scraper remains an optional data collection module, but the prototype uses stable annotated datasets for reproducibility. The next phase is ML: a TF-IDF + Logistic Regression baseline, followed by a Sentence Transformer semantic model, and later transformer/GNN extensions.
```

