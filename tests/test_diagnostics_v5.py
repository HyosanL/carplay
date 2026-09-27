"""Portable stdlib shell tests for the Ubuntu packaging gate."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import time
from mods.diagnostics_v5 import START, STOP, EXPORT


@unittest.skipUnless(os.name=='posix' and shutil.which('sh'), 'requires Ubuntu/POSIX shell')
class DiagnosticsV5Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='id6-v5-test-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.tmp=self.root/'tmp';self.tmp.mkdir()
        self.mounts=self.root/'mounts';self.mounts.write_text('')

    def run_script(self,script):
        script=script.replace('/tmp/',str(self.tmp)+'/').replace('/proc/mounts',str(self.mounts))
        script=script.replace('/mnt/',str(self.root)+'/mnt/')
        return subprocess.run(['sh','-c',script],capture_output=True,text=True,timeout=30)

    def test_native_start_without_logcat_dependency(self):
        self.assertEqual(self.run_script(START).returncode,0)
        self.assertTrue((self.tmp/'id6-rx-enabled').exists())
        self.assertIn('4 MiB',(self.tmp/'id6-log.status').read_text())

    def test_usb123_and_space_native_logs(self):
        for mount in ('usb1','usb2','usb3/USB space'):
            with self.subTest(mount=mount):
                usb=self.root/'mnt'/mount;usb.mkdir(parents=True)
                self.mounts.write_text('/dev/test '+str(usb).replace(' ','\\040')+' vfat rw 0 0\n')
                (usb/'run.sh').write_text('touch '+str(self.root/'BAD'))
                (self.tmp/'id6-rx.log').write_text('AA 55 03 DE 10 04 00 F5\n')
                self.assertEqual(self.run_script(EXPORT).returncode,0)
                out=next(usb.glob('ID6-DIAG-*'))
                self.assertEqual((out/'id6-rx.log').read_bytes(),(self.tmp/'id6-rx.log').read_bytes())
                self.assertTrue((out/'EXPORT-COMPLETE.txt').exists())
                self.assertFalse((self.root/'BAD').exists())

    def test_missing_receive_warning(self):
        usb=self.root/'mnt/usb2';usb.mkdir(parents=True)
        self.mounts.write_text(f'/dev/test {usb} vfat rw 0 0\n')
        self.run_script(EXPORT)
        out=next(usb.glob('ID6-DIAG-*'))
        self.assertIn('WARNING: no receive logs',(out/'t113_diag.txt').read_text())

    def test_no_mount_status(self):
        self.run_script(EXPORT)
        self.assertIn('no writable',(self.tmp/'id6-export.status').read_text())

    def test_stop_then_restart_rotates_and_clears(self):
        self.run_script(START)
        (self.tmp/'id6-rx.log').write_text('first session')
        self.run_script(STOP)
        self.assertFalse((self.tmp/'id6-rx-enabled').exists())
        self.run_script(START)
        self.assertEqual((self.tmp/'id6-rx.log').read_bytes(),b'')
        self.assertEqual((self.tmp/'id6-rx.previous.log').read_text(),'first session')
        self.run_script(STOP)

    def test_repeated_export_reuses_folder(self):
        usb=self.root/'mnt/usb1';usb.mkdir(parents=True)
        self.mounts.write_text(f'/dev/test {usb} vfat rw 0 0\n')
        self.run_script(START)
        self.run_script(STOP+'\n'+EXPORT)
        self.run_script(STOP+'\n'+EXPORT)
        self.assertEqual(len(list(usb.glob('ID6-DIAG-*'))),1)

    def test_unrecognized_old_folders_are_preserved(self):
        usb=self.root/'mnt/usb1';usb.mkdir(parents=True)
        self.mounts.write_text(f'/dev/test {usb} vfat rw 0 0\n')
        for i in range(8):(usb/f'ID6-DIAG-old-{i}').mkdir()
        self.run_script(EXPORT)
        self.assertEqual(len(list(usb.glob('ID6-DIAG-*'))),9)
        for i in range(8):self.assertTrue((usb/f'ID6-DIAG-old-{i}').is_dir())

    def export_mount(self):
        usb=self.root/'mnt/usb1';usb.mkdir(parents=True)
        self.mounts.write_text(f'/dev/test {usb} vfat rw 0 0\n')
        return usb

    def owned(self,usb,i,complete=True):
        folder=usb/f'ID6-DIAG-20200101-00000{i}-1';folder.mkdir()
        (folder/'.id6-owned').write_text('ID6-DIAGNOSTICS-v1\n')
        if complete:(folder/'EXPORT-COMPLETE.txt').write_text('complete')
        else:(folder/'.id6-in-progress').touch()
        return folder

    def test_oldest_completed_export_rotates_at_eight(self):
        usb=self.export_mount();old=[self.owned(usb,i) for i in range(8)]
        unrelated=usb/'photos';unrelated.mkdir();(unrelated/'keep').write_text('keep')
        self.run_script(EXPORT)
        self.assertFalse(old[0].exists())
        self.assertTrue(all(p.exists() for p in old[1:]))
        self.assertEqual(len(list(usb.glob('ID6-DIAG-*'))),8)
        self.assertEqual((unrelated/'keep').read_text(),'keep')

    def test_total_size_rotation_and_incomplete_protection(self):
        usb=self.export_mount();incomplete=self.owned(usb,0,False)
        old=[self.owned(usb,i) for i in range(1,4)]
        for folder in old:(folder/'so.log').write_bytes(b'x'*40960)
        small=EXPORT.replace('131072','128').replace('32768','32')
        self.run_script(small)
        self.assertTrue(incomplete.exists())
        self.assertFalse(old[0].exists())
        self.assertIn('ROTATED:',(self.tmp/'id6-export.status').read_text())

    def test_unknown_file_and_symlink_are_not_deleted(self):
        usb=self.export_mount();protected=self.owned(usb,0)
        (protected/'personal.txt').write_text('keep')
        external=self.root/'outside';external.mkdir();(external/'keep').write_text('keep')
        (usb/'ID6-DIAG-20200101-000001-1').symlink_to(external,target_is_directory=True)
        for i in range(2,10):self.owned(usb,i)
        self.run_script(EXPORT)
        self.assertEqual((protected/'personal.txt').read_text(),'keep')
        self.assertEqual((external/'keep').read_text(),'keep')

    def test_all_incomplete_sessions_block_without_deletion(self):
        usb=self.export_mount();old=[self.owned(usb,i,False) for i in range(8)]
        self.run_script(EXPORT)
        self.assertTrue(all(p.exists() for p in old))
        self.assertEqual(len(list(usb.glob('ID6-DIAG-*'))),8)
        self.assertIn('rotation blocked',(self.tmp/'id6-export.status').read_text())

    def test_completed_r13_export_can_rotate(self):
        usb=self.export_mount();old=self.owned(usb,0)
        (old/'.id6-owned').unlink()
        (old/'t113_diag.txt').write_text('== ID6 diagnostic v5 (read-only device inspection)\n')
        (old/'EXPORT-COMPLETE.txt').write_text('Export finished. Check MISSING/WARNING entries in t113_diag.txt.\n')
        for i in range(1,8):self.owned(usb,i)
        self.run_script(EXPORT)
        self.assertFalse(old.exists())

    def test_automatic_timeout(self):
        fast=START.replace('sleep 5','sleep 0.05').replace('"$elapsed" -lt 600','"$elapsed" -lt 10')
        self.run_script(fast)
        for _ in range(100):
            if not (self.tmp/'id6-rx-enabled').exists():break
            time.sleep(.02)
        self.assertFalse((self.tmp/'id6-rx-enabled').exists())
        self.assertIn('timeout',(self.tmp/'id6-log.status').read_text())

    def test_old_watchdog_cannot_stop_new_session(self):
        fast=START.replace('sleep 5','sleep 0.05').replace('"$elapsed" -lt 600','"$elapsed" -lt 10')
        self.run_script(fast)
        (self.tmp/'id6-rx-enabled').write_text('replacement-session')
        time.sleep(.3)
        self.assertEqual((self.tmp/'id6-rx-enabled').read_text(),'replacement-session')
        self.run_script(STOP)

    def test_automatic_size_stop(self):
        fast=START.replace('sleep 5','sleep 0.05')
        self.run_script(fast)
        with (self.tmp/'id6-rx.log').open('wb') as f:f.truncate(4181984)
        for _ in range(100):
            if not (self.tmp/'id6-rx-enabled').exists():break
            time.sleep(.02)
        self.assertFalse((self.tmp/'id6-rx-enabled').exists())
        self.assertIn('size limit',(self.tmp/'id6-log.status').read_text())


if __name__=='__main__':unittest.main()
