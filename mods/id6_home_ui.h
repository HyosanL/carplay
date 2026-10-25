/* r39 UI-thread-only helpers. Existing link state, no new phone transport. */
struct id6_ui_rect {int left,top,width,height;};
static const struct id6_ui_rect *(*ui_get_rect)(void *);
static void (*ui_set_rect)(void *,const struct id6_ui_rect *);
static int (*ui_link_type)(void);
static void (*ui_button_pic)(void *,int,const char *);
static int ui_type=-1,ui_jog_shortcut,ui_selected=-1;
static int ui_focus_id=22001,ui_focus_from_jog;
static int ui_link_lookup,ui_observed_type=-1,ui_observed_home=-1,ui_observed_page=-1,ui_observed_show=-1;
static void id6_ui_resume(void){ui_type=-1;ui_selected=-1;ui_jog_shortcut=0;ui_focus_id=22001;ui_focus_from_jog=0;}
/* The GUI can be dlopen(RTLD_LOCAL): its lk getter is then invisible to
 * dlsym(NULL,...), even though SDK symbols and normal projection still work.
 * The dispatcher passes its GUI-owned dlsym PLT as resolver. Locate that owner,
 * take a NOLOAD handle to the ALREADY loaded object, and resolve there. Never
 * load another GUI, promote its scope, or infer connectivity from BT alone. */
static void *id6_ui_owner_symbol(resolver r,const char *name){
    struct id6_ui_dl_info {const char *path;void *base;const char *symbol;void *address;} info={0};
    int (*address_of)(const void *,void *)=(void *)r(0,"dladdr");
    void *(*loaded)(const char *,int)=(void *)r(0,"dlopen");
    int (*release)(void *)=(void *)r(0,"dlclose");
    if(!address_of||!loaded||!release||!address_of((const void *)r,&info)||!info.path||!info.path[0])return 0;
    void *owner=loaded(info.path,2|4); /* Linux RTLD_NOW | RTLD_NOLOAD */
    if(!owner)return 0;
    void *symbol=r(owner,name);release(owner);return symbol;
}
static void id6_ui_init(resolver r) {
    ui_get_rect=(void *)r(0,"_ZNK6ZKBase11getPositionEv");
    ui_set_rect=(void *)r(0,"_ZN6ZKBase11setPositionERK14LayoutPosition");
    ui_link_type=(void *)r(0,"_ZN2lk15get_lylink_typeEv");
    ui_link_lookup=ui_link_type?1:0;
    if(!ui_link_type){ui_link_type=id6_ui_owner_symbol(r,"_ZN2lk15get_lylink_typeEv");if(ui_link_type)ui_link_lookup=2;}
    ui_button_pic=(void *)r(0,"_ZN8ZKButton18setButtonStatusPicEiPKc");
}
static int ui_family(int type){return type==1||type==2?1:type==3||type==4?2:0;}
static void ui_place(void *control,struct id6_ui_rect rect) {
    if(!control)return;
    const struct id6_ui_rect *old=ui_get_rect(control);
    if(old&&old->left==rect.left&&old->top==rect.top&&old->width==rect.width&&old->height==rect.height)return;
    ui_set_rect(control,&rect);
}
static int id6_ui_focus_legacy(void *activity) {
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
/* One ordinary root-level button paints the frame. The RadioGroup keeps only
 * logical IDs, with transparent art. No internal RadioButton lookup/reparent,
 * stale parent translation or home-sized rectangle is needed for the new UI. */
static int id6_ui_focus(void *activity) {
    if(!activity||!find_control||!is_visible||!visible||!ui_get_rect||!ui_set_rect)return 0;
    void *frame=find_control(activity,800053);
    if(!frame)return id6_ui_focus_legacy(activity);
    void *group=find_control(activity,94001);
    if(!ui_focus_from_jog||blank||ui_jog_shortcut||!group||!is_visible(group)){
        if(is_visible(frame))visible(frame,0);return 0;}
    const int ids[]={22001,22002,22003,22004,22009,22010};int index=-1;
    for(unsigned i=0;i<6;i++)if(ui_focus_id==ids[i])index=(int)i;
    void *active=0;int main=0,count=0;
    const int slides[]={30003,30002,30004,30001};
    for(unsigned i=0;i<4;i++){void *p=find_control(activity,slides[i]);
        if(p&&is_visible(p)){active=p;main=slides[i]==30001;
            count=main?6:slides[i]==30002?4:3;break;}}
    const struct id6_ui_rect *p=active?ui_get_rect(active):0;
    if(!p||index<0||index>=count||p->width<100||p->width>4096||p->height<100||p->height>2400){
        if(is_visible(frame))visible(frame,0);return 0;}
    int cols=main?3:4,pitch=p->width/cols;
    int width=p->width*(main?495:420)/(main?1665:1824);
    int height=(p->height*62+(main?570:470)/2)/(main?570:470);
    struct id6_ui_rect rect={p->left+(pitch-width)/2+(index%cols)*pitch,p->top,width,height};
    ui_place(frame,rect);
    if(!is_visible(frame))visible(frame,1);
    return 1;
}
static int id6_ui_focus_select(void *activity,int checked) {
    ui_focus_id=checked;ui_focus_from_jog=1;return id6_ui_focus(activity);
}
static void id6_ui_focus_cancel(void *activity) {
    ui_focus_from_jog=0;
    void *frame=activity&&find_control?find_control(activity,800053):0;
    if(frame&&visible)visible(frame,0);
}
static void id6_ui_refresh(void *activity) {
    id6_ui_focus(activity);
    if(!activity||!find_control||!is_visible||!current_page||!visible)return;
    void *home=find_control(activity,30001),*button=find_control(activity,800052);
    if(!button){ui_observed_show=-2;return;}
    int type=ui_link_type?ui_link_type():-1,family=ui_family(type);
    int home_visible=home&&is_visible(home),page=home?current_page(home):-1;
    int show=home_visible&&page==0&&!blank&&family&&ui_button_pic;
    ui_observed_type=type;ui_observed_home=home_visible;ui_observed_page=page;ui_observed_show=!!show;
    void *group=find_control(activity,94001);
    int selected=show&&ui_jog_shortcut&&group&&is_visible(group);
    if(show&&set_picture&&(ui_type!=family||ui_selected!=selected)){
        const char *normal=family==1?"/id6/r39/shortcut-carplay-normal.png":"/id6/r39/shortcut-android-auto-normal.png";
        const char *red=family==1?"/id6/r39/shortcut-carplay-selected.png":"/id6/r39/shortcut-android-auto-selected.png";
        set_picture(button,"");
        if(ui_button_pic){ui_button_pic(button,0,selected?red:normal);ui_button_pic(button,1,red);ui_button_pic(button,2,red);}
        ui_type=family;ui_selected=selected;}
    if(!show){ui_type=-1;ui_selected=-1;ui_jog_shortcut=0;}
    if(!is_visible(button)!=!show)visible(button,show);
}
/* actions 50..57 reverse / 58..65 forward, original desired item 0..7.
 * -1 means preserve the original submenu rotation path. */
static int id6_ui_rotate(unsigned action,void *activity) {
    if(!activity||!find_control||!is_visible||blank)return -1;
    void *home=find_control(activity,30001);
    if(!home||!is_visible(home)){ui_jog_shortcut=0;return -1;}
    for(int id=30002;id<=30004;id++){void *p=find_control(activity,id);if(p&&is_visible(p)){ui_jog_shortcut=0;return -1;}}
    int forward=action>=58,item=(int)(action-(forward?58:50));
    int connected=ui_link_type&&ui_family(ui_link_type())&&ui_button_pic;
    int chosen;
    if(ui_jog_shortcut){ui_jog_shortcut=0;chosen=forward?2:1;}
    else if(connected&&((forward&&item==2)||(!forward&&item==1))){ui_jog_shortcut=1;chosen=6;}
    else chosen=item>=6?(forward?0:5):item;
    id6_ui_refresh(activity);return chosen;
}
static int id6_ui_open(void *activity) {
    if(!activity||!find_control||!is_visible||!current_page||!ui_link_type||!ui_instance||!open_activity||blank)return 0;
    void *home=find_control(activity,30001);
    if(!home||!is_visible(home)||current_page(home)!=0||!ui_family(ui_link_type()))return 0;
    /* Stock connected-link path opens this activity without restarting link. */
    open_activity(ui_instance(),"lylinkviewActivity",0);return 1;
}
