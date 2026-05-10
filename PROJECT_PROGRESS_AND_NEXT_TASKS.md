# Factify Project Progress and Next Tasks

This file summarizes what has been done so far and what remains. Use it as a handoff/checklist when continuing the project.

## Current Project Goal

Build a working proof-of-concept layout for:

```text
Factify: AI for Transparent Information
```

The full idea from the report is:

```text
Dataset / Scraper
-> Preprocessing
-> Claim + Entity + Domain Extraction
-> ML / DL Classification
-> Neo4j Knowledge Graph
-> Explainable AI
-> Django Web Interface
```

We are **not building everything at once**. We are building it in phases.

## Important Decision

The scraper is **not the main demo path** because live X/Twitter scraping can fail due to login, timeout, rate limits, or website changes.

For the working system, use:

```text
Existing labeled dataset -> Django -> ML/KG/XAI
```

Keep `scraper.py` as an optional data collection module.

## Files Checked in Main Folder

Main folder:

```text
D:\000SCRAPPINGG
```

Important files:

- `Factify_Case_Study_Final (1).pdf`
- `Technical_Documentation_v1.pdf`
- `Technical_Documntation_v1.tex`
- `scraper.py`
- `twitter_data.db`
- `misinformation_ontology (1).ttl`
- `misdetect_publication_final.cypher`
- `image.png`
- `639877140_1458958225843750_5253102143138536208_n.png`
- `README.md`
- `requirements.txt`
- `scraper qst ans .md`
- `ANNOTATION.md`
- `ONTOLOGY.md`
- `KG_NEO4J.md`

## What We Found

### Scraper

`scraper.py` exists and was checked.

It can:

- open Chromium using Playwright
- wait for manual X login
- scrape profile/search pages
- save tweets into SQLite

But live scraping is unstable, so it should not be required for the main proof demo.

### twitter_data.db

`twitter_data.db` exists, but scraping did not successfully provide useful data. Therefore, we decided **not to rely on it**.

### Ontology TTL

File:

```text
misinformation_ontology (1).ttl
```

It contains:

- ontology schema
- classes
- object properties
- datatype properties
- controlled vocabulary labels
- sample individuals

It includes only illustrative examples, such as:

- `CAIRDataset_v1`
- `tweet_001`
- `tweet_002`
- `claim_001`
- `label_tweet001`
- `label_tweet002`

Important conclusion:

```text
The TTL does not require a real dataset to exist or run.
It is mostly schema + small examples.
```

### Cypher / Neo4j KG

File:

```text
misdetect_publication_final.cypher
```

It creates a Neo4j property graph version of the ontology:

- constraints
- indexes
- ontology node
- class nodes
- property nodes
- entity/sample nodes
- relationships

Important conclusion:

```text
The Cypher file can run without an external dataset.
It creates ontology/KG structure plus sample nodes.
```

### Dataset Need

For ontology/KG demo:

```text
Dataset is not required.
```

For ML/DL/XAI:

```text
Dataset is required.
```

Minimum dataset columns:

```text
text,label
```

Better dataset columns:

```text
tweet_id,tweet_text,label,domain,source,date
```

Best dataset columns:

```text
tweet_id,tweet_text,label,domain,claim,source_url,evidence_url
```

Important note:

`CAIRDataset_v1` looks like a placeholder/sample dataset node. If the real CAIR-MisDetect dataset exists, use it. If not, use another public misinformation dataset and rename/update the dataset metadata later.

## Django Project Status

Django project folder:

```text
D:\000SCRAPPINGG\factify_app
```

Current clean structure:

```text
factify_app/
  env/
  manage.py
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
```

The nested project mistake was fixed by recreating the Django project with:

```powershell
django-admin startproject factify_app .
```

Apps were created:

- `dashboard`
- `datasets`
- `annotation`
- `kg`
- `ontology`

Django check passed:

```text
System check identified no issues
```

## URL Status

Main URL file:

```text
factify_app/factify_app/urls.py
```

It should contain:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("datasets/", include("datasets.urls")),
]
```

Important lesson:

Templates are not included directly in URLs.

Django flow:

```text
urls.py -> views.py -> template.html
```

## Documentation Files Created

These interview/prep files were created:

- `scraper qst ans .md`
- `ANNOTATION.md`
- `ONTOLOGY.md`
- `KG_NEO4J.md`

They explain scraper, annotation, ontology, and KG concepts in interview Q&A style.

## Recommended Final System Structure

Inside:

```text
D:\000SCRAPPINGG\factify_app
```

Recommended target structure:

```text
factify_app/
  manage.py
  db.sqlite3
  requirements.txt
  .env

  factify_app/
    settings.py
    urls.py

  dashboard/
    views.py
    urls.py
    templates/dashboard/

  datasets/
    models.py
    views.py
    urls.py
    import_data.py
    templates/datasets/

  annotation/
    models.py
    views.py
    templates/annotation/

  ontology/
    views.py
    services.py
    files/
      misinformation_ontology.ttl
      misdetect_publication_final.cypher
    templates/ontology/

  kg/
    neo4j_client.py
    cypher_queries.py
    views.py
    templates/kg/

  ml_engine/
    preprocess.py
    train_baseline.py
    train_transformer.py
    predict.py
    saved_models/

  xai/
    explain.py
    shap_explainer.py
    templates/xai/

  static/
    css/
    js/
    images/

  media/
    datasets/
```

## Phase Plan

### Phase 1: Django Foundation

Goal:

```text
Data exists -> Django stores it -> UI displays it
```

Tasks:

- register apps in `settings.py`
- create `Tweet` and `DatasetSource` models
- create `InformationLabel` model
- register models in admin
- create dashboard view
- create tweet list view
- create tweet detail view
- create basic templates
- run migrations
- create superuser

### Phase 2: Dataset Import

Goal:

```text
Existing dataset CSV -> Django Tweet + Label models
```

Tasks:

- find/provide labeled misinformation dataset
- place dataset in `media/datasets/`
- create import command
- import rows into Django DB
- show tweets in UI

### Phase 3: Annotation Module

Goal:

```text
Tweet -> InformationLabel
```

Tasks:

- display labels beside tweets
- allow manual label update
- add confidence score
- add annotation method
- add annotator name/type

### Phase 4: Baseline ML

Goal:

```text
Tweet text -> misinformation/accurate prediction
```

Tasks:

- preprocess text
- train TF-IDF + Logistic Regression
- save model with `joblib`
- create prediction page
- show label and confidence

### Phase 5: Ontology Page

Goal:

```text
Show ontology in the web interface
```

Tasks:

- copy TTL/Cypher into `ontology/files/`
- display ontology classes
- explain key classes:
  - Tweet
  - User
  - Claim
  - Domain
  - InformationLabel
  - Annotator
  - Dataset

### Phase 6: Neo4j KG

Goal:

```text
Django -> Neo4j -> graph explanation
```

Tasks:

- install Neo4j Python driver
- load Cypher file into Neo4j
- connect Django to Neo4j
- run simple graph queries
- show explanation path:

```text
Tweet -> Claim -> Label -> Domain -> Evidence
```

### Phase 7: Explainable AI

Goal:

```text
Prediction + why explanation
```

Tasks:

- use LIME or SHAP
- show important words
- show model confidence
- combine with KG path explanation

### Phase 8: Deep Learning

Goal:

```text
BERT/RoBERTa based classifier
```

Tasks:

- install `torch` and `transformers`
- fine-tune or use pretrained transformer
- compare baseline vs transformer
- show results in dashboard

### Phase 9: GNN

Goal:

```text
Graph-based reasoning
```

This is advanced and can be kept as final/future extension unless time allows.

## What To Work On Next

Next immediate task:

```text
Complete Phase 1: Django Foundation
```

Start with these files:

```text
factify_app/factify_app/settings.py
factify_app/datasets/models.py
factify_app/annotation/models.py
factify_app/datasets/admin.py
factify_app/annotation/admin.py
factify_app/dashboard/views.py
factify_app/dashboard/urls.py
factify_app/datasets/views.py
factify_app/datasets/urls.py
factify_app/dashboard/templates/dashboard/home.html
factify_app/datasets/templates/datasets/tweet_list.html
factify_app/datasets/templates/datasets/tweet_detail.html
```

## Commands To Continue

Activate environment:

```powershell
cd D:\000SCRAPPINGG\factify_app
.\env\Scripts\activate
```

Check Django:

```powershell
python manage.py check
```

Run migrations after model changes:

```powershell
python manage.py makemigrations
python manage.py migrate
```

Create admin user:

```powershell
python manage.py createsuperuser
```

Run server:

```powershell
python manage.py runserver
```

Open:

```text
http://127.0.0.1:8000/
http://127.0.0.1:8000/admin/
http://127.0.0.1:8000/datasets/tweets/
```

## Best Explanation For Project Defense

Use this answer:

```text
Factify is designed as a transparent misinformation detection system. The ontology and Neo4j knowledge graph provide structured representation of tweets, claims, users, labels, domains, and evidence. The web interface is built with Django. Since live scraping is unstable due to platform restrictions, the working prototype uses an existing labeled dataset as input. The scraper remains an optional data collection module. The system first demonstrates dataset management, annotation, ontology-backed KG explanation, and then adds ML/DL and explainable AI in later phases.
```

