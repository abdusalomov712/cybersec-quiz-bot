# Database migrations

Migrations are idempotent and preserve immutable question snapshots. `database.Store` applies schema additions on startup. Run `python migrations/normalize_topics.py` once to normalize the existing bank's 120 source questions and create `data/topic_groups.json`; question edits become new versions, so active quiz snapshots remain unchanged.
