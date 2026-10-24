"""Execute a harmless host fixture with actual good/bad firmware mode bits.

Never execute the proprietary Bluetooth daemon on a VM or open a hardware UART.
"""
import errno
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def main():
    root = Path(tempfile.mkdtemp(prefix='id6-exec-mode-'))
    good = root / 'good'; bad = root / 'bad'
    shutil.copyfile('/bin/true', good); shutil.copyfile('/bin/true', bad)
    os.chmod(good, 0o770); os.chmod(bad, 0o664)
    assert hashlib.sha256(good.read_bytes()).digest() == hashlib.sha256(bad.read_bytes()).digest()
    subprocess.run([str(good)], check=True)
    try:
        subprocess.run([str(bad)], check=True)
    except PermissionError as error:
        assert error.errno == errno.EACCES
    else:
        raise AssertionError('Non-executable fixture unexpectedly executed')
    print('LINUX_EXEC_PERMISSION_REPRODUCED: identical bytes; mode0664 denied errno13; mode0770 executes')


if __name__ == '__main__':
    main()
