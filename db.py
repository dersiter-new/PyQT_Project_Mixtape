import os
import sqlite3


class Database:
    def __init__(self, db_path="mixtape.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self.cursor.execute("PRAGMA foreign_keys = ON;")
        self.create_tables()

    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                is_favorite INTEGER DEFAULT 0
            );
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS albums (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                cassette_style TEXT NOT NULL
            );
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS album_tracks (
                album_id INTEGER NOT NULL,
                track_id INTEGER NOT NULL,
                PRIMARY KEY (album_id, track_id),
                FOREIGN KEY (album_id) REFERENCES albums(id) ON DELETE CASCADE,
                FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE
            );
        """)

        self.conn.commit()

    def add_tracks(self, filepaths):
        for filepath in filepaths:
            title = os.path.splitext(os.path.basename(filepath))[0]
            self.cursor.execute(
                "INSERT OR IGNORE INTO tracks (file_path, title) VALUES (?, ?)",
                (filepath, title),
            )
        self.conn.commit()

    def link_tracks_to_album(self, album_id, file_paths):
        for path in file_paths:
            title = os.path.splitext(os.path.basename(path))[0]

            self.cursor.execute(
                "INSERT OR IGNORE INTO tracks (file_path, title) VALUES (?, ?)",
                (path, title),
            )
            self.cursor.execute(
                "SELECT id FROM tracks WHERE file_path = ?",
                (path,),
            )
            track_id = self.cursor.fetchone()["id"]

            self.cursor.execute(
                "INSERT OR IGNORE INTO album_tracks (album_id, track_id) VALUES (?, ?)",
                (album_id, track_id),
            )

    def create_album(self, name, cassette_style, file_paths):
        self.cursor.execute(
            "INSERT INTO albums (name, cassette_style) VALUES (?, ?)",
            (name, cassette_style),
        )
        album_id = self.cursor.lastrowid
        self.link_tracks_to_album(album_id, file_paths)
        self.conn.commit()
        return album_id

    def update_album(self, album_id, name, cassette_style, file_paths):
        self.cursor.execute(
            "UPDATE albums SET name = ?, cassette_style = ? WHERE id = ?",
            (name, cassette_style, album_id),
        )
        self.cursor.execute(
            "DELETE FROM album_tracks WHERE album_id = ?",
            (album_id,),
        )
        self.link_tracks_to_album(album_id, file_paths)
        self.conn.commit()

    def get_all_tracks(self):
        self.cursor.execute(
            "SELECT id, file_path, title, is_favorite FROM tracks ORDER BY id"
        )
        return self.cursor.fetchall()

    def get_all_albums(self):
        self.cursor.execute(
            "SELECT id, name, cassette_style FROM albums ORDER BY id"
        )
        return self.cursor.fetchall()

    def get_album_tracks(self, album_id):
        self.cursor.execute("""
            SELECT t.id, t.file_path, t.title, t.is_favorite
            FROM tracks t
            JOIN album_tracks at ON at.track_id = t.id
            WHERE at.album_id = ?
            ORDER BY t.id
        """, (album_id,))
        return self.cursor.fetchall()

    def get_favorite_tracks(self):
        self.cursor.execute(
            "SELECT id, file_path, title, is_favorite FROM tracks WHERE is_favorite = 1 ORDER BY id"
        )
        return self.cursor.fetchall()

    def set_track_favorite(self, track_id, is_favorite=1):
        self.cursor.execute(
            "UPDATE tracks SET is_favorite = ? WHERE id = ?",
            (is_favorite, track_id),
        )
        self.conn.commit()

    def toggle_favorite(self, track_id):
        self.cursor.execute(
            "UPDATE tracks SET is_favorite = 1 - is_favorite WHERE id = ?",
            (track_id,),
        )
        self.conn.commit()
        self.cursor.execute(
            "SELECT is_favorite FROM tracks WHERE id = ?",
            (track_id,),
        )
        row = self.cursor.fetchone()
        if row is None:
            return 0
        return row["is_favorite"]

    def delete_album(self, album_id):
        self.cursor.execute("DELETE FROM albums WHERE id = ?", (album_id,))
        self.conn.commit()

    def delete_track(self, track_id):
        self.cursor.execute("DELETE FROM tracks WHERE id = ?", (track_id,))
        self.conn.commit()
