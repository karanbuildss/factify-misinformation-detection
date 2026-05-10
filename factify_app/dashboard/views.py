from django.shortcuts import render
from datasets.models import SocialMediaPost
from annotation.models import InformationLabel


def home(request):
    total_posts = SocialMediaPost.objects.count()
    total_labels = InformationLabel.objects.count()

    misinformation_count = InformationLabel.objects.filter(
        label="misinformation"
    ).count()

    accurate_count = InformationLabel.objects.filter(
        label="accurate"
    ).count()

    sensitive_count = SocialMediaPost.objects.filter(
        sensitive_content=True
    ).count()

    domain_counts = {
        "Political": SocialMediaPost.objects.filter(domain="POL").count(),
        "Healthcare": SocialMediaPost.objects.filter(domain="HLT").count(),
        "Educational": SocialMediaPost.objects.filter(domain="EDU").count(),
    }

    claim_type_counts = {
        "Accurate Claim": SocialMediaPost.objects.filter(claim_type="AccurateClaim").count(),
        "Misinformation Claim": SocialMediaPost.objects.filter(claim_type="MisinformationClaim").count(),
        "Unverified Claim": SocialMediaPost.objects.filter(claim_type="UnverifiedClaim").count(),
        "Satirical Claim": SocialMediaPost.objects.filter(claim_type="SatiricalClaim").count(),
    }

    context = {
        "total_posts": total_posts,
        "total_labels": total_labels,
        "misinformation_count": misinformation_count,
        "accurate_count": accurate_count,
        "sensitive_count": sensitive_count,
        "domain_counts": domain_counts,
        "claim_type_counts": claim_type_counts,
    }

    return render(request, "dashboard/home.html", context)
