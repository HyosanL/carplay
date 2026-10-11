#include "carplay_speed_sender.h"

struct writer { unsigned char *p; size_t n, cap; int bad; };
/* No compiler division runtime/libc dependency on the vendor ARM system. */
static uint32_t divide(uint32_t n, uint32_t d) {
    uint32_t q=0,r=0; unsigned bit=32;
    while (bit) {
        --bit; r=(r<<1)|((n>>bit)&1u);
        if (r>=d) { r-=d; q|=1u<<bit; }
    }
    return q;
}
static void ch(struct writer *w, unsigned c) {
    if (w->n >= w->cap) { w->bad=1; return; }
    w->p[w->n++]=(unsigned char)c;
}
static void text(struct writer *w, const char *s) { while (*s) ch(w,(unsigned)*s++); }
static void number(struct writer *w, uint32_t n, unsigned pad) {
    char b[10]; unsigned k=0;
    do { uint32_t q=divide(n,10); b[k++]=(char)('0'+n-q*10); n=q; } while (n);
    while (pad>k) { ch(w,'0'); --pad; }
    while (k) ch(w,(unsigned)b[--k]);
}
static unsigned be16(const unsigned char *p) { return ((unsigned)p[0]<<8)|p[1]; }
static void put16(unsigned char *p, unsigned v) { p[0]=(unsigned char)(v>>8); p[1]=(unsigned char)v; }
static int valid_gear(char g) { return g=='P'||g=='R'||g=='N'||g=='D'; }
void id6_speed_init(struct id6_speed_sender *s) {
    unsigned char *p=(unsigned char *)s; size_t i;
    for (i=0;i<sizeof(*s);i++) p[i]=0;
}
void id6_speed_disconnect(struct id6_speed_sender *s) {
    uint32_t g=s->generation+1;
    id6_speed_init(s); s->generation=g;
}
void id6_speed_connect(struct id6_speed_sender *s, id6_speed_transport cb, void *u,
                       unsigned session, unsigned flag, uint32_t proofs) {
    id6_speed_disconnect(s);
    if (session>255) return;
    s->connected=1; s->transport=cb; s->userdata=u;
    s->session_byte=session; s->flag=flag; s->proofs=proofs;
}
int id6_speed_request(struct id6_speed_sender *s, const unsigned char *p, size_t n) {
    size_t pos; unsigned mask=0;
    if (!s->connected) return ID6_SPEED_DISCONNECTED;
    /* Any bad control packet revokes, never preserves a previous START. */
    if (!p||n<6||n>ID6_SPEED_PACKET||p[0]!=0x40||p[1]!=0x40||be16(p+2)!=n) {
        s->requested=0; s->count=0; return ID6_SPEED_INVALID;
    }
    if (be16(p+4)==0xfffc) {
        s->requested=0; s->count=0; s->have_attempt=0;
        return n==6 ? ID6_SPEED_NOT_REQUESTED : ID6_SPEED_INVALID;
    }
    if (be16(p+4)!=0xfffa) return ID6_SPEED_NOT_REQUESTED;
    s->requested=0; s->count=0; s->have_attempt=0;
    for (pos=6;pos<n;) {
        unsigned len,id;
        if (n-pos<4) return ID6_SPEED_INVALID;
        len=be16(p+pos); id=be16(p+pos+2);
        if (len<4||len>n-pos) return ID6_SPEED_INVALID;
        if (id==4) { if (len!=4) return ID6_SPEED_INVALID; mask=1; }
        pos+=len;
    }
    s->requested=mask;
    return mask ? ID6_SPEED_ATTEMPTED : ID6_SPEED_NOT_REQUESTED;
}
int id6_speed_sample(struct id6_speed_sender *s, uint32_t generation,
                     uint32_t ms, unsigned kmh, char gear) {
    unsigned i;
    if (!s->connected) return ID6_SPEED_DISCONNECTED;
    if (generation!=s->generation) return ID6_SPEED_INVALID;
    if (!valid_gear(gear)||kmh>255) { s->count=0; return ID6_SPEED_INVALID; }
    if (s->have_last&&ms<=s->last_ms) return ID6_SPEED_INVALID;
    /* CAN raw units are NOT deemed verified just by calling this function. */
    if (s->proofs!=ID6_PROOF_ALL||!s->transport) return ID6_SPEED_UNVERIFIED;
    if (!s->requested) return ID6_SPEED_NOT_REQUESTED;
    if (s->count&&gear!=s->gear) s->count=0;
    if (s->count==ID6_SPEED_SAMPLES) {
        for (i=1;i<s->count;i++) s->samples[i-1]=s->samples[i];
        --s->count;
    }
    s->samples[s->count].ms=ms;
    /* rounded km/h -> m/s with three decimals; no floating point locale */
    s->samples[s->count++].milli_mps=divide(kmh*2500u+4u,9u);
    s->gear=gear; s->last_ms=ms; s->have_last=1;
    return ID6_SPEED_ATTEMPTED;
}
int id6_speed_packet(const struct id6_speed_sample *a, unsigned count, char gear,
                     unsigned char *p, size_t cap, size_t *out) {
    struct writer w; unsigned i,x=0; size_t j; const char hex[]="0123456789ABCDEF";
    if (out) *out=0;
    if (!a||!p||!out||!count||count>ID6_SPEED_SAMPLES||!valid_gear(gear)||cap<12)
        return ID6_SPEED_INVALID;
    w.p=p; w.n=10; w.cap=cap; w.bad=0;
    ch(&w,'$'); text(&w,"PASCD,"); number(&w,divide(a[0].ms,1000u),1);
    ch(&w,'.'); number(&w,a[0].ms-divide(a[0].ms,1000u)*1000u,3);
    text(&w,",C,"); ch(&w,(unsigned)gear); text(&w,",0,"); number(&w,count,1);
    for (i=0;i<count;i++) {
        uint32_t delta;
        if (a[i].ms<a[0].ms||(i&&a[i].ms<=a[i-1].ms)||a[i].milli_mps>70834u)
            return ID6_SPEED_INVALID;
        delta=a[i].ms-a[0].ms;
        if (delta>2000u) return ID6_SPEED_STALE;
        /* Offset to hundredths, nearest with carry. */
        delta=divide(delta+5u,10u);
        ch(&w,','); number(&w,divide(delta,100u),1); ch(&w,'.'); number(&w,delta-divide(delta,100u)*100u,2);
        ch(&w,','); number(&w,divide(a[i].milli_mps,1000u),1);
        ch(&w,'.'); number(&w,a[i].milli_mps-divide(a[i].milli_mps,1000u)*1000u,3);
    }
    if (w.bad) return ID6_SPEED_OVERFLOW;
    for (j=11;j<w.n;j++) x^=p[j];
    ch(&w,'*'); ch(&w,(unsigned)hex[x>>4]); ch(&w,(unsigned)hex[x&15]);
    ch(&w,'\r'); ch(&w,'\n'); ch(&w,0);
    if (w.bad||w.n>65535u) return ID6_SPEED_OVERFLOW;
    p[0]=p[1]=0x40; put16(p+2,(unsigned)w.n); put16(p+4,0xfffb);
    put16(p+6,(unsigned)w.n-6); put16(p+8,0);
    *out=w.n;
    return ID6_SPEED_ATTEMPTED;
}
int id6_speed_tick(struct id6_speed_sender *s, uint32_t now, int *raw) {
    unsigned char p[ID6_SPEED_PACKET]; size_t len; unsigned first=0,i; int r;
    if (raw) *raw=0;
    if (!s->connected) return ID6_SPEED_DISCONNECTED;
    if (s->proofs!=ID6_PROOF_ALL||!s->transport) return ID6_SPEED_UNVERIFIED;
    if (!s->requested) return ID6_SPEED_NOT_REQUESTED;
    if (!s->count) return ID6_SPEED_NO_SAMPLE;
    if (now<s->last_ms||now-s->last_ms>2000u) { s->count=0; return ID6_SPEED_STALE; }
    if (s->have_attempt&&(now<s->attempt_ms||now-s->attempt_ms<1000u)) return ID6_SPEED_RATE_LIMIT;
    while (first<s->count&&now-s->samples[first].ms>2000u) ++first;
    for (i=first;i<s->count;i++) s->samples[i-first]=s->samples[i];
    s->count-=first;
    r=id6_speed_packet(s->samples,s->count,s->gear,p,sizeof(p),&len);
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    s->attempt_ms=now; s->have_attempt=1;
    r=s->transport(p,(unsigned)len,s->session_byte,s->userdata,s->flag);
    /* Do not replay data after failure; next genuine sample is required. */
    s->count=0;
    if (raw) *raw=r;
    return r<0 ? ID6_SPEED_TRANSPORT_FAILED : ID6_SPEED_ATTEMPTED;
}

static int vendor_send(const unsigned char *p,unsigned n,unsigned session,void *u,unsigned flag) {
    struct id6_vendor_speed *v=(struct id6_vendor_speed *)u;
    /* Original raw API obtains its own session byte and uses stack flag0.
     * The session proof/binding must refer to THIS handle, not a Bluetooth link.
     */
    (void)session; (void)flag;
    if (!v||!v->send_raw||!v->handle) return -1;
    return v->send_raw(v->handle,p,n);
}
void id6_vendor_speed_init(struct id6_vendor_speed *v) {
    id6_speed_init(&v->sender); v->send_raw=0; v->handle=0;
}
void id6_vendor_speed_unbind(struct id6_vendor_speed *v) {
    id6_speed_disconnect(&v->sender); v->send_raw=0; v->handle=0;
}
int id6_vendor_speed_bind(struct id6_vendor_speed *v,id6_vendor_raw_send fn,
                          void *handle,unsigned session,uint32_t proofs) {
    id6_vendor_speed_unbind(v);
    if (!fn||!handle||session>255||proofs!=ID6_PROOF_ALL) return ID6_SPEED_UNVERIFIED;
    v->send_raw=fn; v->handle=handle;
    id6_speed_connect(&v->sender,vendor_send,v,session,0,proofs);
    return ID6_SPEED_ATTEMPTED;
}

void id6_carplay_owner_init(struct id6_carplay_owner *o) {
    id6_vendor_speed_init(&o->vendor);
    o->thread_id=0; o->requests=0; o->attempts=0; o->errors=0;
}
static int owner_check(struct id6_carplay_owner *o,uintptr_t thread_id) {
    if (!o||!thread_id||!o->thread_id) return ID6_SPEED_DISCONNECTED;
    /* Counter update must also be serialized: wrong-thread calls do not mutate. */
    if (thread_id!=o->thread_id) return ID6_SPEED_INVALID;
    return ID6_SPEED_ATTEMPTED;
}
int id6_carplay_owner_ready(struct id6_carplay_owner *o,uintptr_t thread_id,
                            id6_vendor_raw_send fn,void *object,
                            unsigned session,uint32_t proofs) {
    int r;
    if (!o||!thread_id) return ID6_SPEED_INVALID;
    if (o->thread_id && o->thread_id!=thread_id) return ID6_SPEED_INVALID;
    r=id6_vendor_speed_bind(&o->vendor,fn,object,session,proofs);
    o->thread_id=r==ID6_SPEED_ATTEMPTED ? thread_id : 0;
    if (r!=ID6_SPEED_ATTEMPTED) o->errors++;
    return r;
}
int id6_carplay_owner_request(struct id6_carplay_owner *o,uintptr_t thread_id,
                              const unsigned char *p,size_t n) {
    int r=owner_check(o,thread_id);
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    o->requests++;
    return id6_speed_request(&o->vendor.sender,p,n);
}
int id6_carplay_owner_sample(struct id6_carplay_owner *o,uintptr_t thread_id,
                             uint32_t generation,uint32_t ms,unsigned kmh,char gear) {
    int r=owner_check(o,thread_id);
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    return id6_speed_sample(&o->vendor.sender,generation,ms,kmh,gear);
}
int id6_carplay_owner_tick(struct id6_carplay_owner *o,uintptr_t thread_id,
                           uint32_t ms,int *raw_return) {
    int r=owner_check(o,thread_id);
    if (raw_return) *raw_return=0;
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    r=id6_speed_tick(&o->vendor.sender,ms,raw_return);
    if (r==ID6_SPEED_ATTEMPTED||r==ID6_SPEED_TRANSPORT_FAILED) o->attempts++;
    if (r==ID6_SPEED_TRANSPORT_FAILED) o->errors++;
    return r;
}
int id6_carplay_owner_close(struct id6_carplay_owner *o,uintptr_t thread_id) {
    int r=owner_check(o,thread_id);
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    id6_vendor_speed_unbind(&o->vendor); o->thread_id=0;
    return ID6_SPEED_ATTEMPTED;
}

int id6_carplay_owner_vehicle(struct id6_carplay_owner *o,uintptr_t thread_id,
                              const struct id6_vehicle_observation *v) {
    int r=owner_check(o,thread_id);
    if (r!=ID6_SPEED_ATTEMPTED) return r;
    if (!v) return ID6_SPEED_INVALID;
    if (v->generation!=o->vendor.sender.generation) return ID6_SPEED_INVALID;
    if (v->channel!=5||v->type!=0xd0) return ID6_SPEED_NOT_SPEED_FRAME;
    if (!v->payload||v->length<2) return ID6_SPEED_INVALID;
    if (v->payload[0]!=0x43||v->payload[1]!=0x55) return ID6_SPEED_NOT_SPEED_FRAME;
    /* Bad speed/direction invalidates pending samples: no old D packet after
     * current direction becomes unknown. Never infer gear from RPM or camera.
     */
    if (v->length!=3||v->gear_verified!=1||!valid_gear(v->gear)) {
        o->vendor.sender.count=0;
        return v->gear_verified!=1 ? ID6_SPEED_UNVERIFIED : ID6_SPEED_INVALID;
    }
    return id6_carplay_owner_sample(o,thread_id,v->generation,v->ms,
                                    v->payload[2],v->gear);
}

static void set_be16(unsigned char *p,unsigned n) { p[0]=(unsigned char)(n>>8); p[1]=(unsigned char)n; }
static int contains_message(const unsigned char *p,size_t n,unsigned id) {
    size_t at;
    for (at=0;at<n;at+=2) if (be16(p+at)==id) return 1;
    return 0;
}
int id6_speed_identification(const unsigned char *in,size_t n,
                              unsigned char *out,size_t cap,size_t *length,uint32_t proofs) {
    const char name[]="VehicleSpeed";
    size_t at,k,need=n,pos=6; unsigned seen=0,tl,id,extra,added;
    unsigned required[2]={0xfffa,0xfffc};
    if (length) *length=0;
    if (!in||!out||!length||n<6||n>4096||cap>4096) return ID6_SPEED_INVALID;
    if (proofs!=(ID6_PROOF_ALL^ID6_PROOF_SPEED_ADVERTISED)) return ID6_SPEED_UNVERIFIED;
    if ((uintptr_t)out>=(uintptr_t)in ? (uintptr_t)out-(uintptr_t)in<n :
            (uintptr_t)in-(uintptr_t)out<cap) return ID6_SPEED_INVALID;
    if (in[0]!=0x40||in[1]!=0x40||be16(in+2)!=n||be16(in+4)!=0x1d01)
        return ID6_SPEED_INVALID;
    for (at=6;at<n;at+=tl) {
        if (n-at<4) return ID6_SPEED_INVALID;
        tl=be16(in+at); id=be16(in+at+2);
        if (tl<4||tl>n-at||id==22) return ID6_SPEED_INVALID;
        if (id==6||id==7) {
            unsigned bit=id==6?1u:2u;
            if (seen&bit||(tl-4)%2) return ID6_SPEED_INVALID;
            seen|=bit;
            if (id==6) need+=contains_message(in+at+4,tl-4,0xfffb)?0:2;
            else for (k=0;k<2;k++) need+=contains_message(in+at+4,tl-4,required[k])?0:2;
        }
    }
    if (seen!=3) return ID6_SPEED_INVALID;
    /* group22: component id0/u16, name1/NUL, supported speed20/empty.
     * Deliberately no GPS17/18, gyro/heading, transport or other vehicle claims.
     */
    need+=4+6+4+sizeof(name)+4;
    if (need>cap||need>4096) return ID6_SPEED_OVERFLOW;
    for (k=0;k<6;k++) out[k]=in[k];
    for (at=6;at<n;at+=tl) {
        tl=be16(in+at); id=be16(in+at+2); extra=0;
        if (id==6) extra=contains_message(in+at+4,tl-4,0xfffb)?0:2;
        else if (id==7) for (k=0;k<2;k++) extra+=contains_message(in+at+4,tl-4,required[k])?0:2;
        for (k=0;k<tl;k++) out[pos+k]=in[at+k];
        set_be16(out+pos,tl+extra); added=tl;
        if (id==6 && extra) { set_be16(out+pos+added,0xfffb); added+=2; }
        else if (id==7) for (k=0;k<2;k++) if (!contains_message(in+at+4,tl-4,required[k])) {
            set_be16(out+pos+added,required[k]); added+=2;
        }
        pos+=added;
    }
    set_be16(out+pos,(unsigned)(4+6+4+sizeof(name)+4)); set_be16(out+pos+2,22); pos+=4;
    set_be16(out+pos,6); set_be16(out+pos+2,0); set_be16(out+pos+4,0); pos+=6;
    set_be16(out+pos,(unsigned)(4+sizeof(name))); set_be16(out+pos+2,1); pos+=4;
    for (k=0;k<sizeof(name);k++) out[pos++]=(unsigned char)name[k];
    set_be16(out+pos,4); set_be16(out+pos+2,20); pos+=4;
    set_be16(out+2,(unsigned)pos); *length=pos;
    return ID6_SPEED_ATTEMPTED;
}
