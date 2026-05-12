from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404, redirect

from datasets.models import SocialMediaPost
from .models import InformationLabel
from .forms import InformationLabelForm


def annotation_list(request):
    post_queryset = (
        SocialMediaPost.objects
        .select_related("dataset", "information_label")
        .all()
        .order_by("-created_at")
    )
    paginator = Paginator(post_queryset, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "posts": page_obj.object_list,
    }

    return render(request, "annotation/annotation_list.html", context)


@staff_member_required(login_url="/admin/login/")
def annotate_post(request, pk):
    post = get_object_or_404(SocialMediaPost, pk=pk)

    label, created = InformationLabel.objects.get_or_create(
        post=post,
        defaults={
            "label": "unverified",
            "confidence": 0.0,
            "annotator_type": "human",
            "annotator_name": "",
            "annotation_method": "Manual review",
            "annotation_notes": "",
        },
    )

    if request.method == "POST":
        form = InformationLabelForm(request.POST, instance=label)

        if form.is_valid():
            form.save()
            return redirect("annotation_list")
    else:
        form = InformationLabelForm(instance=label)

    context = {
        "post": post,
        "form": form,
    }

    return render(request, "annotation/annotate_post.html", context)


annotate_tweet = annotate_post
