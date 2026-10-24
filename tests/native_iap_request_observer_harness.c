#define main unused_native_main
#include "native_id6_harness.c"
#undef main
int main(int argc,char **argv){
    assert(argc==2);root=argv[1];char path[2048];mapped(path,"/tmp");assert(!mkdir(path,0700));
    assert(init(lookup));capturing=1;
    FILE *f=test_fopen("/tmp/id6-events.log","wb");assert(f);fclose(f);
    uint32_t records[]={0x3150434c,2,7,4,0x3150434c,2,31,2,0x3150434c,3,0,0};
    f=test_fopen("/tmp/id6-location.bin","wb");assert(f);assert(fwrite(records,1,sizeof(records),f)==sizeof(records));fclose(f);
    sample_iap_requests();assert(location_observed_offset==48);sample_iap_requests();assert(location_observed_offset==48);
    f=test_fopen("/tmp/id6-events.log","rb");assert(f);char text[2048]={0};assert(fread(text,1,sizeof(text)-1,f)>0);fclose(f);
    assert(strstr(text,"mask=7 rate_raw=4")&&strstr(text,"mask=31 rate_raw=2")&&strstr(text,"kind=stop_dispatch"));
    assert(strstr(text,"observation_not_iphone_timestamp=1 tunnel_flag=unknown"));
    /* A partial metadata record is retried, not misparsed or skipped. */
    f=test_fopen("/tmp/id6-location.bin","ab");assert(f);assert(fwrite(records,1,8,f)==8);fclose(f);
    sample_iap_requests();assert(location_observed_offset==48);
    f=test_fopen("/tmp/id6-location.bin","ab");assert(f);assert(fwrite((char *)records+8,1,8,f)==8);fclose(f);
    sample_iap_requests();assert(location_observed_offset==64);
    capturing=0;location_observed_offset=0;sample_iap_requests();assert(!location_observed_offset);
    assert(!serial_device_opens);puts("NATIVE_IAP_REQUEST_OBSERVATION_BOUNDED_METADATA_OK");return 0;
}
