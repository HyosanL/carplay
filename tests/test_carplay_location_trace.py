from pathlib import Path
import struct
import pytest
from mods.carplay_location_trace import apply, SITES
from emu.arm_so import SoCore, BASE, SCRATCH
from mods.elf32 import Elf
from unicorn.arm_const import UC_ARM_REG_R4, UC_ARM_REG_R8, UC_ARM_REG_CPSR


def run(tag, gate=True, count=0, busy=False, token=123):
    pristine = Path('build/base_ota/lib/libiap.so').read_bytes()
    data, labels = apply(pristine); e = Elf(data); core = SoCore(data)
    context = SCRATCH + 512
    core.uc.mem_write(context, struct.pack('<HHIII', 5, 4, 0, 0, 0))
    core.uc.reg_write(UC_ARM_REG_R4, context)
    core.write_u32(labels['token'], 123); core.write_u32(labels['count'], count)
    core.write_u32(labels['lock'], int(busy))
    writes = []; opens = []
    errno_pointer = SCRATCH + 1024
    core.uc.mem_write(errno_pointer, struct.pack('<I', 41))
    core.stub(e.plt_stub('__errno_location'), 'errno', ret=errno_pointer)
    def open_file(pointer, flags, unused):
        path = bytes(core.uc.mem_read(pointer, 64)).split(b'\0')[0]
        opens.append((path, flags))
        core.uc.mem_write(errno_pointer, struct.pack('<I', 17))
        return (7 if gate else -1) if path.endswith(b'.capture') else 8
    def read_file(fd, dest, size):
        core.uc.mem_write(dest, struct.pack('<I', token)); return 4
    def write_file(fd, src, size):
        writes.append(bytes(core.uc.mem_read(src, size))); return size
    core.stub(e.plt_stub('open'), 'open', fn=open_file)
    core.stub(e.plt_stub('read'), 'read', fn=read_file)
    core.stub(e.plt_stub('write'), 'write', fn=write_file)
    core.stub(e.plt_stub('close'), 'close', ret=0)
    site = dict((t, a) for a, t in SITES)[tag]
    core.exit_at(site + 4, 'original')
    core.uc.reg_write(UC_ARM_REG_R8, 0xabcdef01)
    core.uc.reg_write(UC_ARM_REG_CPSR, 0xa0000010)
    core.call(site, r0=0xfffa, r1=0x1234, r2=0x5678, r3=0x9abc)
    assert core.passthrough[0] == 'original'
    assert core.uc.reg_read(UC_ARM_REG_R8) == 0xabcdef01
    assert core.uc.reg_read(UC_ARM_REG_R4) == context
    assert bytes(core.uc.mem_read(errno_pointer, 4)) == struct.pack('<I', 41)
    assert core.uc.reg_read(UC_ARM_REG_CPSR) & 0xf0000000 == 0xa0000000
    return writes, opens, core, labels


@pytest.mark.parametrize('tag,fields', [(1, (0xfffa, 0)), (2, (5, 4)), (3, (0, 0))])
def test_location_metadata_only_and_original_resume(tag, fields):
    writes, opens, core, labels = run(tag)
    assert writes == [b'LCP1' + struct.pack('<III', tag, *fields)]
    assert all(flags & 0x20000 for _, flags in opens)
    assert not opens[-1][1] & 0x40  # No O_CREAT.
    assert core.read_u32(labels['lock']) == 0


@pytest.mark.parametrize('opts', [{'gate': False}, {'count': 1024}, {'busy': True}])
def test_no_capture_full_or_busy_never_writes(opts):
    assert run(1, **opts)[0] == []


def test_refuses_changed_source():
    b = bytearray(Path('build/base_ota/lib/libiap.so').read_bytes()); b[0x1407c] ^= 1
    with pytest.raises(AssertionError): apply(bytes(b))


def test_new_session_resets_bounded_count():
    assert len(run(1, count=1024, token=124)[0]) == 1


def test_original_bss_is_zero_and_sections_still_readable():
    original=Path('build/base_ota/lib/libiap.so').read_bytes(); before=Elf(original)
    patched,_=apply(original); after=Elf(patched)
    old=before.phdrs()[1]; start=old[1]+old[4]; count=old[5]-old[4]
    assert patched[start:start+count] == bytes(count)
    assert after.sym('CreateiAP2') == before.sym('CreateiAP2')
    assert after.phdrs()[1][6] & 1


def test_metadata_decoder_never_claims_delivered_fix():
    from tools.analyze_iap2_location import analyze
    a=analyze(b'LCP1'+struct.pack('<III',2,5,4))
    assert a['records'][0]['sentence_mask']==5
    assert not a['location_delivery_verified']
    assert analyze(b'LCP1')['issues']
