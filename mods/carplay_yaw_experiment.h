/* Included ONLY by the explicitly experimental ARM runtime.
 * PAGCD's X/Y=0 are PLANAR MODEL assumptions, not measured roll/pitch.
 * Z is estimated yaw, not measured angular velocity. No quality field exists
 * in the inspected legacy carrier. The phone may fuse it at any time.
 */
#ifndef ID6_CARPLAY_YAW_EXPERIMENT_H
#define ID6_CARPLAY_YAW_EXPERIMENT_H
#include "carplay_yaw_ipc.h"
struct id6_yaw_state {
    uint32_t requested,start_ms,sequence,producer,last_ms,attempt_ms;
    unsigned have_last,have_attempt,attempts,blocked;
    float filtered;
    char gear;
};
static void id6_yaw_reset(struct id6_yaw_state *s) {
    unsigned char *p=(unsigned char *)s;
    for(unsigned i=0;i<sizeof(*s);i++)p[i]=0;
}
static void id6_yaw_revoke(struct id6_yaw_state *s) {
    /* Keep counters through STOP/disconnect for a subsequent USB export. */
    unsigned attempts=s->attempts,blocked=s->blocked;
    id6_yaw_reset(s);s->attempts=attempts;s->blocked=blocked;
}
static int id6_yaw_request(struct id6_yaw_state *s,const unsigned char *p,
                           unsigned n,uint32_t now) {
    unsigned requested=0;
    id6_yaw_revoke(s);
    if(!p||n<6||n>512||p[0]!=0x40||p[1]!=0x40||be16(p+2)!=n)return 0;
    if(be16(p+4)!=0xfffa)return 0;
    for(unsigned at=6;at<n;) {
        if(n-at<4)return 0;
        unsigned size=be16(p+at),id=be16(p+at+2);
        if(size<4||size>n-at)return 0;
        if(id==5){if(size!=4)return 0;requested=1;}
        at+=size;
    }
    s->requested=requested;s->start_ms=now;
    return (int)requested;
}
static unsigned id6_yaw_identification(const unsigned char *in,unsigned n,
                                      unsigned char *out,unsigned cap) {
    size_t size=0;
    /* Keep speed-only core/API unchanged for the non-experimental build. */
    if(id6_speed_identification(in,n,out,cap,&size,15)!=0||cap-size<4)return 0;
    unsigned at=6;
    while(at<size&&be16(out+at+2)!=22)at+=be16(out+at);
    if(at>=size||at+be16(out+at)!=size)return 0;
    put16(out+size,4);put16(out+size+2,21);
    put16(out+at,be16(out+at)+4);put16(out+2,(unsigned)size+4);
    return (unsigned)size+4;
}
static float id6_yaw_abs(float f){return f<0?-f:f;}
static unsigned id6_yaw_target(unsigned word,unsigned kmh,char gear,float *out) {
    if(word==0||word>=1080||kmh>120||(gear!='P'&&gear!='R'&&gear!='D')||(gear=='P'&&kmh))return ID6_YAW_ENVELOPE;
    /* Hypotheses from the previous numerical study, NOT vehicle evidence:
     * center536, 1.05deg/word, increasing-left, ratio15, L2.69m,
     * understeer0.004125103s^2/m. Never auto-zero from a held steering value.
     */
    float front=((int)word-536)*0.0012217304764f;
    if(id6_yaw_abs(front)>0.7f)return ID6_YAW_ENVELOPE;
    float square=front*front;
    float tangent=front*(1+square*(1.0f/3+square*(2.0f/15+square*(17.0f/315))));
    float speed=(float)kmh/3.6f;
    float rate=speed*tangent/(2.69f+0.004125103f*speed*speed);
    if(gear=='R')rate=-rate;
    if(gear=='P'||!kmh)rate=0;
    /* Check the target BEFORE any filter can hide an impossible input. */
    if(id6_yaw_abs(rate)>0.698131701f||id6_yaw_abs(rate)*speed>3.0f)return ID6_YAW_ENVELOPE;
    *out=rate*57.295779513f;
    return ID6_YAW_SENT;
}
static unsigned id6_yaw_evaluate(struct id6_yaw_state *s,const struct id6_yaw_snapshot *v,
                                 uint32_t now,int32_t *milli_deg_s) {
    float target=0;unsigned result;
    if(!s->requested)return ID6_YAW_NOT_REQUESTED;
    if(v->magic!=ID6_YAW_IPC_MAGIC||v->flags!=ID6_YAW_FLAGS_ALL||!v->producer||
       !v->sequence||v->reserved0||v->reserved1)return ID6_YAW_BAD_SOURCE;
    char gear=id6_confirmed_gear(v->gear);
    if(!gear)return ID6_YAW_UNKNOWN_GEAR;
    if(!v->ms||v->ms>now||!v->speed_ms||!v->angle_ms||v->speed_ms>v->ms||v->angle_ms>v->ms||
       now<v->speed_ms||now-v->speed_ms>500||now<v->angle_ms||now-v->angle_ms>500)return ID6_YAW_STALE;
    if(v->speed_ms<s->start_ms||v->angle_ms<s->start_ms)return ID6_YAW_OLD_SESSION;
    unsigned skew=v->speed_ms>v->angle_ms?v->speed_ms-v->angle_ms:v->angle_ms-v->speed_ms;
    if(skew>200)return ID6_YAW_SOURCE_SKEW;
    if(s->producer&&s->producer!=v->producer){
        /* Restart requires both current sources after this observation. */
        s->have_last=s->have_attempt=0;s->filtered=0;s->start_ms=now;
        s->producer=v->producer;s->sequence=0;
        return ID6_YAW_OLD_SESSION;
    }
    if(s->producer==v->producer&&s->sequence==v->sequence)return ID6_YAW_DUPLICATE;
    if(s->have_last&&now<=s->last_ms)return ID6_YAW_STALE;
    if(s->have_attempt&&now-s->attempt_ms<200)return ID6_YAW_RATE_LIMIT;
    result=id6_yaw_target(v->word,v->kmh,gear,&target);
    if(result)return result;
    /* First-order model lag: backward Euler tau100ms. First sample uses the
     * current target, never invent a zero-rate warmup sample. */
    if(!s->have_last||gear!=s->gear||now-s->last_ms>500)s->filtered=target;
    else {float dt=(float)(now-s->last_ms);s->filtered+=dt/(100.0f+dt)*(target-s->filtered);}
    if(!v->kmh||gear=='P')s->filtered=0;
    if(id6_yaw_abs(s->filtered)>40||id6_yaw_abs(s->filtered)*(float)v->kmh/3.6f>171.887339f)
        return ID6_YAW_ENVELOPE;
    *milli_deg_s=(int32_t)(s->filtered*1000.0f+(s->filtered<0?-0.5f:0.5f));
    s->have_last=1;s->last_ms=now;s->gear=gear;s->sequence=v->sequence;s->producer=v->producer;
    return ID6_YAW_SENT;
}
static void id6_yaw_signed(struct writer *w,int32_t value) {
    uint32_t magnitude=(uint32_t)(value<0?-value:value);
    if(value<0)ch(w,'-');
    uint32_t whole=divide(magnitude,1000);
    number(w,whole,1);ch(w,'.');number(w,magnitude-whole*1000u,3);
}
static unsigned id6_yaw_packet(uint32_t ms,int32_t rate,unsigned char *out,
                               unsigned cap,unsigned *size) {
    if(size)*size=0;
    if(!out||!size||cap<12||rate < -40000||rate>40000)return ID6_YAW_OVERFLOW;
    struct writer w={out,10,cap,0};unsigned checksum=0;
    uint32_t whole=divide(ms,1000);
    ch(&w,'$');text(&w,"PAGCD,");number(&w,whole,1);ch(&w,'.');number(&w,ms-whole*1000u,3);
    text(&w,",1,0.000,0.000,0.000,");id6_yaw_signed(&w,rate);
    if(w.bad)return ID6_YAW_OVERFLOW;
    for(unsigned i=11;i<w.n;i++)checksum^=out[i];
    const char hex[]="0123456789ABCDEF";
    ch(&w,'*');ch(&w,hex[checksum>>4]);ch(&w,hex[checksum&15]);ch(&w,'\r');ch(&w,'\n');ch(&w,0);
    if(w.bad)return ID6_YAW_OVERFLOW;
    out[0]=out[1]=0x40;put16(out+2,(unsigned)w.n);put16(out+4,0xfffb);
    put16(out+6,(unsigned)w.n-6);put16(out+8,0);*size=(unsigned)w.n;
    return ID6_YAW_SENT;
}
#endif
