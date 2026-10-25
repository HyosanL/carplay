/* Immutable, separately numbered USB tunnel sessions. No unlink, recursive
 * deletion, shell, or overwrite of a pre-existing unrelated directory.
 * 64 matching names/volume, <=10MiB/archive; full/unknown/incomplete data is
 * preserved, not silently rotated. Live recorder remains independently capped.
 */
#define TUNNEL_ARCHIVE_LIMIT 64u
#define TUNNEL_ARCHIVE_BYTES 10485760u
struct tunnel_archive_target {char mount[512],directory[600];unsigned generation;};
static struct tunnel_archive_target tunnel_archive_targets[4];
static const char *tunnel_archive_prefix="ID6-TUNNEL-";

static unsigned tunnel_archive_number(const char *name){
    if(!prefix(name,tunnel_archive_prefix)||length(name)!=17)return 0;
    unsigned value=0;for(unsigned i=11;i<17;i++){if(name[i]<'0'||name[i]>'9')return 0;value=value*10u+(unsigned)(name[i]-'0');}
    return value;
}
static int tunnel_exact_file(const char *path,const char *value){
    int fd=p_open(path,O_RDONLY|O_NOFOLLOW);if(fd<0)return 0;
    char data[200]={0};ssize_t n=p_read(fd,data,sizeof(data)-1);int ok=p_close(fd)==0;
    return ok&&n==(ssize_t)length(value)&&equal(data,value);
}
static int tunnel_sync_directory(const char *dir){
    int fd=p_open(dir,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);if(fd<0)return 0;
    int ok=p_sync&&p_sync(fd)==0;if(p_close(fd))ok=0;return ok;
}
/* Only scan the one flat directory. Every entry must be a no-follow seekable
 * file; symlinks/subdirectories/too many or oversized files fail closed. */
static int tunnel_archive_size(const char *dir){
    if(!p_lseek||!p_opendir||!p_readdir||!p_closedir)return 0;
    int check=p_open(dir,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);if(check<0)return 0;p_close(check);
    DIR *d=p_opendir(dir);if(!d)return 0;struct dirent *ent;unsigned entries=0,total=0;int ok=1;
    while((ent=p_readdir(d))){
        if(equal(ent->d_name,".")||equal(ent->d_name,".."))continue;
        if(++entries>128){ok=0;break;}
        char path[640];if(!append(path,sizeof(path),dir,"/")||!append(path,sizeof(path),path,ent->d_name)){ok=0;break;}
        int fd=p_open(path,O_RDONLY|O_NOFOLLOW);if(fd<0){ok=0;break;}
        /* A directory must never be accepted just because its fs permits seek. */
        int sub=p_open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
        if(sub>=0){p_close(sub);p_close(fd);ok=0;break;}
        off_t bytes=p_lseek(fd,0,SEEK_END);p_close(fd);
        if(bytes<0||(unsigned long)bytes>TUNNEL_ARCHIVE_BYTES-total){ok=0;break;}
        total+=(unsigned)bytes;
    }p_closedir(d);return ok;
}
static int export_tunnel_archive_attempt(const char *mount,int reclaim){
    if(!allowed(mount)||!p_snprintf||!p_sync||!p_opendir||!p_readdir||!p_closedir||!tunnel_generation)return 0;
    struct tunnel_archive_target *target=0;
    for(unsigned i=0;i<4;i++)if(equal(tunnel_archive_targets[i].mount,mount)){target=&tunnel_archive_targets[i];break;}
    if(!target)for(unsigned i=0;i<4;i++)if(!tunnel_archive_targets[i].mount[0]){target=&tunnel_archive_targets[i];break;}
    if(!target||length(mount)>=sizeof(target->mount))return 0;
    char identity[160];int n=p_snprintf(identity,sizeof(identity),"ID6-TUNNEL-ARCHIVE-v1\ngeneration=%u\nbegin_mono_ms=%lu\n",tunnel_generation,tunnel_begin_ms);
    if(n<=0||(size_t)n>=sizeof(identity))return 0;
    if(target->generation!=tunnel_generation){
        /* Numeric names, including foreign/incomplete ones, reserve their slots.
         * New names continue above the highest one even after a process reboot. */
        int root=p_open(mount,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);if(root<0)return 0;p_close(root);
        DIR *d=p_opendir(mount);if(!d)return 0;struct dirent *ent;unsigned count=0,highest=0,scanned=0;
        while((ent=p_readdir(d))){if(++scanned>4096){p_closedir(d);return 0;}
            unsigned number=tunnel_archive_number(ent->d_name);if(number){count++;if(number>highest)highest=number;}}
        p_closedir(d);if(count>=TUNNEL_ARCHIVE_LIMIT||highest>=999999)return 0;
        char dir[600];int fresh=0;
        for(unsigned attempt=0;attempt<8&&highest<999999;attempt++){
            n=p_snprintf(dir,sizeof(dir),"%s/ID6-TUNNEL-%06u",mount,++highest);
            if(n<=0||(size_t)n>=sizeof(dir))return 0;
            if(p_mkdir(dir,0700)==0){fresh=1;break;}
        }if(!fresh)return 0;
        append(target->mount,sizeof(target->mount),mount,"");append(target->directory,sizeof(target->directory),dir,"");
        target->generation=tunnel_generation;
        char path[640];append(path,sizeof(path),dir,"/.id6-tunnel-owned");
        if(!write_file(path,identity,length(identity)))return 0;
    }
    const char *dir=target->directory;char path[640];
    int fd=p_open(dir,O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if(fd<0){
        /* A replacement USB can reuse the same mount name. Its empty root
         * does not contain our old in-RAM target. Claim a NEW exclusive slot
         * once; never overwrite an existing/symlinked cached destination. */
        if(reclaim&&p_errno&&*p_errno()==2){target->generation=0;return export_tunnel_archive_attempt(mount,0);}
        return 0;
    }p_close(fd);
    append(path,sizeof(path),dir,"/.id6-tunnel-owned");if(!tunnel_exact_file(path,identity))return 0;
    append(path,sizeof(path),dir,"/COMPLETE");
    if(tunnel_exact_file(path,identity))return tunnel_sync_directory(dir); /* immutable, idempotent retry */
    /* A hostile/foreign COMPLETE marker is not an invitation to overwrite it. */
    fd=p_open(path,O_RDONLY|O_NOFOLLOW);if(fd>=0){p_close(fd);return 0;}
    if(!p_errno||*p_errno()!=2)return 0; /* only ENOENT permits new completion */
    if(!tunnel_archive_size(dir)||!export_contents(dir,1))return 0;
    /* Re-copy all required evidence with checked short-write/fsync results.
     * Optional absent device inventories are not fabricated as actual signals. */
    const char *src[]={"/tmp/id6-events.log","/tmp/id6-rx.log","/tmp/id6-location.bin","/tmp/id6-location.status",
        "/tmp/id6-tunnel.txt","/tmp/id6-tunnel-iap-before.bin","/tmp/id6-tunnel-before.status"};
    const char *dst[]={"/id6-events.log","/id6-rx.log","/iap2-location.bin","/iap2-location-status.txt",
        "/tunnel-session.txt","/tunnel-iap-before.bin","/tunnel-before-status.txt"};
    const unsigned cap[]={4194304,4194304,22528,4096,4096,22528,4096};
    for(unsigned i=0;i<7;i++){append(path,sizeof(path),dir,dst[i]);if(!copy_file(src[i],path,cap[i]))return 0;}
    append(path,sizeof(path),dir,"/tunnel-signals.tsv");fd=p_open(path,O_RDONLY|O_NOFOLLOW);
    if(fd<0)return 0;off_t size=p_lseek(fd,0,SEEK_END);p_close(fd);if(size<=0)return 0;
    if(!tunnel_archive_size(dir))return 0;
    append(path,sizeof(path),dir,"/COMPLETE.pending");if(!write_file(path,identity,length(identity)))return 0;
    char completed[640];append(completed,sizeof(completed),dir,"/COMPLETE");
    if(p_rename(path,completed)!=0||!tunnel_sync_directory(dir))return 0;
    return 1;
}
static int export_tunnel_archive(const char *mount){return export_tunnel_archive_attempt(mount,1);}
