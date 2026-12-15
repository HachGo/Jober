use std::path::Path;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use redb::backends::InMemoryBackend;
use redb::{
    Database, DatabaseError, ReadableDatabase, ReadableTable, ReadableTableMetadata,
    TableDefinition, TableHandle,
};

use crate::error::Result;

/// key -> (saved at, unix ms; value). The value is opaque text (the frontend stores JSON).
/// Bump the name when the row layout changes: tables with any other name are dropped
/// on open, since a cache can always be filled again.
const ENTRIES: TableDefinition<&str, (u64, &str)> = TableDefinition::new("entries_v1");

/// An offline cache in one local file. Disposable by design: a file that cannot be
/// read is deleted and started again rather than stopping the app.
pub struct Cache {
    db: Database,
}

impl Cache {
    pub fn open(path: &Path) -> Result<Cache> {
        match Database::create(path) {
            Ok(db) => match Cache::init(db) {
                Ok(c) => Ok(c),
                Err(_) => Cache::recreate(path),
            },
            // Another copy of the app holds it: never delete a file in use.
            Err(e @ DatabaseError::DatabaseAlreadyOpen) => Err(e.into()),
            Err(_) => Cache::recreate(path),
        }
    }

    /// A cache that lives only as long as the process (used when the file cannot be opened).
    pub fn in_memory() -> Result<Cache> {
        Cache::init(Database::builder().create_with_backend(InMemoryBackend::new())?)
    }

    fn recreate(path: &Path) -> Result<Cache> {
        if path.exists() {
            std::fs::remove_file(path)?;
        }
        Cache::init(Database::create(path)?)
    }

    fn init(db: Database) -> Result<Cache> {
        let tx = db.begin_write()?;
        let stale: Vec<_> = tx
            .list_tables()?
            .filter(|t| t.name() != ENTRIES.name())
            .collect();
        for t in stale {
            tx.delete_table(t)?;
        }
        tx.open_table(ENTRIES)?;
        tx.commit()?;
        Ok(Cache { db })
    }

    pub fn get(&self, key: &str) -> Result<Option<String>> {
        let tx = self.db.begin_read()?;
        let table = tx.open_table(ENTRIES)?;
        let value = table.get(key)?.map(|row| row.value().1.to_owned());
        Ok(value)
    }

    pub fn set(&self, key: &str, value: &str) -> Result<()> {
        self.set_at(key, value, now_ms())
    }

    fn set_at(&self, key: &str, value: &str, at_ms: u64) -> Result<()> {
        let tx = self.db.begin_write()?;
        tx.open_table(ENTRIES)?.insert(key, (at_ms, value))?;
        tx.commit()?;
        Ok(())
    }

    pub fn remove(&self, key: &str) -> Result<()> {
        let tx = self.db.begin_write()?;
        tx.open_table(ENTRIES)?.remove(key)?;
        tx.commit()?;
        Ok(())
    }

    /// Drop every entry (on logout, so the next account never sees this one's data).
    pub fn clear(&self) -> Result<()> {
        self.retain(|_| false)
    }

    /// Drop entries saved longer ago than `max_age`, so the file does not grow forever.
    pub fn prune(&self, max_age: Duration) -> Result<()> {
        let oldest = now_ms().saturating_sub(max_age.as_millis() as u64);
        self.retain(|saved_at| saved_at >= oldest)
    }

    pub fn len(&self) -> Result<u64> {
        let tx = self.db.begin_read()?;
        Ok(tx.open_table(ENTRIES)?.len()?)
    }

    pub fn is_empty(&self) -> Result<bool> {
        Ok(self.len()? == 0)
    }

    fn retain(&self, keep: impl Fn(u64) -> bool) -> Result<()> {
        let tx = self.db.begin_write()?;
        tx.open_table(ENTRIES)?
            .retain(|_, (saved_at, _)| keep(saved_at))?;
        tx.commit()?;
        Ok(())
    }
}

fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| d.as_millis() as u64)
}

#[cfg(test)]
mod tests {
    use super::*;

    const DAY: Duration = Duration::from_secs(24 * 3600);

    #[test]
    fn values_round_trip_and_are_replaced() {
        let c = Cache::in_memory().unwrap();
        assert_eq!(c.get("feed").unwrap(), None);
        c.set("feed", r#"{"jobs":[1]}"#).unwrap();
        c.set("feed", r#"{"jobs":[1,2]}"#).unwrap();
        assert_eq!(c.get("feed").unwrap().as_deref(), Some(r#"{"jobs":[1,2]}"#));
        c.remove("feed").unwrap();
        assert_eq!(c.get("feed").unwrap(), None);
    }

    #[test]
    fn clear_drops_everything() {
        let c = Cache::in_memory().unwrap();
        c.set("a", "1").unwrap();
        c.set("b", "2").unwrap();
        c.clear().unwrap();
        assert!(c.is_empty().unwrap());
    }

    #[test]
    fn prune_drops_only_old_entries() {
        let c = Cache::in_memory().unwrap();
        c.set_at("old", "1", now_ms() - 10 * DAY.as_millis() as u64)
            .unwrap();
        c.set("new", "2").unwrap();
        c.prune(7 * DAY).unwrap();
        assert_eq!(c.get("old").unwrap(), None);
        assert_eq!(c.get("new").unwrap().as_deref(), Some("2"));
    }

    #[test]
    fn entries_survive_a_restart() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("cache.redb");
        Cache::open(&path).unwrap().set("feed", "saved").unwrap();
        assert_eq!(
            Cache::open(&path).unwrap().get("feed").unwrap().as_deref(),
            Some("saved")
        );
    }

    #[test]
    fn unreadable_file_is_started_again() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("cache.redb");
        std::fs::write(&path, b"not a database at all").unwrap();
        let c = Cache::open(&path).unwrap();
        c.set("feed", "fresh").unwrap();
        assert_eq!(c.get("feed").unwrap().as_deref(), Some("fresh"));
    }

    #[test]
    fn tables_from_an_older_layout_are_dropped() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("cache.redb");
        {
            let db = Database::create(&path).unwrap();
            let tx = db.begin_write().unwrap();
            let old: TableDefinition<&str, &str> = TableDefinition::new("entries_v0");
            tx.open_table(old).unwrap().insert("k", "v").unwrap();
            tx.commit().unwrap();
        }
        let c = Cache::open(&path).unwrap();
        let tx = c.db.begin_read().unwrap();
        let names: Vec<String> = tx
            .list_tables()
            .unwrap()
            .map(|t| t.name().to_owned())
            .collect();
        assert_eq!(names, vec![ENTRIES.name().to_owned()]);
    }
}
