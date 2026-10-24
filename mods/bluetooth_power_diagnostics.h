/* BT bootstrap evidence independent of manual diagnostic start. No UART reads,
 * payload/PIN/license logging, forced power status or automatic service reset. */
__attribute__((visibility("default"),used))
const char id6_bt_diagnostic_capabilities[]="ID6-R43-BT-STARTUP-1";
static volatile int bt_worker_state; /* 0 unknown, 1 live, 2 failed, 3 retry queued */
static volatile int bt_log_busy;
static unsigned bt_log_bytes,bt_log_initialized,bt_dropped,bt_clicks,bt_retries,bt_writes,bt_is,bt_st;
static int bt_last_fd=-1,bt_last_write;
static int bt_diagnostic(unsigned action,const uintptr_t *a){
    if(!a)return 0;
    int fd=(int)a[0],on=!!a[1],raw=(int)a[2],aux=(int)a[3],error=(int)a[4],retry=0,power=0;
    if(action==70)bt_worker_state=1;
    if(action==71)bt_worker_state=fd<0?2:0;
    if(action==72)bt_worker_state=2;
    if(action==73){__sync_fetch_and_add(&bt_clicks,1);
        if(fd<0&&!on&&__sync_bool_compare_and_swap(&bt_worker_state,2,3)){
            retry=1;__sync_fetch_and_add(&bt_retries,1);}}
    if(action==74){__sync_fetch_and_add(&bt_writes,1);bt_last_write=raw;}
    if(action==75)__sync_fetch_and_add(&bt_is,1);
    if(action==76)__sync_fetch_and_add(&bt_st,1);
    if(action==77&&aux==7&&a[2]){const unsigned char *p=(const unsigned char *)a[2];
        if(p[0]=='A'&&p[1]=='T'&&p[2]=='#'&&p[3]=='P'&&p[5]=='\r'&&p[6]=='\n')
            power=p[4]=='1'?1:p[4]=='0'?-1:0;}
    bt_last_fd=fd;
    if(p_snprintf&&!__sync_lock_test_and_set(&bt_log_busy,1)){
        if(!bt_log_initialized){
            /* One previous bounded process trace; diagnostic start never erases boot evidence. */
            p_rename("/tmp/id6-bt-boot.log","/tmp/id6-bt-boot.previous.log");
            bt_log_initialized=1;bt_log_bytes=0;
            if(!write_file("/tmp/id6-bt-boot.log","",0)){bt_log_bytes=65536;bt_dropped++;}
        }
        char line[320];int n=p_snprintf(line,sizeof(line),
            "r43 mono_ms=%lu event=%u fd=%d on_before=%d worker=%d raw_result=%d errno=%d expected_bytes=%d power_command=%d retry=%d\n",
            monotonic_ms(),action,fd,on,bt_worker_state,action==74||action==72||action==79?raw:0,error,action==74?aux:0,power,retry);
        if(n>0&&(unsigned)n<sizeof(line)&&bt_log_bytes+(unsigned)n<=65536){
            int logfd=p_open("/tmp/id6-bt-boot.log",O_WRONLY|O_CREAT|O_APPEND|O_NOFOLLOW,0600);
            if(logfd>=0){ssize_t count=p_write(logfd,line,n);p_close(logfd);
                if(count>0)bt_log_bytes+=(unsigned)count;if(count!=n)bt_dropped++;}
            else bt_dropped++;
        }else bt_dropped++;
        __sync_lock_release(&bt_log_busy);
    }else __sync_fetch_and_add(&bt_dropped,1);
    /* ARM click adapter calls its pinned original bt::init only for return2,
     * after all trace locks are released. No global dlsym visibility assumption. */
    return retry?2:1;
}
static void export_bt_diagnostic(const char *directory){
    char path[640];
    append(path,sizeof(path),directory,"/bt-boot.log");copy_file("/tmp/id6-bt-boot.log",path,65536);
    append(path,sizeof(path),directory,"/bt-boot.previous.log");copy_file("/tmp/id6-bt-boot.previous.log",path,65536);
    if(p_opendir&&p_readdir&&p_closedir&&p_snprintf){
        char processes[4096];size_t used=0;DIR *d=p_opendir("/proc");unsigned scanned=0;
        if(d){struct dirent *entry;while(scanned<256&&(entry=p_readdir(d))){
            unsigned n=0;while(entry->d_name[n]>='0'&&entry->d_name[n]<='9'&&n<10)n++;
            if(!n||entry->d_name[n])continue;scanned++;
            char file[80],comm[32]={0};p_snprintf(file,sizeof(file),"/proc/%s/comm",entry->d_name);
            int fd=p_open(file,O_RDONLY|O_NOFOLLOW);ssize_t count=-1;
            if(fd>=0){count=p_read(fd,comm,31);p_close(fd);}
            if(count<=0)continue;comm[count]=0;
            for(ssize_t j=0;j<count;j++)if(comm[j]=='\n'||comm[j]=='\r')comm[j]=0;
            if(!equal(comm,"blink")&&!equal(comm,"lylinkapp"))continue;
            if(sizeof(processes)-used<100)break;
            int size=p_snprintf(processes+used,sizeof(processes)-used,"pid=%s comm=%s\n",entry->d_name,comm);
            if(size>0&&(size_t)size<sizeof(processes)-used)used+=size;
        }p_closedir(d);}
        if(!used){const char unavailable[]="No matching process observed in bounded /proc scan; not proof of absence.\n";
            memcpy(processes,unavailable,sizeof(unavailable)-1);used=sizeof(unavailable)-1;}
        append(path,sizeof(path),directory,"/bt-processes.txt");write_file(path,processes,used);
    }
    if(p_snprintf){char text[600];int n=p_snprintf(text,sizeof(text),
        "r43 BT startup diagnostics\nworker=%d\nfd=%d\nclicks=%u\nexplicit_retries=%u\nwrite_returns=%u\nlast_write_return=%d\nIS_handler=%u\nST_handler=%u\ndropped=%u\n"
        "wait_ms=10000; boot trace64KiB plus one previous; metadata only\n"
        "on_before is a pre-instruction snapshot; IS/ST counters are not phone pairing proof\n"
        "no UART node opened by diagnostic helper; no fake ON; no factory reset\n",
        bt_worker_state,bt_last_fd,bt_clicks,bt_retries,bt_writes,bt_last_write,bt_is,bt_st,bt_dropped);
        append(path,sizeof(path),directory,"/bt-startup-summary.txt");if(n>0&&(size_t)n<sizeof(text))write_file(path,text,n);}
}
