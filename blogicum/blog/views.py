from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post

User = get_user_model()


def filtered_select_posts(posts):
    return posts.select_related(
        'author', 'category', 'location'
    ).annotate(
        comment_count=Count('comments')
    ).filter(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    ).order_by('-pub_date', '-pk')


def paginate_posts(request, posts):
    paginator = Paginator(posts, POSTS_BY_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    page_obj = paginate_posts(
        request, filtered_select_posts(Post.objects.all())
    )
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related(
            'author', 'category', 'location'
        ).annotate(comment_count=Count('comments')),
        pk=post_id,
    )
    is_public = (
        post.is_published
        and post.pub_date <= now()
        and post.category is not None
        and post.category.is_published
    )
    if not is_public and request.user != post.author:
        return render(request, 'pages/404.html', status=404)

    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': post.comments.select_related('author'),
        'form': CommentForm(),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = filtered_select_posts(category.posts.all())
    page_obj = paginate_posts(request, posts)
    return render(request, 'blog/category.html', {
        'page_obj': page_obj,
        'category': category,
    })


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = Post.objects.filter(author=profile_user).select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by('-pub_date', '-pk')
    page_obj = paginate_posts(request, posts)
    return render(request, 'blog/profile.html', {
        'page_obj': page_obj,
        'profile': profile_user,
    })


@login_required
def create_post(request):
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None,
    )
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.pk)
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None,
        instance=post,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.pk)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post.pk)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related(
            'author', 'category', 'location'
        ).annotate(comment_count=Count('comments')),
        pk=post_id,
    )
    is_public = (
        post.is_published
        and post.pub_date <= now()
        and post.category is not None
        and post.category.is_published
    )
    if not is_public and request.user != post.author:
        return render(request, 'pages/404.html', status=404)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    else:
        return render(request, 'blog/detail.html', {
            'post': post,
            'comments': post.comments.select_related('author'),
            'form': form,
        })
    return redirect('blog:post_detail', post_id=post.pk)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment.objects.select_related('post'),
        pk=comment_id,
        post_id=post_id,
    )
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None,
        instance=comment,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': form,
        'comment': comment,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment.objects.select_related('post'),
        pk=comment_id,
        post_id=post_id,
    )
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})


@login_required
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def registration(request):
    from django.contrib.auth.forms import UserCreationForm

    form = UserCreationForm(
        request.POST if request.method == 'POST' else None
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('login')
    return render(request, 'registration/registration_form.html', {
        'form': form,
    })
