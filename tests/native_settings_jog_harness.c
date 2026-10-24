#include <assert.h>
#include <stdio.h>
#include <stdint.h>
struct id6_ui_rect {int left,top,width,height;};
struct control {int id,show;struct id6_ui_rect rect;};
static struct control controls[19];
static void *lookup_control(void *activity,int id){(void)activity;for(unsigned i=0;i<19;i++)if(controls[i].id==id)return &controls[i];return 0;}
static void show(void *p,int value){((struct control *)p)->show=value;}
static int shown(void *p){return ((struct control *)p)->show;}
static const struct id6_ui_rect *getrect(void *p){return &((struct control *)p)->rect;}
static void setrect(void *p,const struct id6_ui_rect *r){((struct control *)p)->rect=*r;}
static void *(*find_control)(void *,int)=lookup_control;
static void (*visible)(void *,int)=show;
static int (*is_visible)(void *)=shown;
static const struct id6_ui_rect *(*ui_get_rect)(void *)=getrect;
static void (*ui_set_rect)(void *,const struct id6_ui_rect *)=setrect;
static void ui_place(void *p,struct id6_ui_rect r){ui_set_rect(p,&r);}
#include "../mods/id6_settings_ui.h"
int main(void){
    int index=9;void *activity=(void *)(uintptr_t)1;
    for(int i=0;i<12;i++)controls[i]=(struct control){settings_jog_buttons[i],1,{40+i*10,260+i*5,276,65}};
    controls[12]=(struct control){110004,1,{0}};controls[13]=(struct control){800054,0,{0}};
    int markers[]={50030,50003,50004,50001,50034};
    for(int i=0;i<5;i++)controls[i+14]=(struct control){markers[i],1,{0}};
    assert(id6_settings_jog(80,activity,&index)==1&&index==0);
    for(int i=0;i<12;i++){
        assert(index==i&&controls[13].show);
        assert(controls[13].rect.left==controls[i].rect.left);
        assert(id6_settings_jog(83,activity,&index)==settings_jog_buttons[i]);
        assert(id6_settings_jog(81,activity,&index)==1);
    }
    assert(index==11);
    for(int i=11;i>=0;i--){assert(index==i);id6_settings_jog(82,activity,&index);}
    assert(index==0);
    controls[1].show=0;id6_settings_jog(81,activity,&index);assert(index==2);
    id6_settings_jog(82,activity,&index);assert(index==0);
    assert(id6_settings_jog(84,activity,&index)==1&&!controls[13].show&&index==0);
    for(int i=14;i<19;i++)assert(!controls[i].show);
    controls[12].show=0;assert(id6_settings_jog(80,activity,&index)==0);
    assert(!id6_settings_jog(80,0,&index));assert(!id6_settings_jog(80,activity,0));
    controls[12].show=1;index=999;id6_settings_jog(80,activity,&index);assert(index==0);
    for(int i=0;i<12;i++)controls[i].show=0;
    assert(id6_settings_jog(83,activity,&index)==1&&!controls[13].show);
    puts("NATIVE_SETTINGS_JOG_ALL_BUTTONS_OK");return 0;
}
