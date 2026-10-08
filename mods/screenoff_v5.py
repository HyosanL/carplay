"""Release-to-blank, SDK screen API, and touch-to-wake without timed recovery.
No persistent brightness or panel/register write is performed.
"""
def sources(native=False):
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
    if native:
        # Pass Activity to the native wrappers, never a BrightnessHelper object.
        for name in ('BON','BOFF'):
            at=touch.index('bl #{'+name+'}')
            assert touch[at-1]=='bl #{GI}'
            touch[at-1]='ldr r0, [sp]'
        at=touch.index('bl #{BOFF}')+1
        touch[at:at]=['cmp r0, #0','moveq r3, #0','streq r3, [r4]']
        at=touch.index('bl #{BON}')+1
        # If the helper cannot restore the overlay, retain BLANK and allow the
        # next fresh DOWN to retry. Never leave an invisible, un-wakeable state.
        touch[at:at]=['cmp r0, #0','moveq r3, #1','streq r3, [r4]']
        touch=[ln for ln in touch if not ln.startswith('@MARK_')]
    timer=[
        'movw r2, #{TID}','cmp r1, r2','bne #{TORIG}',
        'stmfd sp!, {{r4,lr}}','GS_PC:','add r4, pc, #{D_GS}',
        'ldr r2, [r4]',
        'cmp r2, #0','bne #{TRET}',
        'mov r2, #3','str r2, [r4]','@MARK_FIRE','b #{TRET}',
        'TRET:','mov r0, #0','ldmfd sp!, {{r4,pc}}',
        'TORIG:','.word {DISP_TIMER}','b #{TCONT}',
    ]
    if native:
        timer=[ln for ln in timer if not ln.startswith('@MARK_')]
    return touch,timer
