"""Build root/settings focus candidates, with explicit r43/r45 deployment mode.

Keep the r42 IAP. Deployment uses real Linux and final inode permission gates;
hardware Bluetooth/jog recovery is not implied by package/emulation checks.
"""
import hashlib
import json
import os
import shlex
import shutil
import time
import uuid
import tarfile
from pathlib import Path

import paramiko
from PIL import Image, ImageDraw, ImageFont

from mods.id6_focus_ui import apply
from mods.id6_v5 import build_library
from sim.id6_approved_render import home
from tools.verify_release_tree import verify
from zkfw.image import wrap_sqfs,unpack


ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'build/id6-r42-20261024-102441-be83fd'
SOURCES=('mods/native_id6.c','mods/carplay_speed_ipc.h','mods/carplay_yaw_ipc.h','mods/id6_home_ui.h','mods/id6_settings_ui.h','mods/bluetooth_power_diagnostics.h',
         'tests/native_id6_harness.c','tests/native_home_ui_harness.c','tests/native_focus_overlay_harness.c',
         'tests/native_left_home_harness.c','tests/native_iap_request_observer_harness.c',
         'tests/native_tunnel_harness.c',
         'tests/native_bluetooth_power_harness.c','tests/native_settings_jog_harness.c','tests/native_jog_tilt_harness.c','tests/native_auto_capture_harness.c','tools/build_id6_native.sh','tools/build_canbus_diag_vm.sh')
INTEGRATION=('mods/id6_v5.py','mods/id6_home_polish.py','mods/id6_r39.py','mods/id6_focus_ui.py',
             'mods/id6_settings_focus.py','mods/bluetooth_startup_patch.py','mods/id6_settings_jog.py','mods/id6_tilt.py',
             'mods/id6_left_home.py','mods/id6_settings_presentation.py',
             'mods/id6_tunnel.py',
             'tools/verify_image_permissions.py','zkfw/squashfs_read.py','tools/prepare_id6_focus_candidate.py')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preview(tree,out,rects):
    examples=[(30001,0,0,'홈 · 내 차량'),(30001,0,1,'홈 · 내비게이션'),
              (30003,0,0,'내비 · Android Auto'),(30003,0,1,'내비 · Apple CarPlay'),
              (30003,0,2,'내비 · 뒤로'),(30002,0,3,'커뮤니케이션 · 뒤로'),
              (30004,0,1,'미디어 · 동영상'),(30004,0,2,'미디어 · 뒤로')]
    font=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',23)
    sheet=Image.new('RGB',(1920,420*4+50),'#080c10');draw=ImageDraw.Draw(sheet)
    draw.text((16,8),'실제 리소스 + C 실행 좌표 / 정적 미리보기 · 실기 화면 아님',font=font,fill='#c2c8d0')
    for i,(menu,page,index,title) in enumerate(examples):
        im=home(tree,menu,page,focus='none')
        x,y,w,h=rects[(menu,index)]
        frame=Image.open(tree/'ui/id6/r38/focus.png').convert('RGBA').resize((w,h),Image.Resampling.LANCZOS)
        canvas=im.convert('RGBA');canvas.alpha_composite(frame,(x,y));im=canvas.convert('RGB')
        im.save(out/f'focus-{menu}-{index}.png')
        left=i%2*960;top=i//2*420+50
        draw.text((left+12,top+8),title,font=font,fill='#eceff3')
        sheet.paste(im.resize((960,360),Image.Resampling.LANCZOS),(left,top+44))
    sheet.save(out/'focus-overview.jpg',quality=96,subsampling=0)
    (out/'gallery.html').write_text('<!doctype html><meta charset="utf-8"><title>ID6 선택 테두리 수정</title>'
        '<style>body{background:#080c10;color:#eee;font:18px sans-serif;margin:16px}img{width:100%;max-width:1920px}</style>'
        '<p>정적 리소스 미리보기. 위치는 Ubuntu C harness 실행값. 실기 검증 및 Bluetooth 복구 확인 아님.</p>'
        '<img src="focus-overview.jpg">',encoding='utf8')


def settings_preview(tree,out):
    from sim.id6_render import native
    font=lambda size:ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',size)
    kw=dict(language='ko_KR',font_fn=font,list_fixtures={'SettingListView':(['화면','사운드','언어','날짜 및 시간','후방 카메라','시스템'],5)})
    selected={'Mcu107UpdateConfirTextView':{'visible':True}}
    before=native(BASE/'pack-tree','settings','SystemWnd',overrides=selected,**kw)
    plain=native(tree,'settings','SystemWnd',**kw)
    after=native(tree,'settings','SystemWnd',overrides=selected,**kw)
    # Text pixels under the marker must be exactly unchanged, not a fake label
    # drawn only in the preview. The old opaque marker does cover this area.
    box=(830,413,1090,462)
    if plain.crop(box).tobytes()!=after.crop(box).tobytes():raise ValueError('Selected marker still hides button text')
    if before.crop(box).tobytes()==after.crop(box).tobytes():raise ValueError('Missing settings regression reproduction')
    after.save(out/'settings-selected.png')
    canvas=Image.new('RGB',(1920,1520),'#080c10');draw=ImageDraw.Draw(canvas)
    draw.text((16,8),'이전 · 선택 표시가 글자를 가림 / 정적 리소스 재현',font=font(25),fill='white');canvas.paste(before,(0,40))
    draw.text((16,768),'수정 · 실제 버튼 글자 유지 / 실기 검증 아님',font=font(25),fill='white');canvas.paste(after,(0,800))
    canvas.save(out/'settings-before-after.jpg',quality=96,subsampling=0)


def build(*,deploy=False,revision='r43'):
    if revision not in ('r43','r45','r46','r47','r48') or (revision in ('r45','r46','r47','r48') and not deploy):raise ValueError('Unsupported candidate revision')
    os.chdir(ROOT);verify(BASE/'pack-tree',BASE/'manifest.json')
    old=(BASE/'pack-tree/lib/libzkgui.so').read_bytes()
    args=dict(native_helper=True,grid_cols=3,main_indices=(0,1,2,4,7,6),details=True,
              diagnostic_events=True,home_polish='r39')
    if build_library(**args)!=old:raise ValueError('Current legacy builder no longer reproduces published GUI')
    new=build_library(**args,focus_overlay=True,bt_startup=deploy,settings_jog=revision in ('r45','r46','r47','r48'),jog_tilt=revision in ('r46','r47','r48'),left_home=revision in ('r47','r48'),tunnel_capture=revision=='r48')
    if not deploy and new[0x136000:0x144000]!=old[0x136000:0x144000]:raise ValueError('BT text changed')
    out=ROOT/'build'/((('id6-'+revision+'-') if deploy else 'id6-focus-review-')+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]);out.mkdir()
    tree=out/'pack-tree';shutil.copytree(BASE/'pack-tree',tree);report=apply(tree)
    if deploy:
        from mods.id6_settings_focus import apply as settings_focus
        report['settings_focus']=settings_focus(tree)
        if revision in ('r45','r46','r47','r48'):
            from mods.id6_settings_jog import apply_ui as settings_jog_ui
            report['settings_jog']=settings_jog_ui(tree)
        if revision in ('r47','r48'):
            from mods.id6_settings_presentation import apply as settings_presentation
            report['settings_presentation']=settings_presentation(tree)
        if revision=='r48':
            from mods.id6_tunnel import apply_ui as tunnel_ui
            report['tunnel_measurement']=tunnel_ui(tree)
    (tree/'lib/libzkgui.so').write_bytes(new)
    client=paramiko.SSHClient();client.load_host_keys(str(Path.home()/'.ssh/id6-vm-known-hosts'))
    client.set_missing_host_key_policy(paramiko.RejectPolicy());logs=[]
    source_hashes={n:sha(ROOT/n) for n in (*SOURCES,*INTEGRATION)}
    def execute(command,*,sudo=False):
        stdin,stdout,stderr=client.exec_command(command);channel=stdout.channel;chunks=[]
        if sudo:stdin.write(os.environ['ID6_VM_PASSWORD']+'\n');stdin.flush();stdin.channel.shutdown_write()
        while not channel.exit_status_ready() or channel.recv_ready() or channel.recv_stderr_ready():
            if channel.recv_ready():chunks.append(channel.recv(65536).decode('utf8','replace'))
            if channel.recv_stderr_ready():chunks.append(channel.recv_stderr(65536).decode('utf8','replace'))
            time.sleep(.03)
        text=''.join(chunks);print(text,flush=True);logs.append(command+'\n'+text)
        if channel.recv_exit_status():raise RuntimeError('Ubuntu UI validation failed')
        return text
    try:
        client.connect('127.0.0.1',port=2222,username='user',password=os.environ['ID6_VM_PASSWORD'],timeout=10)
        remote=execute('mktemp -d /tmp/id6-focus.XXXXXXXX').strip()
        if not remote.startswith('/tmp/id6-focus.') or '\n' in remote:raise ValueError('Invalid temporary path')
        execute('mkdir '+shlex.quote(remote+'/mods')+' '+shlex.quote(remote+'/tests')+' '+shlex.quote(remote+'/tools'))
        s=client.open_sftp()
        for name in SOURCES:
            with s.file(remote+'/'+name,'wb') as f:f.write((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        rects={}
        for source,name in [('tests/native_home_ui_harness.c','legacy-ui'),
                            ('tests/native_focus_overlay_harness.c','root-focus'),
                            ('tests/native_bluetooth_power_harness.c','bt-power'),
                            *([('tests/native_settings_jog_harness.c','settings-jog')] if revision in ('r45','r46','r47','r48') else []),
                            *([('tests/native_jog_tilt_harness.c','jog-tilt'),('tests/native_auto_capture_harness.c','auto-capture')] if revision in ('r46','r47','r48') else []),
                            *([('tests/native_left_home_harness.c','left-home'),('tests/native_iap_request_observer_harness.c','iap-observer')] if revision in ('r47','r48') else []),
                            *([('tests/native_tunnel_harness.c','tunnel')] if revision=='r48' else [])]:
            extra=' "$(mktemp -d /tmp/id6-bt-test.XXXXXXXX)"' if name in ('bt-power','auto-capture','iap-observer','tunnel') else ''
            text=execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread '+source+' -ldl -o '+name+' && ./'+name+extra)
            for line in text.splitlines():
                if line.startswith('FOCUS '):
                    menu,index,x,y,w,h=map(int,line.split()[1:]);rects[(menu,index)]=(x,y,w,h)
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_id6_harness.c -ldl -o native-test && ./native-test "$(mktemp -d /tmp/id6-focus-test.XXXXXXXX)"')
        execute('bash '+shlex.quote(remote+'/tools/build_id6_native.sh')+' '+shlex.quote(remote+'/libid6native.so'))
        s.get(remote+'/libid6native.so',str(tree/'lib/libid6native.so'));s.close()
        preview(tree,out,rects)
        if deploy:settings_preview(tree,out)
        before=json.loads((BASE/'manifest.json').read_text(encoding='utf8'))['tree_sha256']
        after={p.relative_to(tree).as_posix():sha(p) for p in tree.rglob('*') if p.is_file()}
        changed=sorted(n for n,h in after.items() if before.get(n)!=h)
        added=sorted(set(after)-set(before));removed=sorted(set(before)-set(after))
        expected_added=['ui/'+p for p in report.get('settings_presentation',{}).get('assets',[])]
        if removed or added!=expected_added:raise ValueError('Unexpected new/deleted pack files')
        if [n for n in changed if not n.startswith('ui/main') and not (deploy and n.startswith('ui/settings')) and n not in added]!=['lib/libid6native.so','lib/libzkgui.so']:
            raise ValueError('Unexpected change beyond focus UI/helper')
        report.update(base='r42 review tree, NOT Bluetooth recovery',changed_files=changed,
            tree_sha256=after,libiap_unchanged=before['lib/libiap.so']==after['lib/libiap.so'],
            bluetooth_layouts_and_daemon_unchanged=True,bt_text_identical=not deploy,
            native_root_focus_harness=True,native_legacy_ui_harness=True,native_diagnostics_and_wake_harness=True,
            sources_sha256=source_hashes,native_bt_power_harness=True,
            physical_touch_or_jog_verified=False,flash_image_created=False,release_created=False)
        if deploy:
            report.update(revision=revision+'-bt-power-test',base='published r42',
                bt_startup_wait_ms=10000,bt_retry='explicit click after observed worker failure; no duplicate active/queued worker',
                bt_log='64KiB per process plus one previous; independent of diagnostic start',
                bluetooth_recovery_verified=False,device_failure_cause_proven=False,
                can_update_fixed=False,independent_ambient_switching_fixed=False,automatic_flashing=False,
                max_wrapped_bytes=20689468)
            archive=out/'tree.tar'
            with tarfile.open(archive,'w') as tar:
                for p in sorted(tree.rglob('*')):tar.add(p,arcname=p.relative_to(tree).as_posix(),recursive=False)
            s=client.open_sftp();s.put(str(archive),remote+'/tree.tar')
            execute('mkdir '+shlex.quote(remote+'/source-tree')+' && tar --no-same-owner -xf '+shlex.quote(remote+'/tree.tar')+' -C '+shlex.quote(remote+'/source-tree'))
            stem='UI-ID6-'+revision if revision in ('r45','r46','r47','r48') else 'UI-ID6-r43-bt-test'
            execute("sudo -S -p '' bash "+shlex.quote(remote+'/tools/build_canbus_diag_vm.sh')+' '+shlex.quote(remote+'/source-tree')+' '+shlex.quote(remote+'/'+stem+'.sqfs'),sudo=True)
            if 'KERNEL_ALL_INODE_PERMISSIONS_OK' not in '\n'.join(logs):raise ValueError('Missing kernel permission gate')
            sqfs=out/(stem+'.sqfs');s.get(remote+'/'+stem+'.sqfs',str(sqfs));s.close()
            image=out/(stem+'.img');report['wrapped']=wrap_sqfs(sqfs,image,max_bytes=report['max_wrapped_bytes'])
            from tools.verify_image_permissions import verify as verify_modes
            report['permission_audit']=verify_modes(image,expected_files=after)
            report['linux_mounted_all_inode_permissions_checked']=True
            report['native_settings_jog_harness']=revision in ('r45','r46','r47','r48')
            report['native_tilt_harness']=revision in ('r46','r47','r48')
            report['native_auto_capture_harness']=revision in ('r46','r47','r48')
            report['native_left_home_harness']=revision in ('r47','r48')
            report['native_iap_request_observer_harness']=revision in ('r47','r48')
            report['native_tunnel_harness']=revision=='r48'
            report.update(img_sha256=sha(image),sqfs_sha256=sha(sqfs),img_bytes=image.stat().st_size,
                spare_bytes=report['max_wrapped_bytes']-image.stat().st_size,
                linux_kernel_mount_and_full_tree_diff=True,flash_image_created=True)
            (out/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            unpack(image,out/'final-extracted');verify(out/'final-extracted',out/'manifest.json')
            report.update(final_extraction_all_hashes_verified=True,final_extraction_hash_count=len(after))
            (out/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            (out/(image.name+'.sha256')).write_text(report['img_sha256']+'  '+image.name+'\n',encoding='ascii')
        if any(sha(ROOT/n)!=h for n,h in source_hashes.items()):raise ValueError('Source changed during build')
        (out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        print('ID6_ROOT_FOCUS_REVIEW_OK\n'+str(out),flush=True)
        return out
    finally:
        client.close();(out/'ubuntu-ui-build.log').write_text('\n'.join(logs),encoding='utf8')


if __name__=='__main__':build()
