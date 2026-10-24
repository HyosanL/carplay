/* Reuse filesystem/SDK stubs, never the real Bluetooth device/service. */
#include <errno.h>
#define main unused_native_main
#include "native_id6_harness.c"
#undef main
static unsigned bt_init_calls;
static void fake_bt_init(void){bt_init_calls++;errno=37;}
static void click(uintptr_t *a){int result=id6_native(73,a,lookup);if(result==2)fake_bt_init();}
int main(int argc,char **argv){
    assert(argc==2);root=argv[1];char path[2048];
    const char *dirs[]={"/tmp","/data","/proc","/mnt","/mnt/usb1"};
    for(unsigned i=0;i<5;i++){mapped(path,dirs[i]);assert(!mkdir(path,0700));}
    assert(init(lookup));
    manual_capture_decided=1; /* This harness only checks boot trace. Separate auto-capture harness below. */
    uintptr_t a[]={ (uintptr_t)-1,0,0,0,2 };
    errno=11;click(a);assert(!bt_init_calls&&errno==11); /* Unknown startup: no duplicate. */
    id6_native(70,a,lookup);assert(bt_worker_state==1);
    for(unsigned i=0;i<10;i++)click(a);
    assert(!bt_init_calls); /* Original worker is still alive. */
    id6_native(71,a,lookup);assert(bt_worker_state==2);
    errno=11;click(a);assert(bt_init_calls==1&&bt_worker_state==3);
    click(a);assert(bt_init_calls==1); /* Already queued. */
    id6_native(72,a,lookup);a[0]=7;click(a);assert(bt_init_calls==1);
    a[0]=(uintptr_t)-1;a[1]=1;click(a);assert(bt_init_calls==1);
    a[1]=0;click(a);assert(bt_init_calls==2);
    unsigned char p1[]="AT#P1\r\n",private_data[]="SECRET!";
    a[0]=7;a[2]=(uintptr_t)p1;a[3]=7;id6_native(77,a,lookup);
    a[2]=(uintptr_t)private_data;id6_native(77,a,lookup);
    a[2]=7;a[3]=7;id6_native(74,a,lookup);id6_native(75,a,lookup);id6_native(76,a,lookup);
    FILE *f=test_fopen("/tmp/id6-bt-boot.log","rb");assert(f);char text[8192]={0};size_t size=fread(text,1,sizeof(text)-1,f);fclose(f);
    assert(size&&strstr(text,"power_command=1")&&!strstr(text,"SECRET"));
    for(unsigned i=0;i<1000;i++)id6_native(74,a,lookup);
    f=test_fopen("/tmp/id6-bt-boot.log","rb");assert(f);fseek(f,0,SEEK_END);assert(ftell(f)<=65536);fclose(f);assert(bt_dropped);
    export_bt_diagnostic("/mnt/usb1");
    f=test_fopen("/mnt/usb1/bt-startup-summary.txt","rb");assert(f);memset(text,0,sizeof(text));size=fread(text,1,sizeof(text)-1,f);fclose(f);
    assert(size&&strstr(text,"explicit_retries=2")&&strstr(text,"IS_handler=1")&&strstr(text,"ST_handler=1"));
    assert(!serial_device_opens);puts("NATIVE_BT_POWER_DIAGNOSTICS_OK");return 0;
}
