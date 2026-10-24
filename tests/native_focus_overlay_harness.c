#include <assert.h>
#include <stdio.h>
#include "../mods/native_id6.c"

struct node {int id,show;struct id6_ui_rect rect;};
static struct node nodes[8];
static unsigned radio_lookups;
static void *lookup(void *activity,int id){
    assert(activity==(void *)1);
    if(id>=22001&&id<=22012)radio_lookups++;
    for(unsigned i=0;i<8;i++)if(nodes[i].id==id)return nodes+i;
    return 0;
}
static int shown(void *p){return ((struct node *)p)->show;}
static void show(void *p,int value){((struct node *)p)->show=!!value;}
static const struct id6_ui_rect *rect_of(void *p){return &((struct node *)p)->rect;}
static void place(void *p,const struct id6_ui_rect *r){((struct node *)p)->rect=*r;}

int main(void){
    const int ids[]={30001,30002,30003,30004,94001,800053,800052,110002};
    const int radios[]={22001,22002,22003,22004,22009,22010};
    for(unsigned i=0;i<8;i++)nodes[i].id=ids[i];
    find_control=lookup;is_visible=shown;visible=show;ui_get_rect=rect_of;ui_set_rect=place;
    struct node *frame=lookup((void *)1,800053),*group=lookup((void *)1,94001);
    for(int scale=2;scale<=4;scale++){
        int root_width=scale==2?1280:scale==3?1920:2400;
        for(int menu=30001;menu<=30004;menu++){
            for(unsigned i=0;i<4;i++)nodes[i].show=nodes[i].id==menu;
            struct node *slide=lookup((void *)1,menu);int main=menu==30001;
            slide->rect=(struct id6_ui_rect){(main?127:48)*root_width/1920,
                (main?75:130)*root_width/1920,(main?1665:1824)*root_width/1920,
                (main?570:470)*root_width/1920};
            int count=main?6:menu==30002?4:3;group->show=1;blank=ui_jog_shortcut=0;
            for(int index=0;index<6;index++){
                int ok=id6_ui_focus_select((void *)1,radios[index]);
                assert(ok==(index<count));assert(frame->show==(index<count));
                if(index>=count)continue;
                int width=slide->rect.width*(main?495:420)/(main?1665:1824);
                int pitch=slide->rect.width/(main?3:4);
                assert(frame->rect.left==slide->rect.left+(pitch-width)/2+(index%(main?3:4))*pitch);
                assert(frame->rect.top==slide->rect.top&&frame->rect.width==width);
                assert(frame->rect.height==(slide->rect.height*62+(main?570:470)/2)/(main?570:470));
                assert(frame->rect.left>=slide->rect.left&&frame->rect.left+width<=slide->rect.left+slide->rect.width);
                if(root_width==1920)printf("FOCUS %d %d %d %d %d %d\n",menu,index,
                    frame->rect.left,frame->rect.top,frame->rect.width,frame->rect.height);
            }
            assert(!id6_ui_focus_select((void *)1,22011)&&!frame->show);
            assert(id6_ui_focus_select((void *)1,22001));
            blank=1;assert(!id6_ui_focus((void *)1)&&!frame->show);blank=0;
            group->show=0;assert(!id6_ui_focus((void *)1)&&!frame->show);group->show=1;
            ui_jog_shortcut=1;assert(!id6_ui_focus((void *)1)&&!frame->show);ui_jog_shortcut=0;
            assert(id6_ui_focus_select((void *)1,22001));
            id6_ui_focus_cancel((void *)1);assert(!frame->show);
            assert(!id6_ui_focus((void *)1)&&!frame->show); /* Poll cannot revive touch-cancelled frame. */
            assert(id6_ui_focus_select((void *)1,22001));
            id6_ui_resume();assert(!id6_ui_focus((void *)1)&&!frame->show);
        }
    }
    assert(radio_lookups==0); /* These are NOT registered standalone fixtures. */
    assert(!id6_ui_focus(0));puts("NATIVE_ROOT_FOCUS_TESTS_OK");return 0;
}
