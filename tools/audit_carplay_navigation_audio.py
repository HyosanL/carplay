"""Passive archived MCU execution: type14 is navigation AUDIO, not GNSS.

No physical IO, flashing, modified firmware, or location payload is generated.
"""
import json
from tools.audit_can_mcu_relay import archived_core, MCU_BASE
from unicorn import UC_HOOK_CODE


def run_navigation_audio(mode=0, enabled=1):
    core, _ = archived_core('mcuUpdate_tk1130_05.mce', MCU_BASE)
    # Original literal at0x08005024 is the AUX mode flag address.
    flag = int.from_bytes(core.read_mem(0x08005024, 4), 'little')
    core.write_mem(flag, bytes([mode]))
    pointer = 0x20005000
    core.write_mem(pointer, bytes([enabled]))
    messages = []
    stopped = []

    def hook(uc, address, size, unused):
        if address == 0x0800682e:
            text = core.read_mem(core.get_reg('r0'), 96).split(b'\0', 1)[0]
            messages.append(text.decode('ascii'))
            core.set_reg('pc', core.get_reg('lr'))
        elif address in (0x080090c0, 0x08007592, 0x08007596):
            # Passive mocks: GPIO/reset helper effects are not run.
            core.set_reg('pc', core.get_reg('lr'))
        elif address == 0x08004c42:
            stopped.append(address)
            uc.emu_stop()

    core.uc.hook_add(UC_HOOK_CODE, hook)
    core.call(0x08004cbc, r4=pointer, r5=0x14, max_insns=500)
    if not stopped:
        raise RuntimeError('Instruction bound reached')
    return messages


if __name__ == '__main__':
    print(json.dumps({f'aux{mode}_enable{enabled}': run_navigation_audio(mode, enabled)
                      for mode in (0, 1) for enabled in (0, 1)}, indent=2))
