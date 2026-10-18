/* r38 UI-thread-only helpers. Existing link state, no new phone transport. */
struct id6_ui_rect {int left,top,width,height;};
static const struct id6_ui_rect *(*ui_get_rect)(void *);
static void (*ui_set_rect)(void *,const struct id6_ui_rect *);
static int (*ui_link_type)(void);
static int ui_type=-1;
static void id6_ui_resume(void){ui_type=-1;}
static void id6_ui_init(resolver r) {
    ui_get_rect=(void *)r(0,"_ZNK6ZKBase11getPositionEv");
    ui_set_rect=(void *)r(0,"_ZN6ZKBase11setPositionERK14LayoutPosition");
    ui_link_type=(void *)r(0,"_ZN2lk15get_lylink_typeEv");
}
static int ui_family(int type){return type==1||type==2?1:type==3||type==4?2:0;}
static void ui_place(void *control,struct id6_ui_rect rect) {
    if(!control)return;
    const struct id6_ui_rect *old=ui_get_rect(control);
    if(old&&old->left==rect.left&&old->top==rect.top&&old->width==rect.width&&old->height==rect.height)return;
    ui_set_rect(control,&rect);
}
static int id6_ui_focus(void *activity) {
    if(!activity||!find_control||!is_visible||!ui_get_rect||!ui_set_rect)return 0;
    void *active=0;int main=0;
    const int slides[]={30003,30002,30004,30001};
    for(unsigned i=0;i<4;i++) {void *p=find_control(activity,slides[i]);
        if(p&&is_visible(p)){active=p;main=slides[i]==30001;break;}}
    if(!active)return 0;
    const struct id6_ui_rect *r=ui_get_rect(active);if(!r||r->width<100||r->width>4096||r->height<100||r->height>2400)return 0;
    struct id6_ui_rect rect=*r;
    ui_place(find_control(activity,110002),rect);
    ui_place(find_control(activity,94001),(struct id6_ui_rect){0,0,rect.width,rect.height});
    int cols=main?3:4,pitch=rect.width/cols;
    int width=main?rect.width*495/1665:rect.width*420/1824;
    int height=(rect.height*62+(main?570:470)/2)/(main?570:470);
    const int ids[]={22001,22002,22003,22004,22009,22010};
    for(unsigned i=0;i<6;i++)ui_place(find_control(activity,ids[i]),
        (struct id6_ui_rect){(pitch-width)/2+(int)(i%(unsigned)cols)*pitch,0,width,height});
    return 1;
}
static void id6_ui_refresh(void *activity) {
    id6_ui_focus(activity);
    if(!activity||!find_control||!is_visible||!current_page||!visible)return;
    void *home=find_control(activity,30001),*button=find_control(activity,800052);
    if(!button)return;
    int family=ui_link_type?ui_family(ui_link_type()):0;
    int show=home&&is_visible(home)&&current_page(home)==0&&!blank&&family;
    if(show&&set_picture&&ui_type!=family){
        set_picture(button,family==1?"/id6/r38/shortcut-carplay.png":"/id6/r38/shortcut-android-auto.png");ui_type=family;}
    if(!show)ui_type=-1;
    if(!is_visible(button)!=!show)visible(button,show);
}
static int id6_ui_open(void *activity) {
    if(!activity||!find_control||!is_visible||!current_page||!ui_link_type||!ui_instance||!open_activity||blank)return 0;
    void *home=find_control(activity,30001);
    if(!home||!is_visible(home)||current_page(home)!=0||!ui_family(ui_link_type()))return 0;
    /* Stock connected-link path opens this activity without restarting link. */
    open_activity(ui_instance(),"lylinkviewActivity",0);return 1;
}
