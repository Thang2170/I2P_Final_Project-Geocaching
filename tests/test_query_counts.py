"""B: busy pages ask the database a fixed number of times, however much data there is.

On Neon every database question crosses the network, so a page that asks once per post or
per hunt gets slower as the game grows (the Hunts list once took 160 queries). These tests add
lots of data and check the number of queries stays the same.
"""

import unittest

from sqlalchemy import event

from app import create_app
from demo_data import seed_demo_story
from hunt_game_api import HuntGame
from models import (CommentReply, Hunt, HuntMember, HuntMessage, Post, PostComment, PostLike, PostShare, RacePoint,
                    Treasure, User, db)

PAGES = ("/api/feed", "/api/hunts", "/api/ghosts", "/api/treasures", "/api/community", "/api/travelers",
         "/api/team-locks", "/api/leaderboard")


class QueryCountTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.ctx = self.app.app_context()
        self.ctx.push()
        seed_demo_story()
        self.queries = 0
        event.listen(db.engine, "before_cursor_execute", self._count)
        self.client = self.app.test_client()
        r = self.client.post("/api/login", json={"username": "demo_player", "password": "demo1234"})
        self.assertEqual(r.status_code, 200)

    def tearDown(self):
        event.remove(db.engine, "before_cursor_execute", self._count)
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def _count(self, *args, **kwargs):
        self.queries += 1

    def measure(self):
        counts = {}
        for page in PAGES:
            self.client.get(page)  # the first look may tidy up once (old hunts get their race)
            self.queries = 0
            self.assertEqual(self.client.get(page).status_code, 200, page)
            counts[page] = self.queries
        return counts

    def add_lots(self, batch):
        me = db.session.execute(db.select(User.id).filter_by(username="demo_player")).scalar_one()
        treasure = db.session.execute(db.select(Treasure)).scalars().first()
        users = []
        for i in range(12):
            user = User(username=f"bulk{batch}{i:02d}")
            user.set_password("secret1")
            db.session.add(user)
            db.session.flush()
            users.append(user.id)
        for i, uid in enumerate(users + [me]):
            post = Post(user_id=uid, text=f"post {i}")
            db.session.add(post)
            db.session.flush()
            for other in users[:5]:
                db.session.add(PostLike(post_id=post.id, user_id=other))
                comment = PostComment(post_id=post.id, user_id=other, text="nice")
                db.session.add(comment)
                db.session.flush()
                db.session.add(CommentReply(comment_id=comment.id, user_id=me, text="thanks"))
            db.session.add(Post(user_id=me, text="look"))
            db.session.flush()
            hunt = Hunt(name=f"Hunt {i}", capacity=3, created_by=uid)
            db.session.add(hunt)
            db.session.flush()
            for other in [me] + users[:4]:
                db.session.add(HuntMember(hunt_id=hunt.id, user_id=other))
            db.session.add(HuntMessage(hunt_id=hunt.id, user_id=uid, text="hi"))
            game = HuntGame(hunt_id=hunt.id, treasure_id=treasure.id, winner_id=uid,
                            started_at=hunt.created_at, finished_at=hunt.created_at)
            db.session.add(game)
            db.session.add(RacePoint(hunt_id=hunt.id, user_id=uid, at=hunt.created_at, lat=treasure.lat,
                                     lon=treasure.lon))
        first = db.session.execute(db.select(Post.id)).scalars().first()
        db.session.add(PostShare(post_id=db.session.execute(db.select(Post.id).order_by(Post.id.desc())).scalars()
                                 .first(), original_id=first))
        db.session.commit()

    def test_busy_pages_do_not_ask_more_as_the_game_grows(self):
        self.add_lots(1)  # so every kind of thing exists (a share, a race...): each adds one fixed query
        before = self.measure()
        self.add_lots(2)  # twice as many posts, comments, likes, hunts and races
        after = self.measure()
        self.assertEqual(after, before)

    def test_the_feed_and_hunts_stay_small(self):
        counts = self.measure()
        self.assertLessEqual(counts["/api/feed"], 20, counts)
        self.assertLessEqual(counts["/api/hunts"], 15, counts)


if __name__ == "__main__":
    unittest.main()
