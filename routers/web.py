from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from auth import Db, WEB_COOKIE, current_user
from crud_likes import get_likes_count, has_liked
from crud_posts import author_drafts, author_posts, delete_draft
from models import Subscription, User
from routers import categories, posts, users
from schemas import Credentials, Id, PostIn

ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=ROOT / "templates")
templates.env.globals["category_images"] = {
    "Город": "library.jpg",
    "Прогулки": "riverside.png",
    "Еда": "apricot-pastries.png",
    "Новости": "coffee.png",
}
router = APIRouter(include_in_schema=False)


def browser_user(request: Request, db: Db) -> User | None:
    token = request.cookies.get(WEB_COOKIE)
    if token:
        try:
            return current_user(db, HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))
        except HTTPException as error:
            if error.status_code != 401:
                raise
    return None


BrowserUser = Annotated[User | None, Depends(browser_user)]


def render(request, template, user, status_code=200, **context):
    return templates.TemplateResponse(request, template, {"user": user, **context}, status_code=status_code)


def redirect(path):
    return RedirectResponse(path, status_code=303)


def post_form(request, db, user, post=None, values=None, error=None):
    if values is None:
        values = post or {}
    return render(request, "editor.html", user, 400 if error else 200,
                  categories=categories.list_categories(db), post=post, values=values, error=error)


@router.get("/")
def home():
    return redirect("/web")


@router.get("/web/login")
def login_page(request: Request, user: BrowserUser):
    return render(request, "login.html", user)


@router.post("/web/login")
def sign_in(request: Request, db: Db, email: Annotated[str, Form()], password: Annotated[str, Form()]):
    try:
        token = users.login(Credentials(email=email, password=password), db)
    except (ValidationError, HTTPException):
        return render(request, "login.html", None, 401, error="Неверный email или пароль", email=email)
    response = redirect("/web")
    response.set_cookie(WEB_COOKIE, token.access_token, max_age=3600, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https", path="/web")
    return response


@router.post("/web/logout")
def sign_out():
    response = redirect("/web/login")
    response.delete_cookie(WEB_COOKIE, path="/web")
    return response


@router.get("/web")
def feed(request: Request, db: Db, user: BrowserUser, category_id: int | None = None):
    if user is None:
        return redirect("/web/login")
    entries = posts.list_posts(db, category_id)
    return render(request, "feed.html", user, entries=entries,
                  categories=categories.list_categories(db), selected_category=category_id)


@router.get("/web/drafts")
def drafts(request: Request, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    return render(request, "feed.html", user, entries=author_drafts(db, user.id),
                  categories=categories.list_categories(db), drafts=True)


@router.get("/web/posts/new")
def new_post(request: Request, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    if user.role == "admin":
        raise HTTPException(403, "Посты создают пользователи и модераторы")
    return post_form(request, db, user)


@router.get("/web/posts/{post_id}")
def detail(request: Request, post_id: Id, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    post = posts.get_post(post_id, db, user)
    like_count = get_likes_count(db, post_id) if post.status == "published" else 0
    liked = has_liked(db, user.id, post_id) if post.status == "published" else False
    subscribed = db.get(Subscription, (user.id, post.author_id)) is not None
    return render(request, "post.html", user, post=post, category=categories.get_category(post.category_id, db),
                  like_count=like_count, liked=liked, subscribed=subscribed)


@router.post("/web/posts/{post_id}/subscription")
def change_subscription(post_id: Id, db: Db, user: BrowserUser,
                        background_tasks: BackgroundTasks, subscribed: Annotated[bool, Form()]):
    if user is None:
        return redirect("/web/login")
    post = posts.published_post(post_id, db)
    set_subscription(post.author_id, db, user, background_tasks, subscribed)
    return redirect(f"/web/posts/{post_id}")


@router.get("/web/authors/{author_id}")
def author_profile(request: Request, author_id: Id, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    author = users.get_user(author_id, db)
    subscribed = db.get(Subscription, (user.id, author_id)) is not None
    return render(request, "author.html", user, author=author,
                  entries=author_posts(db, author_id), subscribed=subscribed)


@router.post("/web/authors/{author_id}/subscription")
def change_author_subscription(author_id: Id, db: Db, user: BrowserUser,
                               background_tasks: BackgroundTasks, subscribed: Annotated[bool, Form()]):
    if user is None:
        return redirect("/web/login")
    set_subscription(author_id, db, user, background_tasks, subscribed)
    return redirect(f"/web/authors/{author_id}")


def set_subscription(author_id, db, user, background_tasks, subscribed):
    if subscribed:
        users.subscribe(author_id, db, user, background_tasks)
    else:
        users.unsubscribe(author_id, db, user)


@router.post("/web/posts/{post_id}/like")
def change_like(post_id: Id, db: Db, user: BrowserUser, liked: Annotated[bool, Form()]):
    if user is None:
        return redirect("/web/login")
    if liked:
        posts.add_like(post_id, db, user)
    else:
        posts.remove_like(post_id, db, user)
    return redirect(f"/web/posts/{post_id}")


@router.get("/web/posts/{post_id}/edit")
def edit_post(request: Request, post_id: Id, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    post = posts.get_post(post_id, db, user)
    if post.author_id != user.id:
        raise HTTPException(403, "Редактировать пост может только автор")
    return post_form(request, db, user, post)


@router.post("/web/posts")
def create(request: Request, db: Db, user: BrowserUser,
           title: Annotated[str, Form()], body: Annotated[str, Form()], category_id: Annotated[int, Form()]):
    return save_post(request, db, user, title, body, category_id)


@router.post("/web/posts/{post_id}/edit")
def update(request: Request, post_id: Id, db: Db, user: BrowserUser,
           title: Annotated[str, Form()], body: Annotated[str, Form()], category_id: Annotated[int, Form()]):
    return save_post(request, db, user, title, body, category_id, post_id)


def save_post(request, db, user, title, body, category_id, post_id=None):
    if user is None:
        return redirect("/web/login")
    post = posts.get_post(post_id, db, user) if post_id is not None else None
    values = {"title": title.strip(), "body": body.strip(), "category_id": category_id}
    try:
        data = PostIn(**values)
    except ValidationError:
        return post_form(request, db, user, post, values, "Укажите заголовок до 200 символов, текст и рубрику.")
    if post is None:
        post = posts.create_post(data, db, user)
    else:
        post = posts.change_post(post_id, data, db, user)
    return redirect(f"/web/posts/{post.id}")


@router.post("/web/posts/{post_id}/publish")
def publish(post_id: Id, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    posts.publish_post(post_id, db, user)
    return redirect(f"/web/posts/{post_id}")


@router.post("/web/posts/{post_id}/delete")
def remove_draft(post_id: Id, db: Db, user: BrowserUser):
    if user is None:
        return redirect("/web/login")
    delete_draft(db, post_id, user.id)
    return redirect("/web/drafts")
