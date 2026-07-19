from django.core.management.base import BaseCommand

from mlmodel.domain_classifier import classify_domain


class Command(BaseCommand):
    help = "Predict domain for a text using saved domain classifier or fallback rules"

    def add_arguments(self, parser):
        parser.add_argument("text", type=str)

    def handle(self, *args, **options):
        text = options["text"]
        result = classify_domain(text)

        self.stdout.write(f"Text: {text}")
        self.stdout.write(f"Domain: {result['domain']}")
        self.stdout.write(f"Confidence: {result['confidence']:.4f}")
        self.stdout.write(f"Source: {result['source']}")

        probabilities = result.get("probabilities") or {}
        if probabilities:
            self.stdout.write("")
            self.stdout.write("Domain probabilities:")
            for domain, probability in probabilities.items():
                self.stdout.write(f"{domain}: {probability:.4f}")
