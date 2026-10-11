#include "../mods/carplay_speed_sender.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned sends; static int sink_result; static unsigned char saved[512];
static int sink(const unsigned char *p,unsigned n,unsigned session,void *u,unsigned flag) {
    assert(session==2&&u==(void *)0x1234&&flag==1&&n<=sizeof(saved));
    memcpy(saved,p,n); sends++; return sink_result;
}
static const unsigned char start[]={0x40,0x40,0,10,0xff,0xfa,0,4,0,4};
static const unsigned char stop[]={0x40,0x40,0,6,0xff,0xfc};
static int raw_calls;
static int vendor_raw(void *handle,const unsigned char *packet,unsigned length) {
    assert(handle==(void *)0x5678&&length>11&&packet[4]==0xff&&packet[5]==0xfb);
    raw_calls++; return 0;
}
static void connected(struct id6_speed_sender *s) {
    id6_speed_connect(s,sink,(void *)0x1234,2,1,ID6_PROOF_ALL);
    assert(id6_speed_request(s,start,sizeof(start))==0);
}
int main(void) {
    {
        const unsigned char ident[]={0x40,0x40,0,18,0x1d,1,0,6,0,6,0xaa,1,0,6,0,7,0xaa,0};
        unsigned char out[512]; size_t length;
        assert(id6_speed_identification(ident,sizeof(ident),out,sizeof(out),&length,15)==0);
        assert(length>sizeof(ident)&&out[4]==0x1d&&out[5]==1);
        assert(id6_speed_identification(ident,sizeof(ident),out,sizeof(out),&length,0)==ID6_SPEED_UNVERIFIED&&length==0);
        assert(id6_speed_identification(ident,sizeof(ident),out,19,&length,15)==ID6_SPEED_OVERFLOW&&length==0);
        assert(id6_speed_identification(ident,sizeof(ident),(unsigned char *)ident,sizeof(ident),&length,15)==ID6_SPEED_INVALID);
    }
    {
        struct id6_carplay_owner o; unsigned gen; int ret;
        id6_carplay_owner_init(&o);
        assert(id6_carplay_owner_ready(&o,0,vendor_raw,(void *)0x5678,1,31)==ID6_SPEED_INVALID);
        assert(id6_carplay_owner_ready(&o,7,vendor_raw,(void *)0x5678,1,30)==ID6_SPEED_UNVERIFIED);
        assert(!o.thread_id&&!o.vendor.handle);
        assert(id6_carplay_owner_ready(&o,7,vendor_raw,(void *)0x5678,1,31)==0);
        gen=o.vendor.sender.generation;
        assert(id6_carplay_owner_request(&o,8,start,sizeof(start))==ID6_SPEED_INVALID);
        assert(!o.vendor.sender.requested);
        assert(id6_carplay_owner_request(&o,7,start,sizeof(start))==0);
        {
            const unsigned char speed[]={0x43,0x55,36},rpm[]={0x43,0x5c,3,32};
            struct id6_vehicle_observation v={gen,800,5,0xd0,rpm,sizeof(rpm),'D',1};
            assert(id6_carplay_owner_vehicle(&o,7,&v)==ID6_SPEED_NOT_SPEED_FRAME);
            assert(!o.vendor.sender.count);
            v.payload=speed; v.length=sizeof(speed);
            assert(id6_carplay_owner_vehicle(&o,8,&v)==ID6_SPEED_INVALID);
            assert(id6_carplay_owner_vehicle(&o,7,&v)==0);
            assert(o.vendor.sender.samples[0].milli_mps==10000);
            v.gear_verified=0;
            assert(id6_carplay_owner_vehicle(&o,7,&v)==ID6_SPEED_UNVERIFIED);
            assert(!o.vendor.sender.count);
            v.gear_verified=1;v.ms=900;
            assert(id6_carplay_owner_vehicle(&o,7,&v)==0);
        }
        assert(id6_carplay_owner_sample(&o,8,gen,1000,36,'D')==ID6_SPEED_INVALID);
        assert(id6_carplay_owner_sample(&o,7,gen,1000,36,'D')==0);
        assert(id6_carplay_owner_tick(&o,8,1000,&ret)==ID6_SPEED_INVALID);
        assert(!o.attempts);
        assert(id6_carplay_owner_tick(&o,7,1000,&ret)==0&&o.attempts==1);
        assert(id6_carplay_owner_close(&o,8)==ID6_SPEED_INVALID);
        assert(o.vendor.sender.connected);
        assert(id6_carplay_owner_close(&o,7)==0&&!o.vendor.handle&&!o.thread_id);
        assert(id6_carplay_owner_ready(&o,8,vendor_raw,(void *)0x5678,1,31)==0);
        assert(!o.vendor.sender.requested);
        assert(id6_carplay_owner_sample(&o,8,gen,2000,36,'D')==ID6_SPEED_INVALID);
        assert(id6_carplay_owner_close(&o,8)==0);
        raw_calls=0;
    }
    struct id6_speed_sender s; unsigned char p[512]; size_t n; int raw; unsigned g,i;
    struct id6_speed_sample a[]={{17877092,0},{17877252,0}};
    const char golden[]="$PASCD,17877.092,C,P,0,2,0.00,0.000,0.16,0.000*54\r\n";
    assert(id6_speed_packet(a,2,'P',p,sizeof(p),&n)==0);
    assert(n==strlen(golden)+11&&!memcmp(p+10,golden,strlen(golden)+1));
    assert(p[0]==0x40&&p[1]==0x40&&p[4]==0xff&&p[5]==0xfb);
    assert(((unsigned)p[2]*256+p[3])==n&&((unsigned)p[6]*256+p[7])==n-6);
    assert(id6_speed_packet(a,2,'P',p,12,&n)==ID6_SPEED_OVERFLOW&&n==0);
    assert(id6_speed_packet(a,2,'?',p,sizeof(p),&n)==ID6_SPEED_INVALID);
    a[1].ms=a[0].ms; assert(id6_speed_packet(a,2,'P',p,sizeof(p),&n)==ID6_SPEED_INVALID);
    a[1].ms=a[0].ms+2001; assert(id6_speed_packet(a,2,'P',p,sizeof(p),&n)==ID6_SPEED_STALE);
    id6_speed_init(&s);
    assert(id6_speed_tick(&s,1000,&raw)==ID6_SPEED_DISCONNECTED);
    for (i=0;i<5;i++) {
        id6_speed_connect(&s,sink,(void *)0x1234,2,1,ID6_PROOF_ALL^(1u<<i));
        assert(id6_speed_request(&s,start,sizeof(start))==0);
        assert(id6_speed_sample(&s,s.generation,1000,36,'D')==ID6_SPEED_UNVERIFIED);
        assert(id6_speed_tick(&s,1000,&raw)==ID6_SPEED_UNVERIFIED);
    }
    assert(sends==0);
    connected(&s); g=s.generation;
    assert(id6_speed_sample(&s,g-1,1000,36,'D')==ID6_SPEED_INVALID);
    assert(id6_speed_sample(&s,g,1000,256,'D')==ID6_SPEED_INVALID);
    assert(id6_speed_sample(&s,g,1000,36,'?')==ID6_SPEED_INVALID);
    assert(id6_speed_sample(&s,g,1000,36,'D')==0);
    assert(s.samples[0].milli_mps==10000);
    assert(id6_speed_sample(&s,g,1000,36,'D')==ID6_SPEED_INVALID);
    assert(id6_speed_tick(&s,1000,&raw)==0&&sends==1&&raw==0&&s.count==0);
    assert(strstr((char *)saved+10,",D,0,1,0.00,10.000*"));
    assert(id6_speed_tick(&s,1000,&raw)==ID6_SPEED_NO_SAMPLE);
    assert(id6_speed_sample(&s,g,1100,18,'R')==0);
    assert(id6_speed_tick(&s,1100,&raw)==ID6_SPEED_RATE_LIMIT);
    sink_result=-7;
    assert(id6_speed_tick(&s,2000,&raw)==ID6_SPEED_TRANSPORT_FAILED&&raw==-7&&sends==2);
    assert(id6_speed_tick(&s,3000,&raw)==ID6_SPEED_NO_SAMPLE);
    assert(id6_speed_sample(&s,g,2100,0,'P')==0);
    assert(id6_speed_tick(&s,5000,&raw)==ID6_SPEED_STALE&&s.count==0);
    connected(&s);
    for (i=1;i<=30;i++) assert(id6_speed_sample(&s,s.generation,i*10,1,'D')==0);
    assert(s.count==16&&s.samples[0].ms==150);
    assert(id6_speed_sample(&s,s.generation,400,1,'R')==0&&s.count==1);
    assert(id6_speed_request(&s,stop,sizeof(stop))==ID6_SPEED_NOT_REQUESTED&&s.count==0);
    assert(id6_speed_sample(&s,s.generation,500,1,'D')==ID6_SPEED_NOT_REQUESTED);
    assert(id6_speed_request(&s,start,sizeof(start))==0);
    p[0]=0;
    assert(id6_speed_request(&s,p,10)==ID6_SPEED_INVALID&&!s.requested);
    assert(id6_speed_request(&s,start,sizeof(start))==0);
    id6_speed_disconnect(&s);
    assert(!s.transport&&!s.requested&&!s.count&&s.generation>g);
    id6_speed_connect(&s,sink,(void *)0x1234,2,1,31);
    assert(!s.requested&&!s.count);
    assert(id6_speed_sample(&s,g,600,1,'D')==ID6_SPEED_INVALID);
    {
        struct id6_vendor_speed v;
        id6_vendor_speed_init(&v);
        assert(id6_vendor_speed_bind(&v,vendor_raw,(void *)0x5678,2,30)==ID6_SPEED_UNVERIFIED);
        assert(!v.sender.connected&&!v.handle);
        assert(id6_vendor_speed_bind(&v,0,(void *)0x5678,2,31)==ID6_SPEED_UNVERIFIED);
        assert(id6_vendor_speed_bind(&v,vendor_raw,0,2,31)==ID6_SPEED_UNVERIFIED);
        assert(id6_vendor_speed_bind(&v,vendor_raw,(void *)0x5678,2,31)==0);
        assert(id6_speed_request(&v.sender,start,sizeof(start))==0);
        assert(id6_speed_sample(&v.sender,v.sender.generation,1000,36,'D')==0);
        assert(id6_speed_tick(&v.sender,1000,&raw)==0&&raw_calls==1);
        id6_vendor_speed_unbind(&v);
        assert(!v.handle&&!v.send_raw&&!v.sender.transport);
        assert(id6_speed_tick(&v.sender,2000,&raw)==ID6_SPEED_DISCONNECTED&&raw_calls==1);
    }
    puts("NATIVE_SPEED_SENDER_CORE_OK");
    return 0;
}
