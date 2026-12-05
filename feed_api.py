"""The Community feed: posts, likes and comments, like a social news feed (owner: B).

Like route_api.py, this lives in its own Blueprint. Rules live in feed_rules.py.
Every finished hunt shows up as a post by itself; players can also write their own posts.
The page (/community) is served by journey_api.py.
"""

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import IntegrityError

from auth_api import current_user
from feed_rules import (FEED_PAGE_SIZE, MAX_COMMENTS_SHOWN, avatar, like_summary, parse_comment, parse_offset,
                        parse_post, parse_reply, reply_start, time_ago)
from friends import parse_feed_filter
from friends_api import friend_ids_of
from journey_log import format_duration, format_pace
from models import (CommentReply, Journey, Notification, Post, PostComment, PostLike, PostShare, Treasure, User,
                    add_missing_hunt_posts, db)
from notify_api import notify
from notify_rules import COMMENT, LIKE, REPLY, SHARE
from rate_limit import slow_down_message, wait_left
from shares import parse_share, share_target
from shop_api import has_badge  # A: the Explorer badge from the shop

feed_api = Blueprint("feed_api", __name__)


def _login_needed():
    return jsonify(error="Log in first"), 401


def _add_missing_hunt_posts():
    try:
        add_missing_hunt_posts()
    except IntegrityError:  # another request added the same posts at the same moment
        db.session.rollback()


def _hunt_dict(journey, treasure_name):
    return {
        "treasure": treasure_name,
        "distance_km": round(journey.distance_m / 1000, 2),
        "time": format_duration(journey.duration_s),
        "pace": format_pace(journey.distance_m, journey.duration_s),
        "steps": journey.steps,
        "calories": journey.calories,
    }


class _Loaded:
    """Everything the feed shows about some posts, loaded in a few queries for all of them together.

    Asking once per post (its comments, then its likes, then its author...) took about 14 database
    trips per post: fine on a laptop, slow on Neon, where every trip crosses the network.
    """

    def __init__(self, posts):
        ids = [p.id for p in posts]
        self.share_links = {link.post_id: link for link in self._rows(PostShare, PostShare.post_id, ids)}
        original_ids = [link.original_id for link in self.share_links.values() if link.original_id]
        self.posts = {p.id: p for p in posts}
        self.posts.update({p.id: p for p in self._rows(Post, Post.id, original_ids)})
        self.comments = self._group(self._rows(PostComment, PostComment.post_id, ids, PostComment.id), "post_id")
        comment_ids = [c.id for rows in self.comments.values() for c in rows]
        self.replies = self._group(self._rows(CommentReply, CommentReply.comment_id, comment_ids, CommentReply.id),
                                   "comment_id")
        self.likes = self._group(self._rows(PostLike, PostLike.post_id, ids, PostLike.id.desc()), "post_id")
        self.share_counts = dict(db.session.execute(
            db.select(PostShare.original_id, db.func.count()).where(PostShare.original_id.in_(ids))
            .group_by(PostShare.original_id)).all()) if ids else {}
        journey_ids = [p.journey_id for p in self.posts.values() if p.journey_id]
        self.journeys = {j.id: (j, name) for j, name in db.session.execute(
            db.select(Journey, Treasure.name).join(Treasure, Treasure.id == Journey.treasure_id)
            .where(Journey.id.in_(journey_ids))).all()} if journey_ids else {}
        user_ids = {p.user_id for p in self.posts.values()}
        for group in (self.comments, self.replies, self.likes):
            user_ids |= {row.user_id for rows in group.values() for row in rows}
        self.names = dict(db.session.execute(db.select(User.id, User.username).where(User.id.in_(user_ids))).all()) \
            if user_ids else {}

    @staticmethod
    def _rows(model, column, values, order=None):
        if not values:
            return []
        query = db.select(model).where(column.in_(values))
        return db.session.execute(query.order_by(order) if order is not None else query).scalars().all()

    @staticmethod
    def _group(rows, key):
        grouped = {}
        for row in rows:
            grouped.setdefault(getattr(row, key), []).append(row)
        return grouped

    def hunt(self, post):
        if not post.journey_id or post.journey_id not in self.journeys:
            return None
        return _hunt_dict(*self.journeys[post.journey_id])


def _reply_dict(reply, me, names):
    name = names[reply.user_id]
    return {
        "id": reply.id,
        "author": name,
        "avatar": avatar(name),
        "author_badge": has_badge(reply.user_id),  # A: Explorer badge from the shop
        "text": reply.text,
        "ago": time_ago(reply.created_at),
        "mine": reply.user_id == me.id,
        "reply_start": reply_start(name),  # tapping Reply on a reply starts "@name "
    }


def _comment_dict(comment, me, loaded=None):
    if loaded is None:  # one comment on its own (just written)
        loaded = _Loaded([])
        loaded.replies = {comment.id: []}
        loaded.names = {comment.user_id: comment.user.username}
    name = loaded.names[comment.user_id]
    return {
        "id": comment.id,
        "author": name,
        "avatar": avatar(name),
        "author_badge": has_badge(comment.user_id),  # A: Explorer badge from the shop
        "text": comment.text,
        "ago": time_ago(comment.created_at),
        "mine": comment.user_id == me.id,
        # B: shown indented under the comment
        "replies": [_reply_dict(r, me, loaded.names) for r in loaded.replies.get(comment.id, [])],
    }


def _likes_summary(likes, me, names):
    liked_by_me = any(like.user_id == me.id for like in likes)
    others = [names[like.user_id] for like in likes if like.user_id != me.id]
    return {"likes": len(likes), "liked_by_me": liked_by_me, "like_summary": like_summary(others, liked_by_me)}


def _likes_of(post_id, me):
    likes = db.session.execute(db.select(PostLike).where(PostLike.post_id == post_id)
                               .order_by(PostLike.id.desc())).scalars().all()
    ids = {like.user_id for like in likes}
    names = dict(db.session.execute(db.select(User.id, User.username).where(User.id.in_(ids))).all()) if ids else {}
    return _likes_summary(likes, me, names)


def _share_link(post_id):
    """The PostShare row if this post shares another post, else None."""
    return db.session.execute(db.select(PostShare).where(PostShare.post_id == post_id)).scalar_one_or_none()


def _original_dict(post, loaded):
    """The shared post, boxed inside the share. None when it was deleted."""
    if post is None:
        return None
    name = loaded.names[post.user_id]
    return {
        "id": post.id,
        "author": name,
        "avatar": avatar(name),
        "author_badge": has_badge(post.user_id),  # A: Explorer badge from the shop
        "ago": time_ago(post.created_at),
        "text": post.text,
        "hunt": loaded.hunt(post),
    }


def _post_dict(post, me, loaded=None):
    loaded = loaded or _Loaded([post])
    comments = loaded.comments.get(post.id, [])
    name = loaded.names[post.user_id]
    data = {
        "id": post.id,
        "author": name,
        "avatar": avatar(name),
        "author_badge": has_badge(post.user_id),  # A: Explorer badge from the shop
        "mine": post.user_id == me.id,
        "ago": time_ago(post.created_at),
        "when": post.created_at.isoformat(),
        "text": post.text,
        "hunt": loaded.hunt(post),
        # Hunt posts are part of the record, so only a player's own written posts can be deleted.
        "can_delete": post.user_id == me.id and post.journey_id is None,
        "comment_count": len(comments),
        "comments": [_comment_dict(c, me, loaded) for c in comments[-MAX_COMMENTS_SHOWN:]],
    }
    data.update(_likes_summary(loaded.likes.get(post.id, []), me, loaded.names))
    # B: shares. A share boxes the original inside it ("shared" is None once that was deleted).
    link = loaded.share_links.get(post.id)
    data["is_share"] = link is not None
    data["shared"] = (_original_dict(loaded.posts.get(link.original_id), loaded)
                      if link and link.original_id else None)
    data["share_count"] = loaded.share_counts.get(post.id, 0)
    return data


def too_soon(kind, last_sent):
    """A 429 response if this player sent a `kind` too recently (see rate_limit.py), else None."""
    left = wait_left(last_sent, datetime.now(timezone.utc), current_app.config["SPAM_GAPS"][kind])
    if left:
        return jsonify(error=slow_down_message(left), wait_seconds=left), 429
    return None


def _last(model, user_id, *extra):
    """When this player last made a row of `model` (or None)."""
    query = db.select(model.created_at).where(model.user_id == user_id, *extra).order_by(model.id.desc()).limit(1)
    return db.session.execute(query).scalar_one_or_none()


def _find_post(post_id):
    return db.session.get(Post, post_id)


@feed_api.route("/api/feed")
def feed():
    """Newest posts first, FEED_PAGE_SIZE at a time. ?offset= gets the next page.

    ?only=friends shows only your friends' posts and your own (see friends.py).
    """
    me = current_user()
    if me is None:
        return _login_needed()
    try:
        offset = parse_offset(request.args.get("offset"))
        only = parse_feed_filter(request.args.get("only"))
    except ValueError as err:
        return jsonify(error=str(err)), 400

    _add_missing_hunt_posts()
    query = db.select(Post)
    if only == "friends":
        query = query.where(Post.user_id.in_([me.id, *friend_ids_of(me.id)]))
    query = (query.order_by(Post.created_at.desc(), Post.id.desc())
             .offset(offset).limit(FEED_PAGE_SIZE + 1))  # one extra tells us if there is more
    posts = db.session.execute(query).scalars().all()
    more = len(posts) > FEED_PAGE_SIZE
    posts = posts[:FEED_PAGE_SIZE]
    loaded = _Loaded(posts)
    return jsonify(
        me={"username": me.username, "avatar": avatar(me.username)},
        only=only,
        posts=[_post_dict(p, me, loaded) for p in posts],
        next_offset=offset + FEED_PAGE_SIZE if more else None)


@feed_api.route("/api/posts/<int:post_id>")
def one_post(post_id):
    """One post with all its comments and replies, for its own page (/posts/<id>)."""
    me = current_user()
    if me is None:
        return _login_needed()
    post = _find_post(post_id)
    if post is None:
        return jsonify(error="This post was deleted, or it never existed."), 404
    return jsonify(me={"username": me.username, "avatar": avatar(me.username)}, post=_post_dict(post, me))


@feed_api.route("/api/posts", methods=["POST"])
def create_post():
    """Write a post. Send JSON: text."""
    me = current_user()
    if me is None:
        return _login_needed()
    try:
        text = parse_post(request.get_json(silent=True))
    except ValueError as err:
        return jsonify(error=str(err)), 400
    wait = too_soon("post", _last(Post, me.id, Post.journey_id.is_(None)))  # hunt posts don't count
    if wait:
        return wait
    post = Post(user_id=me.id, text=text)
    db.session.add(post)
    db.session.commit()
    return jsonify(_post_dict(post, me)), 201


@feed_api.route("/api/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    me = current_user()
    if me is None:
        return _login_needed()
    post = _find_post(post_id)
    if post is None:
        return jsonify(error="No such post"), 404
    if post.user_id != me.id:
        return jsonify(error="You can only delete your own posts"), 403
    if post.journey_id is not None:
        return jsonify(error="Hunt posts can't be deleted"), 403
    db.session.execute(db.delete(PostLike).where(PostLike.post_id == post.id))
    comment_ids = db.select(PostComment.id).where(PostComment.post_id == post.id)
    db.session.execute(db.delete(CommentReply).where(CommentReply.comment_id.in_(comment_ids)))
    db.session.execute(db.delete(PostComment).where(PostComment.post_id == post.id))
    db.session.execute(db.delete(Notification).where(Notification.post_id == post.id))
    # B: shares. If this was a share, its link goes; shares OF this post now say "This post was deleted".
    db.session.execute(db.delete(PostShare).where(PostShare.post_id == post.id))
    db.session.execute(db.update(PostShare).where(PostShare.original_id == post.id).values(original_id=None))
    db.session.delete(post)
    db.session.commit()
    return jsonify(ok=True)


@feed_api.route("/api/posts/<int:post_id>/share", methods=["POST"])
def share_post(post_id):
    """Share a post to the feed, with your own words if you like. Send JSON: text (optional)."""
    me = current_user()
    if me is None:
        return _login_needed()
    post = _find_post(post_id)
    if post is None:
        return jsonify(error="No such post"), 404
    try:
        text = parse_share(request.get_json(silent=True))
        link = _share_link(post.id)
        target_id = share_target(post.id, link is not None, link.original_id if link else None)
    except ValueError as err:
        return jsonify(error=str(err)), 400
    wait = too_soon("post", _last(Post, me.id, Post.journey_id.is_(None)))  # a share counts as a post
    if wait:
        return wait
    original = _find_post(target_id)
    share = Post(user_id=me.id, text=text)
    db.session.add(share)
    db.session.flush()  # gives the share its id
    db.session.add(PostShare(post_id=share.id, original_id=original.id))
    notify(original.user_id, SHARE, actor_id=me.id, post_id=original.id)
    db.session.commit()
    return jsonify(_post_dict(share, me)), 201


@feed_api.route("/api/posts/<int:post_id>/likes")
def who_liked(post_id):
    """Everyone who liked a post, newest first (tap the "ann and 2 others" line to see them)."""
    me = current_user()
    if me is None:
        return _login_needed()
    if _find_post(post_id) is None:
        return jsonify(error="No such post"), 404
    likes = db.session.execute(db.select(PostLike).where(PostLike.post_id == post_id)
                               .order_by(PostLike.id.desc())).scalars().all()
    return jsonify(likes=[{"username": like.user.username, "avatar": avatar(like.user.username),
                           "is_me": like.user_id == me.id} for like in likes])


@feed_api.route("/api/posts/<int:post_id>/like", methods=["POST"])
def toggle_like(post_id):
    """Like a post, or take the like back if you already liked it."""
    me = current_user()
    if me is None:
        return _login_needed()
    post = _find_post(post_id)
    if post is None:
        return jsonify(error="No such post"), 404
    existing = db.session.execute(db.select(PostLike).where(
        PostLike.post_id == post_id, PostLike.user_id == me.id)).scalar_one_or_none()
    if existing is None:
        db.session.add(PostLike(post_id=post_id, user_id=me.id))
        notify(post.user_id, LIKE, actor_id=me.id, post_id=post_id)  # the bell for the post's author
    else:
        db.session.delete(existing)
    try:
        db.session.commit()
    except IntegrityError:  # a double tap: the first tap already saved the like
        db.session.rollback()
    return jsonify(_likes_of(post_id, me))


@feed_api.route("/api/posts/<int:post_id>/comments", methods=["POST"])
def add_comment(post_id):
    """Comment on a post. Send JSON: text."""
    me = current_user()
    if me is None:
        return _login_needed()
    post = _find_post(post_id)
    if post is None:
        return jsonify(error="No such post"), 404
    try:
        text = parse_comment(request.get_json(silent=True))
    except ValueError as err:
        return jsonify(error=str(err)), 400
    wait = too_soon("comment", _last(PostComment, me.id))
    if wait:
        return wait
    comment = PostComment(post_id=post_id, user_id=me.id, text=text)
    db.session.add(comment)
    notify(post.user_id, COMMENT, actor_id=me.id, post_id=post_id)
    db.session.commit()
    return jsonify(_comment_dict(comment, me)), 201


@feed_api.route("/api/comments/<int:comment_id>", methods=["DELETE"])
def delete_comment(comment_id):
    me = current_user()
    if me is None:
        return _login_needed()
    comment = db.session.get(PostComment, comment_id)
    if comment is None:
        return jsonify(error="No such comment"), 404
    if comment.user_id != me.id:
        return jsonify(error="You can only delete your own comments"), 403
    db.session.execute(db.delete(CommentReply).where(CommentReply.comment_id == comment.id))  # its replies go too
    db.session.delete(comment)
    db.session.commit()
    return jsonify(ok=True)


@feed_api.route("/api/comments/<int:comment_id>/replies", methods=["POST"])
def add_reply(comment_id):
    """Reply to a comment. Send JSON: text. The commenter gets a notification."""
    me = current_user()
    if me is None:
        return _login_needed()
    comment = db.session.get(PostComment, comment_id)
    if comment is None:
        return jsonify(error="No such comment"), 404
    try:
        text = parse_reply(request.get_json(silent=True))
    except ValueError as err:
        return jsonify(error=str(err)), 400
    wait = too_soon("reply", _last(CommentReply, me.id))
    if wait:
        return wait
    reply = CommentReply(comment_id=comment.id, user_id=me.id, text=text)
    db.session.add(reply)
    notify(comment.user_id, REPLY, actor_id=me.id, post_id=comment.post_id)
    db.session.commit()
    return jsonify(_reply_dict(reply, me, {reply.user_id: me.username})), 201


@feed_api.route("/api/replies/<int:reply_id>", methods=["DELETE"])
def delete_reply(reply_id):
    me = current_user()
    if me is None:
        return _login_needed()
    reply = db.session.get(CommentReply, reply_id)
    if reply is None:
        return jsonify(error="No such reply"), 404
    if reply.user_id != me.id:
        return jsonify(error="You can only delete your own replies"), 403
    db.session.delete(reply)
    db.session.commit()
    return jsonify(ok=True)
