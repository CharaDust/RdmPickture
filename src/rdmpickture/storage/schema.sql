-- 与 design.md §4.2 对齐；首次实现时由迁移代码执行。

-- folders（设计 ER 图中的 Folder）
CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    name TEXT,
    is_source INTEGER NOT NULL DEFAULT 0
);

-- images
CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    hash TEXT,
    size INTEGER,
    source TEXT,
    source_url TEXT,
    source_id TEXT,
    acquired_date TEXT,
    author TEXT,
    classification_status TEXT NOT NULL DEFAULT 'not_displayed',
    created_at TEXT,
    updated_at TEXT
);

-- tags
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES tags(id),
    color TEXT
);

-- image_tags
CREATE TABLE IF NOT EXISTS image_tags (
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    source_type TEXT NOT NULL,
    synced INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (image_id, tag_id, source_type)
);

-- batch_queue
CREATE TABLE IF NOT EXISTS batch_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    batch_id INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_images_classification ON images(classification_status);
CREATE INDEX IF NOT EXISTS idx_images_source ON images(source);
CREATE INDEX IF NOT EXISTS idx_batch_queue_batch ON batch_queue(batch_id);
