#define main unused_native_main
#include "native_id6_harness.c"
#undef main
static int queued;
static int defer_create(pthread_t *t,const pthread_attr_t *attr,void *(*fn)(void *),void *a){(void)attr;(void)fn;(void)a;*t=0;queued++;return 0;}
static int no_detach(pthread_t t){(void)t;return 0;}
static int stop_during_init;
static time_t stop_on_time(time_t *out){
    if(stop_during_init){stop_during_init=0;assert(id6_native(2,0,lookup));}
    return test_time(out);
}
int main(int argc,char **argv){
    assert(argc==2);root=argv[1];char path[2048];
    const char *dirs[]={"/tmp","/data","/proc","/mnt","/mnt/usb1"};
    for(unsigned i=0;i<5;i++){mapped(path,dirs[i]);assert(!mkdir(path,0700));}
    assert(init(lookup));p_create=defer_create;p_detach=no_detach;
    uintptr_t a[]={7,0,0,0,0};
    id6_native(74,a,lookup);assert(!queued&&!auto_capture_pending);
    id6_native(75,a,lookup);assert(queued==1&&auto_capture_pending&&auto_capture_done&&!capturing);
    id6_native(75,a,lookup);assert(queued==1); /* No duplicate thread or session. */
    /* Explicit stop before the deferred worker runs wins; does not start later. */
    assert(id6_native(2,0,lookup));assert(manual_capture_decided);
    requested=0;worker(0);assert(!capturing&&!auto_capture_pending);
    id6_native(75,a,lookup);assert(!auto_capture_pending);
    /* Model a fresh process: real worker starts, monotonic expiry stops/exports. */
    manual_capture_decided=0;auto_capture_done=0;worker_busy=0;
    id6_native(75,a,lookup);assert(auto_capture_pending);auto_capture_pending=0;
    assert(diagnostics(1)&&capturing&&capture_time_remaining());
    event("AUTO_START","test real bounded capture");
    const unsigned char steering[]={0x11,0x02,0x1c};vehicle_frame(5,0xd0,steering,3,1);
    monotonic_shift=601;requested=0;worker(0);assert(!capturing);
    id6_native(75,a,lookup);assert(!auto_capture_pending); /* Timeout does not auto-restart. */
    manual_capture_decided=0;auto_capture_done=0;worker_busy=0;monotonic_shift=0;
    id6_native(75,a,lookup);assert(auto_capture_pending);auto_capture_pending=0;
    p_time=stop_on_time;stop_during_init=1;start_automatic_capture();
    assert(!capturing&&manual_capture_decided==2&&!diagnostic_transition);
    id6_native(75,a,lookup);assert(!auto_capture_pending);
    assert(!serial_device_opens);puts("NATIVE_AUTO_CAPTURE_ONCE_STOP_TIMEOUT_OK");return 0;
}
