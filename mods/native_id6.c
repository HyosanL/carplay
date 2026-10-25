/* Freestanding ARM helper: no DT_NEEDED, libc/SDK supplied by dlsym.
 * Never suspend, flash, or run USB scripts. Reboot only on explicit action 22
 * after vehicle save/fsync, using the stock non-forced command. Keeps ONE
 * bounded export, while historical completed exports are left untouched.
 */
/* This helper calls the DEVICE's musl lseek/readdir via dlsym, not the
 * cross-compiler's glibc. ARM musl uses 64-bit off_t/ino_t even on ARM32.
 * Pin the matching GNU header layout before any system header is included. */
#if defined(_FILE_OFFSET_BITS) && _FILE_OFFSET_BITS != 64
#error Native ID6 device file ABI requires _FILE_OFFSET_BITS=64
#endif
#ifndef _FILE_OFFSET_BITS
#define _FILE_OFFSET_BITS 64
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <pthread.h>
#include <time.h>
#include <sys/stat.h>
#include <dirent.h>
_Static_assert(sizeof(off_t)==8,"Device lseek requires a 64-bit off_t");
_Static_assert(sizeof(((struct dirent *)0)->d_ino)==8,"Device directory inode is 64-bit");
_Static_assert(sizeof(((struct dirent *)0)->d_off)==8,"Device directory offset is 64-bit");
_Static_assert(offsetof(struct dirent,d_name)==19,"Device readdir name begins at byte19");
#include "carplay_speed_ipc.h"
#include "carplay_yaw_ipc.h"

typedef void *(*resolver)(void *,const char *);
__attribute__((visibility("default"),used))
const char id6_native_capabilities[]="ID6-R27-SAVE-REBOOT-1;ID6-R28-EVENT-TRACE-1;ID6-R30-CAN-SUMMARY-1;ID6-R31-LOCATION-METADATA-1;ID6-R32-LOCATION-CALLBACK-1;ID6-R33-WIDE-DIAGNOSTICS-1;ID6-R34-CARPLAY-ROUTES-1;ID6-R35-CARPLAY-STACK-FIX-1;ID6-R36-IAP-SESSION-METADATA-1;ID6-R38-HOME-UI-1;ID6-R39-SHORTCUT-STATES-1;ID6-R41-YAW-EXPERIMENT-1;ID6-R50-HOME-LINK-SCOPE-1;ID6-R51-MUSL-FILE-ABI-1";
static resolver resolve;
static FILE *(*f_open)(const char *,const char *);
static size_t (*f_read)(void *,size_t,size_t,FILE *);
static size_t (*f_write)(const void *,size_t,size_t,FILE *);
static int (*f_close)(FILE *),(*f_seek)(FILE *,long,int);
static long (*f_tell)(FILE *);
static char *(*f_gets)(char *,int,FILE *);
static int (*p_open)(const char *,int,...),(*p_close)(int);
static ssize_t (*p_read)(int,void *,size_t),(*p_write)(int,const void *,size_t);
static off_t (*p_lseek)(int,off_t,int);
static int (*p_mkdir)(const char *,mode_t),(*p_rename)(const char *,const char *);
static int (*p_sync)(int);
static int (*p_unlink)(const char *);
static int (*p_system)(const char *);
static void *(*p_malloc)(size_t);
static void (*p_free)(void *);
static int (*p_raise)(int);
static int (*p_create)(pthread_t *,const pthread_attr_t *,void *(*)(void *),void *);
static int (*p_detach)(pthread_t),(*p_sleep)(useconds_t);
static time_t (*p_time)(time_t *);
static int (*p_clock_gettime)(clockid_t,struct timespec *);
static int (*p_snprintf)(char *,size_t,const char *,...);
static int (*p_vsnprintf)(char *,size_t,const char *,void *);
static volatile int event_busy;
static unsigned event_dropped,event_truncated;
static unsigned packet_sequence,event_sequence;
static char firmware_pending[512],firmware_last[512];
static volatile int firmware_busy;
static DIR *(*p_opendir)(const char *);
static struct dirent *(*p_readdir)(DIR *);
static int (*p_closedir)(DIR *);
static int *(*p_errno)(void);
static void *(*brightness_instance)(void);
static int (*get_brightness)(void *);
static void (*set_brightness)(void *,int),(*visible)(void *,int);
static void *(*find_control)(void *,int);
static void (*set_picture)(void *,const char *),(*set_text)(void *,const char *);
static void (*set_checked)(void *,int);
static int (*is_visible)(void *),(*current_page)(void *);
static void (*turn_next)(void *,int),(*turn_prev)(void *,int);
static void *(*ui_instance)(void);
static const char *(*current_app_name)(void *);
static int (*status_bar_shown)(void *);
static void (*open_activity)(void *,const char *,void *);
static int vehicle=-1,background_key=-1;
static int chooser_ready;
static const char *models[]={"F20","F30","F48","G01","G20","G30","F06","F12","F13","F15","F16",
    "F21","F22","F23","F31","F32","F33","F34","F36","F39","F40","F44","F45","F46","F52","F90","F97","F98"};
#define MODEL_COUNT (sizeof(models)/sizeof(models[0]))
static volatile int capturing,requested,worker_busy;
static volatile int auto_capture_pending,auto_capture_done,manual_capture_decided,diagnostic_transition;
/* Tunnel workflow shares the bounded recorder; never opens a second UART. */
static volatile int tunnel_pending,tunnel_mode; /* 0 ordinary,1 pending,2 active,3 ended,4 error */
static volatile int tunnel_exported;
static unsigned tunnel_generation;
static unsigned long tunnel_begin_ms,tunnel_end_ms;
static const char *tunnel_end_reason="not_started";
struct tunnel_signal {unsigned key,count,changes,bytes,first_ms,last_ms,change_ms,hash;unsigned char first[16],last[16];};
static struct tunnel_signal tunnel_signals[64];
static unsigned tunnel_signal_count,tunnel_signal_overflow,tunnel_signal_dropped;
static volatile int tunnel_signal_busy;
static unsigned tilt_held[3];
static time_t started;
static time_t started_monotonic;
static int saved_brightness,blank;
static const char *status="native idle";

/* Compiler-emitted aggregate zeroing; keep the helper self-contained. */
__attribute__((visibility("hidden")))
void *memset(void *dest,int value,size_t count) {
    unsigned char *p=dest;while(count--)*p++=(unsigned char)value;return dest;
}
__attribute__((visibility("hidden")))
void *memcpy(void *dest,const void *src,size_t count) {
    unsigned char *d=dest;const unsigned char *s=src;while(count--)*d++=*s++;return dest;
}
/* libgcc's ARM division trap needs libc raise; resolve it without DT_NEEDED. */
__attribute__((visibility("hidden"))) int raise(int signal){return p_raise?p_raise(signal):-1;}

static size_t length(const char *s) {size_t n=0;while(s[n])n++;return n;}
static int equal(const char *a,const char *b) {while(*a&&*a==*b){a++;b++;}return *a==*b;}
static int prefix(const char *a,const char *b) {while(*b)if(*a++!=*b++)return 0;return 1;}
static int append(char *d,size_t cap,const char *a,const char *b) {
    size_t n=length(a),m=length(b);if(n+m+1>cap)return 0;
    for(size_t i=0;i<n;i++)d[i]=a[i];for(size_t i=0;i<=m;i++)d[n+i]=b[i];return 1;
}
#include "id6_home_ui.h"
#include "id6_settings_ui.h"
static int init(resolver r) {
    if(resolve)return 1;
#define LOAD(var,name) var=(void *)r(0,name);if(!var)return 0
    LOAD(f_open,"fopen");LOAD(f_read,"fread");LOAD(f_write,"fwrite");
    LOAD(f_close,"fclose");LOAD(f_seek,"fseek");LOAD(f_tell,"ftell");LOAD(f_gets,"fgets");
    LOAD(p_open,"open");LOAD(p_read,"read");LOAD(p_write,"write");LOAD(p_close,"close");
    p_lseek=(void *)r(0,"lseek");
    LOAD(p_mkdir,"mkdir");LOAD(p_rename,"rename");LOAD(p_time,"time");
    p_clock_gettime=(void *)r(0,"clock_gettime");
    LOAD(p_create,"pthread_create");LOAD(p_detach,"pthread_detach");LOAD(p_sleep,"usleep");
    p_sync=(void *)r(0,"fsync");
    p_unlink=(void *)r(0,"unlink");
    p_malloc=(void *)r(0,"malloc");p_free=(void *)r(0,"free");
    p_raise=(void *)r(0,"raise");
    brightness_instance=(void *)r(0,"_ZN16BrightnessHelper11getInstanceEv");
    get_brightness=(void *)r(0,"_ZNK16BrightnessHelper13getBrightnessEv");
    set_brightness=(void *)r(0,"_ZN16BrightnessHelper13setBrightnessEi");
    find_control=(void *)r(0,"_ZN7BaseApp15findControlByIDEi");
    visible=(void *)r(0,"_ZN6ZKBase10setVisibleEb");
    set_picture=(void *)r(0,"_ZN6ZKBase16setBackgroundPicEPKc");
    set_text=(void *)r(0,"_ZN10ZKTextView7setTextEPKc");
    set_checked=(void *)r(0,"_ZN12ZKRadioGroup12setCheckedIDEi");
    is_visible=(void *)r(0,"_ZNK6ZKBase9isVisibleEv");
    current_page=(void *)r(0,"_ZNK13ZKSlideWindow14getCurrentPageEv");
    turn_next=(void *)r(0,"_ZN13ZKSlideWindow14turnToNextPageEb");
    turn_prev=(void *)r(0,"_ZN13ZKSlideWindow14turnToPrevPageEb");
    ui_instance=(void *)r(0,"_ZN13EasyUIContext11getInstanceEv");
    open_activity=(void *)r(0,"_ZN13EasyUIContext12openActivityEPKcP6Intent");
    current_app_name=(void *)r(0,"_ZNK13EasyUIContext14currentAppNameEv");
    status_bar_shown=(void *)r(0,"_ZNK13EasyUIContext15isStatusBarShowEv");
    p_system=(void *)r(0,"system");
    p_snprintf=(void *)r(0,"snprintf");p_vsnprintf=(void *)r(0,"vsnprintf");
    p_opendir=(void *)r(0,"opendir");p_readdir=(void *)r(0,"readdir");p_closedir=(void *)r(0,"closedir");
    p_errno=(void *)r(0,"__errno_location");
#undef LOAD
    id6_ui_init(r);resolve=r;return 1;
}
static int write_file(const char *path,const void *data,size_t size) {
    int fd=p_open(path,O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);
    if(fd<0)return 0;size_t n=0;
    while(n<size){ssize_t x=p_write(fd,(const char *)data+n,size-n);if(x<=0)break;n+=(size_t)x;}
    int ok=n==size;if(p_sync&&p_sync(fd)!=0)ok=0;if(p_close(fd)!=0)ok=0;return ok;
}
/* Cached UI-thread observations only; exporting never calls GUI/phone APIs. */
static int export_home_link_status(const char *dir){
    if(!p_snprintf)return 0;char path[640],text[512];
    if(!append(path,sizeof(path),dir,"/home-link-status.txt"))return 0;
    int n=p_snprintf(text,sizeof(text),
        "ID6-R50-HOME-LINK-SCOPE-1\nlookup=%s\nlast_type=%d\nlast_home_visible=%d\nlast_page=%d\nlast_show_requested=%d\nbutton_picture_api=%d\nnegative_values=not_observed_or_missing; show_is_request_not_panel_proof\n",
        ui_link_lookup==2?"owner_noload":ui_link_lookup==1?"global":"unavailable",
        ui_observed_type,ui_observed_home,ui_observed_page,ui_observed_show,ui_button_pic!=0);
    return n>0&&(size_t)n<sizeof(text)&&write_file(path,text,(size_t)n);
}
static void note(const char *message) {status=message;write_file("/tmp/id6-native.status",message,length(message));}
static unsigned location_session;
static unsigned location_observed_offset;
static void location_stop(void){if(p_unlink)p_unlink("/tmp/id6-link.capture");}
static void location_start(void){
    location_observed_offset=0;
    location_stop();
    uint32_t token=(uint32_t)started_monotonic+(++location_session)*1000003u;
    const char *message="location capture unavailable: unlink or file initialization failed\n";
    if(p_unlink&&write_file("/tmp/id6-location.bin","",0)&&write_file("/tmp/id6-link.capture",&token,4))
        message="location metadata capture enabled;r36 session metadata;r35 corrected stack replay;location1024+route256+session128 records/process/session;22KiB total;no pointers/payload/coordinates/auth bytes;experimental yaw has separate status\n";
    write_file("/tmp/id6-location.status",message,length(message));
}
static void event(const char *kind,const char *text) {
    if(!capturing||!p_snprintf)return;
    if(__sync_lock_test_and_set(&event_busy,1)){__sync_fetch_and_add(&event_dropped,1);return;}
    char line[1400];int n=p_snprintf(line,sizeof(line),"[%lu] %s seq=%u %s\n",(unsigned long)p_time(0),kind,++event_sequence,text);
    if(n>0){if((size_t)n>=sizeof(line)){n=sizeof(line)-1;event_truncated++;}
        FILE *f=f_open("/tmp/id6-events.log","ab");
        if(f){if(f_seek(f,0,SEEK_END)==0){long size=f_tell(f);
            if(size>=0&&(size_t)size+(size_t)n<=4194304){if(f_write(line,1,n,f)!=(size_t)n)event_dropped++;}
            else event_dropped++;}else event_dropped++;f_close(f);}else event_dropped++;}
    __sync_lock_release(&event_busy);
}
static unsigned long monotonic_ms(void){struct timespec t;
    if(!p_clock_gettime||p_clock_gettime(CLOCK_MONOTONIC,&t)!=0)return 0;
    return (unsigned long)t.tv_sec*1000ul+(unsigned long)t.tv_nsec/1000000ul;}
static void tunnel_signal_observe(unsigned kind,const unsigned char *p,unsigned size){
    if(tunnel_mode!=2||!capturing)return;
    if(__sync_lock_test_and_set(&tunnel_signal_busy,1)){tunnel_signal_dropped++;return;}
    unsigned selector=size?p[0]:256,sub=(kind==0xd0&&selector==0x43&&size>1)?p[1]:256;
    unsigned key=(kind<<18)|(selector<<9)|sub,i;
    for(i=0;i<tunnel_signal_count;i++)if(tunnel_signals[i].key==key)break;
    if(i==64){tunnel_signal_overflow++;__sync_lock_release(&tunnel_signal_busy);return;}
    unsigned hash=2166136261u;for(unsigned j=0;j<size;j++)hash=(hash^p[j])*16777619u;
    struct tunnel_signal *s=&tunnel_signals[i];unsigned now=(unsigned)monotonic_ms();
    if(i==tunnel_signal_count){tunnel_signal_count++;s->key=key;s->first_ms=now;for(unsigned j=0;j<size&&j<16;j++)s->first[j]=p[j];}
    else if(s->hash!=hash||s->bytes!=size){s->changes++;s->change_ms=now;}
    s->count++;s->hash=hash;s->bytes=size;s->last_ms=now;
    for(unsigned j=0;j<16;j++)s->last[j]=j<size?p[j]:0;
    __sync_lock_release(&tunnel_signal_busy);
}
static int export_tunnel_signals(const char *dir){
    if(!p_snprintf||__sync_lock_test_and_set(&tunnel_signal_busy,1))return 0;
    char path[640];append(path,sizeof(path),dir,"/tunnel-signals.tsv");
    int fd=p_open(path,O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600),ok=fd>=0;
#define SIGNAL_WRITE(data,count) do{size_t amount=(size_t)(count);if(ok&&p_write(fd,(data),amount)!=(ssize_t)amount)ok=0;}while(0)
    if(fd>=0){char line[700];int n=p_snprintf(line,sizeof(line),
        "# app-visible checksum-valid channel5 frames; NOT raw CAN IDs or decoded meanings\n"
        "# changes compare full-payload FNV32+length (not collision-proof); first/last are 16-byte prefixes\n"
        "# max_keys=64 overflow=%u dropped=%u\nkey_hex\tframes\tchanges\tbytes\tfirst_mono_ms\tlast_mono_ms\tchange_mono_ms\tfirst16\tlast16\n",tunnel_signal_overflow,tunnel_signal_dropped);
        if(n>0)SIGNAL_WRITE(line,n);else ok=0;
        for(unsigned i=0;i<tunnel_signal_count;i++){struct tunnel_signal *s=&tunnel_signals[i];
            n=p_snprintf(line,sizeof(line),"%08x\t%u\t%u\t%u\t%u\t%u\t%u\t",s->key,s->count,s->changes,s->bytes,s->first_ms,s->last_ms,s->change_ms);
            if(n>0)SIGNAL_WRITE(line,n);else ok=0;
            for(unsigned j=0;j<16;j++){n=p_snprintf(line,sizeof(line),"%02x",s->first[j]);SIGNAL_WRITE(line,n);}SIGNAL_WRITE("\t",1);
            for(unsigned j=0;j<16;j++){n=p_snprintf(line,sizeof(line),"%02x",s->last[j]);SIGNAL_WRITE(line,n);}SIGNAL_WRITE("\n",1);
        }if(!p_sync||p_sync(fd)!=0)ok=0;if(p_close(fd)!=0)ok=0;
    }__sync_lock_release(&tunnel_signal_busy);return ok;
#undef SIGNAL_WRITE
}
/* Passive companion to the unchanged IAP tracer. The time below is the GUI
 * worker OBSERVATION time, not iPhone event time or proof of tunnel/GNSS loss.
 * Read only bounded 16-byte metadata; never coordinates or raw phone data. */
static void sample_iap_requests(void){
    if(!capturing||!p_lseek||!p_snprintf||location_observed_offset>=22528)return;
    int fd=p_open("/tmp/id6-location.bin",O_RDONLY|O_NOFOLLOW);if(fd<0)return;
    unsigned char data[2048];ssize_t n=-1;
    if(p_lseek(fd,(off_t)location_observed_offset,SEEK_SET)==(off_t)location_observed_offset)n=p_read(fd,data,sizeof(data));
    p_close(fd);if(n<=0)return;
    unsigned complete=(unsigned)n&~15u;
    for(unsigned at=0;at<complete;at+=16){const unsigned char *p=data+at;
        if(p[0]!='L'||p[1]!='C'||p[2]!='P'||p[3]!='1')continue;
        unsigned tag,a,b;memcpy(&tag,p+4,4);memcpy(&a,p+8,4);memcpy(&b,p+12,4);
        if(tag!=2&&tag!=3)continue;
        char text[200];p_snprintf(text,sizeof(text),"observed_mono_ms=%lu record_offset=%u kind=%s mask=%u rate_raw=%u observation_not_iphone_timestamp=1 tunnel_flag=unknown",
            monotonic_ms(),location_observed_offset+at,tag==2?"start_dispatch":"stop_dispatch",a,b);
        event("IAP_REQUEST_OBSERVED",text);
    }
    location_observed_offset+=complete;
}
/* Passive bounded stream recognizer. Never sends or acknowledges anything.
 * Only channel5 RX is interpreted; WIRE is the pre-write buffer, not a pin trace. */
struct can_stream {unsigned char data[4096];unsigned used,valid,bad;};
static struct can_stream can_rx,can_wire;
static struct can_stream speed_rx;
static struct id6_speed_snapshot speed_value;
static volatile int speed_busy;
static unsigned speed_write_ms;
static int speed_have_write;
static struct id6_yaw_snapshot yaw_value;
static unsigned yaw_write_ms,yaw_have_write;
static void yaw_frame(unsigned kind,const unsigned char *p,unsigned n,unsigned ms) {
    if(!ms||kind!=0xd0||n!=3)return;
    unsigned invalidate=0;
    if(p[0]==0x11){
        yaw_value.word=((unsigned)p[1]<<8)|p[2];yaw_value.angle_ms=ms;
        if(yaw_value.word&&yaw_value.word<1080)yaw_value.flags|=4;
        else {yaw_value.flags&=~4u;invalidate=1;}
    }else if(p[0]==0x43&&p[1]==0x54){
        /* Do not carry steering/speed from the previous direction across a
         * gear change. Repeated same-gear heartbeats must not starve yaw. */
        if(yaw_value.gear!=p[2]){yaw_value.flags=0;yaw_value.speed_ms=yaw_value.angle_ms=0;invalidate=1;}
        yaw_value.gear=p[2];
        if(id6_confirmed_gear(p[2]))yaw_value.flags|=1;
        else {yaw_value.flags&=~1u;invalidate=1;}
    }else if(p[0]==0x43&&p[1]==0x55){
        yaw_value.kmh=p[2];yaw_value.speed_ms=ms;yaw_value.flags|=2;
    }else return;
    if(!invalidate&&yaw_have_write&&ms>=yaw_write_ms&&ms-yaw_write_ms<100)return;
    if(!p_open||!p_write||!p_close||!p_rename)return;
    yaw_value.magic=ID6_YAW_IPC_MAGIC;yaw_value.sequence++;yaw_value.ms=ms;
    if(!yaw_value.producer)yaw_value.producer=ms;
    int fd=p_open(ID6_YAW_IPC_PATH ".new",O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);
    if(fd<0)return;
    int ok=p_write(fd,&yaw_value,sizeof(yaw_value))==(ssize_t)sizeof(yaw_value);
    if(p_close(fd))ok=0;
    if(ok&&p_rename(ID6_YAW_IPC_PATH ".new",ID6_YAW_IPC_PATH)==0){yaw_write_ms=ms;yaw_have_write=1;}
}
static void speed_frame(unsigned kind,const unsigned char *p,unsigned n) {
    unsigned ms=(unsigned)monotonic_ms();
    yaw_frame(kind,p,n,ms);
    if(!ms||kind!=0xd0||n!=3||p[0]!=0x43)return;
    if(p[1]==0x54){speed_value.gear=p[2];speed_value.valid=0;speed_have_write=0;}
    else if(p[1]==0x55){speed_value.kmh=p[2];speed_value.ms=ms;
        speed_value.valid=id6_confirmed_gear(speed_value.gear)!=0;}
    else return;
    if(speed_have_write&&ms>=speed_write_ms&&ms-speed_write_ms<100)return;
    if(!p_open||!p_write||!p_close||!p_rename)return;
    speed_value.magic=ID6_SPEED_IPC_MAGIC;speed_value.sequence++;
    /* Current process boot marker, not a persisted identity. */
    if(!speed_value.producer)speed_value.producer=ms;
    int fd=p_open(ID6_SPEED_IPC_PATH ".new",O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);
    if(fd<0)return;
    int ok=p_write(fd,&speed_value,sizeof(speed_value))==(ssize_t)sizeof(speed_value);
    if(p_close(fd))ok=0;
    if(ok&&p_rename(ID6_SPEED_IPC_PATH ".new",ID6_SPEED_IPC_PATH)==0){speed_write_ms=ms;speed_have_write=1;}
}
static unsigned can_requests,can_wire_starts,can_accepted,can_refused,can_other_de;
static unsigned can_metadata,can_blocks,can_finished,can_summary_dropped,can_last_status;
static volatile int can_summary_busy;
static void can_observe(struct can_stream *stream,const unsigned char *data,size_t count,int rx){
    for(size_t i=0;i<count;i++){
        if(stream->used>=sizeof(stream->data)){stream->used=0;stream->bad++;}
        stream->data[stream->used++]=data[i];
        while(stream->used){
            if(stream->data[0]!=0xaa){for(unsigned j=1;j<stream->used;j++)stream->data[j-1]=stream->data[j];stream->used--;continue;}
            if(stream->used<2)break;
            if(stream->data[1]!=0x55){for(unsigned j=1;j<stream->used;j++)stream->data[j-1]=stream->data[j];stream->used--;continue;}
            if(stream->used<4)break;
            unsigned size=((unsigned)stream->data[2]<<8)|stream->data[3];size+=4;
            if(size<6||size>sizeof(stream->data)){stream->data[0]=0;stream->bad++;continue;}
            if(stream->used<size)break;
            unsigned sum=0;for(unsigned j=2;j<size;j++)sum+=stream->data[j];
            if(sum&255){stream->data[0]=0;stream->bad++;continue;}
            stream->valid++;
            unsigned kind=stream->data[4],payload=size-6;
            if(rx==1)tunnel_signal_observe(kind,stream->data+5,payload);
            if(rx==2)speed_frame(kind,stream->data+5,payload);
            if(!rx&&kind==0x4c&&payload==3&&stream->data[5]==0x10&&stream->data[6]==4&&stream->data[7]==0)can_wire_starts++;
            if(rx==1&&kind==0xde){
                if(payload>=3&&stream->data[6]==4){unsigned sub=stream->data[5],status=stream->data[7];
                    if(sub==0x10){can_last_status=status;if(status==0)can_accepted++;else can_refused++;}
                    else if(sub==0x11)can_metadata++;
                    else if(sub==0x12)can_blocks++;
                    else if(sub==0x13)can_finished++;
                    else can_other_de++;
                }else can_other_de++;
            }
            for(unsigned j=size;j<stream->used;j++)stream->data[j-size]=stream->data[j];stream->used-=size;
        }
    }
}
static int can_reset(void){
    if(__sync_lock_test_and_set(&can_summary_busy,1))return 0;
    can_rx.used=can_rx.valid=can_rx.bad=can_wire.used=can_wire.valid=can_wire.bad=0;
    can_requests=can_wire_starts=can_accepted=can_refused=can_other_de=0;
    can_metadata=can_blocks=can_finished=can_summary_dropped=can_last_status=0;
    __sync_lock_release(&can_summary_busy);return 1;
}
static int trace(unsigned action,const uintptr_t *a) {
    /* Independent of diagnostic gate. Check framing/checksum before publishing
     * fixed speed/gear and experimental steering snapshots; no raw UART or CAN injected. */
    if(action==25&&a&&a[0]==5&&a[1]&&a[2]<=4096){
        if(!__sync_lock_test_and_set(&speed_busy,1)){
            can_observe(&speed_rx,(const unsigned char *)a[1],a[2],2);
            __sync_lock_release(&speed_busy);
        }
    }
    if(!capturing||!a||!p_snprintf)return 0;
    char text[1200];
    if(action==23){if(!p_vsnprintf||!a[2])return 0;
        int n=p_vsnprintf(text,sizeof(text),(const char *)a[2],(void *)a[3]);
        if(n<0)return 0;if((size_t)n>=sizeof(text))event_truncated++;
        event("APP",text);return 1;
    }
    if(action==24||action==25||action==29){
        /* Context channel is not a protocol channel. Mark it 0 instead of
         * guessing the object's ABI; preserve the exact framed byte buffer. */
        unsigned channel=action==29?0:(unsigned)a[0],type=action==24?(unsigned)a[1]:0;
        const unsigned char *data=(void *)a[action==24?2:1];size_t size=a[action==24?3:2];
        if(data&&size<=4096){
            if(__sync_lock_test_and_set(&can_summary_busy,1))__sync_fetch_and_add(&can_summary_dropped,1);
            else{
                if(action==24&&channel==5&&type==0x4c&&size==3&&data[0]==0x10&&data[1]==4&&data[2]==0)can_requests++;
                if(action==25&&channel==5)can_observe(&can_rx,data,size,1);
                if(action==29)can_observe(&can_wire,data,size,0);
                __sync_lock_release(&can_summary_busy);
            }
        }
        unsigned id=__sync_add_and_fetch(&packet_sequence,1);
        int n=p_snprintf(text,sizeof(text),"channel=%u type=%u bytes=%lu packet=%u mono_ms=%lu",channel,type,(unsigned long)size,id,monotonic_ms());
        event(action==29?"WIRE_BEGIN":action==24?"TX_BEGIN":"RX_BEGIN",text);
        if(!data||size>4096){event("FRAME_SKIP","null buffer or bytes > 4096");return 0;}
        /* Full packet in indexed chunks, not a silently truncated hex string. */
        for(size_t pos=0;pos<size;){size_t end=pos+128;if(end>size)end=size;
            n=p_snprintf(text,sizeof(text),"channel=%u packet=%u offset=%lu ",channel,id,(unsigned long)pos);
            for(;pos<end;pos++){const char hex[]="0123456789ABCDEF";text[n++]=hex[data[pos]>>4];text[n++]=hex[data[pos]&15];text[n++]=' ';}
            text[n]=0;event(action==29?"WIRE_DATA":action==24?"TX_DATA":"RX_DATA",text);}
        return 1;
    }
    if(action==26){unsigned code=a[0];const uintptr_t *args=a+2;
        if(code==11){const char *key=(const char *)args[1];if(!key)return 0;
            if(!prefix(key,"mcu_")&&!prefix(key,"can_")&&!prefix(key,"update"))return 0;
            p_snprintf(text,sizeof(text),"translation_key=%.900s",key);event("UPDATE_UI_STATE",text);return 1;}
        if(code==8||code==9){const char *path=(const char *)args[0];if(!path)return 0;
            size_t size=length(path);if(size<4)return 0;
            if(!equal(path+size-4,".mce")&&!equal(path+size-4,".bin"))return 0;
            p_snprintf(text,sizeof(text),"operation=%s path=%.900s",code==8?"fopen":"access",path);
            event("FIRMWARE_FILE_REQUEST",text);
            if(equal(path+size-4,".mce")&&size<sizeof(firmware_pending)&&!__sync_lock_test_and_set(&firmware_busy,1)){
                if(!equal(path,firmware_last))append(firmware_pending,sizeof(firmware_pending),path,"");
                __sync_lock_release(&firmware_busy);}
            return 1;}
        p_snprintf(text,sizeof(text),"operation=%u arg0=%lu arg1=%lu",code,(unsigned long)args[0],(unsigned long)args[1]);
        event(code==10||code==12?"TIMER_REQUEST":"DISPLAY_REQUEST",text);return 1;
    }
    if(action==27){int error=p_errno?*p_errno():0;p_snprintf(text,sizeof(text),"site=%08lx flags=%08lx r0=%08lx r1=%08lx r2=%08lx r3=%08lx r4=%08lx r5=%08lx r6=%08lx r7=%08lx r8=%08lx r9=%08lx r10=%08lx r11=%08lx r12=%08lx errno=%d",
        (unsigned long)a[0],(unsigned long)a[1],(unsigned long)a[4],(unsigned long)a[5],(unsigned long)a[6],(unsigned long)a[7],(unsigned long)a[8],(unsigned long)a[9],(unsigned long)a[10],(unsigned long)a[11],(unsigned long)a[12],(unsigned long)a[13],(unsigned long)a[14],(unsigned long)a[15],(unsigned long)a[16],error);event(a[0]<0x120000?"UART_BRANCH":"UPDATE_BRANCH",text);return 1;}
    if(action==28){if(a[1]>13)return 0;p_snprintf(text,sizeof(text),"settings timer_id=%lu",(unsigned long)a[1]);event("TIMER_FIRE",text);return 1;}
    return 0;
}
static uint32_t little32(const unsigned char *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void inspect_firmware(const char *path){
    if(!capturing||!p_snprintf)return;
    FILE *f=f_open(path,"rb");char text[1200];
    if(!f){p_snprintf(text,sizeof(text),"path=%.900s readable=0",path);event("FIRMWARE_SNAPSHOT",text);return;}
    unsigned char header[128]={0},buf[4096];size_t count=f_read(header,1,128,f),payload=0;uint32_t sum=0;
    if(count==128){size_t n;while(payload<8388608&&(n=f_read(buf,1,sizeof(buf),f))){for(size_t i=0;i<n;i++)sum+=buf[i];payload+=n;}
        int complete=f_read(buf,1,1,f)==0;
        p_snprintf(text,sizeof(text),"path=%.750s header_bytes=%lu payload_bytes=%lu complete=%d declared=%u expected_sum=%08x actual_sum=%08x size_match=%d sum_match=%d",
            path,(unsigned long)count,(unsigned long)payload,complete,little32(header+8),little32(header+0x74),sum,complete&&little32(header+8)==payload,complete&&little32(header+0x74)==sum);
        event("FIRMWARE_SNAPSHOT",text);
    }else{p_snprintf(text,sizeof(text),"path=%.900s short_header_bytes=%lu",path,(unsigned long)count);event("FIRMWARE_SNAPSHOT",text);}
    f_close(f);
    int n=p_snprintf(text,sizeof(text),"128-byte header: ");const char hex[]="0123456789ABCDEF";
    for(size_t i=0;i<count;i++){text[n++]=hex[header[i]>>4];text[n++]=hex[header[i]&15];text[n++]=' ';}text[n]=0;event("FIRMWARE_HEADER",text);
}
static int copy_file(const char *src,const char *dst,size_t maximum) {
    /* Only fixed /tmp/proc sources. Destinations reject symlinks. */
    FILE *in=f_open(src,"rb");if(!in)return 0;
    int out=p_open(dst,O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);
    if(out<0){f_close(in);return 0;}
    unsigned char buf[4096];size_t total=0;int ok=1;
    while(total<maximum){size_t n=f_read(buf,1,maximum-total>sizeof(buf)?sizeof(buf):maximum-total,in);
        if(!n)break;size_t pos=0;
        while(pos<n){ssize_t x=p_write(out,buf+pos,n-pos);if(x<=0){ok=0;break;}pos+=(size_t)x;}
        if(!ok)break;total+=n;
    }
    if(f_close(in)!=0)ok=0;if(p_sync&&p_sync(out)!=0)ok=0;if(p_close(out)!=0)ok=0;return ok;
}
static int allowed(const char *p) {
    return equal(p,"/mnt/usbotg")||equal(p,"/mnt/extsd")||equal(p,"/mnt/usb")||
        equal(p,"/mnt/udisk")||equal(p,"/mnt/usb1")||equal(p,"/mnt/usb2")||
        equal(p,"/mnt/usb3")||prefix(p,"/mnt/usbotg/")||prefix(p,"/mnt/usb/")||
        prefix(p,"/mnt/usb1/")||prefix(p,"/mnt/usb2/")||prefix(p,"/mnt/usb3/")||
        prefix(p,"/mnt/udisk/")||prefix(p,"/media/")||prefix(p,"/run/media/");
}
static int owned_directory(const char *dir) {
    const char marker[]="ID6-NATIVE-v1\n";char path[640];
    int fresh=p_mkdir(dir,0700)==0;
    int fd=p_open(dir,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);if(fd<0)return 0;p_close(fd);
    if(!append(path,sizeof(path),dir,"/.id6-native-owned"))return 0;
    if(fresh){fd=p_open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);if(fd<0)return 0;
        int ok=p_write(fd,marker,sizeof(marker)-1)==sizeof(marker)-1;p_close(fd);return ok;}
    fd=p_open(path,O_RDONLY|O_NOFOLLOW);if(fd<0)return 0;
    char data[32]={0};ssize_t n=p_read(fd,data,sizeof(data)-1);p_close(fd);
    return n==(ssize_t)(sizeof(marker)-1)&&equal(data,marker);
}
static void export_location_inventory(const char *dir) {
    char path[640],inventory[4096];
    const char notice[]="Read-only device-name inventory; does not prove GNSS hardware or a usable source. No UART opened, no coordinates read.\n";
    memcpy(inventory,notice,sizeof(notice));size_t used=sizeof(notice)-1;
    if(p_opendir&&p_readdir&&p_closedir){DIR *d=p_opendir("/dev");
        if(d){struct dirent *entry;unsigned count=0;
            while(count<64&&(entry=p_readdir(d))){const char *name=entry->d_name;
                if(!prefix(name,"tty")&&!prefix(name,"gps")&&!prefix(name,"gnss"))continue;
                size_t n=length(name);if(used+n+6>=sizeof(inventory))break;
                memcpy(inventory+used,"/dev/",5);used+=5;memcpy(inventory+used,name,n);used+=n;inventory[used++]='\n';count++;}
            p_closedir(d);
        }else{const char missing[]="Device directory unavailable; absence cannot be inferred.\n";
            memcpy(inventory+used,missing,sizeof(missing)-1);used+=sizeof(missing)-1;}}
    else{const char missing[]="Directory APIs unavailable; absence cannot be inferred.\n";
        memcpy(inventory+used,missing,sizeof(missing)-1);used+=sizeof(missing)-1;}
    append(path,sizeof(path),dir,"/location-source-inventory.txt");write_file(path,inventory,used);
    append(path,sizeof(path),dir,"/tty-drivers.txt");
    if(!copy_file("/proc/tty/drivers",path,8192)){
        const char missing[]="TTY driver inventory unavailable; not proof that GNSS is absent.\n";
        write_file(path,missing,sizeof(missing)-1);}
}
static int safe_entry(const char *name){
    if(!*name||name[0]=='.')return 0;
    for(unsigned i=0;name[i];i++){char c=name[i];if(i>120||!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-'||c==':'))return 0;}
    return 1;
}
static void snapshot_value(char *out,size_t cap,size_t *used,const char *path){
    char value[160];int fd=p_open(path,O_RDONLY|O_NOFOLLOW);ssize_t n=-1;
    if(fd>=0){n=p_read(fd,value,sizeof(value)-1);p_close(fd);}
    if(n<0){const char missing[]="UNAVAILABLE";memcpy(value,missing,sizeof(missing));n=sizeof(missing)-1;}
    value[n]=0;for(ssize_t i=0;i<n;i++)if((unsigned char)value[i]<32)value[i]=' ';
    int size=p_snprintf(out+*used,cap-*used,"%s=%s\n",path,value);
    if(size>0&&(size_t)size<cap-*used)*used+=(size_t)size;
}
static void sensor_inventory(const char *dest){
    if(!p_snprintf){const char missing[]="UNAVAILABLE: formatter not resolved; not proof of absent hardware\n";write_file(dest,missing,sizeof(missing)-1);return;}
    char out[16384],path[640];size_t used=0;
    const char *roots[]={"/sys/bus/iio/devices","/sys/class/thermal","/sys/class/power_supply"};
    const char *attrs[]={"name","type","temp","in_illuminance_input","in_illuminance_raw","in_illuminance_scale",
        "in_anglvel_z_raw","in_anglvel_scale","in_magn_x_raw","in_magn_y_raw","in_magn_z_raw","in_magn_scale",
        "status","voltage_now","current_now","capacity"};
    const char notice[]="Read-only exposed attributes; missing is not proof of absent hardware. Temperatures/power describe monitor, not iPhone. No device node opened.\n";
    memcpy(out,notice,sizeof(notice)-1);used=sizeof(notice)-1;
    for(unsigned r=0;r<3;r++){
        if(!p_opendir||!p_readdir||!p_closedir){snapshot_value(out,sizeof(out),&used,roots[r]);continue;}
        DIR *d=p_opendir(roots[r]);if(!d){snapshot_value(out,sizeof(out),&used,roots[r]);continue;}
        unsigned count=0;struct dirent *e;
        while(count<16&&(e=p_readdir(d))){if(!safe_entry(e->d_name))continue;count++;
            for(unsigned a=0;a<sizeof(attrs)/sizeof(attrs[0]);a++){
                if(r==0&&a>=12)continue;
                if(r==1&&a!=1&&a!=2)continue;
                if(r==2&&a!=0&&a!=2&&a<12)continue;
                if(sizeof(out)-used<850)break;
                int n=p_snprintf(path,sizeof(path),"%s/%s/%s",roots[r],e->d_name,attrs[a]);
                if(n>0&&(size_t)n<sizeof(path))snapshot_value(out,sizeof(out),&used,path);}}
        p_closedir(d);
    }
    write_file(dest,out,used);
}
static void platform_sample(void){
    if(!p_snprintf)return;char data[512],text[700];
    const char *files[]={"/proc/loadavg","/proc/net/wireless"};
    for(unsigned i=0;i<2;i++){int fd=p_open(files[i],O_RDONLY|O_NOFOLLOW);ssize_t n=-1;
        if(fd>=0){n=p_read(fd,data,sizeof(data)-1);p_close(fd);}
        if(n<0){data[0]=0;}else{data[n]=0;for(ssize_t j=0;j<n;j++)if((unsigned char)data[j]<32)data[j]='|';}
        p_snprintf(text,sizeof(text),"mono_ms=%lu file=%s readable=%d data=%s",monotonic_ms(),files[i],n>=0,data);event("PLATFORM_SAMPLE",text);
    }
}
#include "bluetooth_power_diagnostics.h"
static int export_contents(const char *dir,int archive) {
    char path[640];
    {const char abi[]="ID6-R51-MUSL-FILE-ABI-1\noff_t_bytes=8\ndirent_inode_bytes=8\ndirent_offset_bytes=8\ndirent_name_offset=19\nseek_api=lseek with 64-bit offset; ARM32 r2:r3 offset, stack whence\nCompile-time contract, not a physical USB acceptance proof.\n";
     append(path,sizeof(path),dir,"/runtime-file-abi.txt");write_file(path,abi,sizeof(abi)-1);}
    append(path,sizeof(path),dir,"/STATUS.txt");int ok=write_file(path,status,length(status));
    append(path,sizeof(path),dir,"/mounts.txt");ok=copy_file("/proc/mounts",path,32768)&&ok;
    append(path,sizeof(path),dir,"/uptime.txt");copy_file("/proc/uptime",path,4096);
    append(path,sizeof(path),dir,"/version.txt");copy_file("/proc/version",path,4096);
    append(path,sizeof(path),dir,"/helper-load.txt");copy_file("/tmp/id6-native-load.status",path,4096);
    append(path,sizeof(path),dir,"/native-status.txt");copy_file("/tmp/id6-native.status",path,4096);
    append(path,sizeof(path),dir,"/export-status.txt");copy_file("/tmp/id6-native-export.status",path,4096);
    if(p_opendir&&p_readdir&&p_closedir){DIR *d=p_opendir("/sys/class/backlight");if(d){struct dirent *entry;
        while((entry=p_readdir(d))){if(entry->d_name[0]=='.')continue;
            const char *attrs[]={"brightness","actual_brightness","max_brightness","bl_power"};
            for(unsigned i=0;i<4;i++){char src[640],name[640];
                if(!append(src,sizeof(src),"/sys/class/backlight/",entry->d_name)||!append(src,sizeof(src),src,"/")||!append(src,sizeof(src),src,attrs[i]))continue;
                if(!append(name,sizeof(name),"/backlight-",entry->d_name)||!append(name,sizeof(name),name,"-")||!append(name,sizeof(name),name,attrs[i])||!append(name,sizeof(name),name,".txt"))continue;
                append(path,sizeof(path),dir,name);copy_file(src,path,4096);}}
        p_closedir(d);}}
    append(path,sizeof(path),dir,"/id6-events.log");copy_file("/tmp/id6-events.log",path,4194304);
    export_bt_diagnostic(dir);
    append(path,sizeof(path),dir,"/iap2-location.bin");copy_file("/tmp/id6-location.bin",path,65536);
    append(path,sizeof(path),dir,"/iap2-location-status.txt");copy_file("/tmp/id6-location.status",path,4096);
    append(path,sizeof(path),dir,"/tunnel-session.txt");copy_file("/tmp/id6-tunnel.txt",path,4096);
    append(path,sizeof(path),dir,"/tunnel-iap-before.bin");copy_file("/tmp/id6-tunnel-iap-before.bin",path,22528);
    append(path,sizeof(path),dir,"/tunnel-before-status.txt");copy_file("/tmp/id6-tunnel-before.status",path,4096);
    {int signal_ok=export_tunnel_signals(dir);if(archive)ok=signal_ok&&ok;}
    export_home_link_status(dir);
    export_location_inventory(dir);
    append(path,sizeof(path),dir,"/sensors-start.txt");copy_file("/tmp/id6-sensors-start.txt",path,16384);
    append(path,sizeof(path),dir,"/sensors-end.txt");sensor_inventory(path);
    const char *sources[]={"/proc/meminfo","/proc/stat","/proc/bus/input/devices","/proc/net/wireless"};
    const char *names[]={"/memory.txt","/cpu-stat.txt","/input-devices.txt","/wireless.txt"};
    for(unsigned i=0;i<4;i++){append(path,sizeof(path),dir,names[i]);
        if(!copy_file(sources[i],path,16384)){const char missing[]="UNAVAILABLE: not evidence of absence\n";write_file(path,missing,sizeof(missing)-1);}}
    if(!archive){append(path,sizeof(path),dir,"/id6-events.previous.log");copy_file("/tmp/id6-events.previous.log",path,4194304);}
    if(p_snprintf&&!__sync_lock_test_and_set(&can_summary_busy,1)){
        char summary[1800];int n=p_snprintf(summary,sizeof(summary),
          "CAN passive summary v1\nsession_start_epoch=%lu\nstart_requests=%u\nstart_wire_buffers=%u\nrx_channel5_valid=%u\nrx_bad_checksum_or_length=%u\nrx_partial_bytes=%u\nstart_accepted=%u\nstart_refused=%u\nlast_start_status=%u\nother_DE=%u\nmetadata_replies=%u\nblock_replies=%u\nversion_subtype13_messages=%u\nsummary_dropped=%u\nevent_dropped=%u\nevent_truncated=%u\n"
          "WIRE is pre-write, not physical delivery. No direct MCU-CAN UART capture.\n"
          "No ACK does not distinguish MCU relay failure from CAN bootloader failure.\n"
          "DE00/00 is not a start ACK. Subtype13 is not proof of completed flash.\n"
          "Checksum assumes observed twos-complement protocol. Raw events remain authoritative.\n",
          (unsigned long)started,can_requests,can_wire_starts,can_rx.valid,can_rx.bad,can_rx.used,
          can_accepted,can_refused,can_last_status,can_other_de,can_metadata,can_blocks,can_finished,
          can_summary_dropped,event_dropped,event_truncated);
        __sync_lock_release(&can_summary_busy);
        append(path,sizeof(path),dir,"/can-update-summary.txt");if(n>0&&(size_t)n<sizeof(summary))ok=write_file(path,summary,n)&&ok;
    }
    if(p_snprintf){char counters[700];int n=p_snprintf(counters,sizeof(counters),"session_start_epoch=%lu\ncapturing=%d\nauto_capture_claimed=%d\nmanual_capture_decided=%d\nevent_dropped=%u\nevent_truncated=%u\nlimits=600 seconds; RX 4MiB; events 4MiB; one previous session\nRX entry before channel filter; TX protocol requests; APP messages; display requests and SDK readback\nNot raw vehicle CAN; not photometric measurement.\nIf session_start_epoch=0, maneuvers were NOT captured. Start diagnostics before retrying.\n",(unsigned long)started,capturing,auto_capture_done,manual_capture_decided,event_dropped,event_truncated);
        append(path,sizeof(path),dir,"/coverage.txt");if(n>0&&(size_t)n<sizeof(counters))write_file(path,counters,n);}
    append(path,sizeof(path),dir,"/id6-rx.log");
    if(!copy_file("/tmp/id6-rx.log",path,4194304)){
        /* A stop/export without a start still leaves a useful snapshot. */
        const char missing[]="RX unavailable: start recording before collecting CAN/app traffic.\n";
        ok=write_file(path,missing,sizeof(missing)-1)&&ok;
    }
    if(!archive){append(path,sizeof(path),dir,"/id6-rx.previous.log");copy_file("/tmp/id6-rx.previous.log",path,4194304);}
    append(path,sizeof(path),dir,"/carplay-speed.status");copy_file("/tmp/id6-carplay-speed.status",path,32);
    append(path,sizeof(path),dir,"/carplay-yaw.status");copy_file(ID6_YAW_STATUS_PATH,path,80);
    append(path,sizeof(path),dir,"/vehicle-yaw.bin");copy_file(ID6_YAW_IPC_PATH,path,sizeof(struct id6_yaw_snapshot));
    /* No COMPLETE file: this fixed latest snapshot is never a rotating export.
     * STATUS says whether recording/timeout/manual stop; RX may be empty.
     */
    return ok;
}
static int export_volume(const char *mount){
    char dir[600];if(!append(dir,sizeof(dir),mount,"/ID6-DIAG-NATIVE")||!owned_directory(dir))return 0;
    return export_contents(dir,0);
}
#include "id6_tunnel_archive.h"
static void export_logs(void) {
    FILE *mounts=f_open("/proc/mounts","r");if(!mounts){note("ERROR: native /proc/mounts unavailable");return;}
    char line[2048],path[512];int successes=0,archives=0;
    int needs_archive=tunnel_mode==3&&tunnel_begin_ms!=0;
    while(f_gets(line,sizeof(line),mounts)){
        char *p=line;while(*p&&*p!=' ')p++;while(*p==' ')p++;
        size_t n=0;
        while(*p&&*p!=' '&&n+1<sizeof(path)){
            if(p[0]=='\\'&&p[1]&&p[2]&&p[3]&&p[1]>='0'&&p[1]<='7'&&p[2]>='0'&&p[2]<='7'&&p[3]>='0'&&p[3]<='7'){
                path[n++]=(char)((p[1]-'0')*64+(p[2]-'0')*8+p[3]-'0');p+=4;
            }else path[n++]=*p++;
        }
        path[n]=0;if(*p==' '&&allowed(path)){
            successes+=export_volume(path);
            if(needs_archive)archives+=export_tunnel_archive(path);
        }
    }
    f_close(mounts);
    if(needs_archive&&!archives){const char msg[]="ERROR: tunnel session not archived; retained in RAM; retry USB / check 64-session limit\n";write_file("/tmp/id6-native-export.status",msg,sizeof(msg)-1);}
    else if(!successes&&!archives)write_file("/tmp/id6-native-export.status","ERROR: no native writable USB export",36);
    else write_file("/tmp/id6-native-export.status","native export finished",22);
    if(tunnel_mode==3&&((needs_archive&&archives)||(!needs_archive&&successes)))tunnel_exported=1;
}
static void schedule(void);
static int diagnostics(int action);
static void process_tunnel_request(void);
static void tunnel_finished(const char *reason);
static void start_automatic_capture(void){
    if(__sync_lock_test_and_set(&diagnostic_transition,1))return;
    if(!manual_capture_decided&&!capturing&&diagnostics(1)){
        /* A UI stop may arrive while the worker initializes snapshots. Do not
         * allow the later capturing=1 assignment to undo that explicit stop. */
        if(manual_capture_decided){capturing=0;location_stop();requested=1;
            note("native automatic start cancelled by concurrent manual diagnostic action");}
        else event("AUTO_START","r46 first real BT IS response; bounded once per process; stop/export disables automatic restart");
    }
    __sync_lock_release(&diagnostic_transition);
}
/* Wall time can jump when the car/phone supplies a date. Never use it for
 * capture duration. Failure is fail-closed, not unlimited recording. */
static int capture_time_remaining(void) {
    struct timespec now;
    if(!p_clock_gettime||p_clock_gettime(CLOCK_MONOTONIC,&now))return 0;
    return now.tv_sec>=started_monotonic&&now.tv_sec-started_monotonic<600;
}
static void *worker(void *unused) {
    (void)unused;
    int previous_brightness=-1;unsigned sample_ticks=0;
    for(;;){
        if(__sync_lock_test_and_set(&auto_capture_pending,0))start_automatic_capture();
        if(tunnel_pending)process_tunnel_request();
        if(capturing)sample_iap_requests();
        /* Start snapshots already cover startup; defer periodic sampling to
         * avoid competing with the initial handshake packet burst. */
        if(capturing&&++sample_ticks%5==0)platform_sample();
        if(capturing&&!__sync_lock_test_and_set(&firmware_busy,1)){char path[512];append(path,sizeof(path),firmware_pending,"");firmware_pending[0]=0;
            if(path[0])append(firmware_last,sizeof(firmware_last),path,"");__sync_lock_release(&firmware_busy);if(path[0])inspect_firmware(path);}
        if(capturing&&brightness_instance&&get_brightness&&p_snprintf){void *b=brightness_instance();
            if(b){int value=get_brightness(b);if(value!=previous_brightness){char text[100];p_snprintf(text,sizeof(text),"SDK brightness=%d blank_overlay=%d",value,blank);event("DISPLAY_READBACK",text);previous_brightness=value;}}}
        if(capturing&&!capture_time_remaining()){event("STOP","600 second monotonic timeout or clock failure");capturing=0;location_stop();note("native stopped: monotonic time limit/clock failure");requested=1;}
        if(capturing){FILE *f=f_open("/tmp/id6-rx.log","rb");if(f){
            if(f_seek(f,0,SEEK_END)==0&&f_tell(f)>=4181984){event("STOP","RX size limit");capturing=0;note("native stopped: size limit");requested=1;}
            f_close(f);}}
        if(capturing){FILE *f=f_open("/tmp/id6-events.log","rb");if(f){
            if(f_seek(f,0,SEEK_END)==0&&f_tell(f)>=4181984){event("STOP","event size limit");capturing=0;note("native stopped: event size limit");requested=1;}f_close(f);}}
        if(!capturing){if(tunnel_mode==2)tunnel_finished("recorder_time_size_or_clock_limit");location_stop();}
        if(__sync_lock_test_and_set(&requested,0))export_logs();
        if(!capturing&&!requested&&!auto_capture_pending&&!tunnel_pending)break;
        p_sleep(1000000);
    }
    __sync_lock_release(&worker_busy);
    if(requested||capturing||auto_capture_pending||tunnel_pending)schedule();
    return 0;
}
static void schedule(void) {
    if(!__sync_lock_test_and_set(&worker_busy,1)){
        pthread_t tid;
        if(p_create(&tid,0,worker,0)){worker_busy=0;note("ERROR: native worker creation failed");return;}
        p_detach(tid);
    }
}
static int diagnostics(int action) {
    if(action==1&&(!p_snprintf||!p_vsnprintf)){note("ERROR: diagnostic formatting functions unavailable");return 0;}
    struct timespec clock_start;
    if(action==1&&(!p_clock_gettime||p_clock_gettime(CLOCK_MONOTONIC,&clock_start))){note("ERROR: monotonic clock unavailable; recording not started");return 0;}
    if(action==1){capturing=0;if(!can_reset()){note("ERROR: diagnostic summary busy; retry start");return 0;}p_rename("/tmp/id6-rx.log","/tmp/id6-rx.previous.log");
        p_rename("/tmp/id6-events.log","/tmp/id6-events.previous.log");event_dropped=0;event_truncated=0;packet_sequence=0;event_sequence=0;firmware_last[0]=0;firmware_pending[0]=0;
        if(!write_file("/tmp/id6-events.log","",0)){note("ERROR: native event file not writable");return 0;}
        if(!write_file("/tmp/id6-rx.log","",0)){note("ERROR: native RX file not writable");return 0;}
        started=p_time(0);started_monotonic=clock_start.tv_sec;location_start();sensor_inventory("/tmp/id6-sensors-start.txt");capturing=1;event("START","diagnostic action 1; button/factory route not distinguishable; monotonic 600 second limit");note("native recording; 600 monotonic seconds; RX/events each 4 MiB; stop/export button ends recording");
    }else{event("STOP","diagnostic stop/export requested");capturing=0;location_stop();note("native stopped by diagnostic action 2; latest bounded snapshot");}
    requested=1;
    schedule();
    return 1;
}
static void tunnel_metadata(void){
    if(!p_snprintf)return;
    char text[1000];int n=p_snprintf(text,sizeof(text),
        "tunnel_measurement_v1\nmode=%d\nbegin_mono_ms=%lu\nend_mono_ms=%lu\nend_reason=%s\n"
        "event_dropped=%u\nevent_truncated=%u\nlimits=600 seconds; RX/events each 4MiB; USB 64 separate archives, 10MiB each; never auto-delete\n"
        "Sources: app-visible MCU/CAN serial RX, light/display events, existing iAP request/session metadata.\n"
        "Not raw vehicle CAN, iPhone GNSS fix/lost, photometric measurement, or automatic tunnel detection.\n"
        "IAP observed_mono_ms is GUI polling time, not the iPhone event time.\n",
        tunnel_mode,tunnel_begin_ms,tunnel_end_ms,tunnel_end_reason,event_dropped,event_truncated);
    if(n>0&&(size_t)n<sizeof(text))write_file("/tmp/id6-tunnel.txt",text,n);
}
static void tunnel_finished(const char *reason){
    tunnel_pending=0;tunnel_mode=3;tunnel_exported=0;tunnel_end_ms=monotonic_ms();tunnel_end_reason=reason;tunnel_metadata();
}
static void tunnel_button(void *activity){
    if(!activity||!find_control||!set_text)return;
    void *button=find_control(activity,800023);if(!button)return;
    const char *text=tunnel_mode==1?"터널 측정 준비 중":tunnel_mode==2?"터널 종료 / 저장":
        tunnel_mode==3&&!tunnel_exported?"터널 로그 USB 재저장":tunnel_mode==4?"터널 측정 재시도":"터널 진입 시작";
    set_text(button,text);
}
/* Worker only: export the previous recorder BEFORE making a fresh tunnel
 * session. Keep its normal previous-file rotation and USB error reporting.
 * A manual stop clears pending even while old USB export is in progress. */
static void process_tunnel_request(void){
    if(__sync_lock_test_and_set(&diagnostic_transition,1))return;
    if(tunnel_pending){
        if(capturing){event("TUNNEL_PREVIOUS_STOP","export existing recorder before fresh tunnel capture");capturing=0;location_stop();}
        /* A phone may request location only once at connection. Preserve the
         * available pre-button metadata before the fresh recorder truncates
         * it; an empty/new capture is NOT evidence that it requested nothing. */
        write_file("/tmp/id6-tunnel-iap-before.bin","",0);
        int before_ok=copy_file("/tmp/id6-location.bin","/tmp/id6-tunnel-iap-before.bin",22528);
        const char *before_status=before_ok?"Available prior gated IAP metadata copied; may predate the button. Not current GNSS fix/lost.\n":
            "UNAVAILABLE: no prior gated IAP metadata; absence is not no request.\n";
        write_file("/tmp/id6-tunnel-before.status",before_status,length(before_status));
        if(started)export_logs();
        requested=0;
        if(tunnel_pending&&tunnel_mode==1){
            if(diagnostics(1)){
                if(!tunnel_pending||tunnel_mode!=1){capturing=0;location_stop();requested=1;}
                else{
                    while(__sync_lock_test_and_set(&tunnel_signal_busy,1))p_sleep(1000);
                    memset(tunnel_signals,0,sizeof(tunnel_signals));tunnel_signal_count=tunnel_signal_overflow=tunnel_signal_dropped=0;
                    __sync_lock_release(&tunnel_signal_busy);
                    tunnel_generation++;tunnel_begin_ms=monotonic_ms();tunnel_end_ms=0;tunnel_end_reason="running";tunnel_mode=2;
                    tunnel_metadata();event("TUNNEL_BEGIN","fresh bounded capture; press tunnel button again after exit and parking");}
            }else{tunnel_mode=4;tunnel_end_reason="recorder_start_failed";tunnel_metadata();}
        }
        tunnel_pending=0;
    }
    __sync_lock_release(&diagnostic_transition);
}
static int tunnel_toggle(void *activity){
    manual_capture_decided=1;auto_capture_pending=0;
    if(tunnel_mode==1){tunnel_finished("cancelled_while_pending");capturing=0;requested=1;schedule();tunnel_button(activity);return 1;}
    if(__sync_lock_test_and_set(&diagnostic_transition,1))return 0;
    if(tunnel_mode==2){event("TUNNEL_END","user pressed tunnel stop/export");tunnel_finished("user_stop");diagnostics(2);}
    else if(tunnel_mode==3&&!tunnel_exported){requested=1;schedule();} /* retain completed capture until USB succeeds */
    else{tunnel_exported=0;tunnel_begin_ms=tunnel_end_ms=0;tunnel_end_reason="pending";tunnel_mode=1;tunnel_pending=1;schedule();}
    __sync_lock_release(&diagnostic_transition);tunnel_button(activity);return 1;
}
static void load_vehicle(void) {
    if(vehicle>=0)return;vehicle=0;
    int fd=p_open("/data/id6-vehicle.txt",O_RDONLY|O_NOFOLLOW);
    if(fd>=0){char value[4]={0};ssize_t n=p_read(fd,value,3);p_close(fd);
        for(unsigned i=0;i<MODEL_COUNT;i++)if(n==3&&equal(value,models[i]))vehicle=(int)i;}
}
static int select_vehicle(unsigned index,void *activity) {
    if(index>=MODEL_COUNT)return 0;
    /* Stock activity initialization checks the former wallpaper preference.
     * Do not turn that programmatic check into a saved vehicle choice. */
    if(!chooser_ready)return 1;
    if(!write_file("/data/id6-vehicle.new",models[index],3)||
       p_rename("/data/id6-vehicle.new","/data/id6-vehicle.txt")){
        if(find_control&&set_text){void *label=find_control(activity,800030);
            if(label)set_text(label,"저장 실패 — 차량 그림은 변경되지 않았습니다.");}
        return 0;
    }
    vehicle=(int)index;background_key=-1;
    /* Flush rename metadata as well as file contents before reporting success. */
    if(p_sync){int directory=p_open("/data",O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
        int durable=directory>=0&&p_sync(directory)==0;
        if(directory>=0)p_close(directory);
        if(!durable){
            if(find_control&&set_text){void *label=find_control(activity,800030);
                if(label)set_text(label,"저장 동기화 실패 — 재부팅 후 선택 유지 여부를 확인하세요.");}
            return 0;
        }
    }
    if(find_control&&set_text){void *label=find_control(activity,800030);
        if(label)set_text(label,"저장 완료 — 다음 앱 시작 시 차량 아이콘이 적용됩니다.");}
    return 1;
}
static int refresh_vehicle(void *activity) {
    if(!activity||!find_control||!is_visible||!current_page)return 0;
    void *slide=find_control(activity,30001);
    if(!slide)return 0;
    int home=is_visible(slide),page=current_page(slide);
    if(visible){void *left=find_control(activity,800050),*right=find_control(activity,800051);
        if(left)visible(left,home&&page==1);if(right)visible(right,home&&page==0);}
    id6_ui_refresh(activity);return 1;
}
static const char *vehicle_layout(const char *original) {
    static char layout[128];
    if(!original||!prefix(original,"main"))return original;
    size_t n=length(original);if(n<4||n>110)return original;
    load_vehicle();
    int extension=n>4&&equal(original+n-4,".ftu");
    size_t stem=extension?n-4:n;
    for(size_t i=0;i<stem;i++)layout[i]=original[i];layout[stem]=0;
    append(layout,sizeof(layout),layout,"-");append(layout,sizeof(layout),layout,models[vehicle]);
    if(extension)append(layout,sizeof(layout),layout,".ftu");
    return layout;
}
/* Called only by original UI-thread protocol callbacks AFTER their existing
 * activity/transition checks. Do not handle rotation, press, other directions,
 * phone display, hidden home slide, screen blank, or unknown phases. */
static int jog_tilt(const uintptr_t *args){
    if(!args||!args[0]||!args[1]||args[2]>1||blank)return 0;
    const unsigned char *p=(const unsigned char *)args[1];unsigned context=(unsigned)args[2];
    if(p[4]!=0xd0||p[10]!=0x4b||p[11]!=0x81||p[12]!=0||
       (p[13]!=0x43&&p[13]!=0x44)||(p[14]!=0x30&&p[14]!=0x31))return 0;
    if(!context){void *home=find_control?find_control((void *)args[0],30001):0;
        if(!home||!is_visible||!is_visible(home))return 0;}
    unsigned key=p[13];
    if(p[14]==0x30){tilt_held[context]=0;return 2;}
    if(tilt_held[context]==key)return 2;
    tilt_held[context]=key;
    if(p_snprintf){char text[100];p_snprintf(text,sizeof(text),"context=%u key=%02x phase=31 direction=%s",context,key,key==0x43?"left":"right");event("JOG_TILT",text);}
    return key==0x43?-1:1;
}
static int left_home(const uintptr_t *args){
    if(!args||!args[0]||!args[1])return 0;
    const unsigned char *p=(const unsigned char *)args[1];
    if(p[4]!=0xd0||p[10]!=0x4b||p[11]!=0x81||p[12]||p[13]!=0x43)return 0;
    if(p[14]==0x30){tilt_held[2]=0;return 0;}
    if(p[14]!=0x31||blank||!ui_instance||!current_app_name||!status_bar_shown)return 0;
    void *ui=ui_instance();if(!ui)return 0;
    if(status_bar_shown(ui))return 0; /* preserve the original overlay gate */
    const char *name=current_app_name(ui);if(!name)return 0;
    int submenu=0,allowed=0;
    if(equal(name,"mainActivity")){
        if(!find_control||!is_visible)return 0;
        const int slides[]={30003,30002,30004};
        for(unsigned i=0;i<3;i++){void *s=find_control((void *)args[0],slides[i]);
            if(s&&is_visible(s)){submenu=slides[i];break;}}
        if(!submenu)return 0;
    }else{
        const char *pages[]={"btsettingActivity","btMusicActivity","musicActivity","videoActivity","eqActivity","bgActivity","carActivity","linkhelpActivity","linkDisplayAdjustActivity"};
        for(unsigned i=0;i<sizeof(pages)/sizeof(pages[0]);i++)if(equal(name,pages[i]))allowed=1;
        if(!allowed||!open_activity)return 0;
    }
    if(tilt_held[2])return 1;
    tilt_held[2]=0x43;
    event("JOG_HOME",submenu?"native submenu existing Back callback":"whitelisted native page -> mainActivity; not phone/camera/call/factory");
    if(submenu)return submenu; /* ARM adapter calls the existing tile Back. */
    open_activity(ui,"mainActivity",0);return 1;
}
/* action 1/2 factory codes; 3 RX gate; 4/5 screen blank/wake.
 * Invoked on the native UI thread for screen actions only.
 */
__attribute__((visibility("default")))
int id6_native(unsigned action,void *activity,resolver r) {
    if(!init(r))return 0;
    if(action>=70&&action<=79){int *error=p_errno?p_errno():0;int before=error?*error:0;
        int result=bt_diagnostic(action,(const uintptr_t *)activity);
        if(action==75&&activity&&!manual_capture_decided&&!capturing&&__sync_bool_compare_and_swap(&auto_capture_done,0,1)){
            auto_capture_pending=1;schedule();}
        if(error)*error=before;return result;}
    if(action==85)return jog_tilt((const uintptr_t *)activity);
    if(action==87)return left_home((const uintptr_t *)activity);
    if(action==88)return tunnel_toggle(activity);
    if(action==89){tunnel_button(activity);return 1;}
    if(action>=80&&action<=84){const uintptr_t *a=(const uintptr_t *)activity;
        if(action==84)tilt_held[1]=0;
        return a?id6_settings_jog(action,(void *)a[0],(int *)a[1]):0;}
    if(action==45){const uintptr_t *a=(const uintptr_t *)activity;
        return a?id6_ui_focus_select((void *)a[0],(int)a[1]):0;}
    if(action==41)return id6_ui_open(activity);
    if(action==42)return id6_ui_focus(activity);
    if(action==43){ui_jog_shortcut=0;id6_ui_focus_cancel(activity);id6_ui_refresh(activity);return 1;}
    if(action==44)return ui_jog_shortcut?id6_ui_open(activity):0;
    if(action>=50&&action<=65)return id6_ui_rotate(action,activity);
    if(action>=23&&action<=29){int *error=p_errno?p_errno():0;int before=error?*error:0;
        if(action==28&&activity)tunnel_button((void *)((const uintptr_t *)activity)[0]);
        int result=trace(action,(const uintptr_t *)activity);if(error)*error=before;return result;}
    if(action==40)return (int)(uintptr_t)vehicle_layout((const char *)activity);
    if(action==1||action==2){manual_capture_decided=(int)action;int ok;
        if(action==1&&(tunnel_mode==1||tunnel_mode==2||(tunnel_mode==3&&tunnel_begin_ms&&!tunnel_exported))){
            note("ERROR: finish and archive the tunnel session before a new ordinary capture");return 0;}
        if(tunnel_mode==1||tunnel_mode==2){event("TUNNEL_END","ordinary diagnostic action ended tunnel workflow");tunnel_finished("ordinary_diagnostic_override");}
        if(action==1){tunnel_mode=0;tunnel_begin_ms=tunnel_end_ms=0;tunnel_end_reason="ordinary_session";tunnel_metadata();}
        if(__sync_lock_test_and_set(&diagnostic_transition,1)){
            ok=action==2;
            if(ok){capturing=0;requested=1;schedule();}
            else note("ERROR: diagnostic start busy; retry start");
        }else{ok=diagnostics((int)action);__sync_lock_release(&diagnostic_transition);}
        if(activity&&find_control&&set_text){void *label=find_control(activity,800031);
            if(label)set_text(label,ok?(action==1?"진단 수집 시작 / 최대 10분·RX 및 사건 각 4MiB":"수집 종료 / USB 내보내기 요청됨"):"진단 시작 실패 / 저장 상태를 확인하세요.");}
        return ok;}
    if(action==3)return capturing&&capture_time_remaining();
    if(action==14){chooser_ready=0;return 1;}
    if(action==22){
        if(!activity||!chooser_ready||!p_system)return 0;
        load_vehicle();
        if(!select_vehicle((unsigned)vehicle,activity))return 0;
        if(find_control&&set_text){void *label=find_control(activity,800030);
            if(label)set_text(label,"차량 선택 저장 완료 — 기기를 재부팅합니다.");}
        int ok=p_system("reboot")==0;
        if(!ok&&find_control&&set_text){void *label=find_control(activity,800030);
            if(label)set_text(label,"차량 선택은 저장됐지만 재부팅 요청에 실패했습니다.");}
        return ok;
    }
    if(action==13){load_vehicle();
        if(find_control&&set_checked){void *group=find_control(activity,94002);
            if(group)set_checked(group,22100+vehicle);
            group=find_control(activity,94009);if(group)set_checked(group,22200+vehicle);}
        if(visible){void *models=find_control(activity,110021);if(models)visible(models,1);}
        chooser_ready=1;return 1;}
    if(action>=100&&action<100+MODEL_COUNT)return select_vehicle(action-100,activity);
    if(action==10||action==12){if(action==12){background_key=-1;tilt_held[0]=0;id6_ui_resume();}return refresh_vehicle(activity);}
    if(action==30||action==31){
        if(!activity||!find_control||!is_visible||!current_page||!turn_prev||!turn_next)return 0;
        void *slide=find_control(activity,30001);
        if(!slide||!is_visible(slide)||current_page(slide)!=(action==30?1:0))return 0;
        if(action==30)turn_prev(slide,1);else turn_next(slide,1);
        refresh_vehicle(activity);return 1;
    }
    if(action==20){if(!ui_instance||!open_activity)return 0;
        chooser_ready=0;
        open_activity(ui_instance(),"bgActivity",0);return 1;}
    if(action==4){
        if(blank)return 1;
        if(!find_control||!visible||!brightness_instance||!get_brightness||!set_brightness)return 0;
        void *window=find_control(activity,800016);if(!window)return 0;
        void *b=brightness_instance();if(!b)return 0;int value=get_brightness(b);
        if(value<1||value>100)return 0;
        /* Keep the panel/controller powered and the input loop alive. The
         * opaque black overlay blanks pixels; level 1 avoids driver zero/off
         * semantics that are not documented by this firmware SDK. */
        saved_brightness=value;visible(window,1);set_brightness(b,1);blank=1;
        event("SCREEN_BLANK","overlay enabled; SDK brightness requested=1; no suspend");
        note("native screen blank: app alive; no suspend/screenOff call");return 1;
    }
    if(action==5){
        if(!find_control||!visible||!brightness_instance||!set_brightness)return 0;
        if(!blank)return 1;void *window=find_control(activity,800016);if(!window)return 0;
        void *b=brightness_instance();if(!b)return 0;
        set_brightness(b,saved_brightness);visible(window,0);blank=0;
        event("SCREEN_WAKE","overlay disabled; saved SDK brightness requested");
        note("native screen wake: saved brightness restored");return 1;
    }
    return 0;
}
