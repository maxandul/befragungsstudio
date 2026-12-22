"""Additive migrations for wave-wide statements. Never repurpose historical text tables."""
from contextlib import closing
from datetime import datetime
import sqlite3


def back_up_before_upgrade(folder):
    path = folder / 'studio.sqlite3'
    if not path.exists() or not path.stat().st_size:
        return
    with closing(sqlite3.connect(path)) as src:
        if src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ft_schema'").fetchone():
            if src.execute('SELECT COALESCE(MAX(version),0) FROM ft_schema').fetchone()[0] >= 2:
                return
        target = folder / 'backups' / f'vor-freitext-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3'
        target.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            if dst.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Datenbanksicherung fehlerhaft. Aktualisierung abgebrochen.')


def install(c):
    # Use individual statements. executescript would commit the caller's transaction.
    c.execute('SAVEPOINT freetext_upgrade')
    try:
        c.execute('CREATE TABLE IF NOT EXISTS ft_schema(version INTEGER PRIMARY KEY)')
        version = c.execute('SELECT COALESCE(MAX(version),0) FROM ft_schema').fetchone()[0]
        if version > 2:
            raise ValueError('Diese Datenbank benötigt eine neuere Version des Befragungsstudios.')
        if version == 0:
            for statement in SCHEMA:
                c.execute(statement)
            c.execute('INSERT INTO ft_schema VALUES(1)')
        if version < 2:
            for statement in BOTTOM_UP_SCHEMA:
                c.execute(statement)
            c.execute('INSERT INTO ft_schema VALUES(2)')
        c.execute("""CREATE TABLE IF NOT EXISTS ft_bu_ratings(
            version TEXT NOT NULL REFERENCES ft_versions(id) ON DELETE CASCADE,
            object_id TEXT NOT NULL, body_hash TEXT NOT NULL, rating TEXT NOT NULL,
            PRIMARY KEY(version,object_id))""")
        c.execute('RELEASE freetext_upgrade')
    except Exception:
        c.execute('ROLLBACK TO freetext_upgrade')
        c.execute('RELEASE freetext_upgrade')
        raise


SCHEMA = [
    """CREATE TABLE ft_jobs(
       id TEXT PRIMARY KEY NOT NULL, project INTEGER REFERENCES projects(id) ON DELETE SET NULL,
       wave TEXT NOT NULL, office TEXT NOT NULL, format INTEGER NOT NULL,
       content_hash TEXT NOT NULL, scope_hash TEXT NOT NULL,
       snapshot TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""",
    # The seed utility uses separate SQLite connections without foreign keys.
    """CREATE TRIGGER ft_detach BEFORE DELETE ON projects BEGIN
       UPDATE ft_jobs SET project=NULL WHERE project=OLD.id;
       END""",
    'CREATE INDEX ft_scope ON ft_jobs(project,wave,office)',
    """CREATE TABLE ft_versions(
       id TEXT PRIMARY KEY NOT NULL, job TEXT NOT NULL REFERENCES ft_jobs(id),
       digest TEXT NOT NULL, original TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
       state TEXT NOT NULL CHECK(state IN ('review','approved','archived')),
       created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(job,digest))""",
    """CREATE TABLE ft_active(
       project INTEGER NOT NULL, wave TEXT NOT NULL, office TEXT NOT NULL,
       version TEXT UNIQUE NOT NULL REFERENCES ft_versions(id), PRIMARY KEY(project,wave,office))""",
    """CREATE TRIGGER ft_deactivate BEFORE DELETE ON projects BEGIN
       DELETE FROM ft_active WHERE project=OLD.id;
       END""",
    """CREATE TRIGGER ft_check_active BEFORE INSERT ON ft_active WHEN NOT EXISTS(
       SELECT 1 FROM ft_versions v JOIN ft_jobs j ON j.id=v.job WHERE v.id=NEW.version
       AND v.state='approved' AND j.project=NEW.project AND j.wave=NEW.wave AND j.office=NEW.office)
       BEGIN SELECT RAISE(ABORT,'Ungültige Freigabe'); END""",
    """CREATE TRIGGER ft_no_move BEFORE UPDATE ON ft_active
       BEGIN SELECT RAISE(ABORT,'Freigabe neu anlegen'); END""",
    """CREATE TABLE ft_statements(
       version TEXT NOT NULL REFERENCES ft_versions(id), id TEXT NOT NULL,
       body TEXT NOT NULL, target TEXT NOT NULL, subtopic TEXT, leadership TEXT,
       kind TEXT NOT NULL CHECK(kind IN ('Rückmeldung','Wunsch','Vorschlag')),
       hidden INTEGER NOT NULL DEFAULT 0, sensitive INTEGER NOT NULL DEFAULT 0,
       PRIMARY KEY(version,id))""",
    """CREATE TABLE ft_sources(
       version TEXT NOT NULL, statement TEXT NOT NULL, source TEXT NOT NULL,
       PRIMARY KEY(version,statement,source),
       FOREIGN KEY(version,statement) REFERENCES ft_statements(version,id))""",
    'CREATE INDEX ft_by_source ON ft_sources(version,source)',
    """CREATE TABLE ft_topics(
       version TEXT NOT NULL REFERENCES ft_versions(id), id TEXT NOT NULL,
       label TEXT NOT NULL, parent TEXT, PRIMARY KEY(version,id))""",
    """CREATE TABLE ft_summaries(
       version TEXT NOT NULL REFERENCES ft_versions(id), scope TEXT NOT NULL, target TEXT NOT NULL,
       basis TEXT NOT NULL, thoughts TEXT NOT NULL, examples TEXT NOT NULL,
       PRIMARY KEY(version,scope,target))""",
    """CREATE TABLE ft_reviews(
       version TEXT NOT NULL REFERENCES ft_versions(id), object_type TEXT NOT NULL,
       object_id TEXT NOT NULL, reason TEXT NOT NULL, required INTEGER NOT NULL,
       resolved INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(version,object_type,object_id,reason))""",
    """CREATE TABLE ft_changes(
       version TEXT NOT NULL REFERENCES ft_versions(id), revision INTEGER NOT NULL,
       changes TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(version,revision))""",
]


# Immutable format-5 graph stays in ft_versions.original. Separate mutable
# HR overrides preserve the original evidence and version history.
BOTTOM_UP_SCHEMA = [
    """CREATE TABLE ft_bu_edits(
       version TEXT NOT NULL REFERENCES ft_versions(id),
       object_type TEXT NOT NULL CHECK(object_type IN ('statement','synthesis','source')),
       object_id TEXT NOT NULL,
       body TEXT, hidden INTEGER NOT NULL DEFAULT 0,
       protected INTEGER NOT NULL DEFAULT 0,
       reviewed INTEGER NOT NULL DEFAULT 0,
       PRIMARY KEY(version,object_type,object_id))""",
]
