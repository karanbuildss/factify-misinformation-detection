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

from mlmodel.domain_classifier import DOMAIN_ID_TO_LABEL, DOMAIN_LABEL_TO_ID


class DomainDataset(Dataset):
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

        return {
            "input_ids": encoding["input_ids"].squeeze(0),
            "attention_mask": encoding["attention_mask"].squeeze(0),
            "labels": torch.tensor(self.labels[index], dtype=torch.long),
        }


class Command(BaseCommand):
    help = "Train BERT domain classifier for Healthcare/Political/Education/General"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dataset",
            default=os.path.join(
                settings.BASE_DIR,
                "mlmodel",
                "domain_data",
                "domain_training_dataset.csv",
            ),
        )
        parser.add_argument("--epochs", type=int, default=2)
        parser.add_argument("--batch-size", type=int, default=8)
        parser.add_argument("--model-name", type=str, default="bert-base-uncased")
        parser.add_argument("--max-length", type=int, default=128)

    def handle(self, *args, **options):
        dataset_path = options["dataset"]
        epochs = options["epochs"]
        batch_size = options["batch_size"]
        model_name = options["model_name"]
        max_length = options["max_length"]

        if not os.path.exists(dataset_path):
            self.stderr.write(
                f"Dataset not found: {dataset_path}. "
                "Run build_domain_training_dataset first."
            )
            return

        texts = []
        labels = []

        with open(dataset_path, newline="", encoding="utf-8") as dataset_file:
            reader = csv.DictReader(dataset_file)
            for row in reader:
                text = (row.get("text") or "").strip()
                domain = (row.get("domain") or "").strip()

                if not text or domain not in DOMAIN_LABEL_TO_ID:
                    continue

                texts.append(text)
                labels.append(DOMAIN_LABEL_TO_ID[domain])

        if len(texts) < 100:
            self.stderr.write("Not enough domain training data.")
            return

        self.stdout.write(f"Loaded {len(texts)} domain samples.")

        train_texts, test_texts, train_labels, test_labels = train_test_split(
            texts,
            labels,
            test_size=0.2,
            random_state=42,
            stratify=labels,
        )

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.stdout.write(f"Using device: {device}")

        tokenizer = BertTokenizerFast.from_pretrained(model_name)
        model = BertForSequenceClassification.from_pretrained(
            model_name,
            num_labels=len(DOMAIN_LABEL_TO_ID),
            id2label=DOMAIN_ID_TO_LABEL,
            label2id=DOMAIN_LABEL_TO_ID,
        )
        model.to(device)

        train_dataset = DomainDataset(train_texts, train_labels, tokenizer, max_length)
        test_dataset = DomainDataset(test_texts, test_labels, tokenizer, max_length)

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

        self.stdout.write("Starting domain classifier training...")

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

        self.stdout.write("Evaluating domain classifier...")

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

        target_names = [
            DOMAIN_ID_TO_LABEL[index]
            for index in sorted(DOMAIN_ID_TO_LABEL)
        ]
        accuracy = accuracy_score(actual_labels, predictions)
        report = classification_report(
            actual_labels,
            predictions,
            target_names=target_names,
        )

        self.stdout.write(f"Accuracy: {accuracy:.4f}")
        self.stdout.write(report)

        save_dir = os.path.join(
            settings.BASE_DIR,
            "mlmodel",
            "saved_models",
            "domain_classifier",
        )
        os.makedirs(save_dir, exist_ok=True)

        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)

        self.stdout.write(
            self.style.SUCCESS(f"Domain classifier saved to: {save_dir}")
        )
