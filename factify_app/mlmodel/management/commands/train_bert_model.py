import csv
import os

import torch
from django.conf import settings
from django.core.management.base import BaseCommand
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset
from tqdm import tqdm
from transformers import BertForSequenceClassification, BertTokenizerFast

from annotation.models import InformationLabel


LABEL_TO_ID = {
    "accurate": 0,
    "misinformation": 1,
}

ID_TO_LABEL = {
    0: "accurate",
    1: "misinformation",
}


class FactifyPostDataset(Dataset):
    def __init__(self, texts, labels, tokenizer, max_length=128):
        self.texts = list(texts)
        self.labels = list(labels)
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, index):
        encoding = self.tokenizer(
            self.texts[index],
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )

        item = {
            "input_ids": encoding["input_ids"].squeeze(0),
            "attention_mask": encoding["attention_mask"].squeeze(0),
            "labels": torch.tensor(self.labels[index], dtype=torch.long),
        }

        return item


class Command(BaseCommand):
    help = "Train BERT misinformation classifier using imported Factify labels"

    def add_arguments(self, parser):
        parser.add_argument("--epochs", type=int, default=1)
        parser.add_argument("--batch-size", type=int, default=8)
        parser.add_argument("--max-samples", type=int, default=5000)
        parser.add_argument("--max-samples-per-class", type=int, default=None)
        parser.add_argument("--model-name", type=str, default="bert-base-uncased")
        parser.add_argument("--curated-csv", type=str, default=None)
        parser.add_argument("--curated-repeat", type=int, default=5)

    def handle(self, *args, **options):
        epochs = options["epochs"]
        batch_size = options["batch_size"]
        max_samples = options["max_samples"]
        max_samples_per_class = options["max_samples_per_class"]
        model_name = options["model_name"]
        curated_csv = options["curated_csv"]
        curated_repeat = options["curated_repeat"]

        self.stdout.write("Loading labeled posts from database...")

        base_labels = (
            InformationLabel.objects
            .select_related("post")
            .filter(label__in=LABEL_TO_ID.keys())
            .exclude(post__post_text="")
        )

        if max_samples_per_class:
            labels = []
            for label_name in LABEL_TO_ID:
                class_labels = list(
                    base_labels
                    .filter(label=label_name)
                    .order_by("?")[:max_samples_per_class]
                )
                labels.extend(class_labels)
                self.stdout.write(
                    f"Loaded {len(class_labels)} {label_name} samples."
                )
        else:
            labels = base_labels.order_by("?")

            if max_samples:
                labels = labels[:max_samples]

        texts = []
        y = []

        for item in labels:
            texts.append(item.post.post_text)
            y.append(LABEL_TO_ID[item.label])

        curated_count = 0
        if curated_csv:
            curated_path = curated_csv
            if not os.path.isabs(curated_path):
                curated_path = os.path.join(settings.BASE_DIR, curated_path)

            if not os.path.exists(curated_path):
                self.stderr.write(f"Curated CSV not found: {curated_path}")
                return

            with open(curated_path, newline="", encoding="utf-8") as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    text = (row.get("text") or "").strip()
                    label = (row.get("label") or "").strip().lower()

                    if not text or label not in LABEL_TO_ID:
                        continue

                    for _ in range(curated_repeat):
                        texts.append(text)
                        y.append(LABEL_TO_ID[label])
                        curated_count += 1

            self.stdout.write(
                f"Loaded {curated_count} curated examples "
                f"from {curated_path}."
            )

        if len(texts) < 10:
            self.stderr.write("Not enough labeled data to train.")
            return

        self.stdout.write(f"Loaded {len(texts)} labeled posts.")

        train_texts, test_texts, train_labels, test_labels = train_test_split(
            texts,
            y,
            test_size=0.2,
            random_state=42,
            stratify=y,
        )

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.stdout.write(f"Using device: {device}")

        tokenizer = BertTokenizerFast.from_pretrained(model_name)
        model = BertForSequenceClassification.from_pretrained(
            model_name,
            num_labels=2,
            id2label=ID_TO_LABEL,
            label2id=LABEL_TO_ID,
        )
        model.to(device)

        train_dataset = FactifyPostDataset(train_texts, train_labels, tokenizer)
        test_dataset = FactifyPostDataset(test_texts, test_labels, tokenizer)

        train_loader = DataLoader(
            train_dataset,
            batch_size=batch_size,
            shuffle=True,
        )
        test_loader = DataLoader(
            test_dataset,
            batch_size=batch_size,
            shuffle=False,
        )

        optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)

        self.stdout.write("Starting BERT training...")

        model.train()
        for epoch in range(epochs):
            total_loss = 0.0
            progress = tqdm(train_loader, desc=f"Epoch {epoch + 1}/{epochs}")

            for batch in progress:
                optimizer.zero_grad()

                input_ids = batch["input_ids"].to(device)
                attention_mask = batch["attention_mask"].to(device)
                batch_labels = batch["labels"].to(device)

                outputs = model(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    labels=batch_labels,
                )

                loss = outputs.loss
                loss.backward()
                optimizer.step()

                total_loss += loss.item()
                progress.set_postfix(loss=loss.item())

            avg_loss = total_loss / len(train_loader)
            self.stdout.write(f"Epoch {epoch + 1} average loss: {avg_loss:.4f}")

        self.stdout.write("Evaluating model...")

        model.eval()
        predictions = []
        actual_labels = []

        with torch.no_grad():
            for batch in tqdm(test_loader, desc="Evaluating"):
                input_ids = batch["input_ids"].to(device)
                attention_mask = batch["attention_mask"].to(device)
                batch_labels = batch["labels"].to(device)

                outputs = model(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                )

                predicted_ids = torch.argmax(outputs.logits, dim=1)

                predictions.extend(predicted_ids.cpu().tolist())
                actual_labels.extend(batch_labels.cpu().tolist())

        accuracy = accuracy_score(actual_labels, predictions)
        report = classification_report(
            actual_labels,
            predictions,
            target_names=["accurate", "misinformation"],
        )

        self.stdout.write(f"Accuracy: {accuracy:.4f}")
        self.stdout.write(report)

        save_dir = os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "saved_models",
            "bert_factify",
        )
        os.makedirs(save_dir, exist_ok=True)

        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)

        self.stdout.write(
            self.style.SUCCESS(f"BERT model saved to: {save_dir}")
        )
