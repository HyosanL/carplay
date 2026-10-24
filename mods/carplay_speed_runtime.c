/* Embedded in pinned libiap. No imports, extra threads, fake coordinates or
 * GUI-thread CarPlay calls. Transport only on original identity/START owner. */
#include "carplay_speed_sender.c"
#include "carplay_speed_ipc.h"
#ifdef ID6_YAW_EXPERIMENT
#include "carplay_yaw_experiment.h"
#endif
static long system3(long n,long a,long b,long c) {
    register long r0 __asm__("r0")=a,r1 __asm__("r1")=b,r2 __asm__("r2")=c;
    register long r7 __asm__("r7")=n;
    __asm__ volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r7):"memory","cc");return r0;
}
struct stamp {int32_t sec,nsec;};
static uint32_t now_ms(void) {
    struct stamp t;
    if(system3(263,1,(long)&t,0)<0||t.sec<0||t.nsec<0||t.nsec>=1000000000)return 0;
    return (uint32_t)t.sec*1000u+divide((uint32_t)t.nsec,1000000);
}
static unsigned tid(void){return (unsigned)system3(224,0,0,0);}
static unsigned word(void *p,unsigned at){return *(unsigned *)((unsigned char *)p+at);}
static unsigned char byte(void *p,unsigned at){return *((unsigned char *)p+at);}
static volatile unsigned busy;
static volatile unsigned lock_tid;
static struct id6_speed_sender sender;
/* Read by tiny ARM guards: BT/non-CarPlay paths never enter the C runtime. */
static void * volatile context;
static volatile unsigned id6_runtime_active;
static unsigned owner_tid,advertised,pending_identity,sequence,producer,have_poll;
static uint32_t poll_ms,status[8];
#ifdef ID6_YAW_EXPERIMENT
static struct id6_yaw_state yaw;
static uint32_t yaw_status[20];
static void report_yaw(unsigned result,int raw,const struct id6_yaw_snapshot *v,
                       uint32_t ms,int32_t rate) {
    yaw_status[0]=ID6_YAW_STATUS_MAGIC;yaw_status[1]=1;yaw_status[2]=1;
    yaw_status[3]=advertised;yaw_status[4]=yaw.requested;yaw_status[5]=yaw.attempts;
    yaw_status[6]=result;yaw_status[7]=(uint32_t)raw;
    yaw_status[8]=v&&v->speed_ms&&ms>=v->speed_ms?ms-v->speed_ms:0xffffffffu;
    yaw_status[9]=v&&v->angle_ms&&ms>=v->angle_ms?ms-v->angle_ms:0xffffffffu;
    yaw_status[10]=v?v->word:0;yaw_status[11]=v?v->kmh:0;yaw_status[12]=v?v->gear:0;
    yaw_status[13]=(uint32_t)rate;yaw_status[14]=yaw.sequence;yaw_status[15]=yaw.producer;
    yaw_status[16]=yaw.start_ms;yaw_status[17]=yaw.blocked;yaw_status[18]=v?v->flags:0;
    if(result==ID6_YAW_SENT||result==ID6_YAW_TRANSPORT_FAILED)yaw_status[19]=(uint32_t)raw;
    long fd=system3(5,(long)ID6_YAW_STATUS_PATH,0x20241,0600);
    if(fd>=0){system3(4,fd,(long)yaw_status,sizeof(yaw_status));system3(6,fd,0,0);}
}
static void yaw_tick(uint32_t ms) {
    if(!yaw.requested)return;
    struct id6_yaw_snapshot v;unsigned char packet[128];unsigned size=0;
    int32_t rate=0;int raw=0;unsigned result=ID6_YAW_NO_SOURCE;
    long fd=system3(5,(long)ID6_YAW_IPC_PATH,0x20000,0),count=-1;
    if(fd>=0){count=system3(3,fd,(long)&v,sizeof(v));system3(6,fd,0,0);}
    if(count==(long)sizeof(v)) {
        result=id6_yaw_evaluate(&yaw,&v,ms,&rate);
        if(result==ID6_YAW_SENT){
            result=id6_yaw_packet(ms,rate,packet,sizeof(packet),&size);
            if(result==ID6_YAW_SENT){
                yaw.attempt_ms=ms;yaw.have_attempt=1;yaw.attempts++;
                raw=sender.transport(packet,size,sender.session_byte,sender.userdata,sender.flag);
                if(raw<0)result=ID6_YAW_TRANSPORT_FAILED;
            }
        }
    }
    if(result!=ID6_YAW_SENT){
        yaw.blocked++;
        if(result!=ID6_YAW_DUPLICATE&&result!=ID6_YAW_RATE_LIMIT){yaw.have_last=0;yaw.filtered=0;}
    }
    report_yaw(result,raw,count==(long)sizeof(v)?&v:0,ms,rate);
}
#endif
static unsigned stream_requested(void) {
#ifdef ID6_YAW_EXPERIMENT
    return sender.requested||yaw.requested;
#else
    return sender.requested;
#endif
}
static int enter(void){
    if(__sync_lock_test_and_set(&busy,1))return 0;
    lock_tid=tid();return 1;
}
static void leave(void){lock_tid=0;__sync_lock_release(&busy);}
static void report(unsigned result,int raw,uint32_t age) {
    status[0]=0x31505343;status[1]=advertised;status[2]=sender.requested;
    if(result==ID6_SPEED_ATTEMPTED)status[3]++;
    status[4]=result;status[5]=(uint32_t)raw;status[6]=age;status[7]=sequence;
    long fd=system3(5,(long)"/tmp/id6-carplay-speed.status",0x20241,0600);
    if(fd>=0){system3(4,fd,(long)status,sizeof(status));system3(6,fd,0,0);}
}
static void reset(void) {
    id6_runtime_active=0;
    id6_speed_disconnect(&sender);context=0;owner_tid=advertised=pending_identity=0;
    sequence=producer=have_poll=0;
#ifdef ID6_YAW_EXPERIMENT
    id6_yaw_revoke(&yaw);
#endif
}
/* ff70/10034: root+0 is parent userdata. e8 derives from config+40 (mode).
 * This pinned app creates mode3 in its actual CarPlay transport-ready path. */
static int cp_context(void *ctx) {
    void *p=ctx?(void *)(uintptr_t)word(ctx,0):0;
    return p&&word(p,0xe8)==3&&word(p,0xec)&&
        word(p,0x104)==(unsigned)(uintptr_t)ctx&&word(ctx,0x48);
}
unsigned id6_runtime_identity(void *ctx,const unsigned char *in,unsigned n,unsigned char *out) {
    size_t size=0;unsigned result=0;
    if(!ctx||!in||!out||n<6||n>2048||be16(in+4)!=0x1d01||!cp_context(ctx)||!enter())return 0;
    if(!context||context==ctx){
        if(context!=ctx){reset();context=ctx;owner_tid=tid();status[3]=0;}
        if(owner_tid==tid()){
#ifdef ID6_YAW_EXPERIMENT
            size=id6_yaw_identification(in,n,out,2048);
            id6_yaw_revoke(&yaw);
#else
            if(id6_speed_identification(in,n,out,2048,&size,15)!=0)size=0;
#endif
        }
        if(size){
            pending_identity=1;advertised=id6_runtime_active=0;sender.requested=sender.count=0;result=(unsigned)size;
        }
    }
    leave();return result;
}
void id6_runtime_identity_done(void *ctx,int raw,unsigned replaced) {
    if(!enter())return;
    if(context==ctx&&owner_tid==tid()&&pending_identity&&replaced){
        pending_identity=0;
        if(raw>=0&&cp_context(ctx)){
            advertised=id6_runtime_active=1;
            id6_speed_connect(&sender,(id6_speed_transport)(uintptr_t)word(ctx,0x48),
                (void *)(uintptr_t)word(ctx,0),byte(ctx,0x20),0,31);
        }else reset();
        report(ID6_SPEED_NOT_REQUESTED,raw,0);
#ifdef ID6_YAW_EXPERIMENT
        report_yaw(ID6_YAW_NOT_REQUESTED,raw,0,0,0);
#endif
    }
    leave();
}
void id6_runtime_request(unsigned msg,const unsigned char *payload,unsigned n,void *ctx) {
    unsigned char p[512];
    if(msg!=0xfffa&&msg!=0xfffc)return;
    if(!ctx||context!=ctx||!advertised)return;
    if(!enter())return;
    if(context==ctx&&advertised&&owner_tid==tid()){
        if(n>506||(!payload&&n)){sender.requested=sender.count=0;
#ifdef ID6_YAW_EXPERIMENT
            id6_yaw_revoke(&yaw);
#endif
        }
        else{
            p[0]=p[1]=0x40;put16(p+2,n+6);put16(p+4,msg);
            for(unsigned i=0;i<n;i++)p[i+6]=payload[i];
            id6_speed_request(&sender,p,n+6);
#ifdef ID6_YAW_EXPERIMENT
            id6_yaw_request(&yaw,p,n+6,now_ms());
#endif
        }
        have_poll=0;report(ID6_SPEED_NOT_REQUESTED,0,0);
#ifdef ID6_YAW_EXPERIMENT
        report_yaw(ID6_YAW_NOT_REQUESTED,0,0,0,0);
#endif
    }
    leave();
}
void id6_runtime_tick(void) {
    if(!id6_runtime_active)return;
    struct id6_speed_snapshot v;uint32_t ms=now_ms();int raw=0;
    if(!ms||!enter())return;
    if(!context||!advertised||owner_tid!=tid()||!stream_requested()){leave();return;}
    if(have_poll&&ms>=poll_ms&&ms-poll_ms<200){leave();return;}
    poll_ms=ms;have_poll=1;
#ifdef ID6_YAW_EXPERIMENT
    yaw_tick(ms);
    if(!sender.requested){leave();return;}
#endif
    long fd=system3(5,(long)ID6_SPEED_IPC_PATH,0x20000,0),count=-1;
    if(fd>=0){count=system3(3,fd,(long)&v,sizeof(v));system3(6,fd,0,0);}
    uint32_t age=0xffffffffu;
    if(count==(long)sizeof(v)&&v.magic==ID6_SPEED_IPC_MAGIC&&v.reserved==0&&v.producer&&
       v.ms&&v.ms<=ms&&ms-v.ms<=2000&&v.kmh<=255){
        age=ms-v.ms;
        if(!v.valid||!id6_confirmed_gear(v.gear))sender.count=0;
        else if(v.sequence!=sequence||v.producer!=producer){
            if(producer&&producer!=v.producer){sender.count=sender.have_last=0;}
            id6_speed_sample(&sender,sender.generation,v.ms,v.kmh,id6_confirmed_gear(v.gear));
        }
        sequence=v.sequence;producer=v.producer;
    }else sender.count=0;
    int result=id6_speed_tick(&sender,ms,&raw);
    report((unsigned)result,raw,age);leave();
}
void id6_runtime_close(void *ctx) {
    /* r41 incorrectly waited even for unrelated BT contexts. Never take the
     * CarPlay lock for a foreign close. The ARM guard enforces this too. */
    if(!ctx||context!=ctx)return;
    if(busy&&lock_tid==tid()){
        /* Original transport can synchronously destroy this session. Waiting
         * for our own callback lock deadlocks. Revoke under the already-owned
         * lock; sender post-callback code uses no vendor context after return. */
        reset();report(ID6_SPEED_DISCONNECTED,0,0);
#ifdef ID6_YAW_EXPERIMENT
        report_yaw(ID6_YAW_NOT_REQUESTED,0,0,0,0);
#endif
        return;
    }
    /* A different thread may finish an in-flight callback before real free. */
    while(!enter())system3(158,0,0,0);
    if(context==ctx){reset();report(ID6_SPEED_DISCONNECTED,0,0);
#ifdef ID6_YAW_EXPERIMENT
        report_yaw(ID6_YAW_NOT_REQUESTED,0,0,0,0);
#endif
    }
    leave();
}
typedef int (*wait_fn)(void *,void *);
typedef int (*timed_fn)(void *,void *,const struct stamp *);
int id6_runtime_wait(void *cond,void *mutex,void *link,const uintptr_t *api) {
    int enabled=0;
    if(enter()){enabled=context&&advertised&&stream_requested()&&owner_tid==tid();leave();}
    if(!enabled)return ((wait_fn)api[0])(cond,mutex);
    struct stamp deadline;
    if(system3(263,0,(long)&deadline,0)<0)return ((wait_fn)api[0])(cond,mutex);
    deadline.nsec+=250000000;
    if(deadline.nsec>=1000000000){deadline.sec++;deadline.nsec-=1000000000;}
    int result=((timed_fn)api[1])(cond,mutex,&deadline);
    if(result==110){
        /* Mutex held again. Original 4588 consumes one wake token; timer wake
         * never pretends an incoming iAP message or changes original events. */
        unsigned *pending=(unsigned *)((unsigned char *)link+0x1c);
        if(*pending<0x7fffffffu){++*pending;return 0;}
    }
    return result;
}
