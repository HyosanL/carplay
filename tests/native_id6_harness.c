#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include "../mods/native_id6.c"

static const char *root;
static int level=63,shown,page,slide_shown=1;
static int model_panel_shown;
static int reboot_requests,reboot_result;
static long wall_shift,monotonic_shift;
static int clock_failure;
static unsigned serial_device_opens;
static time_t test_time(time_t *out){time_t value=time(0)+wall_shift;if(out)*out=value;return value;}
static int test_clock(clockid_t id,struct timespec *out){assert(id==CLOCK_MONOTONIC);if(clock_failure)return -1;int result=clock_gettime(id,out);out->tv_sec+=monotonic_shift;return result;}
static int test_system(const char *command){assert(!strcmp(command,"reboot"));reboot_requests++;return reboot_result;}
static char picture[128],message[256];
static void mapped(char *out,const char *path) {snprintf(out,2048,"%s%s",root,path);}
static FILE *test_fopen(const char *path,const char *mode) {char p[2048];mapped(p,path);return fopen(p,mode);}
static int test_open(const char *path,int flags,...) {char p[2048];if(!strncmp(path,"/dev/tty",8))serial_device_opens++;mapped(p,path);return open(p,flags,0600);}
static DIR *test_opendir(const char *path){char p[2048];mapped(p,path);return opendir(p);}
static int test_mkdir(const char *path,mode_t mode) {char p[2048];mapped(p,path);return mkdir(p,mode);}
static int test_rename(const char *a,const char *b) {char x[2048],y[2048];mapped(x,a);mapped(y,b);return rename(x,y);}
static int test_unlink(const char *path){char p[2048];mapped(p,path);return unlink(p);}
static void *instance(void) {return (void *)1;}
static int brightness(void *unused) {(void)unused;return level;}
static void setlevel(void *unused,int n) {(void)unused;level=n;}
static void *control(void *a,int id) {
    if(id==110021)return (void *)(intptr_t)id;
    if(id==800050||id==800051)return (void *)(intptr_t)id;
    return (id==800016||id==30001||id==800040||id==800030||id==800031)?a:0;
}
static void show(void *control,int n) {
    if((intptr_t)control==110021)model_panel_shown=n;
    else if((intptr_t)control<800050)shown=n;
}
static int is_shown(void *unused){(void)unused;return slide_shown;}
static int get_page(void *unused){(void)unused;return page;}
static void next_page(void *unused,int animate){(void)unused;assert(animate==1);page++;}
static void prev_page(void *unused,int animate){(void)unused;assert(animate==1);page--;}
static void set_pic(void *unused,const char *p){(void)unused;snprintf(picture,sizeof(picture),"%s",p);}
static void set_message(void *unused,const char *p){(void)unused;snprintf(message,sizeof(message),"%s",p);}
static void *lookup(void *h,const char *name) {
    if(!strcmp(name,"time"))return test_time;
    if(!strcmp(name,"clock_gettime"))return test_clock;
    if(!strcmp(name,"fopen"))return test_fopen;
    if(!strcmp(name,"open"))return test_open;
    if(!strcmp(name,"mkdir"))return test_mkdir;
    if(!strcmp(name,"rename"))return test_rename;
    if(!strcmp(name,"unlink"))return test_unlink;
    if(!strcmp(name,"opendir"))return test_opendir;
    if(!strcmp(name,"system"))return test_system;
    if(!strcmp(name,"_ZN16BrightnessHelper11getInstanceEv"))return instance;
    if(!strcmp(name,"_ZNK16BrightnessHelper13getBrightnessEv"))return brightness;
    if(!strcmp(name,"_ZN16BrightnessHelper13setBrightnessEi"))return setlevel;
    if(!strcmp(name,"_ZN7BaseApp15findControlByIDEi"))return control;
    if(!strcmp(name,"_ZN6ZKBase10setVisibleEb"))return show;
    if(!strcmp(name,"_ZNK6ZKBase9isVisibleEv"))return is_shown;
    if(!strcmp(name,"_ZNK13ZKSlideWindow14getCurrentPageEv"))return get_page;
    if(!strcmp(name,"_ZN13ZKSlideWindow14turnToNextPageEb"))return next_page;
    if(!strcmp(name,"_ZN13ZKSlideWindow14turnToPrevPageEb"))return prev_page;
    if(!strcmp(name,"_ZN6ZKBase16setBackgroundPicEPKc"))return set_pic;
    if(!strcmp(name,"_ZN10ZKTextView7setTextEPKc"))return set_message;
    return dlsym(h,name);
}
static void vehicle_frame(unsigned channel,unsigned type,const unsigned char *payload,unsigned size,int checksum_ok) {
    unsigned char p[64]={0xaa,0x55,0,0};assert(size+6<=sizeof(p));
    p[3]=(unsigned char)(size+2);p[4]=(unsigned char)type;
    unsigned sum=p[3]+p[4];
    for(unsigned i=0;i<size;i++){p[5+i]=payload[i];sum+=payload[i];}
    p[5+size]=(unsigned char)(-sum+(checksum_ok?0:1));
    uintptr_t args[]={channel,(uintptr_t)p,size+6,0};
    id6_native(25,args,lookup);
}
int main(int argc,char **argv) {
    assert(argc==2);root=argv[1];char p[2048];
    const char *dirs[]={"/tmp","/data","/proc","/mnt","/mnt/extsd","/mnt/usb1","/media","/media/USB space",
        "/dev","/sys","/sys/bus","/sys/bus/iio","/sys/bus/iio/devices","/sys/bus/iio/devices/iio:device0"};
    for(unsigned i=0;i<sizeof(dirs)/sizeof(dirs[0]);i++){mapped(p,dirs[i]);assert(mkdir(p,0700)==0);}
    FILE *f=test_fopen("/proc/mounts","w");assert(f);
    fputs("/dev/sda1 /mnt/usb1 vfat rw 0 0\n/dev/sdb1 /media/USB\\040space vfat rw 0 0\n",f);fclose(f);
    f=test_fopen("/proc/uptime","w");fputs("42.0\n",f);fclose(f);
    f=test_fopen("/proc/version","w");fputs("test kernel\n",f);fclose(f);
    f=test_fopen("/sys/bus/iio/devices/iio:device0/in_illuminance_input","w");assert(f);fputs("123\n",f);fclose(f);
    f=test_fopen("/dev/ttyUSB0","w");assert(f);fclose(f);
    assert(id6_native(12,(void *)2,lookup)==1);
    assert(!strcmp(vehicle_layout("main.ftu"),"main-F20.ftu"));
    assert(!id6_native(30,(void *)2,lookup));
    assert(id6_native(31,(void *)2,lookup));assert(page==1);
    assert(!id6_native(31,(void *)2,lookup));
    assert(id6_native(30,(void *)2,lookup));assert(page==0);
    assert(id6_native(105,(void *)2,lookup)==1);assert(vehicle==0);
    assert(!id6_native(22,(void *)2,lookup));assert(reboot_requests==0);
    assert(id6_native(13,(void *)2,lookup)==1);
    for(unsigned i=0;i<MODEL_COUNT;i++){
        assert(id6_native(100+i,(void *)2,lookup)==1);vehicle=-1;
        assert(vehicle_layout("main_1280_480.ftu"));assert(vehicle==(int)i);
    }
    assert(!strcmp(vehicle_layout("main.ftu"),"main-F98.ftu"));
    assert(!strcmp(vehicle_layout("main_1280_480.ftu"),"main_1280_480-F98.ftu"));
    /* Persistence must not depend on a USB/external-card mount. */
    f=test_fopen("/data/id6-vehicle.txt","r");assert(f);assert(fgetc(f)=='F');fclose(f);
    mapped(p,"/mnt/extsd");assert(rmdir(p)==0);vehicle=-1;
    assert(!strcmp(vehicle_layout("main_1920_720_1.ftu"),"main_1920_720_1-F98.ftu"));
    assert(id6_native(13,(void *)2,lookup));assert(model_panel_shown);
    /* Previous color preference must never select a runtime colored layout. */
    f=test_fopen("/data/id6-color.txt","w");fputs("1",f);fclose(f);
    vehicle=-1;assert(!strcmp(vehicle_layout("main.ftu"),"main-F98.ftu"));
    assert(id6_native(161,(void *)2,lookup)==0);
    assert(id6_native(100,(void *)2,lookup));
    assert(!strcmp(vehicle_layout("main.ftu"),"main-F20.ftu"));
    assert(!id6_native(22,0,lookup));assert(reboot_requests==0);
    reboot_result=-1;assert(!id6_native(22,(void *)2,lookup));assert(reboot_requests==1);
    reboot_result=0;assert(id6_native(22,(void *)2,lookup));assert(reboot_requests==2);
    vehicle=-1;assert(!strcmp(vehicle_layout("main.ftu"),"main-F20.ftu"));
    page=1;assert(id6_native(10,(void *)2,lookup)==1);
    page=0;slide_shown=0;assert(id6_native(10,(void *)2,lookup)==1);
    slide_shown=1;assert(id6_native(10,(void *)2,lookup)==1);assert(picture[0]==0);
    assert(id6_native(100+MODEL_COUNT,(void *)2,lookup)==0);
    assert(id6_native(4,(void *)2,lookup)==1);assert(level==1&&shown==1);
    assert(id6_native(4,(void *)2,lookup)==1);assert(saved_brightness==63);
    assert(id6_native(5,(void *)2,lookup)==1);assert(level==63&&shown==0);
    assert(id6_native(4,0,lookup)==0);assert(level==63);
    /* Speed producer operates without logging and without opening a UART. */
    unsigned char gear_speed[]={0xaa,0x55,0,5,0xd0,0x43,0x54,0x33,0x61};
    uintptr_t speed_args[]={5,(uintptr_t)gear_speed,9,0};
    assert(!capturing);id6_native(25,speed_args,lookup);
    assert(speed_value.gear==0x33&&!speed_value.valid);
    unsigned char speed_packet[]={0xaa,0x55,0,5,0xd0,0x43,0x55,36,0x6f};
    speed_args[1]=(uintptr_t)speed_packet;
    speed_have_write=0;id6_native(25,speed_args,lookup);
    assert(speed_value.valid&&speed_value.kmh==36&&speed_value.ms);
    struct id6_speed_snapshot snapshot;
    f=test_fopen(ID6_SPEED_IPC_PATH,"rb");assert(f);
    assert(fread(&snapshot,1,sizeof(snapshot),f)==sizeof(snapshot));fclose(f);
    assert(snapshot.magic==ID6_SPEED_IPC_MAGIC&&snapshot.valid&&snapshot.kmh==36);
    unsigned before_speed=speed_value.sequence;speed_packet[8]=0;
    id6_native(25,speed_args,lookup);assert(speed_value.sequence==before_speed);
    gear_speed[7]=0x31;gear_speed[8]=0x63;speed_args[1]=(uintptr_t)gear_speed;
    id6_native(25,speed_args,lookup);assert(!speed_value.valid&&!id6_confirmed_gear(speed_value.gear));
    assert(serial_device_opens==0);
    /* Experimental source: checksum-valid channel5 only; preserve the real
     * arrival time of steering, never refresh it from speed or log polling. */
    unsigned char yaw_gear[]={0x43,0x54,0x33},yaw_angle[]={0x11,0x02,0x22},yaw_speed[]={0x43,0x55,36};
    vehicle_frame(5,0xd0,yaw_gear,3,1);
    yaw_have_write=0;vehicle_frame(5,0xd0,yaw_angle,3,1);
    yaw_have_write=0;vehicle_frame(5,0xd0,yaw_speed,3,1);
    struct id6_yaw_snapshot yaw_snapshot;
    f=test_fopen(ID6_YAW_IPC_PATH,"rb");assert(f);
    assert(fread(&yaw_snapshot,1,sizeof(yaw_snapshot),f)==sizeof(yaw_snapshot));fclose(f);
    assert(yaw_snapshot.magic==ID6_YAW_IPC_MAGIC&&yaw_snapshot.flags==7);
    assert(yaw_snapshot.word==546&&yaw_snapshot.kmh==36&&yaw_snapshot.gear==0x33);
    unsigned real_angle_time=yaw_value.angle_ms,real_sequence=yaw_value.sequence;
    yaw_angle[2]=0x23;
    vehicle_frame(4,0xd0,yaw_angle,3,1);vehicle_frame(5,0xd0,yaw_angle,3,0);
    assert(yaw_value.angle_ms==real_angle_time&&yaw_value.sequence==real_sequence);
    monotonic_shift++;yaw_have_write=0;vehicle_frame(5,0xd0,yaw_speed,3,1);
    assert(yaw_value.angle_ms==real_angle_time&&yaw_value.speed_ms-real_angle_time>=1000);
    yaw_gear[2]=0x31;vehicle_frame(5,0xd0,yaw_gear,3,1);
    assert(yaw_value.flags==0&&!yaw_value.angle_ms&&!yaw_value.speed_ms);
    yaw_gear[2]=0x32;vehicle_frame(5,0xd0,yaw_gear,3,1);
    assert(yaw_value.flags==1&&!yaw_value.angle_ms&&!yaw_value.speed_ms);
    assert(serial_device_opens==0);
    /* Inject this deterministic payload fixture before allowing the async
     * worker's first DISPLAY_READBACK/export writes. The production event
     * writer deliberately drops/counts contended writes (it must never block
     * the UART). Expecting every fixture record during that race is invalid.
     * Other harnesses exercise concurrent automatic start/stop separately. */
    assert(!worker_busy);worker_busy=1;
    assert(id6_native(1,0,lookup)==1);assert(id6_native(3,0,lookup)==1);
    unsigned char packet[]={0x10,0x04,0x00};
    uintptr_t tx[]={5,0xde,(uintptr_t)packet,3};
    assert(id6_native(24,tx,lookup)==1);
    uintptr_t rx[]={7,(uintptr_t)packet,3,0};
    assert(id6_native(25,rx,lookup)==1);
    unsigned char wire_bytes[]={0xaa,0x55,0,5,0x4c,0x10,4,0,0x9b};
    uintptr_t wire_args[]={0,(uintptr_t)wire_bytes,sizeof(wire_bytes),0};
    assert(id6_native(29,wire_args,lookup));
    unsigned char can_reply[]={0xaa,0x55,0,5,0xde,0x10,4,0,9};
    uintptr_t can_args[]={5,(uintptr_t)can_reply,4,0};assert(id6_native(25,can_args,lookup));
    can_args[1]=(uintptr_t)(can_reply+4);can_args[2]=5;assert(id6_native(25,can_args,lookup));
    assert(can_accepted==1&&can_refused==0&&can_rx.used==0);
    unsigned char non_ack[]={0xaa,0x55,0,4,0xde,0,0,0x1e};
    can_args[1]=(uintptr_t)non_ack;can_args[2]=sizeof(non_ack);assert(id6_native(25,can_args,lookup));
    assert(can_other_de==1&&can_accepted==1);
    can_reply[8]=0;can_args[1]=(uintptr_t)can_reply;can_args[2]=sizeof(can_reply);assert(id6_native(25,can_args,lookup));
    assert(can_rx.bad==1&&can_accepted==1);
    can_reply[7]=1;can_reply[8]=8;assert(id6_native(25,can_args,lookup));
    assert(can_refused==1&&can_last_status==1);
    uintptr_t display[]={1,0,100,38,0,0};
    /* Worker writes use the documented nonblocking/drop-accounted event gate.
     * This assertion tests the payload, not an arbitrary scheduling race. */
    int display_recorded=0;
    for(int attempt=0;attempt<20&&!display_recorded;attempt++){
        unsigned lost=event_dropped;
        assert(id6_native(26,display,lookup)==1);
        display_recorded=event_dropped==lost;
        if(!display_recorded)usleep(1000);
    }
    assert(display_recorded);
    unsigned char header[128]={4,0,0,0,0x55,0xaa,0x55,0xaa};header[8]=3;header[0x74]=0x14;
    f=test_fopen("/mnt/usb1/can_tk668_bmw.mce","wb");assert(f);assert(fwrite(header,1,128,f)==128);assert(fwrite(packet,1,3,f)==3);fclose(f);
    inspect_firmware("/mnt/usb1/can_tk668_bmw.mce");
    uintptr_t branch[17]={0x268174,0x60000000,0,0,12,34};assert(id6_native(27,branch,lookup));
    uintptr_t timer_args[]={0,13,0,0};assert(id6_native(28,timer_args,lookup));
    event("TEST","bounded event export");
    f=test_fopen("/tmp/id6-events.log","r+");assert(f);assert(fseek(f,0,SEEK_END)==0);long saved_size=ftell(f);
    assert(ftruncate(fileno(f),4194300)==0);fclose(f);unsigned dropped_before=event_dropped;
    event("TEST","must not grow past file cap");assert(event_dropped==dropped_before+1);
    f=test_fopen("/tmp/id6-events.log","r+");assert(f);assert(fseek(f,0,SEEK_END)==0);assert(ftell(f)==4194300);
    assert(ftruncate(fileno(f),saved_size)==0);fclose(f);
    worker_busy=0;schedule();
    usleep(100000);
    f=test_fopen("/tmp/id6-rx.log","a");fputs("AA 55 RX\n",f);fclose(f);
    assert(id6_native(2,0,lookup)==1);assert(id6_native(3,0,lookup)==0);
    for(int i=0;i<30&&worker_busy;i++)usleep(100000);
    assert(!worker_busy);
    f=test_fopen("/tmp/id6-link.capture","rb");assert(!f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/iap2-location-status.txt","r");assert(f);
    char location_status[256]={0};fread(location_status,1,sizeof(location_status)-1,f);fclose(f);
    assert(strstr(location_status,"location metadata capture enabled"));
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/can-update-summary.txt","r");assert(f);
    char can_report[2048]={0};fread(can_report,1,sizeof(can_report)-1,f);fclose(f);
    assert(strstr(can_report,"start_wire_buffers=1\n"));
    assert(strstr(can_report,"start_accepted=1\n"));assert(strstr(can_report,"start_refused=1\n"));
    assert(strstr(can_report,"rx_bad_checksum_or_length=1\n"));
    assert(strstr(can_report,"No direct MCU-CAN UART capture"));
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/id6-events.log","r");assert(f);
    char events[8192]={0};fread(events,1,sizeof(events)-1,f);fclose(f);
    assert(strstr(events,"channel=5 type=222 bytes=3"));
    assert(strstr(events,"offset=0 10 04 00"));
    assert(strstr(events,"channel=7"));
    assert(strstr(events,"WIRE_BEGIN"));assert(strstr(events,"AA 55 00 05 4C 10 04 00 9B"));
    assert(strstr(events,"operation=1 arg0=100 arg1=38"));
    assert(strstr(events,"diagnostic stop/export requested"));
    assert(strstr(events,"size_match=1 sum_match=1"));
    assert(strstr(events,"site=00268174"));assert(strstr(events,"settings timer_id=13"));
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/coverage.txt","r");assert(f);fclose(f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/location-source-inventory.txt","r");assert(f);fclose(f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/tty-drivers.txt","r");assert(f);fclose(f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/sensors-start.txt","r");assert(f);fclose(f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/sensors-end.txt","r");assert(f);fclose(f);
    assert(strstr(events,"mono_ms="));
    char sensor_report[16384]={0};f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/sensors-end.txt","r");assert(f);
    assert(fread(sensor_report,1,sizeof(sensor_report)-1,f)>0);fclose(f);
    assert(strstr(sensor_report,"iio:device0/in_illuminance_input=123"));assert(serial_device_opens==0);
    f=test_fopen("/media/USB space/ID6-DIAG-NATIVE/STATUS.txt","r");assert(f);fclose(f);
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/id6-rx.log","r");assert(f);
    char data[32];assert(fgets(data,sizeof(data),f));fclose(f);assert(!strcmp(data,"AA 55 RX\n"));
    clock_failure=1;assert(!id6_native(1,0,lookup));assert(!capturing);clock_failure=0;
    assert(id6_native(1,0,lookup)==1);usleep(100000);
    wall_shift=-32400;assert(id6_native(3,0,lookup));
    wall_shift=32400;assert(id6_native(3,0,lookup));
    wall_shift=0;monotonic_shift=601;
    assert(!id6_native(3,0,lookup));
    for(int i=0;i<30&&worker_busy;i++)usleep(100000);
    assert(!worker_busy&&!capturing);
    monotonic_shift=0;
    assert(id6_native(1,0,lookup));usleep(100000);clock_failure=1;
    assert(!id6_native(3,0,lookup));
    for(int i=0;i<30&&worker_busy;i++)usleep(100000);
    assert(!worker_busy&&!capturing);clock_failure=0;
    /* Snapshot writes never grow beyond 4 MiB, even for an oversized source. */
    f=test_fopen("/tmp/id6-rx.log","w");assert(f);
    char block[4096]={0};for(int i=0;i<1030;i++)assert(fwrite(block,1,sizeof(block),f)==sizeof(block));fclose(f);
    assert(export_volume("/mnt/usb1"));
    mapped(p,"/mnt/usb1/ID6-DIAG-NATIVE/id6-rx.log");struct stat st;
    assert(stat(p,&st)==0&&st.st_size==4194304);
    /* A destination symlink must not overwrite an unrelated file. */
    assert(write_file("/tmp/protected","SAFE",4));
    assert(unlink(p)==0);char target[2048];mapped(target,"/tmp/protected");
    assert(symlink(target,p)==0);assert(!export_volume("/mnt/usb1"));
    f=test_fopen("/tmp/protected","r");assert(f);assert(fread(data,1,4,f)==4);fclose(f);
    assert(!memcmp(data,"SAFE",4));assert(unlink(p)==0);
    mapped(p,"/tmp/id6-rx.log");assert(unlink(p)==0);
    assert(export_volume("/mnt/usb1"));
    f=test_fopen("/mnt/usb1/ID6-DIAG-NATIVE/id6-rx.log","r");assert(f);
    assert(fgets(data,sizeof(data),f));fclose(f);assert(!strncmp(data,"RX unavailable:",15));
    /* Unknown owner marker must prevent all writes in an existing folder. */
    assert(write_file("/mnt/usb1/ID6-DIAG-NATIVE/.id6-native-owned","foreign",7));
    assert(!export_volume("/mnt/usb1"));
    puts("NATIVE_LOG_EXPORT_AND_WAKE_TESTS_OK");return 0;
}
