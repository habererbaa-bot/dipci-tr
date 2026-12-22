"""
Ortak veritabanı yazma kilidi (22 Ara 2026). Zamanlanmış işler `flock <dosya> komut` ile başlıyor; komut kilidi miras alıyor
ve internetten veri beklerken bile tutuyordu (görsel işi 34 dk, akakçe 16 dk: diğer bütün işler bekliyordu).

  serbest(): blok boyunca kilidi bırakır (indirme, bekleme), çıkarken geri alır.
  sirada():  kilit miras alınmamışsa blok boyunca alır (elle çalıştırılan işler).
Bloktan önce açık yazma işlemi (commit edilmemiş değişiklik) olmamalı; serbest(conn) varsa kaydeder. İş parçacığı içinde kullanma.
"""
import contextlib
import fcntl
import os

KILIT = os.getenv("DIPCI_YAZICI_KILIDI", "/tmp/dipci_db_yazici.lock")


def _miras():
    """flock(1)'den miras kalan dosya tanıtıcısı; yoksa None."""
    try:
        hedef = os.stat(KILIT)
        for ad in os.listdir("/proc/self/fd"):
            with contextlib.suppress(OSError, ValueError):
                s = os.fstat(int(ad))
                if (s.st_dev, s.st_ino) == (hedef.st_dev, hedef.st_ino):
                    return int(ad)
    except OSError:
        pass
    return None


@contextlib.contextmanager
def serbest(conn=None):
    if conn is not None and conn.in_transaction:
        conn.commit()  # açık yazma işlemiyle beklemek veritabanını herkese kilitler
    fd = _miras()
    if fd is None:
        yield
        return
    fcntl.flock(fd, fcntl.LOCK_UN)
    try:
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_EX)


@contextlib.contextmanager
def sirada():
    if _miras() is not None or not os.path.exists(KILIT):
        yield
        return
    with open(KILIT) as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield
