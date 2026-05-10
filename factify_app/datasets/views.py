from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404
from .models import SocialMediaPost


def post_list(request):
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

    return render(request, "datasets/post_list.html", context)


def post_detail(request, pk):
    post = get_object_or_404(SocialMediaPost, pk=pk)

    context = {
        "post": post,
    }

    return render(request, "datasets/post_detail.html", context)


tweet_list = post_list
tweet_detail = post_detail
