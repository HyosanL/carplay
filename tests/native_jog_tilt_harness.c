#define main unused_native_main
#include "native_id6_harness.c"
#undef main
int main(void){
    assert(init(lookup));unsigned char p[32]={0};p[4]=0xd0;p[10]=0x4b;p[11]=0x81;p[13]=0x43;p[14]=0x31;
    uintptr_t a[]={2,(uintptr_t)p,0};
    assert(jog_tilt(a)==-1);assert(jog_tilt(a)==2);
    p[14]=0x30;assert(jog_tilt(a)==2);p[14]=0x31;assert(jog_tilt(a)==-1);
    p[13]=0x44;assert(jog_tilt(a)==1);assert(jog_tilt(a)==2);
    a[2]=1;assert(jog_tilt(a)==1);assert(jog_tilt(a)==2);
    p[14]=0x32;assert(!jog_tilt(a));p[14]=0x31;
    p[12]=1;assert(!jog_tilt(a));p[12]=0;
    for(unsigned key=0;key<256;key++)if(key!=0x43&&key!=0x44){p[13]=key;assert(!jog_tilt(a));}
    p[13]=0x43;blank=1;assert(!jog_tilt(a));blank=0;
    a[2]=0;slide_shown=0;assert(!jog_tilt(a));slide_shown=1;
    a[0]=0;assert(!jog_tilt(a));a[0]=2;a[2]=2;assert(!jog_tilt(a));
    puts("NATIVE_HORIZONTAL_TILT_PHASE_SCOPE_OK");return 0;
}
