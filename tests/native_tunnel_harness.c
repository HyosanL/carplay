#define main unused_native_main
#include "native_id6_harness.c"
#undef main
static void pause_until(int mode){for(int i=0;i<100&&tunnel_mode!=mode;i++)usleep(100000);assert(tunnel_mode==mode);}
static void done(void){for(int i=0;i<100&&worker_busy;i++)usleep(100000);assert(!worker_busy);}
static void mounts(int usb){FILE *f=test_fopen("/proc/mounts","w");assert(f);if(usb)fputs("/dev/sda1 /mnt/usb1 vfat rw 0 0\n",f);fclose(f);}
int main(int argc,char **argv){
    assert(argc==2);root=argv[1];char p[2048];
    const char *dirs[]={"/tmp","/proc","/mnt","/mnt/usb1","/sys","/sys/bus","/sys/bus/iio","/sys/bus/iio/devices"};
    for(unsigned i=0;i<sizeof(dirs)/sizeof(dirs[0]);i++){mapped(p,dirs[i]);assert(!mkdir(p,0700));}
    mounts(1);assert(init(lookup));
    uint32_t before_record[]={0x3150434c,2,7,4};
    FILE *f=test_fopen("/tmp/id6-location.bin","wb");assert(f);assert(fwrite(before_record,1,16,f)==16);fclose(f);
    assert(tunnel_toggle(0));pause_until(2);assert(capturing&&tunnel_begin_ms&&!tunnel_end_ms);
    unsigned char light[]={0x43,0x59,1};vehicle_frame(5,0xd0,light,3,1);
    light[2]=0;vehicle_frame(5,0xd0,light,3,1);
    assert(tunnel_signal_count==1&&tunnel_signals[0].count==2&&tunnel_signals[0].changes==1);
    assert(tunnel_toggle(0));done();assert(tunnel_mode==3&&!capturing&&tunnel_exported);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/tunnel-session.txt","r");assert(f);char text[2048]={0};assert(fread(text,1,sizeof(text)-1,f)>0);fclose(f);
    assert(strstr(text,"end_reason=user_stop")&&strstr(text,"Not raw vehicle CAN"));
    uint32_t saved_before[4]={0};f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/tunnel-iap-before.bin","rb");assert(f);assert(fread(saved_before,1,16,f)==16);fclose(f);assert(!memcmp(saved_before,before_record,16));
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/tunnel-signals.tsv","r");assert(f);memset(text,0,sizeof(text));assert(fread(text,1,sizeof(text)-1,f)>0);fclose(f);
    assert(strstr(text,"frames\tchanges")&&strstr(text,"435901")&&strstr(text,"435900"));
    /* No USB: preserve the stopped session and retry, do not silently restart. */
    mounts(0);assert(tunnel_toggle(0));pause_until(2);unsigned long begin=tunnel_begin_ms;
    assert(tunnel_toggle(0));done();assert(!tunnel_exported&&tunnel_mode==3);
    assert(tunnel_toggle(0));done();assert(!capturing&&tunnel_begin_ms==begin&&!tunnel_exported);
    mounts(1);assert(tunnel_toggle(0));done();assert(tunnel_exported&&tunnel_begin_ms==begin);
    /* Restart after success; the original monotonic limit still terminates. */
    assert(tunnel_toggle(0));pause_until(2);monotonic_shift+=601;done();
    assert(!capturing&&tunnel_mode==3&&!strcmp(tunnel_end_reason,"recorder_time_size_or_clock_limit"));monotonic_shift-=601;
    /* Cancellation before the worker starts must not later create a session. */
    worker_busy=1;assert(tunnel_toggle(0));assert(tunnel_pending&&tunnel_mode==1);
    assert(tunnel_toggle(0));assert(!tunnel_pending&&tunnel_mode==3&&!capturing);
    worker_busy=0;process_tunnel_request();assert(!capturing);
    schedule();done();assert(!serial_device_opens);
    puts("NATIVE_TUNNEL_TOGGLE_USB_RETRY_LIMIT_CANCEL_OK");return 0;
}
