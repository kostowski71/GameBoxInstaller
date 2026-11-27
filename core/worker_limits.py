"""Limits for dedicated Linux network workers, never the GUI process."""
import signal
from contextlib import contextmanager
from core.i18n import t


@contextmanager
def install_worker_limits(seconds):
    def stop(signum, frame):
        # A second TERM must not interrupt temporary-file cleanup.
        signal.alarm(0)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        raise RuntimeError(t('Anulowano operację.') if signum==signal.SIGTERM else t('Przekroczono limit czasu operacji.'))
    old_term=signal.signal(signal.SIGTERM, stop)
    old_alarm=signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGTERM,old_term)
        signal.signal(signal.SIGALRM,old_alarm)
