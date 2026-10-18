#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "../mods/native_id6.c"

struct fake_control {int id,show;struct id6_ui_rect rect;};
static struct fake_control controls[18];
static int link_type,link_page,opened,changes;
static char shortcut_pic[128];
static void *find(void *a,int id){(void)a;for(unsigned i=0;i<18;i++)if(controls[i].id==id)return &controls[i];return 0;}
static int shown(void *p){return ((struct fake_control *)p)->show;}
static int page_of(void *p){(void)p;return link_page;}
static const struct id6_ui_rect *rect_of(void *p){return &((struct fake_control *)p)->rect;}
static void rect_set(void *p,const struct id6_ui_rect *r){((struct fake_control *)p)->rect=*r;changes++;}
static void show(void *p,int value){((struct fake_control *)p)->show=!!value;}
static int type_of(void){return link_type;}
static void pic_set(void *p,const char *name){(void)p;snprintf(shortcut_pic,sizeof(shortcut_pic),"%s",name);}
static void *context(void){return (void *)1;}
static void open_link(void *p,const char *name,void *intent){assert(p==(void *)1&&!strcmp(name,"lylinkviewActivity")&&!intent);opened++;}

int main(void){
    const int ids[]={30001,30002,30003,30004,110002,94001,22001,22002,22003,22004,22009,22010,800052};
    for(unsigned i=0;i<sizeof(ids)/sizeof(ids[0]);i++)controls[i].id=ids[i];
    find_control=find;is_visible=shown;current_page=page_of;visible=show;
    ui_get_rect=rect_of;ui_set_rect=rect_set;ui_link_type=type_of;
    set_picture=pic_set;ui_instance=context;open_activity=open_link;
    struct fake_control *home=find(0,30001),*nav=find(0,30003),*frame=find(0,110002),*radio=find(0,22002),*button=find(0,800052);
    home->rect=(struct id6_ui_rect){127,75,1665,570};home->show=1;
    assert(id6_ui_focus((void *)1));assert(frame->rect.left==127&&frame->rect.top==75);
    assert(radio->rect.left==585&&radio->rect.width==495&&radio->rect.height==62);
    int old=changes;assert(id6_ui_focus((void *)1));assert(changes==old);
    home->show=0;nav->show=1;nav->rect=(struct id6_ui_rect){48,130,1824,470};
    assert(id6_ui_focus((void *)1));assert(frame->rect.left==48&&frame->rect.top==130);
    assert(radio->rect.left==474&&radio->rect.width==420&&radio->rect.height==62);
    nav->rect=(struct id6_ui_rect){32,87,1216,313};assert(id6_ui_focus((void *)1));
    assert(radio->rect.left==316&&radio->rect.width==280&&radio->rect.height==41);
    for(link_type=0;link_type<16;link_type++){
        home->show=1;nav->show=0;link_page=0;blank=0;
        id6_ui_refresh((void *)1);int expected=link_type>=1&&link_type<=4;
        assert(button->show==expected);int before=opened;
        assert(id6_ui_open((void *)1)==expected);assert(opened==before+expected);
        if(expected)assert(strstr(shortcut_pic,link_type<=2?"carplay.png":"android-auto.png"));
        link_page=1;id6_ui_refresh((void *)1);assert(!button->show&&!id6_ui_open((void *)1));
        link_page=0;home->show=0;nav->show=1;id6_ui_refresh((void *)1);assert(!button->show&&!id6_ui_open((void *)1));
        home->show=1;nav->show=0;blank=1;id6_ui_refresh((void *)1);assert(!button->show&&!id6_ui_open((void *)1));
    }
    blank=0;link_page=0;link_type=4;home->show=1;nav->show=0;
    ui_type=2;shortcut_pic[0]=0;id6_ui_resume();id6_ui_refresh((void *)1);
    assert(strstr(shortcut_pic,"android-auto.png"));
    assert(!id6_ui_open(0));puts("NATIVE_HOME_UI_TESTS_OK");return 0;
}
