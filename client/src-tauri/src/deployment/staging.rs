//! 仅在写入、完整性检查与刷盘全部成功后替换同目录的旧文件。
use std::{
    fs::{self, File},
    io::{self, Read, Write},
    path::Path,
    sync::{
        atomic::{AtomicU64, Ordering},
        Mutex,
    },
};

static NEXT: AtomicU64 = AtomicU64::new(0);

#[derive(PartialEq, Eq)]
enum Phase {
    Receiving,
    Cancelled,
    Publishing,
}

#[derive(Default)]
pub(crate) struct Transfers(Mutex<Option<(String, Phase)>>);

pub(crate) struct Transfer<'a> {
    owner: &'a Transfers,
}

impl Transfers {
    pub(crate) fn begin(&self, id: String) -> Result<Transfer<'_>, String> {
        let mut slot = self.0.lock().map_err(|_| "无法读取下载状态")?;
        if slot.is_some() {
            return Err("启动器更新正在进行".into());
        }
        *slot = Some((id, Phase::Receiving));
        Ok(Transfer { owner: self })
    }

    pub(crate) fn cancel(&self, id: &str) -> bool {
        let Ok(mut slot) = self.0.lock() else {
            return false;
        };
        if let Some((current, phase)) = slot.as_mut() {
            if current == id && *phase == Phase::Receiving {
                *phase = Phase::Cancelled;
                return true;
            }
        }
        false
    }
}

impl Drop for Transfer<'_> {
    fn drop(&mut self) {
        if let Ok(mut slot) = self.owner.0.lock() {
            *slot = None;
        }
    }
}

impl Transfer<'_> {
    pub(crate) fn cancelled(&self) -> bool {
        self.owner
            .0
            .lock()
            .is_ok_and(|slot| matches!(*slot, Some((_, Phase::Cancelled))))
    }

    fn check(&self, publish: bool) -> io::Result<()> {
        let mut slot = self
            .owner
            .0
            .lock()
            .map_err(|_| io::Error::other("无法读取下载状态"))?;
        if let Some((_, phase)) = slot.as_mut() {
            if *phase == Phase::Receiving {
                if publish {
                    *phase = Phase::Publishing;
                }
                return Ok(());
            }
        }
        Err(io::Error::other("下载已停止"))
    }
}

pub(super) fn replace(
    target: &Path,
    mut source: impl Read,
    expected: Option<u64>,
    transfer: Option<&Transfer<'_>>,
) -> io::Result<()> {
    let parent = target.parent().ok_or(io::ErrorKind::InvalidInput)?;
    // 独占创建，清理时只触碰本次写入的临时文件。
    let (temporary, mut file) = loop {
        let id = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = parent.join(format!(".sparkarc-{}-{id}.part", std::process::id()));
        match File::create_new(&path) {
            Ok(file) => break (path, file),
            Err(err) if err.kind() == io::ErrorKind::AlreadyExists => continue,
            Err(err) => return Err(err),
        }
    };
    let result = (|| {
        let mut size = 0u64;
        let mut buffer = vec![0u8; 128 * 1024];
        loop {
            if let Some(job) = transfer {
                job.check(false)?;
            }
            let n = source.read(&mut buffer)?;
            if n == 0 {
                break;
            }
            file.write_all(&buffer[..n])?;
            size += n as u64;
        }
        if size == 0 || expected.is_some_and(|bytes| bytes != size) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("文件不完整，实际收到 {size} 字节"),
            ));
        }
        file.sync_all()
    })();
    drop(file);
    let result = result.and_then(|_| {
        // 和取消操作竞争同一把锁。进入发布阶段后不能再报告取消成功。
        if let Some(job) = transfer {
            job.check(true)?;
        }
        fs::rename(&temporary, target)
    });
    if result.is_err() {
        let _ = fs::remove_file(temporary);
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Disconnect;

    impl Read for Disconnect {
        fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
            Err(io::ErrorKind::ConnectionReset.into())
        }
    }

    #[test]
    fn interrupted_update_preserves_previous_file_and_can_retry() {
        let root = std::env::temp_dir().join(format!("sparkarc-retry-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let target = root.join("package");
        fs::write(&target, b"old").unwrap();
        for result in [
            replace(&target, &b""[..], None, None),
            replace(&target, &b"one"[..], Some(4), None),
            replace(&target, (&b"one"[..]).chain(Disconnect), None, None),
        ] {
            assert!(result.is_err());
            assert_eq!(fs::read(&target).unwrap(), b"old");
            assert_eq!(fs::read_dir(&root).unwrap().count(), 1);
        }
        let transfers = Transfers::default();
        {
            let job = transfers.begin("first".into()).unwrap();
            assert!(transfers.begin("duplicate".into()).is_err());
            struct CancelOnRead<'a>(&'a Transfers);
            impl Read for CancelOnRead<'_> {
                fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
                    assert!(self.0.cancel("first"));
                    Ok(0)
                }
            }
            let input = (&b"first"[..]).chain(CancelOnRead(&transfers));
            assert!(replace(&target, input, None, Some(&job)).is_err());
            assert!(job.cancelled());
            assert_eq!(fs::read(&target).unwrap(), b"old");
        }
        let retry = transfers.begin("second".into()).unwrap();
        assert!(!transfers.cancel("first"));
        replace(&target, &b"next"[..], Some(4), Some(&retry)).unwrap();
        assert!(!transfers.cancel("second"));
        assert_eq!(fs::read(&target).unwrap(), b"next");
        fs::remove_file(target).unwrap();
        fs::remove_dir(root).unwrap();
    }

    #[test]
    fn failed_publish_preserves_destination_and_cleans_partial() {
        let root = std::env::temp_dir().join(format!("sparkarc-busy-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let target = root.join("occupied");
        fs::create_dir(&target).unwrap();
        assert!(replace(&target, &b"next"[..], None, None).is_err());
        assert!(target.is_dir());
        assert_eq!(fs::read_dir(&root).unwrap().count(), 1);
        fs::remove_dir(target).unwrap();
        fs::remove_dir(root).unwrap();
    }
}
