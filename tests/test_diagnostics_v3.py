"""Run directly on Ubuntu with stdlib unittest; no firmware or physical device needed."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from mods.diagnostics_v3 import START, EXPORT


@unittest.skipUnless(shutil.which('sh'), 'requires POSIX shell; run in build VM')
class DiagnosticShellTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='id6-diag-test-')
        self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.tmp=self.root/'tmp';self.tmp.mkdir();self.bin=self.root/'bin';self.bin.mkdir()
        self.usb=self.root/'mnt/usbotg/USB space';self.usb.mkdir(parents=True)
        self.mounts=self.root/'mounts'
        self.mounts.write_text('/dev/test '+str(self.usb).replace(' ','\\040')+' vfat rw 0 0\n')
        self.logcat=self.bin/'logcat'
        self.logcat.write_text('#!/bin/sh\nprintf "D/zkgui(123): AA 55 03 DE 10 04 00 F5\\n"\n')
        self.logcat.chmod(0o755)
        self.env=dict(os.environ,PATH=str(self.bin)+':'+os.environ['PATH'])

    def run_script(self,script):
        # Fixture paths only; never write to VM /tmp or actual USB mounts.
        script=script.replace('/tmp/',str(self.tmp)+'/').replace('/proc/mounts',str(self.mounts))
        script=script.replace('/mnt/',str(self.root)+'/mnt/')
        return subprocess.run(['sh','-c',script],env=self.env,capture_output=True,text=True,timeout=20)

    def export_folder(self):
        folders=list(self.usb.glob('ID6-DIAG-*'))
        status=self.tmp/'id6-export.status'
        self.assertEqual(len(folders),1,status.read_text() if status.exists() else 'Missing export status')
        return folders[0]

    def test_start_export_space_mount_and_no_runner(self):
        (self.usb/'run.sh').write_text('touch '+str(self.root/'SHOULD-NOT-EXIST'))
        self.assertEqual(self.run_script(START).returncode,0)
        self.assertEqual(self.run_script(EXPORT).returncode,0)
        out=self.export_folder()
        self.assertTrue((out/'EXPORT-COMPLETE.txt').exists())
        self.assertEqual((out/'t113.log').read_bytes(),(self.tmp/'t113.log').read_bytes())
        self.assertFalse((self.root/'SHOULD-NOT-EXIST').exists())
        self.assertIn('MISSING:',(out/'t113_diag.txt').read_text())
        self.assertIn('EXPORTED:',(self.tmp/'id6-export.status').read_text())

    def test_capture_limit(self):
        self.logcat.write_text('#!/bin/sh\nhead -c 9000000 /dev/zero\n')
        self.assertEqual(self.run_script(START).returncode,0)
        self.assertEqual((self.tmp/'t113.log').stat().st_size,8388608)
        self.assertFalse((self.tmp/'id6-log-lock').exists())

    def test_no_mount_report(self):
        self.mounts.write_text('')
        self.run_script(EXPORT)
        self.assertIn('no writable',(self.tmp/'id6-export.status').read_text())

    def test_export_without_start_has_snapshot_and_missing_notice(self):
        self.run_script(EXPORT)
        out=self.export_folder()
        self.assertTrue((out/'logcat-snapshot.log').stat().st_size)
        self.assertIn('MISSING:',(out/'t113_diag.txt').read_text())


if __name__=='__main__':unittest.main()
