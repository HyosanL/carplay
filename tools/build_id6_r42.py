"""Build Bluetooth bootstrap-isolated r42, retaining requested speed/yaw."""
import argparse,getpass,os
from pathlib import Path
from tools.build_id6_r41 import build,BASE

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',type=Path,default=BASE)
    p.add_argument('--runtime',type=Path);a=p.parse_args()
    build(os.environ.get('ID6_VM_PASSWORD') or getpass.getpass('Ubuntu password: '),
          a.base,a.runtime,revision='r42')
