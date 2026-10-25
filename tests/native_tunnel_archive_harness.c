#define main unused_native_main
#include "native_id6_harness.c"
#undef main
static int fail_archive_write;
static ssize_t archive_write(int fd,const void *p,size_t n){
    char link[64],name[4096];snprintf(link,sizeof(link),"/proc/self/fd/%d",fd);ssize_t z=readlink(link,name,sizeof(name)-1);
    if(z>0){name[z]=0;if(fail_archive_write&&strstr(name,"/ID6-TUNNEL-")&&strstr(name,"/id6-rx.log"))return -1;}
    return write(fd,p,n);
}
static void file(const char *path,const char *text){assert(write_file(path,text,strlen(text)));}
static void check_file(const char *path,const char *text){FILE *f=test_fopen(path,"rb");assert(f);char b[2048]={0};assert(fread(b,1,sizeof(b)-1,f)==strlen(text));fclose(f);assert(!strcmp(b,text));}
static int exists(const char *path){char p[2048];mapped(p,path);return access(p,F_OK)==0;}
static void latest(unsigned gen){
    char value[80];tunnel_generation=gen;tunnel_begin_ms=1000+gen;tunnel_end_ms=2000+gen;tunnel_mode=3;tunnel_exported=0;
    snprintf(value,sizeof(value),"session=%u\n",gen);file("/tmp/id6-rx.log",value);file("/tmp/id6-events.log",value);tunnel_metadata();
}
int main(int argc,char **argv){
    assert(argc==2);root=argv[1];char p[2048];
    const char *dirs[]={"/tmp","/proc","/mnt","/mnt/usb1","/mnt/usb2","/mnt/usb3","/sys"};
    for(unsigned i=0;i<sizeof(dirs)/sizeof(dirs[0]);i++){mapped(p,dirs[i]);assert(!mkdir(p,0700));}
    assert(init(lookup));p_write=archive_write;
    file("/proc/mounts","/dev/sda1 /mnt/usb1 vfat rw 0 0\n");
    file("/tmp/id6-location.bin","metadata");file("/tmp/id6-location.status","fixture");
    file("/tmp/id6-tunnel-iap-before.bin","before");file("/tmp/id6-tunnel-before.status","fixture");
    /* Ten consecutive captures remain separate and byte-identical after later
     * captures, ordinary latest-snapshot exports and repeated stop/export. */
    for(unsigned i=1;i<=10;i++){latest(i);export_logs();assert(tunnel_exported);}
    for(unsigned i=1;i<=10;i++){
        char name[160],value[80];snprintf(name,sizeof(name),"/mnt/usb1/ID6-TUNNEL-%06u/id6-rx.log",i);
        snprintf(value,sizeof(value),"session=%u\n",i);check_file(name,value);
        snprintf(name,sizeof(name),"/mnt/usb1/ID6-TUNNEL-%06u/COMPLETE",i);assert(exists(name));
    }
    export_logs();assert(!exists("/mnt/usb1/ID6-TUNNEL-000011"));
    file("/tmp/id6-rx.log","mutated latest must not change archive");export_logs();
    check_file("/mnt/usb1/ID6-TUNNEL-000010/id6-rx.log","session=10\n");
    /* Partial USB failure is not COMPLETE, does not unlock the next capture,
     * and retries the same claimed directory instead of adding duplicates. */
    latest(11);fail_archive_write=1;export_logs();assert(!tunnel_exported);
    assert(!exists("/mnt/usb1/ID6-TUNNEL-000011/COMPLETE"));
    assert(!id6_native(1,0,lookup));assert(!capturing&&tunnel_generation==11);
    fail_archive_write=0;export_logs();assert(tunnel_exported&&exists("/mnt/usb1/ID6-TUNNEL-000011/COMPLETE"));
    assert(!exists("/mnt/usb1/ID6-TUNNEL-000012"));
    /* Process reboot loses only the in-RAM target cache. USB numbering continues
     * above every existing/foreign/incomplete numeric name, never truncates. */
    memset(tunnel_archive_targets,0,sizeof(tunnel_archive_targets));latest(1);export_logs();assert(tunnel_exported);
    check_file("/mnt/usb1/ID6-TUNNEL-000012/id6-rx.log","session=1\n");
    mapped(p,"/mnt/usb1/ID6-TUNNEL-000020");assert(!mkdir(p,0700));file("/mnt/usb1/ID6-TUNNEL-000020/personal.txt","keep");
    latest(2);export_logs();assert(tunnel_exported&&exists("/mnt/usb1/ID6-TUNNEL-000021/COMPLETE"));
    check_file("/mnt/usb1/ID6-TUNNEL-000020/personal.txt","keep");
    /* Cap is fail-closed, not destructive rotation. Retry/new USB stays usable. */
    for(unsigned i=22;i<=71;i++){char name[160];snprintf(name,sizeof(name),"/mnt/usb1/ID6-TUNNEL-%06u",i);mapped(p,name);assert(!mkdir(p,0700));}
    latest(3);export_logs();assert(!tunnel_exported&&!exists("/mnt/usb1/ID6-TUNNEL-000072"));
    check_file("/mnt/usb1/ID6-TUNNEL-000001/id6-rx.log","session=1\n");
    assert(export_tunnel_archive("/mnt/usb2"));assert(exists("/mnt/usb2/ID6-TUNNEL-000001/COMPLETE"));
    /* Foreign symlink reserves its name; we neither follow nor overwrite it. */
    char outside[2048];mapped(outside,"/tmp/protected");assert(!mkdir(outside,0700));file("/tmp/protected/keep.txt","unchanged");
    mapped(p,"/mnt/usb3/ID6-TUNNEL-000001");assert(!symlink(outside,p));
    assert(export_tunnel_archive("/mnt/usb3"));assert(exists("/mnt/usb3/ID6-TUNNEL-000002/COMPLETE"));
    check_file("/tmp/protected/keep.txt","unchanged");
    /* Incomplete archives are not marked complete through a symlink, nested
     * folder, or oversized injected file; unrelated content is never removed. */
    latest(4);fail_archive_write=1;assert(!export_tunnel_archive("/mnt/usb3"));fail_archive_write=0;
    mapped(p,"/mnt/usb3/ID6-TUNNEL-000003/foreign-link");assert(!symlink(outside,p));
    assert(!export_tunnel_archive("/mnt/usb3"));check_file("/tmp/protected/keep.txt","unchanged");assert(!unlink(p));
    mapped(p,"/mnt/usb3/ID6-TUNNEL-000003/nested");assert(!mkdir(p,0700));assert(!export_tunnel_archive("/mnt/usb3"));assert(!rmdir(p));
    FILE *large=test_fopen("/mnt/usb3/ID6-TUNNEL-000003/too-large","wb");assert(large);
    assert(!ftruncate(fileno(large),TUNNEL_ARCHIVE_BYTES+1));fclose(large);assert(!export_tunnel_archive("/mnt/usb3"));
    mapped(p,"/mnt/usb3/ID6-TUNNEL-000003/too-large");assert(!unlink(p));
    /* A 64-bit file size must not wrap through unsigned long on ARM32. */
    large=test_fopen("/mnt/usb3/ID6-TUNNEL-000003/too-large","wb");assert(large);
    assert(!ftruncate(fileno(large),((off_t)1<<32)+1));fclose(large);assert(!export_tunnel_archive("/mnt/usb3"));assert(!unlink(p));
    assert(export_tunnel_archive("/mnt/usb3"));
    /* A different empty USB can be inserted at the same mount name after a
     * partial write. Reclaim on the new volume, preserve the old incomplete. */
    latest(5);fail_archive_write=1;assert(!export_tunnel_archive("/mnt/usb2"));fail_archive_write=0;
    assert(!test_rename("/mnt/usb2","/tmp/old-usb2"));mapped(p,"/mnt/usb2");assert(!mkdir(p,0700));
    assert(export_tunnel_archive("/mnt/usb2"));assert(exists("/mnt/usb2/ID6-TUNNEL-000001/COMPLETE"));
    assert(!exists("/tmp/old-usb2/ID6-TUNNEL-000002/COMPLETE"));
    assert(!export_tunnel_archive("/tmp"));assert(!serial_device_opens);
    puts("NATIVE_TUNNEL_MULTI_ARCHIVE_TEN_RETRY_REBOOT_CAP_NO_DELETE_OK");return 0;
}
