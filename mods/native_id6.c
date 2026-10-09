/* Freestanding ARM helper: no DT_NEEDED, libc/SDK supplied by dlsym.
 * Never suspend/reboot, flash, or run USB scripts. Native fallback keeps ONE
 * bounded export, while historical completed exports are left untouched.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <pthread.h>
#include <time.h>
#include <sys/stat.h>

typedef void *(*resolver)(void *,const char *);
__attribute__((visibility("default"),used))
const char id6_native_capabilities[]="ID6-R25-MODEL-COLOR-1";
static resolver resolve;
static FILE *(*f_open)(const char *,const char *);
static size_t (*f_read)(void *,size_t,size_t,FILE *);
static size_t (*f_write)(const void *,size_t,size_t,FILE *);
static int (*f_close)(FILE *),(*f_seek)(FILE *,long,int);
static long (*f_tell)(FILE *);
static char *(*f_gets)(char *,int,FILE *);
static int (*p_open)(const char *,int,...),(*p_close)(int);
static ssize_t (*p_read)(int,void *,size_t),(*p_write)(int,const void *,size_t);
static int (*p_mkdir)(const char *,mode_t),(*p_rename)(const char *,const char *);
static int (*p_sync)(int);
static void *(*p_malloc)(size_t);
static void (*p_free)(void *);
static int (*p_raise)(int);
static int (*p_create)(pthread_t *,const pthread_attr_t *,void *(*)(void *),void *);
static int (*p_detach)(pthread_t),(*p_sleep)(useconds_t);
static time_t (*p_time)(time_t *);
static void *(*brightness_instance)(void);
static int (*get_brightness)(void *);
static void (*set_brightness)(void *,int),(*visible)(void *,int);
static void *(*find_control)(void *,int);
static void (*set_picture)(void *,const char *),(*set_text)(void *,const char *);
static void (*set_checked)(void *,int);
static int (*is_visible)(void *),(*current_page)(void *);
static void (*turn_next)(void *,int),(*turn_prev)(void *,int);
static void *(*ui_instance)(void);
static void (*open_activity)(void *,const char *,void *);
static int vehicle=-1,background_key=-1;
static int chooser_ready;
static int paint=-1,paint_cache=-1;
static int paint_cache_vehicle=-1;
static const char *models[]={"F20","F30","F48","G01","G20","G30","F06","F12","F13","F15","F16",
    "F21","F22","F23","F31","F32","F33","F34","F36","F39","F40","F44","F45","F46","F52","F90","F97","F98"};
#define MODEL_COUNT (sizeof(models)/sizeof(models[0]))
static volatile int capturing,requested,worker_busy;
static time_t started;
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
static int init(resolver r) {
    if(resolve)return 1;
#define LOAD(var,name) var=(void *)r(0,name);if(!var)return 0
    LOAD(f_open,"fopen");LOAD(f_read,"fread");LOAD(f_write,"fwrite");
    LOAD(f_close,"fclose");LOAD(f_seek,"fseek");LOAD(f_tell,"ftell");LOAD(f_gets,"fgets");
    LOAD(p_open,"open");LOAD(p_read,"read");LOAD(p_write,"write");LOAD(p_close,"close");
    LOAD(p_mkdir,"mkdir");LOAD(p_rename,"rename");LOAD(p_time,"time");
    LOAD(p_create,"pthread_create");LOAD(p_detach,"pthread_detach");LOAD(p_sleep,"usleep");
    p_sync=(void *)r(0,"fsync");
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
#undef LOAD
    resolve=r;return 1;
}
static int write_file(const char *path,const void *data,size_t size) {
    int fd=p_open(path,O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);
    if(fd<0)return 0;size_t n=0;
    while(n<size){ssize_t x=p_write(fd,(const char *)data+n,size-n);if(x<=0)break;n+=(size_t)x;}
    int ok=n==size;if(p_sync&&p_sync(fd)!=0)ok=0;if(p_close(fd)!=0)ok=0;return ok;
}
#include "native_color.h"
static void note(const char *message) {status=message;write_file("/tmp/id6-native.status",message,length(message));}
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
static int export_volume(const char *mount) {
    char dir[600],path[640];if(!append(dir,sizeof(dir),mount,"/ID6-DIAG-NATIVE"))return 0;
    if(!owned_directory(dir))return 0;
    append(path,sizeof(path),dir,"/STATUS.txt");int ok=write_file(path,status,length(status));
    append(path,sizeof(path),dir,"/mounts.txt");ok=copy_file("/proc/mounts",path,32768)&&ok;
    append(path,sizeof(path),dir,"/uptime.txt");copy_file("/proc/uptime",path,4096);
    append(path,sizeof(path),dir,"/version.txt");copy_file("/proc/version",path,4096);
    append(path,sizeof(path),dir,"/helper-load.txt");copy_file("/tmp/id6-native-load.status",path,4096);
    append(path,sizeof(path),dir,"/native-status.txt");copy_file("/tmp/id6-native.status",path,4096);
    append(path,sizeof(path),dir,"/id6-rx.log");
    if(!copy_file("/tmp/id6-rx.log",path,4194304)){
        /* A stop/export without a start still leaves a useful snapshot. */
        const char missing[]="RX unavailable: start recording before collecting CAN/app traffic.\n";
        ok=write_file(path,missing,sizeof(missing)-1)&&ok;
    }
    append(path,sizeof(path),dir,"/id6-rx.previous.log");copy_file("/tmp/id6-rx.previous.log",path,4194304);
    /* No COMPLETE file: this fixed latest snapshot is never a rotating export.
     * STATUS says whether recording/timeout/manual stop; RX may be empty.
     */
    return ok;
}
static void export_logs(void) {
    FILE *mounts=f_open("/proc/mounts","r");if(!mounts){note("ERROR: native /proc/mounts unavailable");return;}
    char line[2048],path[512];int successes=0;
    while(f_gets(line,sizeof(line),mounts)){
        char *p=line;while(*p&&*p!=' ')p++;while(*p==' ')p++;
        size_t n=0;
        while(*p&&*p!=' '&&n+1<sizeof(path)){
            if(p[0]=='\\'&&p[1]&&p[2]&&p[3]&&p[1]>='0'&&p[1]<='7'&&p[2]>='0'&&p[2]<='7'&&p[3]>='0'&&p[3]<='7'){
                path[n++]=(char)((p[1]-'0')*64+(p[2]-'0')*8+p[3]-'0');p+=4;
            }else path[n++]=*p++;
        }
        path[n]=0;if(*p==' '&&allowed(path))successes+=export_volume(path);
    }
    f_close(mounts);
    if(!successes)write_file("/tmp/id6-native-export.status","ERROR: no native writable USB export",36);
    else write_file("/tmp/id6-native-export.status","native export finished",22);
}
static void schedule(void);
static void *worker(void *unused) {
    (void)unused;
    for(;;){
        if(capturing&&p_time(0)-started>=600){capturing=0;note("native stopped: 600 second timeout");requested=1;}
        if(capturing){FILE *f=f_open("/tmp/id6-rx.log","rb");if(f){
            if(f_seek(f,0,SEEK_END)==0&&f_tell(f)>=4181984){capturing=0;note("native stopped: size limit");requested=1;}
            f_close(f);}}
        if(__sync_lock_test_and_set(&requested,0))export_logs();
        if(!capturing&&!requested)break;
        p_sleep(1000000);
    }
    __sync_lock_release(&worker_busy);
    if(requested||capturing)schedule();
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
    if(action==1){capturing=0;p_rename("/tmp/id6-rx.log","/tmp/id6-rx.previous.log");
        if(!write_file("/tmp/id6-rx.log","",0)){note("ERROR: native RX file not writable");return 0;}
        started=p_time(0);capturing=1;note("native recording; 600 seconds / 4 MiB; 2582 stops and exports");
    }else{capturing=0;note("native stopped by 2582; latest bounded snapshot");}
    requested=1;
    schedule();
    return 1;
}
static void load_vehicle(void) {
    if(vehicle>=0)return;vehicle=0;
    int fd=p_open("/data/id6-vehicle.txt",O_RDONLY|O_NOFOLLOW);
    if(fd>=0){char value[4]={0};ssize_t n=p_read(fd,value,3);p_close(fd);
        for(unsigned i=0;i<MODEL_COUNT;i++)if(n==3&&equal(value,models[i]))vehicle=(int)i;}
}
static void load_paint(void){
    if(paint>=0)return;paint=0;
    int fd=p_open("/data/id6-color.txt",O_RDONLY|O_NOFOLLOW);
    if(fd>=0){char digit=0;ssize_t n=p_read(fd,&digit,1);p_close(fd);
        if(n==1&&digit>='0'&&digit<='9')paint=digit-'0';}
}
static void paint_controls(void *activity){
    load_paint();
    if(!activity||!find_control)return;
    for(int i=0;i<10;i++){
        void *button=find_control(activity,800060+i);
        if(!button)continue;if(visible)visible(button,1);
        if(set_picture){char path[64]="id6/r25/color-0";path[14]=(char)('0'+i);
            append(path,sizeof(path),path,i==paint?"-selected.png":".png");set_picture(button,path);}
    }
    if(set_text){void *title=find_control(activity,800073);
        if(title)set_text(title,"차량 색상 · 실제 도장색과 다른 근사 표현");}
}
static int select_paint(unsigned index,void *activity){
    if(index>9||!chooser_ready)return 0;
    char digit=(char)('0'+index);
    int ok=write_file("/data/id6-color.new",&digit,1)&&!p_rename("/data/id6-color.new","/data/id6-color.txt");
    if(ok&&p_sync){int fd=p_open("/data",O_RDONLY|O_DIRECTORY|O_NOFOLLOW);ok=fd>=0&&p_sync(fd)==0;if(fd>=0)p_close(fd);}
    if(ok){paint=(int)index;paint_cache=-1;paint_controls(activity);}
    if(find_control&&set_text){void *label=find_control(activity,800030);
        if(label)set_text(label,ok?"색상 저장 완료 — 다음 앱 시작 시 합성됩니다.":"색상 저장 실패 — 기존 선택을 유지합니다.");}
    return ok;
}
static int color_pair(void){
    load_paint();if(paint==0)return 0;
    if(paint_cache==paint&&paint_cache_vehicle==vehicle)return 1;
    typedef struct{const char *file;void *base;const char *symbol;void *address;} owner_info;
    int (*owner)(const void *,owner_info *)=(void *)resolve(0,"dladdr");owner_info info;
    if(!owner||!owner((void *)njInit,&info)||!info.file)return 0;
    const char *file=info.file;size_t size=length(file),slash=0;
    if(size>140)return 0;for(size_t i=0;i<size;i++)if(file[i]=='/')slash=i+1;
    if(!slash)return 0;
    char source[200];for(size_t i=0;i<slash;i++)source[i]=file[i];source[slash]=0;
    append(source,sizeof(source),source,"../ui/id6/vehicles/tile-");
    append(source,sizeof(source),source,models[vehicle]);append(source,sizeof(source),source,"-n.jpg");
    if(!color_render(source,"/tmp/id6-color-n.new",(unsigned)paint))return 0;
    source[length(source)-5]='s';
    if(!color_render(source,"/tmp/id6-color-s.new",(unsigned)paint))return 0;
    if(p_rename("/tmp/id6-color-n.new","/tmp/id6-color-n.png")||p_rename("/tmp/id6-color-s.new","/tmp/id6-color-s.png"))return 0;
    paint_cache=paint;paint_cache_vehicle=vehicle;return 1;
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
    paint_controls(activity);
    return 1;
}
static int refresh_vehicle(void *activity) {
    if(!activity||!find_control||!is_visible||!current_page)return 0;
    void *slide=find_control(activity,30001);
    if(!slide)return 0;
    int home=is_visible(slide),page=current_page(slide);
    if(visible){void *left=find_control(activity,800050),*right=find_control(activity,800051);
        if(left)visible(left,home&&page==1);if(right)visible(right,home&&page==0);}
    return 1;
}
static const char *vehicle_layout(const char *original) {
    static char layout[128];
    if(!original||!prefix(original,"main"))return original;
    size_t n=length(original);if(n<4||n>110)return original;
    load_vehicle();
    int extension=n>4&&equal(original+n-4,".ftu");
    size_t stem=extension?n-4:n;
    for(size_t i=0;i<stem;i++)layout[i]=original[i];layout[stem]=0;
    append(layout,sizeof(layout),layout,"-");append(layout,sizeof(layout),layout,color_pair()?"color":models[vehicle]);
    if(extension)append(layout,sizeof(layout),layout,".ftu");
    return layout;
}
/* action 1/2 factory codes; 3 RX gate; 4/5 screen blank/wake.
 * Invoked on the native UI thread for screen actions only.
 */
__attribute__((visibility("default")))
int id6_native(unsigned action,void *activity,resolver r) {
    if(!init(r))return 0;
    if(action==40)return (int)(uintptr_t)vehicle_layout((const char *)activity);
    if(action==1||action==2){int ok=diagnostics((int)action);
        if(activity&&find_control&&set_text){void *label=find_control(activity,800031);
            if(label)set_text(label,ok?(action==1?"진단 수집 시작 / 최대 10분·4MiB":"수집 종료 / USB 내보내기 요청됨"):"진단 시작 실패 / 저장 상태를 확인하세요.");}
        return ok;}
    if(action==3)return capturing&&p_time(0)-started<600;
    if(action==14){chooser_ready=0;return 1;}
    if(action==13){load_vehicle();
        if(find_control&&set_checked){void *group=find_control(activity,94002);
            if(group)set_checked(group,22100+vehicle);
            group=find_control(activity,94009);if(group)set_checked(group,22200+vehicle);}
        if(visible){void *models=find_control(activity,110021),*colors=find_control(activity,800072);
            if(models)visible(models,1);if(colors)visible(colors,1);}
        chooser_ready=1;paint_controls(activity);return 1;}
    if(action==18||action==19){
        if(!find_control||!visible)return 0;
        void *models=find_control(activity,110021),*colors=find_control(activity,800072);
        if(!models||!colors)return 0;
        visible(models,1);visible(colors,1);paint_controls(activity);return 1;}
    if(action>=160&&action<170)return select_paint(action-160,activity);
    if(action>=100&&action<100+MODEL_COUNT)return select_vehicle(action-100,activity);
    if(action==10||action==12){if(action==12)background_key=-1;return refresh_vehicle(activity);}
    if(action==30||action==31){
        if(!activity||!find_control||!is_visible||!current_page||!turn_prev||!turn_next)return 0;
        void *slide=find_control(activity,30001);
        if(!slide||!is_visible(slide)||current_page(slide)!=(action==30?1:0))return 0;
        if(action==30)turn_prev(slide,1);else turn_next(slide,1);
        refresh_vehicle(activity);return 1;
    }
    if(action==20||action==21){if(!ui_instance||!open_activity)return 0;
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
        note("native screen blank: app alive; no suspend/screenOff call");return 1;
    }
    if(action==5){
        if(!find_control||!visible||!brightness_instance||!set_brightness)return 0;
        if(!blank)return 1;void *window=find_control(activity,800016);if(!window)return 0;
        void *b=brightness_instance();if(!b)return 0;
        set_brightness(b,saved_brightness);visible(window,0);blank=0;
        note("native screen wake: saved brightness restored");return 1;
    }
    return 0;
}
