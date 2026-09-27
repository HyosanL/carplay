"""Release-to-blank, SDK screen API, and touch-to-wake without timed recovery.
No persistent brightness or panel/register write is performed.
"""
def sources():
    from mods.patch_screenoff import TOUCH
    touch=list(TOUCH)
    at=touch.index('cmp r3, #1')
    touch[at:at]=['cmp r3, #3','beq #{RELEASE}']
    at=touch.index('NORMAL:')
    touch[at:at]=[
        'RELEASE:', 'cmp r2, #{CANCEL}', 'beq #{ABORT}',
        'cmp r2, #{UP}', 'bne #{CONSUME}',
        'mov r3, #1','str r3, [r4]',
        'bl #{GI}','bl #{BOFF}','@MARK_OFF',
        'b #{CONSUME}',
        'ABORT:','mov r3, #0','str r3, [r4]','b #{DISARM}',
    ]
    timer=[
        'movw r2, #{TID}','cmp r1, r2','bne #{TORIG}',
        'stmfd sp!, {{r4,lr}}','GS_PC:','add r4, pc, #{D_GS}',
        'ldr r2, [r4]',
        'cmp r2, #0','bne #{TRET}',
        'mov r2, #3','str r2, [r4]','@MARK_FIRE','b #{TRET}',
        'TRET:','mov r0, #0','ldmfd sp!, {{r4,pc}}',
        'TORIG:','.word {DISP_TIMER}','b #{TCONT}',
    ]
    return touch,timer
